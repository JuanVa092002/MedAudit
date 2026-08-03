"""Carga y limpieza del catálogo CUPS 2026 (verdad terminológica).

El catálogo ``others/data/cups.csv`` es la única fuente de verdad sobre qué
códigos CUPS existen y qué descripción oficial les corresponde. No se usan los
códigos del dataset histórico (``datos_unificados_validaciones.csv``) como
gold: 8/18 no existen en este catálogo y 10/18 existen con descripción distinta.

Limpiezas aplicadas (reproducibles, sin pérdida de códigos válidos):

- Normaliza ``habilitado`` (corrige el typo ``SECCIO4R`` → ``SECCION`` y el
  valor ``NULL`` literal → vacío).
- Rellena metadatos vacíos (``cant_min``, ``sexo``, etc.) con ``""`` y los
  marca como desconocidos, sin inventar valores.
- Valida unicidad de ``codigo`` y no vacío de ``descripcion``.

El catálogo es configurable: permite filtrar por sección (``habilitado``) o
por prefijo de grupo, pero por defecto devuelve todos los códigos válidos.
"""

from __future__ import annotations

import csv
import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

RUTA_CUPS_DEFAULT = (
    Path(__file__).resolve().parents[4] / "others" / "data" / "cups.csv"
)

# Secciones válidas observadas en el catálogo (post-corrección del typo).
SECCIONES_VALIDAS = frozenset(
    {
        "SECCION 00 PROCEDIMIENTOS QUIRURGICOS",
        "SECCION 01 PROCEDIMIENTOS NO QUIRURGICOS",
        "SECCION 02 PROCEDIMIENTOS E INTERVENCIONES SOBRE LA COMUNIDAD SU ENTORNO Y SALUD",
        "SECCION 03 PROCEDIMIENTOS E INTERVENCIONES HACIA LA PROTECCION DE LA SALUD DE LOS TRABAJADORES",
        "SECCION 04 SERVICIOS DE SALUD",
    }
)

# Valores sentinela que significan "vacío/desconocido" en los metadatos.
_VALORES_VACIOS = frozenset({"", "NULL", "None", "N/A", "NA"})


@dataclass(frozen=True)
class CodigoCups:
    """Un código CUPS con su descripción oficial y metadatos."""

    codigo: str
    descripcion: str
    habilitado: str
    quirurgico: str
    cant_min: str
    cant_max: str
    dx_requerido: str
    sexo: str
    ambito: str
    estancia: str
    cobertura: str

    @property
    def grupo(self) -> str:
        """Prefijo de 2 dígitos usado como unidad de agrupación jerárquica."""
        return self.codigo[:2] if len(self.codigo) >= 2 else self.codigo

    @property
    def subgrupo(self) -> str:
        """Prefijo de 3 dígitos (subgrupo más fino dentro del grupo)."""
        return self.codigo[:3] if len(self.codigo) >= 3 else self.codigo

    def to_dict(self) -> dict:
        d = asdict(self)
        d["grupo"] = self.grupo
        d["subgrupo"] = self.subgrupo
        return d


