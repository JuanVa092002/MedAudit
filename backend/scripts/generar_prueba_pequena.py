"""Genera dataset de prueba (30 filas) a partir de un CSV export real.

Toma 5 casos puros de cada inconsistencia + 5 consistentes.
CODIGO_NO_COINCIDE no aparece en el export (el ETL nunca deja CUPS
distintos en la misma fila); se construye a partir de filas CONSISTENTE
cambiando codigo_cups_facturado por otro CUPS genérico real.
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

RAIZ_PROYECTO = Path(__file__).resolve().parents[2]
FUENTE_DEFAULT = RAIZ_PROYECTO / "resultado_20260805T190643Z.csv"
OUT = RAIZ_PROYECTO / "others" / "data" / "prueba_pequena"
OUT_SEP = OUT / "separados"

BINS = [
    "CANTIDAD_DISCORDANTE",
    "NO_FACTURADO",
    "SIN_SOPORTE_CLINICO",
    "DIAGNOSTICO_NO_RELACIONADO",
    "CODIGO_NO_COINCIDE",
]

# Columnas del CSV unificado que consume POST /cargas/unificado (seed)
COLS_UNIFICADO = [
    "_fila_origen",
    "CANTIDAD_DISCORDANTE",
    "NO_FACTURADO",
    "SIN_SOPORTE_CLINICO",
    "VALIDADO",
    "id_detalle",
    "id_atencion",
    "tipo_item",
    "codigo_cups",
    "descripcion",
    "cantidad_realizada",
    "fecha_registro",
    "soporte_clinico",
    "profesional_responsable",
    "id_prefactura",
    "id_paciente_prefactura",
    "codigo_cups_facturado",
    "descripcion_servicio_facturado",
    "cantidad_facturada",
    "valor_unitario",
    "valor_total",
    "fecha_facturacion",
    "eps",
    "codigo_cups_unificado",
    "estado_conciliacion",
    "inconsistencia",
    "descripcion_inconsistencia",
    "id_paciente_atencion",
    "fecha_atencion_atencion",
    "tipo_atencion_atencion",
    "diagnostico_principal_cie10_atencion",
    "descripcion_diagnostico_atencion",
    "medico_tratante_atencion",
    "sede_atencion",
    "eps_atencion",
    "id_paciente_unificado",
    "tipo_documento_paciente",
    "edad_paciente",
    "sexo_paciente",
    "eps_paciente",
    "tipo_afiliacion_paciente",
    "ciudad_paciente",
    "caso_esperado",
    "id_origen",
]


def _v(row: dict, key: str, default: str = "") -> str:
    val = row.get(key, default)
    if val is None:
        return default
    return str(val).strip()


def _solo(row: dict, target: str) -> bool:
    return _v(row, target) == "1" and all(_v(row, b) != "1" for b in BINS if b != target)


def _consistente(row: dict) -> bool:
    return (
        _v(row, "VALIDADO") == "1"
        and _v(row, "alertas") == "CONSISTENTE"
        and _v(row, "estado_conciliacion") == "COINCIDE"
        and all(_v(row, b) != "1" for b in BINS)
        and bool(_v(row, "codigo_cups"))
        and _v(row, "codigo_cups") == _v(row, "codigo_cups_facturado")
        and bool(_v(row, "id_detalle"))
        and bool(_v(row, "id_prefactura"))
    )


def _inconsistencia_y_desc(estado: str) -> tuple[str, str]:
    if estado == "SOLO_HISTORIA_CLINICA":
        return "SI", "Detalle clínico sin prefactura relacionada"
    if estado == "SOLO_PREFACTURA":
        return "SI", "Prefactura sin detalle de historia clínica relacionado"
    return "NO", ""


def a_unificado(row: dict, fila: int, caso: str) -> dict:
    estado = _v(row, "estado_conciliacion")
    inconsistencia, desc_inc = _inconsistencia_y_desc(estado)

    # Flags de reglas (las 3 estructurales). VALIDADO del seed sigue reglas,
    # no las etiquetas IA (DIAG/CODIGO se recalculan al exportar con incluir_ia).
    cant = 1 if _v(row, "CANTIDAD_DISCORDANTE") == "1" else 0
    no_fact = 1 if _v(row, "NO_FACTURADO") == "1" else 0
    sin_sop = 1 if _v(row, "SIN_SOPORTE_CLINICO") == "1" else 0

    if caso == "CODIGO_NO_COINCIDE":
        cant = no_fact = sin_sop = 0
        estado = "COINCIDE"
        inconsistencia, desc_inc = "NO", ""

    if caso == "DIAGNOSTICO_NO_RELACIONADO":
        # En el export VALIDADO=0 por IA; en seed dejamos las 3 reglas en 0
        # para que el registro entre limpio y la IA marque DIAG al exportar.
        cant = no_fact = sin_sop = 0
        inconsistencia, desc_inc = "NO", ""

    if caso == "CONSISTENTE":
        cant = no_fact = sin_sop = 0

    validado = 0 if (cant or no_fact or sin_sop) else 1

    cups = _v(row, "codigo_cups") or _v(row, "codigo_cups_facturado")
    return {
        "_fila_origen": fila,
        "caso_esperado": caso,
        "id_origen": _v(row, "id"),
        "CANTIDAD_DISCORDANTE": cant,
        "NO_FACTURADO": no_fact,
        "SIN_SOPORTE_CLINICO": sin_sop,
        "VALIDADO": validado,
        "id_detalle": _v(row, "id_detalle"),
        "id_atencion": _v(row, "id_atencion"),
        "tipo_item": _v(row, "tipo_item"),
        "codigo_cups": _v(row, "codigo_cups"),
        "descripcion": _v(row, "descripcion"),
        "cantidad_realizada": int(float(_v(row, "cantidad_realizada") or 0)),
        "fecha_registro": _v(row, "fecha_registro"),
        "soporte_clinico": _v(row, "soporte_clinico"),
        "profesional_responsable": _v(row, "profesional_responsable"),
        "id_prefactura": _v(row, "id_prefactura"),
        "id_paciente_prefactura": _v(row, "id_paciente_prefactura"),
        "codigo_cups_facturado": _v(row, "codigo_cups_facturado"),
        "descripcion_servicio_facturado": _v(row, "descripcion_servicio_facturado"),
        "cantidad_facturada": int(float(_v(row, "cantidad_facturada") or 0)),
        "valor_unitario": float(_v(row, "valor_unitario") or 0),
        "valor_total": float(_v(row, "valor_total") or 0),
        "fecha_facturacion": _v(row, "fecha_facturacion"),
        "eps": _v(row, "eps"),
        "codigo_cups_unificado": _v(row, "codigo_cups_unificado") or cups,
        "estado_conciliacion": estado,
        "inconsistencia": inconsistencia,
        "descripcion_inconsistencia": desc_inc,
        "id_paciente_atencion": _v(row, "id_paciente_atencion"),
        "fecha_atencion_atencion": _v(row, "fecha_atencion_atencion"),
        "tipo_atencion_atencion": _v(row, "tipo_atencion_atencion"),
        "diagnostico_principal_cie10_atencion": _v(row, "diagnostico_principal_cie10_atencion"),
        "descripcion_diagnostico_atencion": _v(row, "descripcion_diagnostico_atencion"),
        "medico_tratante_atencion": _v(row, "medico_tratante_atencion"),
        "sede_atencion": _v(row, "sede_atencion"),
        "eps_atencion": _v(row, "eps_atencion"),
        "id_paciente_unificado": _v(row, "id_paciente_unificado")
        or _v(row, "id_paciente_atencion")
        or _v(row, "id_paciente_prefactura"),
        "tipo_documento_paciente": _v(row, "tipo_documento_paciente"),
        "edad_paciente": _v(row, "edad_paciente"),
        "sexo_paciente": _v(row, "sexo_paciente"),
        "eps_paciente": _v(row, "eps_paciente"),
        "tipo_afiliacion_paciente": _v(row, "tipo_afiliacion_paciente"),
        "ciudad_paciente": _v(row, "ciudad_paciente"),
    }


def write_csv(path: Path, fieldnames: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    fuente = Path(sys.argv[1]) if len(sys.argv) > 1 else FUENTE_DEFAULT
    if not fuente.exists():
        raise SystemExit(f"No existe la fuente: {fuente}")

    with fuente.open(encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))

    pools = {
        "CANTIDAD_DISCORDANTE": [r for r in rows if _solo(r, "CANTIDAD_DISCORDANTE")],
        "NO_FACTURADO": [r for r in rows if _solo(r, "NO_FACTURADO")],
        "SIN_SOPORTE_CLINICO": [r for r in rows if _solo(r, "SIN_SOPORTE_CLINICO")],
        "DIAGNOSTICO_NO_RELACIONADO": [r for r in rows if _solo(r, "DIAGNOSTICO_NO_RELACIONADO")],
        "CONSISTENTE": [r for r in rows if _consistente(r)],
    }
    for nombre, pool in pools.items():
        if len(pool) < 5:
            raise SystemExit(f"Insuficientes casos puros de {nombre}: {len(pool)}")

    seleccion: list[tuple[str, dict]] = []
    for caso in [
        "NO_FACTURADO",
        "SIN_SOPORTE_CLINICO",
        "CANTIDAD_DISCORDANTE",
        "DIAGNOSTICO_NO_RELACIONADO",
    ]:
        for r in pools[caso][:5]:
            seleccion.append((caso, r))

    # CODIGO_NO_COINCIDE: no existe en el export (ETL une por CUPS iguales).
    # Se construye desde filas CONSISTENTE reales cambiando el CUPS facturado,
    # verificando que la capa de conocimiento NO marque DIAGNOSTICO_NO_RELACIONADO.
    sys.path.insert(0, str(RAIZ_PROYECTO / "backend"))
    from app.ml.knowledge import evaluar_relacion
    from app.ml.zeroshot_classifier import ZeroShotSemanticClassifier

    clf = ZeroShotSemanticClassifier()
    desc_por_cups: dict[str, str] = {}
    for r in pools["CONSISTENTE"]:
        c = _v(r, "codigo_cups")
        if c and c not in desc_por_cups:
            desc_por_cups[c] = _v(r, "descripcion")

    cups_genéricos = [
        c
        for c in desc_por_cups
        if c.startswith(("89", "90")) and "-M" not in c
    ]
    codigo_cases: list[dict] = []
    usados_origen: set[str] = set()
    for donor in pools["CONSISTENTE"]:
        if len(codigo_cases) >= 5:
            break
        oid = _v(donor, "id")
        if oid in usados_origen:
            continue
        cups_hc = _v(donor, "codigo_cups")
        for cups_pf in cups_genéricos:
            if cups_pf == cups_hc:
                continue
            if not clf._clasificar_por_cups(cups_hc, cups_pf):
                continue
            kb = evaluar_relacion(
                _v(donor, "descripcion_diagnostico_atencion"),
                desc_por_cups[cups_pf],
                cie10=_v(donor, "diagnostico_principal_cie10_atencion"),
                cups=cups_pf,
            )
            if kb.estado == "NO_RELACIONADO":
                continue
            base = dict(donor)
            base["codigo_cups"] = cups_hc
            base["descripcion"] = desc_por_cups[cups_hc]
            base["codigo_cups_facturado"] = cups_pf
            base["descripcion_servicio_facturado"] = desc_por_cups[cups_pf]
            base["codigo_cups_unificado"] = cups_hc
            base["CANTIDAD_DISCORDANTE"] = "0"
            base["NO_FACTURADO"] = "0"
            base["SIN_SOPORTE_CLINICO"] = "0"
            base["DIAGNOSTICO_NO_RELACIONADO"] = "0"
            base["CODIGO_NO_COINCIDE"] = "0"
            base["VALIDADO"] = "1"
            base["alertas"] = "CONSISTENTE"
            base["estado_conciliacion"] = "COINCIDE"
            codigo_cases.append(base)
            usados_origen.add(oid)
            break

    if len(codigo_cases) < 5:
        raise SystemExit(f"Solo se pudieron armar {len(codigo_cases)} CODIGO_NO_COINCIDE puros")

    for base in codigo_cases:
        seleccion.append(("CODIGO_NO_COINCIDE", base))

    # CONSISTENTE: evitar reutilizar los mismos orígenes ya usados en CODIGO
    consistentes_libres = [
        r for r in pools["CONSISTENTE"] if _v(r, "id") not in usados_origen
    ]
    for r in consistentes_libres[:5]:
        seleccion.append(("CONSISTENTE", r))

    assert len(seleccion) == 30, len(seleccion)

    unificados = [a_unificado(row, i, caso) for i, (caso, row) in enumerate(seleccion, start=1)]

    # Reasignar IDs limpios de prueba para evitar colisiones al cargar
    for i, u in enumerate(unificados, start=1):
        u["id_atencion"] = f"ATN-P{i:03d}"
        pac = f"PAC-P{i:03d}"
        if u["id_detalle"]:
            u["id_detalle"] = f"DET-P{i:03d}"
        if u["id_prefactura"]:
            u["id_prefactura"] = f"PF-P{i:03d}"
        if u["id_paciente_atencion"] or u["caso_esperado"] != "SIN_SOPORTE_CLINICO":
            u["id_paciente_atencion"] = pac
        if u["id_paciente_prefactura"] or u["id_prefactura"]:
            u["id_paciente_prefactura"] = pac
        u["id_paciente_unificado"] = pac

    write_csv(OUT / "datos_prueba_unificado_30.csv", COLS_UNIFICADO, unificados)

    # Separados para POST /cargas (ETL). CODIGO_NO_COINCIDE se parte en 2 filas
    # en ETL; el dataset canónico de 30 filas es el unificado.
    pacientes: dict[str, dict] = {}
    atenciones: dict[str, dict] = {}
    hc_rows: list[dict] = []
    pf_rows: list[dict] = []

    for u in unificados:
        pac = u["id_paciente_unificado"]
        atn = u["id_atencion"]
        pacientes[pac] = {
            "id_paciente": pac,
            "tipo_documento": u["tipo_documento_paciente"] or "CC",
            "edad": u["edad_paciente"] or 30,
            "sexo": u["sexo_paciente"] or "M",
            "eps": u["eps_paciente"] or u["eps"] or "Nueva EPS",
            "tipo_afiliacion": u["tipo_afiliacion_paciente"] or "Contributivo",
            "ciudad": u["ciudad_paciente"] or "Bogota",
        }
        atenciones[atn] = {
            "id_atencion": atn,
            "id_paciente": pac,
            "fecha_atencion": u["fecha_atencion_atencion"] or "2026-01-15 00:00:00",
            "tipo_atencion": u["tipo_atencion_atencion"] or "Consulta externa",
            "diagnostico_principal_cie10": u["diagnostico_principal_cie10_atencion"],
            "descripcion_diagnostico": u["descripcion_diagnostico_atencion"],
            "medico_tratante": u["medico_tratante_atencion"] or "MED-001",
            "sede": u["sede_atencion"] or "Sede Prueba",
            "eps": u["eps_atencion"] or u["eps"] or "Nueva EPS",
        }
        if u["id_detalle"] and u["codigo_cups"]:
            hc_rows.append(
                {
                    "id_detalle": u["id_detalle"],
                    "id_atencion": atn,
                    "tipo_item": u["tipo_item"] or "procedimiento",
                    "codigo_cups": u["codigo_cups"],
                    "descripcion": u["descripcion"],
                    "cantidad_realizada": u["cantidad_realizada"],
                    "fecha_registro": u["fecha_registro"] or "2026-01-15 10:00:00",
                    "soporte_clinico": u["soporte_clinico"] or "SI",
                    "profesional_responsable": u["profesional_responsable"] or "MED-001",
                }
            )
        if u["id_prefactura"] and u["codigo_cups_facturado"]:
            pf_rows.append(
                {
                    "id_prefactura": u["id_prefactura"],
                    "id_atencion": atn,
                    "id_paciente": pac,
                    "codigo_cups_facturado": u["codigo_cups_facturado"],
                    "descripcion_servicio_facturado": u["descripcion_servicio_facturado"],
                    "cantidad_facturada": u["cantidad_facturada"],
                    "valor_unitario": u["valor_unitario"],
                    "valor_total": u["valor_total"],
                    "fecha_facturacion": u["fecha_facturacion"] or "2026-01-18 00:00:00",
                    "eps": u["eps"] or "Nueva EPS",
                }
            )

    write_csv(
        OUT_SEP / "pacientes.csv",
        ["id_paciente", "tipo_documento", "edad", "sexo", "eps", "tipo_afiliacion", "ciudad"],
        list(pacientes.values()),
    )
    write_csv(
        OUT_SEP / "atenciones.csv",
        [
            "id_atencion",
            "id_paciente",
            "fecha_atencion",
            "tipo_atencion",
            "diagnostico_principal_cie10",
            "descripcion_diagnostico",
            "medico_tratante",
            "sede",
            "eps",
        ],
        list(atenciones.values()),
    )
    write_csv(
        OUT_SEP / "historia_clinica.csv",
        [
            "id_detalle",
            "id_atencion",
            "tipo_item",
            "codigo_cups",
            "descripcion",
            "cantidad_realizada",
            "fecha_registro",
            "soporte_clinico",
            "profesional_responsable",
        ],
        hc_rows,
    )
    write_csv(
        OUT_SEP / "prefactura.csv",
        [
            "id_prefactura",
            "id_atencion",
            "id_paciente",
            "codigo_cups_facturado",
            "descripcion_servicio_facturado",
            "cantidad_facturada",
            "valor_unitario",
            "valor_total",
            "fecha_facturacion",
            "eps",
        ],
        pf_rows,
    )

    notas = {
        "NO_FACTURADO": "Fila real pura del export; visible al cargar",
        "SIN_SOPORTE_CLINICO": "Fila real pura del export; visible al cargar",
        "CANTIDAD_DISCORDANTE": "Fila real pura del export; visible al cargar",
        "DIAGNOSTICO_NO_RELACIONADO": "Fila real pura; se confirma con export incluir_ia",
        "CODIGO_NO_COINCIDE": "Construido desde CONSISTENTE real con CUPS distintos; requiere CSV unificado + incluir_ia",
        "CONSISTENTE": "Fila real CONSISTENTE del export",
    }
    write_csv(
        OUT / "indice_casos.csv",
        ["fila", "caso_esperado", "id_origen", "id_atencion", "id_detalle", "id_prefactura", "notas"],
        [
            {
                "fila": u["_fila_origen"],
                "caso_esperado": u["caso_esperado"],
                "id_origen": u["id_origen"],
                "id_atencion": u["id_atencion"],
                "id_detalle": u["id_detalle"],
                "id_prefactura": u["id_prefactura"],
                "notas": notas[u["caso_esperado"]],
            }
            for u in unificados
        ],
    )

    # Verificación IA de los casos construidos
    sys.path.insert(0, str(RAIZ_PROYECTO / "backend"))
    from app.ml.knowledge import evaluar_relacion
    from app.ml.zeroshot_classifier import ZeroShotSemanticClassifier

    clf = ZeroShotSemanticClassifier()
    print(f"Fuente: {fuente} ({len(rows)} filas)")
    print("Seleccion:")
    from collections import Counter

    print(Counter(u["caso_esperado"] for u in unificados))
    for u in unificados:
        if u["caso_esperado"] == "CODIGO_NO_COINCIDE":
            regla = clf._clasificar_por_cups(u["codigo_cups"], u["codigo_cups_facturado"])
            kb = evaluar_relacion(
                u["descripcion_diagnostico_atencion"],
                u["descripcion_servicio_facturado"] or u["descripcion"],
                cie10=u["diagnostico_principal_cie10_atencion"],
                cups=u["codigo_cups_facturado"] or u["codigo_cups"],
            )
            print(
                u["id_atencion"],
                "CUPS",
                regla["clase"] if regla else "FAIL",
                "KB",
                kb.estado,
            )
        if u["caso_esperado"] == "DIAGNOSTICO_NO_RELACIONADO":
            kb = evaluar_relacion(
                u["descripcion_diagnostico_atencion"],
                u["descripcion_servicio_facturado"] or u["descripcion"],
                cie10=u["diagnostico_principal_cie10_atencion"],
                cups=u["codigo_cups"] or u["codigo_cups_facturado"],
            )
            print(u["id_atencion"], "DIAG KB", kb.estado)

    print(f"\nUnificado: {OUT / 'datos_prueba_unificado_30.csv'}")
    print(f"Separados: {OUT_SEP}")
    print(f"Indice: {OUT / 'indice_casos.csv'}")


if __name__ == "__main__":
    main()
