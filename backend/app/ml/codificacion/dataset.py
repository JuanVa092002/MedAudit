"""Carga y preparación de datos para la tarea DL de codificación clínica.

Tareas de clasificación supervisada (texto libre -> código):
- ``codigo_cups``: predecir el código CUPS exacto (18 clases en el dataset).
- ``grupo_cups``: predecir el grupo de 2 dígitos (8 grupos).
- ``capitulo_cie10``: predecir el capítulo CIE-10 (letra inicial, 8 capítulos).

La salida es una partición estratificada train/val/test y el mapa de etiquetas,
guardables en disco para reproducibilidad.
"""

from __future__ import annotations

import collections
import csv
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sklearn.model_selection import train_test_split

RUTA_CSV_DEFAULT = Path(__file__).resolve().parents[4] / "others" / "data" / "datos_unificados_validaciones.csv"

TAREAS_SOPORTADAS = ("codigo_cups", "grupo_cups", "capitulo_cie10")


def _texto_columna(tarea: str) -> str:
    if tarea == "capitulo_cie10":
        return "descripcion_diagnostico_atencion"
    return "descripcion"


def _etiqueta_bruta(tarea: str, fila: dict[str, str]) -> str | None:
    if tarea == "capitulo_cie10":
        codigo = (fila.get("diagnostico_principal_cie10_atencion") or "").strip()
        return codigo[:1] if codigo else None
    codigo = (
        fila.get("codigo_cups_unificado")
        or fila.get("codigo_cups_facturado")
        or fila.get("codigo_cups")
        or ""
    ).strip()
    if not codigo:
        return None
    return codigo[:2] if tarea == "grupo_cups" else codigo


def _extraer_texto(fila: dict[str, str], tarea: str) -> str:
    columna = _texto_columna(tarea)
    texto = (fila.get(columna) or "").strip()
    if not texto and tarea != "capitulo_cie10":
        texto = (fila.get("descripcion_servicio_facturado") or "").strip()
    return texto


@dataclass
class DatosCodificacion:
    tarea: str
    textos: list[str]
    etiquetas: list[str]
    clases: list[str]
    mapa_clases: dict[str, int]
    texto_columna: str
    n_total: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "tarea": self.tarea,
            "textos": self.textos,
            "etiquetas": self.etiquetas,
            "clases": self.clases,
            "mapa_clases": self.mapa_clases,
            "texto_columna": self.texto_columna,
            "n_total": self.n_total,
        }


def _cargar_filas(ruta: Path) -> list[dict[str, str]]:
    with ruta.open(encoding="utf-8-sig", newline="") as f:
        return [dict(fila) for fila in csv.DictReader(f)]


def construir_datos(
    *,
    tarea: str = "grupo_cups",
    ruta_csv: Path | None = None,
    min_ejemplos_por_clase: int = 10,
    seed: int = 42,
    val_size: float = 0.10,
    test_size: float = 0.20,
) -> DatosCodificacion:
    """Construye el conjunto supervisado texto -> código para la tarea dada.

    Solo se usan filas con etiqueta conocida (conciliadas COINCIDE) y texto
    no vacío, y clases con al menos ``min_ejemplos_por_clase`` ejemplos.
    """
    if tarea not in TAREAS_SOPORTADAS:
        raise ValueError(f"Tarea desconocida: {tarea}. Soporta: {TAREAS_SOPORTADAS}")
    ruta = ruta_csv or RUTA_CSV_DEFAULT
    if not ruta.exists():
        raise FileNotFoundError(f"Dataset no encontrado: {ruta}")

    pares: list[tuple[str, str]] = []
    for fila in _cargar_filas(ruta):
        etiqueta = _etiqueta_bruta(tarea, fila)
        texto = _extraer_texto(fila, tarea)
        if not etiqueta or not texto:
            continue
        pares.append((texto, etiqueta))

    conteo: dict[str, int] = {}
    for _, etiqueta in pares:
        conteo[etiqueta] = conteo.get(etiqueta, 0) + 1
    clases = [c for c, n in sorted(conteo.items(), key=lambda kv: (-kv[1], kv[0])) if n >= min_ejemplos_por_clase]
    filtrados = [(t, e) for t, e in pares if e in clases]
    if len(clases) < 2:
        raise ValueError("No hay al menos 2 clases válidas para entrenar.")

    textos = [t for t, _ in filtrados]
    etiquetas = [e for _, e in filtrados]
    mapa_clases = {c: i for i, c in enumerate(clases)}

    return DatosCodificacion(
        tarea=tarea,
        textos=textos,
        etiquetas=etiquetas,
        clases=clases,
        mapa_clases=mapa_clases,
        texto_columna=_texto_columna(tarea),
        n_total=len(filtrados),
    )


