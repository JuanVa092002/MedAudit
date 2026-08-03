from __future__ import annotations

from pathlib import Path
from typing import Any

from app.ml.knowledge import evaluar_relacion
from app.ml.retrieval_cups.catalogo import cargar_catalogo
from app.ml.retrieval_cups.compositor import decidir
from app.ml.zeroshot_classifier import ZeroShotSemanticClassifier

RUTA_MODELO_PAIRWISE = (
    Path(__file__).resolve().parents[3] / "others" / "data" / "cups_retrieval"
    / "pairwise_definitivo" / "modelo"
)


_SEPARADOR_SEGMENTO = " | "

# Orden canónico: debe coincidir con ``_ALERTAS_SEVERIDAD`` (list/export UI).
# El frontend empareja alertas[i] ↔ justificacion[i] ↔ accion[i] por índice.
_ORDEN_INCONSISTENCIAS: tuple[str, ...] = (
    "NO_FACTURADO",
    "SIN_SOPORTE_CLINICO",
    "CODIGO_NO_COINCIDE",
    "CANTIDAD_DISCORDANTE",
    "DIAGNOSTICO_NO_RELACIONADO",
)


def _recortar(texto: str, max_len: int = 180) -> str:
    t = " ".join((texto or "").split())
    if len(t) <= max_len:
        return t
    return t[: max_len - 1].rstrip() + "…"


def _componer_auditoria_multilabel(
    *,
    cantidad_discordante: bool,
    no_facturado: bool,
    sin_soporte_clinico: bool,
    diagnostico_no_relacionado: bool,
    codigo_no_coincide: bool,
    cantidad_realizada: int,
    cantidad_facturada: int,
    cups_hc: str,
    cups_facturado: str,
    diagnostico: str,
    cie10: str,
    texto_clinico: str = "",
    razon_cod_no_co: str | None = None,
) -> tuple[str, str]:
    """Compone justificacion y accion recomendada a partir de las 5 inconsistencias.

    El orden de los segmentos coincide con ``_ORDEN_INCONSISTENCIAS`` / alertas
    del export, para que la UI pueda alinear etiqueta ↔ justificación ↔ acción.
    """
    segmentos: list[str] = []
    acciones: list[str] = []

    # 1) NO_FACTURADO
    if no_facturado:
        segmentos.append(
            "ALERTA: El procedimiento de la historia clinica no aparece en la "
            "prefactura."
        )
        acciones.append(
            "Genere la prefactura correspondiente o retire el detalle si no aplica."
        )

    # 2) SIN_SOPORTE_CLINICO
    if sin_soporte_clinico:
        segmentos.append(
            "ALERTA: La prefactura no tiene soporte clinico asociado en la "
            "historia clinica."
        )
        acciones.append("Adjunte el soporte clinico o retire el cobro.")

    # 3) CODIGO_NO_COINCIDE
    if codigo_no_coincide:
        texto = _recortar(texto_clinico)
        cups_f = cups_facturado or "—"
        cups_h = cups_hc or "—"
        if razon_cod_no_co:
            # Pairwise / política / catálogo: la razón ya puede citar texto+CUPS;
            # reforzamos ambos datos de forma explícita si faltan.
            razon = razon_cod_no_co.rstrip(".")
            if texto and texto.lower() not in razon.lower():
                razon = (
                    f"{razon}. Texto clinico: '{texto}'. "
                    f"CUPS facturado: '{cups_f}'."
                )
            elif f"'{cups_f}'" not in razon and cups_f != "—":
                razon = f"{razon}. CUPS facturado: '{cups_f}'."
            segmentos.append(f"ALERTA CRITICA: {razon}")
        else:
            segmentos.append(
                f"ALERTA CRITICA: El codigo CUPS facturado '{cups_f}' no coincide "
                f"con el registrado en la Historia Clinica '{cups_h}'."
                + (f" Texto clinico: '{texto}'." if texto else "")
            )
        acciones.append(
            "Verifique el codigo CUPS en la prefactura y corrija antes de radicar."
        )

    # 4) CANTIDAD_DISCORDANTE
    if cantidad_discordante:
        segmentos.append(
            f"ALERTA: Cantidad realizada ({cantidad_realizada}) difiere de la "
            f"facturada ({cantidad_facturada})."
        )
        acciones.append("Verifique y concilie la cantidad antes de radicar.")

    # 5) DIAGNOSTICO_NO_RELACIONADO
    if diagnostico_no_relacionado:
        cups_diag = cups_facturado or cups_hc or "—"
        segmentos.append(
            f"ALERTA: No existe relacion clinica esperada entre el codigo CUPS "
            f"('{cups_diag}') y el diagnostico '{diagnostico}' (CIE-10 {cie10})."
        )
        acciones.append(
            "Un auditor medico debe revisar manualmente la justificacion clinica "
            "antes de radicar."
        )

    if not segmentos:
        return (
            "VALIDACION: Coincidencia estructural y semantica verificada.",
            "Proceda con la radicacion sin observaciones.",
        )
    return _SEPARADOR_SEGMENTO.join(segmentos), _SEPARADOR_SEGMENTO.join(acciones)


