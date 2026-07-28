"""Carga del dataset unificado para evaluación DL (sin depender de pandas)."""

from __future__ import annotations

import csv
import random
from pathlib import Path

from app.config import settings

# Campos que el modelo necesita para predecir
CAMPOS_REGISTRO = [
    "id_detalle",
    "id_atencion",
    "descripcion",
    "descripcion_diagnostico_atencion",
    "codigo_cups",
    "descripcion_servicio_facturado",
    "codigo_cups_facturado",
    "codigo_cups_unificado",
    "estado_conciliacion",
    "cantidad_realizada",
    "cantidad_facturada",
    "soporte_clinico",
    "cantidad_discordante",
    "no_facturado",
    "sin_soporte_clinico",
    "inconsistencia",
]


def _a_int(valor: str | None, default: int = 0) -> int:
    if valor is None or valor == "":
        return default
    try:
        return int(float(valor))
    except (TypeError, ValueError):
        return default


def _a_bool_flag(valor: str | None) -> bool:
    if valor is None or valor == "":
        return False
    return str(valor).strip() in {"1", "True", "true", "SI", "si"}


def etiqueta_binaria(fila: dict) -> int:
    """
    1 = requiere alerta preventiva (caso de negocio del auditor).

    Positivo de negocio = cualquiera de:
    - NO_FACTURADO (fuga de ingreso: HC sin prefactura)
    - SIN_SOPORTE_CLINICO (riesgo de glosa: prefactura sin HC)
    - CANTIDAD_DISCORDANTE (cantidad HC != facturada)
    - VALIDADO == 0 (fila no validada en el CSV unificado)

    La columna `inconsistencia` del CSV solo cubre SOLO_HC / SOLO_PREFACTURA
    (450/3240); el auditor también debe alertar las 70 filas COINCIDE con
    cantidad discordante. Por eso el label de evaluación usa las banderas.
    """
    validado = str(fila.get("VALIDADO", "1")).strip()
    if validado in {"0", "False", "false", "NO", "no"}:
        return 1
    for col in ("NO_FACTURADO", "SIN_SOPORTE_CLINICO", "CANTIDAD_DISCORDANTE"):
        if _a_bool_flag(fila.get(col)):
            return 1
    return 1 if str(fila.get("inconsistencia", "NO")).strip().upper() == "SI" else 0


def cargar_dataset_evaluacion(
    ruta_csv: Path | None = None,
    *,
    limit: int | None = None,
    seed: int = 42,
    estratificado: bool = True,
) -> list[dict]:
    """
    Lee others/data/datos_unificados_validaciones.csv y devuelve registros listos
    para predecir + label binaria en `_y_true`.
    """
    path = Path(ruta_csv or settings.seed_csv_path)
    if not path.exists():
        raise FileNotFoundError(f"No existe el CSV de evaluación: {path}")

    filas: list[dict] = []
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            registro = {k: row.get(k) for k in CAMPOS_REGISTRO}
            registro["cantidad_realizada"] = _a_int(row.get("cantidad_realizada"))
            registro["cantidad_facturada"] = _a_int(row.get("cantidad_facturada"))
            registro["cantidad_discordante"] = _a_bool_flag(row.get("CANTIDAD_DISCORDANTE"))
            registro["no_facturado"] = _a_bool_flag(row.get("NO_FACTURADO"))
            registro["sin_soporte_clinico"] = _a_bool_flag(row.get("SIN_SOPORTE_CLINICO"))
            registro["_y_true"] = etiqueta_binaria(row)
            filas.append(registro)

    if limit is None or limit >= len(filas):
        return filas

    rng = random.Random(seed)
    if not estratificado:
        return rng.sample(filas, limit)

    positivos = [r for r in filas if r["_y_true"] == 1]
    negativos = [r for r in filas if r["_y_true"] == 0]
    # Mantener proporción aproximada del dataset (~14% positivos)
    n_pos = max(1, int(round(limit * (len(positivos) / max(len(filas), 1)))))
    n_pos = min(n_pos, len(positivos), limit)
    n_neg = min(limit - n_pos, len(negativos))
    muestra = rng.sample(positivos, n_pos) + rng.sample(negativos, n_neg)
    rng.shuffle(muestra)
    return muestra