def particionar(
    datos: DatosCodificacion,
    *,
    seed: int = 42,
    agrupar_por_texto: bool = False,
) -> dict[str, list[int]]:
    """Partición estratificada train/val/test (índices de ``datos.textos``).

    Con ``agrupar_por_texto=True`` los índices se agrupan por texto idéntico
    para que ningún texto aparezca a la vez en train y test: medición honesta
    de generalización sin fuga por memorización (dataset sintético con
    mapeo texto->código casi determinista).
    """
    if not agrupar_por_texto:
        return _particionar_estratificada(datos, seed=seed)

    grupos: dict[str, list[int]] = {}
    for i, texto in enumerate(datos.textos):
        grupos.setdefault(texto, []).append(i)
    claves = list(grupos)
    etiqueta_grupo = [
        collections.Counter(datos.etiquetas[i] for i in grupos[k]).most_common(1)[0][0]
        for k in claves
    ]
    idx_claves = list(range(len(claves)))
    def _dividir(indices: list[int], labels: list[str], test: float, semilla: int) -> tuple[list[int], list[int]]:
        try:
            return train_test_split(indices, test_size=test, random_state=semilla, stratify=labels)
        except ValueError:
            return train_test_split(indices, test_size=test, random_state=semilla)

    train_c, resto_c = _dividir(idx_claves, etiqueta_grupo, 0.30, seed)
    val_c, test_c = _dividir(
        resto_c, [etiqueta_grupo[i] for i in resto_c], 2 / 3, seed
    )
    return {
        "train": sorted(i for c in train_c for i in grupos[claves[c]]),
        "val": sorted(i for c in val_c for i in grupos[claves[c]]),
        "test": sorted(i for c in test_c for i in grupos[claves[c]]),
    }


def _particionar_estratificada(datos: DatosCodificacion, *, seed: int) -> dict[str, list[int]]:
    idx = list(range(len(datos.textos)))
    train_idx, resto = train_test_split(
        idx, test_size=0.30, random_state=seed, stratify=datos.etiquetas
    )
    val_idx, test_idx = train_test_split(
        resto, test_size=2 / 3, random_state=seed, stratify=[datos.etiquetas[i] for i in resto]
    )
    return {"train": sorted(train_idx), "val": sorted(val_idx), "test": sorted(test_idx)}


def guardar_datos(
    datos: DatosCodificacion, indice: dict[str, list[int]], directorio: Path
) -> None:
    """Persiste el dataset preparado para reproducibilidad."""
    directorio.mkdir(parents=True, exist_ok=True)
    (directorio / "datos.json").write_text(
        json.dumps(datos.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (directorio / "indices.json").write_text(
        json.dumps(indice, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def cargar_datos(directorio: Path) -> tuple[DatosCodificacion, dict[str, list[int]]]:
    datos = DatosCodificacion(**json.loads((directorio / "datos.json").read_text(encoding="utf-8")))
    indice = json.loads((directorio / "indices.json").read_text(encoding="utf-8"))
    return datos, {k: [int(i) for i in v] for k, v in indice.items()}
