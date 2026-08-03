"""Grouped split por CUPS + dedup semántico + auditoría de honestidad.

Fase 3 del plan. La unidad de independencia para generalización es el
**código CUPS** (no el texto ni el paciente): un código visto en train no debe
aparecer en TEST B. Esto responde la pregunta original —¿un encoder recupera
el CUPS correcto sin entrenamiento supervisado específico?— porque TEST B
contiene códigos **nunca vistos** en train.

Estructura del split:

- **TRAIN**: ejemplos de ~80% de los códigos (parte de TRAIN + TEST A).
- **TEST A (seen-CUPS)**: ejemplos de los mismos códigos que TRAIN, mide
  generalización **lingüística** (mismo código, texto distinto).
- **TEST B (unseen-CUPS)**: ejemplos del 20% de códigos **retenido**, mide
  generalización **de código/concepto** (cero CUPS compartido con TRAIN).

Prevención de leakage:

- TEST B garantiza cero CUPS compartido con TRAIN (grouped split por código).
- Dedup semántico cross-split: queries de TEST (A y B) demasiado similares a
  cualquier query de TRAIN se eliminan. ``encoder`` opcional (cosine); si no
  se proporciona, se usa un proxy determinista (normalización + Jaccard de
  tokens) para que el split sea ejecutable sin descargar un modelo.
- Auditoría programática: ``n_textos_unicos``, ``inter_train_test`` (textos
  compartidos), ``cups_test_no_en_train``, ``cups_compartidos``.
"""

from __future__ import annotations

import json
import random
import re
from dataclasses import asdict, dataclass
from pathlib import Path

from app.ml.retrieval_cups.generacion import EjemploRetrieval


def _normalizar(texto: str) -> str:
    return re.sub(r"\s+", " ", texto.lower().strip())


def _tokens(texto: str) -> set[str]:
    return set(_normalizar(texto).split())


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    union = len(a | b)
    return inter / union if union else 0.0


@dataclass
class IndicesSplit:
    """Conjuntos de ids por split + códigos retenidos para TEST B."""

    train_ids: list[str]
    test_a_ids: list[str]
    test_b_ids: list[str]
    cups_train: list[str]
    cups_test_b: list[str]  # códigos retenidos (unseen en train)
    semilla: int
    pct_test_b: float
    pct_test_a_dentro: float

    def to_dict(self) -> dict:
        return asdict(self)


def particionar_por_cups(
    ejemplos: list[EjemploRetrieval],
    *,
    pct_test_b: float = 0.2,
    pct_test_a_dentro: float = 0.15,
    semilla: int = 42,
) -> tuple[list[EjemploRetrieval], list[EjemploRetrieval], list[EjemploRetrieval], IndicesSplit]:
    """Split grouped por ``codigo_cups``.

    1. Códigos únicos → 80% seen / 20% unseen (TEST B), shuffle determinista.
    2. Ejemplos de códigos unseen → TEST B.
    3. Ejemplos de códigos seen → reparto: ``pct_test_a_dentro`` a TEST A,
       resto a TRAIN (mismos códigos en ambos → mide generalización lingüística).
    """
    rng = random.Random(semilla)
    codigos_unicos = sorted({e.codigo_cups for e in ejemplos})
    rng.shuffle(codigos_unicos)
    n_test_b = int(round(len(codigos_unicos) * pct_test_b))
    cups_test_b = set(codigos_unicos[:n_test_b])
    cups_seen = set(codigos_unicos[n_test_b:])

    train: list[EjemploRetrieval] = []
    test_a: list[EjemploRetrieval] = []
    test_b: list[EjemploRetrieval] = []
    # Reparto determinista por código: para cada código seen, una fracción de
    # sus ejemplos va a TEST A (mismo código → seen-CUPS).
    ejemplos_por_codigo: dict[str, list[EjemploRetrieval]] = {}
    for e in ejemplos:
        ejemplos_por_codigo.setdefault(e.codigo_cups, []).append(e)
    for codigo, ejemplos_codigo in ejemplos_por_codigo.items():
        # Orden estable por id para reproducibilidad.
        ejemplos_codigo = sorted(ejemplos_codigo, key=lambda x: x.id)
        if codigo in cups_test_b:
            test_b.extend(ejemplos_codigo)
            continue
        rng_local = random.Random(semilla + hash(codigo))
        rng_local.shuffle(ejemplos_codigo)
        n_a = max(1, int(round(len(ejemplos_codigo) * pct_test_a_dentro))) if ejemplos_codigo else 0
        n_a = min(n_a, len(ejemplos_codigo))
        test_a.extend(ejemplos_codigo[:n_a])
        train.extend(ejemplos_codigo[n_a:])

    indices = IndicesSplit(
        train_ids=[e.id for e in train],
        test_a_ids=[e.id for e in test_a],
        test_b_ids=[e.id for e in test_b],
        cups_train=sorted(cups_seen),
        cups_test_b=sorted(cups_test_b),
        semilla=semilla,
        pct_test_b=pct_test_b,
        pct_test_a_dentro=pct_test_a_dentro,
    )
    return train, test_a, test_b, indices


