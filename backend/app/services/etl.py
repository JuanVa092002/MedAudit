"""ETL: transforma CSV crudos subidos por la IPS al formato de datos_unificados_validaciones.csv."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from app.services.conciliacion import construir_registros, texto_seguro

ARCHIVOS_REQUERIDOS = {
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


def validar_columnas_csv(df: pd.DataFrame, requeridas: list[str], etiqueta: str) -> None:
    faltantes = [col for col in requeridas if col not in df.columns]
    if faltantes:
        raise ValueError(f"Faltan columnas en {etiqueta}: {', '.join(faltantes)}")


def _leer(directorio: Path, nombre: str) -> pd.DataFrame:
    # Todo como texto: "890201-M" convive con números y "00123" no pierde ceros.
    df = pd.read_csv(directorio / f"{nombre}.csv", encoding="utf-8-sig", dtype=str)
    validar_columnas_csv(df, ARCHIVOS_REQUERIDOS[nombre], f"{nombre}.csv")
    return df


def _por_clave(df: pd.DataFrame, clave: str) -> dict[str, dict]:
    return {texto_seguro(f.get(clave)) or "": f for f in df.to_dict("records")}


def ejecutar_etl(directorio_subida: Path) -> list[dict]:
    pacientes = _leer(directorio_subida, "pacientes")
    atenciones = _leer(directorio_subida, "atenciones")
    hc = _leer(directorio_subida, "historia_clinica")
    pref = _leer(directorio_subida, "prefactura")

    return construir_registros(
        hc.to_dict("records"),
        pref.to_dict("records"),
        _por_clave(atenciones, "id_atencion"),
        _por_clave(pacientes, "id_paciente"),
    )
