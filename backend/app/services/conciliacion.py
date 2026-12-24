"""Cruce historia clínica ↔ prefactura, único para todas las entradas.

La subida de cuatro archivos, el CSV unificado y la semilla pasan por aquí, así
que el mismo dato produce siempre las mismas filas y banderas.

Dentro de cada atención:

1. Se emparejan una a una las líneas con el mismo código CUPS.
2. Lo que sobra en ambos lados se empareja en orden: mismo acto con código
   distinto (``CODIGO_NO_COINCIDE``), no dos hallazgos sueltos.
3. Lo que queda solo en la historia es ``NO_FACTURADO``; solo en la prefactura,
   ``SIN_SOPORTE_CLINICO``.
"""

from __future__ import annotations

from collections import defaultdict
from statistics import median
from typing import Any

import pandas as pd

from app.services.rules import calcular_banderas

Linea = dict[str, Any]
Par = tuple[Linea | None, Linea | None]


def entero_seguro(valor, default: int = 0) -> int:
    if valor is None or pd.isna(valor):
        return default
    try:
        return int(float(valor))
    except (TypeError, ValueError):
        return default


def real_seguro(valor, default: float = 0.0) -> float:
    if valor is None or pd.isna(valor):
        return default
    try:
        return float(valor)
    except (TypeError, ValueError):
        return default


def texto_seguro(valor) -> str | None:
    if valor is None or pd.isna(valor):
        return None
    texto = str(valor).strip()
    return texto or None


def codigo_seguro(valor) -> str | None:
    """Código CUPS como texto (``890201.0`` → ``890201``)."""
    texto = texto_seguro(valor)
    if texto is None:
        return None
    return texto.removesuffix(".0").upper()


def _en_orden(lineas: list[Linea], clave: str) -> list[Linea]:
    """Orden por identificador (orden de registro); estable si falta."""
    return sorted(lineas, key=lambda x: texto_seguro(x.get(clave)) or "")


def _emparejar_atencion(historia: list[Linea], prefactura: list[Linea]) -> list[Par]:
    libres = list(prefactura)
    pareja: dict[int, Linea] = {}

    # 1) Mismo código, uno a uno; si hay varias, la de la misma cantidad.
    for i, hc in enumerate(historia):
        codigo = codigo_seguro(hc.get("codigo_cups"))
        candidatas = [
            pf for pf in libres
            if codigo and codigo_seguro(pf.get("codigo_cups_facturado")) == codigo
        ]
        if not candidatas:
            continue
        cantidad = entero_seguro(hc.get("cantidad_realizada"))
        elegida = next(
            (pf for pf in candidatas if entero_seguro(pf.get("cantidad_facturada")) == cantidad),
            candidatas[0],
        )
        libres.remove(elegida)
        pareja[i] = elegida

    # 2) Sobrantes de ambos lados: mismo acto con código distinto.
    sin_pareja = [i for i in range(len(historia)) if i not in pareja]
    for i, pf in zip(sin_pareja, list(libres)):
        pareja[i] = pf
        libres.remove(pf)

    pares: list[Par] = [(hc, pareja.get(i)) for i, hc in enumerate(historia)]
    pares.extend((None, pf) for pf in libres)
    return pares


def conciliar_lineas(historia: list[Linea], prefactura: list[Linea]) -> list[Par]:
    grupos: dict[str, tuple[list[Linea], list[Linea]]] = defaultdict(lambda: ([], []))
    for hc in historia:
        grupos[texto_seguro(hc.get("id_atencion")) or ""][0].append(hc)
    for pf in prefactura:
        grupos[texto_seguro(pf.get("id_atencion")) or ""][1].append(pf)

    pares: list[Par] = []
    for hcs, pfs in grupos.values():
        pares.extend(
            _emparejar_atencion(_en_orden(hcs, "id_detalle"), _en_orden(pfs, "id_prefactura"))
        )
    return pares


def _tarifas(prefactura: list[Linea]) -> dict[str, float]:
    """Valor unitario típico de cada código según la propia prefactura."""
    valores: dict[str, list[float]] = defaultdict(list)
    for pf in prefactura:
        codigo = codigo_seguro(pf.get("codigo_cups_facturado"))
        unitario = real_seguro(pf.get("valor_unitario"))
        if codigo and unitario > 0:
            valores[codigo].append(unitario)
    return {codigo: float(median(v)) for codigo, v in valores.items()}