def dedup_semantico_cross_split(
    test: list[EjemploRetrieval],
    train: list[EjemploRetrieval],
    *,
    umbral: float = 0.9,
    encoder=None,
) -> list[EjemploRetrieval]:
    """Elimina ejemplos de ``test`` demasiado similares a cualquier ejemplo de ``train``.

    Si se proporciona ``encoder`` (callable texto→vector), usa similitud
    coseno. Si no, usa un proxy determinista: igualdad de texto normalizado o
    Jaccard de tokens ≥ umbral. Esto permite ejecutar el split sin descargar
    un modelo; el usuario puede conectar un encoder para dedup semántico real.
    """
    if not test or not train:
        return list(test)
    if encoder is not None:
        import math
        def _cos(u, v) -> float:
            num = sum(a * b for a, b in zip(u, v))
            du = math.sqrt(sum(a * a for a in u))
            dv = math.sqrt(sum(b * b for b in v))
            return num / (du * dv) if du and dv else 0.0
        vecs_train = [encoder(t.query) for t in train]
        out: list[EjemploRetrieval] = []
        for e in test:
            ve = encoder(e.query)
            if all(_cos(ve, vt) < umbral for vt in vecs_train):
                out.append(e)
        return out
    # Proxy determinista sin modelo.
    norm_train = [_normalizar(t.query) for t in train]
    tok_train = [_tokens(t.query) for t in train]
    out: list[EjemploRetrieval] = []
    for e in test:
        ne = _normalizar(e.query)
        te = _tokens(e.query)
        duplicado = False
        for nt, tt in zip(norm_train, tok_train):
            if ne == nt or _jaccard(te, tt) >= umbral:
                duplicado = True
                break
        if not duplicado:
            out.append(e)
    return out


def marcar_cups_visto_en_train(
    ejemplos: list[EjemploRetrieval], cups_train: set[str]
) -> list[EjemploRetrieval]:
    """Marca ``cups_visto_en_train`` en cada ejemplo (None → bool)."""
    for e in ejemplos:
        e.cups_visto_en_train = e.codigo_cups in cups_train
    return ejemplos


@dataclass
class AuditoriaHonestidad:
    """Reporte de honestidad del split (el chequeo que faltaba en el dataset histórico)."""

    n_total: int
    n_train: int
    n_test_a: int
    n_test_b: int
    n_textos_unicos: int
    n_cups_unicos: int
    inter_train_test_a: int  # textos compartidos TRAIN↔TEST A
    inter_train_test_b: int
    cups_test_a_no_en_train: int  # debe ser 0 (seen-CUPS)
    cups_test_b_no_en_train: int  # debe ser == n_cups_test_b (unseen)
    cups_compartidos_train_test_b: int  # debe ser 0
    cups_test_b: list[str]

    def to_dict(self) -> dict:
        return asdict(self)


def auditar(
    train: list[EjemploRetrieval],
    test_a: list[EjemploRetrieval],
    test_b: list[EjemploRetrieval],
) -> AuditoriaHonestidad:
    """Auditoría programática de leakage del split."""
    textos_train = {_normalizar(e.query) for e in train}
    textos_a = {_normalizar(e.query) for e in test_a}
    textos_b = {_normalizar(e.query) for e in test_b}
    cups_train = {e.codigo_cups for e in train}
    cups_a = {e.codigo_cups for e in test_a}
    cups_b = {e.codigo_cups for e in test_b}
    todos = train + test_a + test_b
    return AuditoriaHonestidad(
        n_total=len(todos),
        n_train=len(train),
        n_test_a=len(test_a),
        n_test_b=len(test_b),
        n_textos_unicos=len({_normalizar(e.query) for e in todos}),
        n_cups_unicos=len({e.codigo_cups for e in todos}),
        inter_train_test_a=len(textos_train & textos_a),
        inter_train_test_b=len(textos_train & textos_b),
        cups_test_a_no_en_train=len(cups_a - cups_train),
        cups_test_b_no_en_train=len(cups_b - cups_train),
        cups_compartidos_train_test_b=len(cups_train & cups_b),
        cups_test_b=sorted(cups_b),
    )


def guardar_indices(indices: IndicesSplit, ruta: Path) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(indices.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")


def cargar_indices(ruta: Path) -> IndicesSplit | None:
    if not ruta.exists():
        return None
    d = json.loads(ruta.read_text(encoding="utf-8"))
    return IndicesSplit(**d)


def guardar_auditoria(auditoria: AuditoriaHonestidad, ruta: Path) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(auditoria.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