def calcular_estado_deterministico(registro: dict[str, Any]) -> dict[str, Any]:
    """Flags baratos (sin DL): DIAG knowledge + CODIGO por desigualdad exacta de CUPS.

    DIAGNOSTICO_NO_RELACIONADO es determinístico (capa de conocimiento CIE-10/CUPS).
    CODIGO_NO_COINCIDE exacto también; el pairwise se aplica después solo si
    ``pendiente_pairwise`` es True.
    """
    norm = ZeroShotSemanticClassifier._normalizar_cups
    cups_hc = registro.get("codigo_cups")
    cups_facturado = registro.get("codigo_cups_facturado")
    diagnostico = (registro.get("descripcion_diagnostico_atencion") or "").strip()
    procedimiento = (
        registro.get("descripcion_servicio_facturado")
        or registro.get("descripcion")
        or ""
    ).strip()
    cie10 = registro.get("diagnostico_principal_cie10_atencion")

    a, b = norm(cups_hc), norm(cups_facturado)
    cod_no_co = bool(a) and bool(b) and a != b
    razon_cod_no_co: str | None = None
    if cod_no_co:
        razon_cod_no_co = (
            f"El codigo CUPS facturado '{cups_facturado}' no coincide "
            f"con el registrado en la Historia Clinica '{cups_hc}'."
        )

    cant_disc = bool(
        registro.get("CANTIDAD_DISCORDANTE")
        if "CANTIDAD_DISCORDANTE" in registro
        else registro.get("cantidad_discordante")
    )
    no_fact = bool(
        registro.get("NO_FACTURADO")
        if "NO_FACTURADO" in registro
        else registro.get("no_facturado")
    )
    sin_sop = bool(
        registro.get("SIN_SOPORTE_CLINICO")
        if "SIN_SOPORTE_CLINICO" in registro
        else registro.get("sin_soporte_clinico")
    )

    if diagnostico and procedimiento:
        kb = evaluar_relacion(
            diagnostico,
            procedimiento,
            cie10=cie10,
            cups=cups_hc or cups_facturado,
        )
        diag_no_rel = kb.estado == "NO_RELACIONADO"
    else:
        diag_no_rel = False

    texto_clinico = (registro.get("descripcion") or "").strip()
    pendiente_pairwise = (not cod_no_co) and bool(texto_clinico) and bool(b)

    return {
        "cant_disc": cant_disc,
        "no_fact": no_fact,
        "sin_sop": sin_sop,
        "diag_no_rel": diag_no_rel,
        "cod_no_co": cod_no_co,
        "razon_cod_no_co": razon_cod_no_co,
        "cantidad_realizada": int(registro.get("cantidad_realizada") or 0),
        "cantidad_facturada": int(registro.get("cantidad_facturada") or 0),
        "cups_hc": str(cups_hc or ""),
        "cups_facturado": str(cups_facturado or ""),
        "diagnostico": diagnostico,
        "cie10": str(cie10 or ""),
        "texto_clinico": texto_clinico,
        "pendiente_pairwise": pendiente_pairwise,
    }