def construir_registros(
    historia: list[Linea],
    prefactura: list[Linea],
    atenciones: dict[str, Linea],
    pacientes: dict[str, Linea],
) -> list[dict]:
    """Filas listas para ``Validacion`` con las banderas estructurales."""
    tarifas = _tarifas(prefactura)
    registros: list[dict] = []

    for numero, (hc, pf) in enumerate(conciliar_lineas(historia, prefactura), start=1):
        hc_ = hc or {}
        pf_ = pf or {}
        id_atencion = texto_seguro(hc_.get("id_atencion")) or texto_seguro(pf_.get("id_atencion")) or ""
        at = atenciones.get(id_atencion, {})
        id_paciente_atencion = texto_seguro(at.get("id_paciente"))
        id_paciente_pf = texto_seguro(pf_.get("id_paciente"))
        id_paciente = id_paciente_atencion or id_paciente_pf
        pac = pacientes.get(id_paciente or "", {})

        if hc and pf:
            estado = "COINCIDE"
        elif hc:
            estado = "SOLO_HISTORIA_CLINICA"
        else:
            estado = "SOLO_PREFACTURA"

        cups_hc = codigo_seguro(hc_.get("codigo_cups"))
        cups_pf = codigo_seguro(pf_.get("codigo_cups_facturado"))
        realizada = entero_seguro(hc_.get("cantidad_realizada"))
        facturada = entero_seguro(pf_.get("cantidad_facturada"))
        soporte = texto_seguro(hc_.get("soporte_clinico"))
        banderas = calcular_banderas(
            estado_conciliacion=estado,
            cantidad_realizada=realizada,
            cantidad_facturada=facturada,
            soporte_clinico=soporte,
            mismo_codigo=not (cups_hc and cups_pf) or cups_hc == cups_pf,
        )

        # Lo no facturado no tiene valor propio: se estima con la tarifa del código.
        estimado = 0.0
        if estado == "SOLO_HISTORIA_CLINICA" and cups_hc in tarifas:
            estimado = tarifas[cups_hc] * max(realizada, 1)

        eps = texto_seguro(pf_.get("eps")) or texto_seguro(at.get("eps"))
        edad = pac.get("edad")
        registros.append(
            {
                "id_detalle": texto_seguro(hc_.get("id_detalle")),
                "id_atencion": id_atencion,
                "id_prefactura": texto_seguro(pf_.get("id_prefactura")),
                "tipo_item": texto_seguro(hc_.get("tipo_item")),
                "codigo_cups": cups_hc,
                "descripcion": texto_seguro(hc_.get("descripcion")),
                "cantidad_realizada": realizada,
                "fecha_registro": texto_seguro(hc_.get("fecha_registro")),
                "soporte_clinico": soporte,
                "profesional_responsable": texto_seguro(hc_.get("profesional_responsable")),
                "id_paciente_prefactura": id_paciente_pf,
                "codigo_cups_facturado": cups_pf,
                "descripcion_servicio_facturado": texto_seguro(pf_.get("descripcion_servicio_facturado")),
                "cantidad_facturada": facturada,
                "valor_unitario": real_seguro(pf_.get("valor_unitario")),
                "valor_total": real_seguro(pf_.get("valor_total")),
                "valor_estimado": estimado,
                "fecha_facturacion": texto_seguro(pf_.get("fecha_facturacion")),
                "eps": eps,
                "codigo_cups_unificado": cups_hc or cups_pf,
                "estado_conciliacion": estado,
                "inconsistencia": banderas["inconsistencia"],
                "descripcion_inconsistencia": banderas["descripcion_inconsistencia"],
                "cantidad_discordante": banderas["cantidad_discordante"],
                "no_facturado": banderas["no_facturado"],
                "sin_soporte_clinico": banderas["sin_soporte_clinico"],
                "validado": banderas["validado"],
                "id_paciente_atencion": id_paciente_atencion,
                "fecha_atencion_atencion": texto_seguro(at.get("fecha_atencion")),
                "tipo_atencion_atencion": texto_seguro(at.get("tipo_atencion")),
                "diagnostico_principal_cie10_atencion": texto_seguro(
                    at.get("diagnostico_principal_cie10")
                ),
                "descripcion_diagnostico_atencion": texto_seguro(at.get("descripcion_diagnostico")),
                "medico_tratante_atencion": texto_seguro(at.get("medico_tratante")),
                "sede_atencion": texto_seguro(at.get("sede")),
                "eps_atencion": texto_seguro(at.get("eps")) or eps,
                "id_paciente_unificado": id_paciente,
                "tipo_documento_paciente": texto_seguro(pac.get("tipo_documento")),
                "edad_paciente": None if edad is None or pd.isna(edad) else entero_seguro(edad),
                "sexo_paciente": texto_seguro(pac.get("sexo")),
                "eps_paciente": texto_seguro(pac.get("eps")) or eps,
                "tipo_afiliacion_paciente": texto_seguro(pac.get("tipo_afiliacion")),
                "ciudad_paciente": texto_seguro(pac.get("ciudad")),
                "_fila_origen": numero,
            }
        )

    return registros


