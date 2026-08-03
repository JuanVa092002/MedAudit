"""Derivación determinista de hard/soft negatives desde la jerarquía CUPS.

Fase 2 (parte determinista) del plan: los hard negatives **estructurales** se
obtienen del propio catálogo, sin LLM, lo que los hace reproducibles. Los
counterfactuals (CausalNeg), que requieren manipular texto, viven en
``generacion.py`` porque producen texto, no referencias a códigos.

Tipos de negatives (según el plan):

- **Hard estructural (grupo)**: CUPS del mismo grupo (prefijo 2 dígitos).
  Capturan confusiones entre procedimientos del mismo bloque funcional.
- **Hard estructural (subgrupo)**: CUPS del mismo subgrupo (prefijo 3 dígitos).
  Más finos: comparten prefijo largo, alta similitud superficial.
- **Soft**: CUPS de grupos/secciones no relacionados. Para que el modelo no
  colapse a "todo se parece a todo".

La selección es determinista dada una semilla (``random.Random``), para que
train y test obtengan los mismos vecinos y la auditoría de leakage sea
reproducible.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from app.ml.retrieval_cups.catalogo import CatalogoCups, CodigoCups


@dataclass(frozen=True)
class Negativos:
    """Negativos seleccionados para un CUPS ancla."""

    codigo_ancla: str
    hard_grupo: list[str]   # códigos del mismo grupo
    hard_subgrupo: list[str]  # códigos del mismo subgrupo
    soft: list[str]         # códigos de grupos/secciones no relacionados

    def todos(self) -> list[str]:
        return [*self.hard_grupo, *self.hard_subgrupo, *self.soft]


def hard_negatives_grupo(
    catalogo: CatalogoCups, codigo: str, k: int, *, rng: random.Random
) -> list[str]:
    """K vecinos del mismo grupo (prefijo 2 dígitos), deterministas."""
    vecinos = catalogo.vecinos_de_grupo(codigo)
    if not vecinos:
        return []
    rng.shuffle(vecinos)
    return [v.codigo for v in vecinos[:k]]


def hard_negatives_subgrupo(
    catalogo: CatalogoCups, codigo: str, k: int, *, rng: random.Random
) -> list[str]:
    """K vecinos del mismo subgrupo (prefijo 3 dígitos), deterministas."""
    vecinos = catalogo.vecinos_de_subgrupo(codigo)
    if not vecinos:
        return []
    rng.shuffle(vecinos)
    return [v.codigo for v in vecinos[:k]]


def soft_negatives(
    catalogo: CatalogoCups, codigo: str, k: int, *, rng: random.Random
) -> list[str]:
    """K CUPS de grupos distintos al del ancla (no relacionados por jerarquía).

    Se excluye el grupo del ancla para garantizar que no haya solape
    estructural. Si el catálogo es pequeño, se relaja a "cualquier código que
    no sea el ancla ni de su grupo".
    """
    ancla = catalogo.obtener(codigo)
    if ancla is None:
        return []
    grupo_ancla = ancla.grupo
    candidatos = [c for c in catalogo.codigos if c.grupo != grupo_ancla]
    if not candidatos:  # catálogo degenerado
        candidatos = [c for c in catalogo.codigos if c.codigo != codigo]
    rng.shuffle(candidatos)
    return [c.codigo for c in candidatos[:k]]


def seleccionar_negativos(
    catalogo: CatalogoCups,
    codigo: str,
    *,
    n_hard_grupo: int = 2,
    n_hard_subgrupo: int = 2,
    n_soft: int = 2,
    rng: random.Random | None = None,
) -> Negativos:
    """Selecciona el paquete de negativos para un CUPS ancla.

    Por defecto 2 hard de grupo + 2 hard de subgrupo + 2 soft (ratio del plan
    para el bi-encoder). Determinista dada la semilla del ``rng``.
    """
    rng = rng or random.Random(0)
    return Negativos(
        codigo_ancla=codigo,
        hard_grupo=hard_negatives_grupo(catalogo, codigo, n_hard_grupo, rng=rng),
        hard_subgrupo=hard_negatives_subgrupo(catalogo, codigo, n_hard_subgrupo, rng=rng),
        soft=soft_negatives(catalogo, codigo, n_soft, rng=rng),
    )


def negativos_para_retrieval(
    catalogo: CatalogoCups,
    codigo: str,
    *,
    n_hard: int = 2,
    n_soft: int = 2,
    rng: random.Random | None = None,
) -> Negativos:
    """Atajo: hard (mezcla grupo+subgrupo) + soft, sin distinguir nivel.

    Útil para el sanity check y para el bi-encoder cuando no se necesita el
    desglose fino. Los hard se toman primero del subgrupo (más finos) y el
    resto del grupo.
    """
    rng = rng or random.Random(0)
    hard_sub = hard_negatives_subgrupo(catalogo, codigo, n_hard, rng=rng)
    restante = max(0, n_hard - len(hard_sub))
    # Excluye los ya seleccionados por subgrupo antes de pedir del grupo,
    # para no quedarnos sin hard por dedup post-selección.
    vistos = set(hard_sub)
    hard_grp: list[str] = []
    if restante > 0:
        ancla = catalogo.obtener(codigo)
        if ancla is not None:
            candidatos = [
                v for v in catalogo.vecinos_de_grupo(codigo)
                if v.codigo not in vistos
            ]
            rng.shuffle(candidatos)
            hard_grp = [c.codigo for c in candidatos[:restante]]
    return Negativos(
        codigo_ancla=codigo,
        hard_grupo=hard_grp,
        hard_subgrupo=hard_sub,
        soft=soft_negatives(catalogo, codigo, n_soft, rng=rng),
    )