@dataclass
class CatalogoCups:
    """Catálogo CUPS indexado por código y por grupo."""

    codigos: list[CodigoCups]
    por_codigo: dict[str, CodigoCups] = field(default_factory=dict)
    por_grupo: dict[str, list[CodigoCups]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for c in self.codigos:
            self.por_codigo[c.codigo] = c
            self.por_grupo.setdefault(c.grupo, []).append(c)

    @property
    def n_total(self) -> int:
        return len(self.codigos)

    @property
    def grupos(self) -> list[str]:
        return sorted(self.por_grupo)

    def existe(self, codigo: str) -> bool:
        return codigo in self.por_codigo

    def obtener(self, codigo: str) -> CodigoCups | None:
        return self.por_codigo.get(codigo)

    def vecinos_de_grupo(self, codigo: str) -> list[CodigoCups]:
        """Otros CUPS del mismo grupo (hard negatives estructurales)."""
        c = self.por_codigo.get(codigo)
        if c is None:
            return []
        return [v for v in self.por_grupo.get(c.grupo, []) if v.codigo != codigo]

    def vecinos_de_subgrupo(self, codigo: str) -> list[CodigoCups]:
        """Otros CUPS del mismo subgrupo (hard negatives más finos)."""
        c = self.por_codigo.get(codigo)
        if c is None:
            return []
        return [v for v in self.por_grupo.get(c.grupo, []) if v.codigo != codigo and v.subgrupo == c.subgrupo]

    def to_dict(self) -> dict:
        return {
            "n_total": self.n_total,
            "n_grupos": len(self.grupos),
            "codigos": [c.to_dict() for c in self.codigos],
        }


def _norm(value: str) -> str:
    """Normaliza un valor de celda: strip + sentinela vacío → ``""``."""
    v = (value or "").strip()
    return "" if v.upper() in _VALORES_VACIOS else v


def _corregir_habilitado(raw: str) -> str:
    """Corrige el typo ``SECCIO4R`` → ``SECCION`` y descarta ``NULL`` literal."""
    v = _norm(raw)
    if "SECCIO4R" in v:
        v = v.replace("SECCIO4R", "SECCION")
    return v


def _cargar_filas_crudas(ruta: Path) -> list[dict[str, str]]:
    if not ruta.exists():
        raise FileNotFoundError(f"Catálogo CUPS no encontrado: {ruta}")
    with ruta.open(encoding="utf-8-sig", newline="") as f:
        return [dict(fila) for fila in csv.DictReader(f)]


def limpiar_catalogo(filas: list[dict[str, str]]) -> CatalogoCups:
    """Construye el catálogo canónico limpio desde filas crudas del CSV.

    Reproducible: no descarta códigos por metadatos vacíos, solo por código
    duplicado o descripción vacía.
    """
    codigos: list[CodigoCups] = []
    vistos: set[str] = set()
    duplicados: list[str] = []
    sin_descripcion: list[str] = []

    for fila in filas:
        codigo = _norm(fila.get("codigo", ""))
        descripcion = _norm(fila.get("descripcion", ""))
        if not codigo:
            continue
        if not descripcion:
            sin_descripcion.append(codigo)
            continue
        if codigo in vistos:
            duplicados.append(codigo)
            continue
        vistos.add(codigo)
        codigos.append(
            CodigoCups(
                codigo=codigo,
                descripcion=descripcion,
                habilitado=_corregir_habilitado(fila.get("habilitado", "")),
                quirurgico=_norm(fila.get("quirurgico", "")),
                cant_min=_norm(fila.get("cant_min", "")),
                cant_max=_norm(fila.get("cant_max", "")),
                dx_requerido=_norm(fila.get("dx_requerido", "")),
                sexo=_norm(fila.get("sexo", "")),
                ambito=_norm(fila.get("ambito", "")),
                estancia=_norm(fila.get("estancia", "")),
                cobertura=_norm(fila.get("cobertura", "")),
            )
        )

    catalogo = CatalogoCups(codigos=codigos)
    # Adjunta el reporte de calidad como atributo no persistido en el dataclass.
    catalogo.reporte_calidad = {  # type: ignore[attr-defined]
        "n_filas_crudas": len(filas),
        "n_codigos_validos": len(codigos),
        "duplicados": duplicados,
        "sin_descripcion": sin_descripcion,
        "secciones": sorted({c.habilitado for c in codigos}),
        "secciones_no_validas": sorted(
            {c.habilitado for c in codigos} - SECCIONES_VALIDAS
        ),
    }
    return catalogo


def cargar_catalogo(
    ruta: Path | None = None,
    *,
    seccion: str | None = None,
    grupo_prefijo: str | None = None,
) -> CatalogoCups:
    """Carga, limpia y opcionalmente filtra el catálogo CUPS 2026.

    ``seccion`` filtra por el valor de ``habilitado`` (p. ej.
    ``"SECCION 01 PROCEDIMIENTOS NO QUIRURGICOS"``). ``grupo_prefijo`` filtra
    por prefijo de código (p. ej. ``"89"``). Ambos opcionales.
    """
    ruta = ruta or RUTA_CUPS_DEFAULT
    catalogo = limpiar_catalogo(_cargar_filas_crudas(ruta))
    if seccion is not None:
        catalogo = _filtrar(catalogo, lambda c: c.habilitado == seccion)
    if grupo_prefijo is not None:
        prefijo = grupo_prefijo
        catalogo = _filtrar(catalogo, lambda c: c.codigo.startswith(prefijo))
    return catalogo


def _filtrar(catalogo: CatalogoCups, predicado) -> CatalogoCups:
    codigos = [c for c in catalogo.codigos if predicado(c)]
    return CatalogoCups(codigos=codigos)


def guardar_catalogo(catalogo: CatalogoCups, ruta: Path) -> None:
    """Persiste el catálogo canónico en JSON para reproducibilidad."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "n_total": catalogo.n_total,
        "n_grupos": len(catalogo.grupos),
        "codigos": [c.to_dict() for c in catalogo.codigos],
    }
    ruta.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def documento_retrieval(codigo: CodigoCups) -> str:
    """Construye el documento textual indexado para un CUPS.

    Formato compacto y estable usado para embeber el catálogo y para el
    sanity check (descripción oficial → su código)::

        [CUPS] 010100
        [DESCRIPCION] PUNCION CISTERNAL SOD
    """
    return f"[CUPS] {codigo.codigo}\n[DESCRIPCION] {codigo.descripcion}"
