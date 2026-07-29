"""Genera los 4 CSV crudos (pacientes, atenciones, historia_clinica, prefactura).

Se derivan del CSV unificado SIN las etiquetas de inconsistencia
(CANTIDAD_DISCORDANTE, NO_FACTURADO, SIN_SOPORTE_CLINICO, VALIDADO, inconsistencia...),
tal y como una IPS los entregaría, para alimentar POST /api/v1/cargas y las pruebas E2E.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import CSV_UNIFICADO_OFICIAL

COLUMNAS = {
    "pacientes": ["id_paciente", "tipo_documento", "edad", "sexo", "eps", "tipo_afiliacion", "ciudad"],
    "atenciones": [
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
    "historia_clinica": [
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
    "prefactura": [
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
}


def generar(fuente: Path, salida: Path) -> None:
    unificado = pd.read_csv(fuente)
    salida.mkdir(parents=True, exist_ok=True)

    pacientes = (
        unificado.dropna(subset=["id_paciente_unificado"])
        .drop_duplicates("id_paciente_unificado")
        .copy()
    )
    pacientes = pacientes.rename(
        columns={
            "id_paciente_unificado": "id_paciente",
            "tipo_documento_paciente": "tipo_documento",
            "edad_paciente": "edad",
            "sexo_paciente": "sexo",
            "eps_paciente": "eps",
            "tipo_afiliacion_paciente": "tipo_afiliacion",
            "ciudad_paciente": "ciudad",
        }
    )
    pacientes[COLUMNAS["pacientes"]].to_csv(salida / "pacientes.csv", index=False)

    atenciones = unificado.dropna(subset=["id_atencion"]).drop_duplicates("id_atencion").copy()
    atenciones["id_paciente"] = atenciones["id_paciente_unificado"]
    atenciones["fecha_atencion"] = atenciones["fecha_atencion_atencion"]
    atenciones["tipo_atencion"] = atenciones["tipo_atencion_atencion"]
    atenciones["diagnostico_principal_cie10"] = atenciones["diagnostico_principal_cie10_atencion"]
    atenciones["descripcion_diagnostico"] = atenciones["descripcion_diagnostico_atencion"]
    atenciones["medico_tratante"] = atenciones["medico_tratante_atencion"]
    atenciones["sede"] = atenciones["sede_atencion"]
    atenciones["eps"] = atenciones["eps_atencion"]
    atenciones[COLUMNAS["atenciones"]].to_csv(salida / "atenciones.csv", index=False)

    hc = (
        unificado.dropna(subset=["id_detalle"])
        .drop_duplicates(["id_atencion", "codigo_cups"], keep="first")
        .copy()
    )
    hc[COLUMNAS["historia_clinica"]].to_csv(salida / "historia_clinica.csv", index=False)

    pref = (
        unificado.dropna(subset=["id_prefactura"])
        .drop_duplicates(["id_atencion", "codigo_cups_facturado"], keep="first")
        .copy()
    )
    pref["id_paciente"] = pref["id_paciente_unificado"]
    pref[COLUMNAS["prefactura"]].to_csv(salida / "prefactura.csv", index=False)

    for nombre in ("pacientes", "atenciones", "historia_clinica", "prefactura"):
        ruta = salida / f"{nombre}.csv"
        print(f"{ruta}: {len(pd.read_csv(ruta))} filas")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fuente", type=Path, default=CSV_UNIFICADO_OFICIAL)
    parser.add_argument("--salida", type=Path, required=True)
    args = parser.parse_args()

    if not args.fuente.exists():
        parser.error(f"CSV fuente no encontrado: {args.fuente}")
    generar(args.fuente, args.salida)


if __name__ == "__main__":
    main()
