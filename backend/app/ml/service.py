from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from app.ml.knowledge import (
    es_equivalencia_clinica,
    evaluar_relacion,
    incompatibilidad_por_sexo,
)
from app.ml.retrieval_cups.catalogo import cargar_catalogo
from app.ml.retrieval_cups.compositor import decidir
from app.ml.zeroshot_classifier import ZeroShotSemanticClassifier

RUTA_MODELO_PAIRWISE = (
    Path(__file__).resolve().parents[3] / "others" / "data" / "cups_retrieval"
    / "pairwise_definitivo" / "modelo"
)


_SEPARADOR_SEGMENTO = " | "

# Usos mínimos de un (código, texto) para tratarlo como el diccionario de la IPS.
MIN_USO_HABITUAL = 5


class ModeloNoDisponible(RuntimeError):
    """El cross-encoder pairwise no se pudo cargar."""

# Orden canónico: debe coincidir con ``_ALERTAS_SEVERIDAD`` (list/export UI).
# El frontend empareja alertas[i] ↔ justificacion[i] ↔ accion[i] por índice.
_ORDEN_INCONSISTENCIAS: tuple[str, ...] = (
    "NO_FACTURADO",
    "SIN_SOPORTE_CLINICO",
    "CODIGO_NO_COINCIDE",
    "INCOMPATIBLE_SEXO",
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
    razon_sexo: str | None = None,
) -> tuple[str, str]:
    """Compone justificacion y accion recomendada a partir de las inconsistencias.

    El orden de los segmentos coincide con ``_ORDEN_INCONSISTENCIAS`` / alertas
    del export, para que la UI pueda alinear etiqueta ↔ justificación ↔ acción.
    """
    segmentos: list[str] = []
    acciones: list[str] = []

    # 1) NO_FACTURADO
    if no_facturado:
        segmentos.append(
            "ALERTA: El procedimiento de la historia clínica no aparece en la "
            "prefactura."
        )
        acciones.append(
            "Genere la prefactura correspondiente o retire el detalle si no aplica."
        )

    # 2) SIN_SOPORTE_CLINICO
    if sin_soporte_clinico:
        segmentos.append(
            "ALERTA: La prefactura no tiene soporte clínico asociado en la "
            "historia clínica."
        )
        acciones.append("Adjunte el soporte clínico o retire el cobro.")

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
                razon = f"{razon}. Texto clínico: '{texto}'"
            if f"'{cups_f}'" not in razon and cups_f != "—":
                razon = f"{razon}. CUPS facturado: '{cups_f}'"
            razon = razon.rstrip(".") + "."
            segmentos.append(f"ALERTA CRITICA: {razon}")
        else:
            segmentos.append(
                f"ALERTA CRITICA: El código CUPS facturado '{cups_f}' no coincide "
                f"con el registrado en la Historia Clínica '{cups_h}'."
                + (f" Texto clínico: '{texto}'." if texto else "")
            )
        acciones.append(
            "Verifique el código CUPS en la prefactura y corrija antes de radicar."
        )

    # INCOMPATIBLE_SEXO
    if razon_sexo:
        segmentos.append(f"ALERTA CRITICA: {razon_sexo}")
        acciones.append("Verifique la identidad del paciente y el servicio antes de radicar.")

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
            f"ALERTA: No existe relación clínica esperada entre el código CUPS "
            f"('{cups_diag}') y el diagnóstico '{diagnostico}' (CIE-10 {cie10})."
        )
        acciones.append(
            "Un auditor médico debe revisar manualmente la justificación clínica "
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
            f"El código CUPS facturado '{cups_facturado}' no coincide "
            f"con el registrado en la Historia Clínica '{cups_hc}'."
        )
        realizada = registro.get("cantidad_realizada")
        facturada = registro.get("cantidad_facturada")
        if realizada is not None and facturada is not None and int(realizada) != int(facturada):
            razon_cod_no_co += (
                f" Además se realizaron {int(realizada)} y se facturaron {int(facturada)}."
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

    razon_sexo = incompatibilidad_por_sexo(
        registro.get("sexo_paciente"),
        [registro.get("descripcion_servicio_facturado"), registro.get("descripcion")],
        cie10=cie10,
    )
    # Un solo problema, un solo hallazgo: el sexo ya explica que no es pertinente.
    diag_no_rel = diag_no_rel and not razon_sexo

    texto_clinico = (registro.get("descripcion") or "").strip()
    # Sin historia se revisa el catálogo con la descripción facturada.
    texto_catalogo = texto_clinico or (registro.get("descripcion_servicio_facturado") or "").strip()
    pendiente_pairwise = (not cod_no_co) and bool(texto_catalogo) and bool(b)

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
        "texto_catalogo": texto_catalogo,
        "pendiente_pairwise": pendiente_pairwise,
        "razon_sexo": razon_sexo,
        "advertencia_codigo": None,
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
        razon_sexo=estado.get("razon_sexo"),
    )
    registro["DIAGNOSTICO_NO_RELACIONADO"] = int(estado["diag_no_rel"])
    registro["CODIGO_NO_COINCIDE"] = int(estado["cod_no_co"])
    registro["INCOMPATIBLE_SEXO"] = int(bool(estado.get("razon_sexo")))
    registro["advertencia_codigo"] = estado.get("advertencia_codigo")
    registro["justificacion"] = justificacion
    registro["accion_recomendada"] = accion
    registro["VALIDADO"] = int(
        not (
            estado["cant_disc"]
            or estado["no_fact"]
            or estado["sin_sop"]
            or estado["diag_no_rel"]
            or estado["cod_no_co"]
            or estado.get("razon_sexo")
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
        equivalencias: dict | None = None,
    ) -> int:
        """Revisa cada (texto, código facturado) con catálogo, atributos y cross-encoder.

        Cada par distinto se evalúa una sola vez. Un texto inusual para su código
        marca ``CODIGO_NO_COINCIDE``. Si es el uso habitual del código en el archivo
        (el diccionario de la IPS no sigue CUPS) queda como advertencia, no como
        cientos de hallazgos. Con códigos distintos en HC y factura, el modelo
        añade su veredicto a la justificación.

        Devuelve cuántos pares distintos evaluó. Lanza ``ModeloNoDisponible``.
        """
        distintos = [
            (i, e["texto_clinico"], e["cups_facturado"])
            for i, e in enumerate(estados)
            if e["cod_no_co"] and e["texto_clinico"] and e["cups_facturado"]
        ]
        if not pendientes and not distintos:
            return 0
        try:
            modelo = self.pairwise_model
            tokenizer = self.pairwise_tokenizer
            catalogo = self.catalogo_cups
        except (FileNotFoundError, OSError, ImportError, RuntimeError, ValueError) as exc:
            raise ModeloNoDisponible(str(exc)) from exc

        decisiones: dict[tuple[str, str], Any] = {}

        def evaluar(texto: str, cups: str):
            clave = (" ".join(texto.lower().split()), cups)
            if clave not in decisiones:
                decisiones[clave] = decidir(texto, cups, catalogo, modelo, tokenizer)
            return decisiones[clave]

        usos: dict[str, Counter] = defaultdict(Counter)
        for e in estados:
            if e["cups_facturado"] and e["texto_catalogo"]:
                usos[e["cups_facturado"]][" ".join(e["texto_catalogo"].lower().split())] += 1

        for idx, texto, cups in pendientes:
            if es_equivalencia_clinica(texto, cups, equivalencias):
                continue
            decision = evaluar(texto, cups)
            if not decision.codigo_no_coincide:
                continue
            veces = usos[cups][" ".join(texto.lower().split())]
            habitual = veces >= MIN_USO_HABITUAL and veces == max(usos[cups].values())
            estado = estados[idx]
            if not habitual and estado["texto_clinico"]:
                estado["cod_no_co"] = True
                estado["razon_cod_no_co"] = decision.justificacion
                continue
            oficial = catalogo.obtener(cups)
            estado["advertencia_codigo"] = (
                f"El código {cups} no existe en el catálogo CUPS 2026."
                if oficial is None
                else f"En CUPS 2026 el código {cups} es '{oficial.descripcion}', no '{texto}'."
            )

        for idx, texto, cups in distintos:
            decision = evaluar(texto, cups)
            veredicto = (
                "El modelo semántico confirma que el texto clínico no describe el código facturado."
                if decision.codigo_no_coincide
                else "El modelo semántico considera compatibles las descripciones: verifique cuál código aplica."
            )
            estados[idx]["razon_cod_no_co"] = f"{estados[idx]['razon_cod_no_co']} {veredicto}"

        return len(decisiones)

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
                    (idx, estado["texto_catalogo"], estado["cups_facturado"])
                )
            estados.append(estado)

        try:
            self.aplicar_pairwise_a_estados(estados, pendientes_pairwise)
        except ModeloNoDisponible:
            pass  # quedan las reglas; la carga persistida sí informa el fallo

        for registro, estado in zip(registros, estados):
            materializar_estado_en_registro(registro, estado)
        return registros


servicio_modelos = ServicioModelos()