def materializar_estado_en_registro(registro: dict[str, Any], estado: dict[str, Any]) -> None:
    """Escribe DIAG/CODIGO/justificacion/accion/VALIDADO sobre un dict de export."""
    justificacion, accion = _componer_auditoria_multilabel(
        cantidad_discordante=estado["cant_disc"],
        no_facturado=estado["no_fact"],
        sin_soporte_clinico=estado["sin_sop"],
        diagnostico_no_relacionado=estado["diag_no_rel"],
        codigo_no_coincide=estado["cod_no_co"],
        cantidad_realizada=estado["cantidad_realizada"],
        cantidad_facturada=estado["cantidad_facturada"],
        cups_hc=estado["cups_hc"],
        cups_facturado=estado["cups_facturado"],
        diagnostico=estado["diagnostico"],
        cie10=estado["cie10"],
        texto_clinico=estado.get("texto_clinico") or "",
        razon_cod_no_co=estado["razon_cod_no_co"],
    )
    registro["DIAGNOSTICO_NO_RELACIONADO"] = int(estado["diag_no_rel"])
    registro["CODIGO_NO_COINCIDE"] = int(estado["cod_no_co"])
    registro["justificacion"] = justificacion
    registro["accion_recomendada"] = accion
    registro["VALIDADO"] = int(
        not (
            estado["cant_disc"]
            or estado["no_fact"]
            or estado["sin_sop"]
            or estado["diag_no_rel"]
            or estado["cod_no_co"]
        )
    )


class ServicioModelos:
    def __init__(self) -> None:
        self._pairwise_model = None
        self._pairwise_tokenizer = None
        self._catalogo_cups = None

    @property
    def catalogo_cups(self):
        """Catalogo CUPS 2026 (carga perezosa y cacheada)."""
        if self._catalogo_cups is None:
            self._catalogo_cups = cargar_catalogo()
        return self._catalogo_cups

    @property
    def pairwise_model(self):
        """Cross-encoder pairwise de CODIGO_NO_COINCIDE (carga perezosa y cacheada)."""
        if self._pairwise_model is None:
            from transformers import AutoModelForSequenceClassification

            self._pairwise_model = AutoModelForSequenceClassification.from_pretrained(
                str(RUTA_MODELO_PAIRWISE)
            )
        return self._pairwise_model

    @property
    def pairwise_tokenizer(self):
        if self._pairwise_tokenizer is None:
            from transformers import AutoTokenizer

            self._pairwise_tokenizer = AutoTokenizer.from_pretrained(
                str(RUTA_MODELO_PAIRWISE)
            )
        return self._pairwise_tokenizer

    def aplicar_pairwise_a_estados(
        self,
        estados: list[dict[str, Any]],
        pendientes: list[tuple[int, str, str]],
    ) -> None:
        """Actualiza ``cod_no_co``/razón en ``estados`` vía cross-encoder pairwise."""
        if not pendientes:
            return
        try:
            modelo = self.pairwise_model
            tokenizer = self.pairwise_tokenizer
            catalogo = self.catalogo_cups
        except (FileNotFoundError, OSError, ImportError, RuntimeError):
            return
        for idx, texto, cups_fact in pendientes:
            decision = decidir(texto, cups_fact, catalogo, modelo, tokenizer)
            if decision.codigo_no_coincide:
                estados[idx]["cod_no_co"] = True
                estados[idx]["razon_cod_no_co"] = decision.justificacion

    def enriquecer_registros_con_ia(self, registros: list[dict]) -> list[dict]:
        """Enriquece cada fila con etiquetas en formato multi-label (in-memory).

        Por cada registro añade:
          - DIAGNOSTICO_NO_RELACIONADO (0/1) — knowledge determinística
          - CODIGO_NO_COINCIDE        (0/1) — exacta + pairwise
          - justificacion / accion_recomendada

        Preferir persistir en BD tras ETL; este método queda para tests y
        recompute on-demand.
        """
        estados: list[dict] = []
        pendientes_pairwise: list[tuple[int, str, str]] = []

        for idx, registro in enumerate(registros):
            estado = calcular_estado_deterministico(registro)
            if estado["pendiente_pairwise"]:
                pendientes_pairwise.append(
                    (idx, estado["texto_clinico"], registro.get("codigo_cups_facturado"))
                )
            estados.append(estado)

        self.aplicar_pairwise_a_estados(estados, pendientes_pairwise)

        for registro, estado in zip(registros, estados):
            materializar_estado_en_registro(registro, estado)
        return registros


servicio_modelos = ServicioModelos()