# ---------------------------------------------------------------------------
# CSV unificado → líneas originales
# ---------------------------------------------------------------------------
_CAMPOS_HC = (
    "id_detalle", "id_atencion", "tipo_item", "codigo_cups", "descripcion",
    "cantidad_realizada", "fecha_registro", "soporte_clinico", "profesional_responsable",
)
_CAMPOS_PF = (
    "id_prefactura", "id_atencion", "codigo_cups_facturado", "descripcion_servicio_facturado",
    "cantidad_facturada", "valor_unitario", "valor_total", "fecha_facturacion", "eps",
)
_CAMPOS_ATENCION = {
    "id_paciente": "id_paciente_atencion",
    "fecha_atencion": "fecha_atencion_atencion",
    "tipo_atencion": "tipo_atencion_atencion",
    "diagnostico_principal_cie10": "diagnostico_principal_cie10_atencion",
    "descripcion_diagnostico": "descripcion_diagnostico_atencion",
    "medico_tratante": "medico_tratante_atencion",
    "sede": "sede_atencion",
    "eps": "eps_atencion",
}
_CAMPOS_PACIENTE = {
    "tipo_documento": "tipo_documento_paciente",
    "edad": "edad_paciente",
    "sexo": "sexo_paciente",
    "eps": "eps_paciente",
    "tipo_afiliacion": "tipo_afiliacion_paciente",
    "ciudad": "ciudad_paciente",
}


def _completar(destino: Linea, fila: Linea, mapa: dict[str, str]) -> None:
    for campo, columna in mapa.items():
        if destino.get(campo) is None and texto_seguro(fila.get(columna)) is not None:
            destino[campo] = fila.get(columna)


def lineas_desde_unificado(
    df: pd.DataFrame,
) -> tuple[list[Linea], list[Linea], dict[str, Linea], dict[str, Linea]]:
    """Recupera las líneas de HC y de prefactura de un CSV ya unificado.

    Las banderas y el emparejamiento que traiga el archivo se ignoran: se vuelven
    a calcular. Una línea repetida (mismo identificador) cuenta una sola vez.
    """
    historia: list[Linea] = []
    prefactura: list[Linea] = []
    atenciones: dict[str, Linea] = {}
    pacientes: dict[str, Linea] = {}
    vistos_hc: set[str] = set()
    vistos_pf: set[str] = set()

    for fila in df.to_dict("records"):
        id_atencion = texto_seguro(fila.get("id_atencion")) or ""

        id_detalle = texto_seguro(fila.get("id_detalle"))
        if (id_detalle or texto_seguro(fila.get("codigo_cups"))) and id_detalle not in vistos_hc:
            historia.append({c: fila.get(c) for c in _CAMPOS_HC})
            if id_detalle:
                vistos_hc.add(id_detalle)

        id_pf = texto_seguro(fila.get("id_prefactura"))
        if (id_pf or texto_seguro(fila.get("codigo_cups_facturado"))) and id_pf not in vistos_pf:
            linea = {c: fila.get(c) for c in _CAMPOS_PF}
            linea["id_paciente"] = fila.get("id_paciente_prefactura")
            prefactura.append(linea)
            if id_pf:
                vistos_pf.add(id_pf)

        atencion = atenciones.setdefault(id_atencion, {})
        _completar(atencion, fila, _CAMPOS_ATENCION)
        id_paciente = (
            texto_seguro(fila.get("id_paciente_unificado"))
            or texto_seguro(fila.get("id_paciente_atencion"))
            or texto_seguro(fila.get("id_paciente_prefactura"))
        )
        if id_paciente:
            if atencion.get("id_paciente") is None:
                atencion["id_paciente"] = id_paciente
            _completar(pacientes.setdefault(id_paciente, {}), fila, _CAMPOS_PACIENTE)

    return historia, prefactura, atenciones, pacientes
