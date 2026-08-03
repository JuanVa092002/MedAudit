"""Clasificador pairwise para ``CODIGO_NO_COINCIDE`` (Fase P).

Reformulación clave: NO necesitamos recuperar el CUPS entre 13.640 clases.
Nosotros **ya tenemos** ``codigo_cups_facturado``; su descripción oficial se
obtiene determinísticamente del catálogo CUPS 2026. La tarea del DL se reduce a
**semantic textual matching binario**:

    (descripcion_clinica, descripcion_cups_oficial) -> 0/1

    ``1`` = NO coinciden (``CODIGO_NO_COINCIDE`` = 1, hay mismatch, alerta).
    ``0`` = coinciden (``CODIGO_NO_COINCIDE`` = 0, el código facturado
    describe el mismo procedimiento que el texto clínico). Esto elimina la
    complejidad de la clasificación multi-clase y usa el catálogo como fuente de
    verdad determinista.

Dataset sintético: se construye **a partir de los contrastivos ya generados**
(``contrastivos.jsonl``) + el catálogo CUPS 2026, sin usar el dataset histórico
(que tiene códigos incorrectos deliberados):

- Positivo (label 0, coinciden): ``(query, descripcion(positivo))`` — la
  query describe el procedimiento ``positivo`` y se empareja con su
  descripción oficial.
- Hard negative (label 1, no coinciden): ``(query, descripcion(hard_neg))`` —
  un CUPS vecino del mismo grupo/subgrupo (semánticamente cercano pero
  distinto procedimiento).
- Soft negative (label 1, no coinciden): ``(query, descripcion(soft_neg))`` —
  un CUPS no relacionado.

Solo se usan ``query`` limpias (``dificultad=easy``): la query menciona el
procedimiento del ``positivo``. Las ``medium``/``hard`` del generador
determinista son ruidosas (a veces no mencionan el procedimiento) y se
excluyen por defecto para un experimento mínimo con positivos confiables.

Split agrupado por ``codigo_positivo`` (el código que la query describe): el
conjunto de test contiene **CUPS no vistos en train**, así el modelo debe
generalizar el matching semántico, no memorizar códigos.
"""

from __future__ import annotations

import json
import logging
import random
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Iterator

from app.config import settings
from app.ml.retrieval_cups.catalogo import CatalogoCups
from app.ml.retrieval_cups.normalizacion import normalizar_descripcion_cups
from app.ml.retrieval_cups.generacion import EjemploContrastivo, cargar_jsonl_contrastivo

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Registro de pares
# ---------------------------------------------------------------------------

@dataclass
class EjemploPairwise:
    """Un par (texto_clinico, descripcion_cups) con etiqueta 0/1.

    ``codigo_positivo`` es el CUPS que la ``texto_clinico`` describe (la unidad
    de split agrupado). ``codigo_cups`` es el código cuya descripción oficial
    se empareja (el positivo para label=1, o un negativo para label=0).
    """

    id: str
    texto_clinico: str
    descripcion_cups: str
    codigo_positivo: str  # código que describe la query (unidad de split)
    codigo_cups: str      # código cuya descripción se empareja
    label: int            # CODIGO_NO_COINCIDE: 0 = coinciden, 1 = no coinciden
    dificultad: str
    tipo_neg: str         # "positivo" | "hard" | "soft"
    tipo_positivo: str = "paraphrase"  # "paraphrase" | "subset" (sólo positivos)
    descripcion_cups_normalizada: str = ""  # descripción normalizada (Fase P5)
    familia: str = ""  # familia del dataset definitivo (Fase P8): ver familias.py
    atributo_dim: str = ""  # dimensión del atributo (via/abordaje/lateralidad/modalidad) si aplica
    atributo_valor_cups: str = ""  # valor del atributo en el CUPS (si aplica)
    atributo_valor_texto: str = ""  # valor del atributo en el texto clínico (si aplica)

    def to_dict(self) -> dict:
        return asdict(self)


# ---------------------------------------------------------------------------
# Construcción de pares desde contrastivos + catálogo
# ---------------------------------------------------------------------------

def construir_pares(
    contrastivos: list[EjemploContrastivo],
    catalogo: CatalogoCups,
    *,
    dificultades: tuple[str, ...] = ("easy",),
    n_hard: int = 1,
    n_soft: int = 1,
    semilla: int = 42,
) -> list[EjemploPairwise]:
    """Construye pares (texto_clinico, descripcion_cups, label) desde los
    contrastivos y el catálogo.

    Por cada contrastivo con ``dificultad`` incluida:
    - 1 positivo: ``(query, descripcion(positivo), 1)``.
    - ``n_hard`` hard negatives: ``(query, descripcion(hard_neg), 0)``.
    - ``n_soft`` soft negatives: ``(query, descripcion(soft_neg), 0)``.

    Se saltan contrastivos cuyo ``positivo`` o un negativo no existan en el
    catálogo (los negativos inexistentes se omiten individualmente).
    """
    rng = random.Random(semilla)
    pares: list[EjemploPairwise] = []
    for c in contrastivos:
        if c.dificultad not in dificultades:
            continue
        pos = catalogo.obtener(c.positivo)
        if pos is None:
            continue
        # Positivo (coinciden → CODIGO_NO_COINCIDE = 0)
        pares.append(EjemploPairwise(
            id=f"{c.id}#pos", texto_clinico=c.query,
            descripcion_cups=pos.descripcion, codigo_positivo=c.positivo,
            codigo_cups=c.positivo, label=0, dificultad=c.dificultad,
            tipo_neg="positivo",
        ))
        # Hard negatives (vecinos del mismo grupo/subgrupo → no coinciden = 1)
        rng.shuffle(c.hard_negatives)
        hard = c.hard_negatives[:n_hard]
        for cod in hard:
            neg = catalogo.obtener(cod)
            if neg is None or cod == c.positivo:
                continue
            pares.append(EjemploPairwise(
                id=f"{c.id}#hard#{cod}", texto_clinico=c.query,
                descripcion_cups=neg.descripcion, codigo_positivo=c.positivo,
                codigo_cups=cod, label=1, dificultad=c.dificultad,
                tipo_neg="hard",
            ))
        # Soft negatives (no relacionados → no coinciden = 1)
        rng.shuffle(c.soft_negatives)
        soft = c.soft_negatives[:n_soft]
        for cod in soft:
            neg = catalogo.obtener(cod)
            if neg is None or cod == c.positivo:
                continue
            pares.append(EjemploPairwise(
                id=f"{c.id}#soft#{cod}", texto_clinico=c.query,
                descripcion_cups=neg.descripcion, codigo_positivo=c.positivo,
                codigo_cups=cod, label=1, dificultad=c.dificultad,
                tipo_neg="soft",
            ))
    return pares


# ---------------------------------------------------------------------------
# Split agrupado por codigo_positivo (CUPS no vistos en test)
# ---------------------------------------------------------------------------

@dataclass
class SplitPairwise:
    train: list[EjemploPairwise]
    test: list[EjemploPairwise]
    codigos_train: set[str]
    codigos_test: set[str]


def particionar_por_codigo(
    pares: list[EjemploPairwise],
    *,
    pct_test: float = 0.2,
    semilla: int = 42,
) -> SplitPairwise:
    """Split agrupado por ``codigo_positivo``: los CUPS del test no aparecen
    en train (generalización a procedimientos no vistos).
    """
    rng = random.Random(semilla)
    codigos = sorted({p.codigo_positivo for p in pares})
    rng.shuffle(codigos)
    n_test = int(len(codigos) * pct_test)
    codigos_test = set(codigos[:n_test])
    codigos_train = set(codigos[n_test:])
    train = [p for p in pares if p.codigo_positivo in codigos_train]
    test = [p for p in pares if p.codigo_positivo in codigos_test]
    return SplitPairwise(train, test, codigos_train, codigos_test)


# ---------------------------------------------------------------------------
# Persistencia
# ---------------------------------------------------------------------------

def guardar_jsonl_pares(pares: list[EjemploPairwise], ruta: Path) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with ruta.open("w", encoding="utf-8") as f:
        for p in pares:
            f.write(json.dumps(p.to_dict(), ensure_ascii=False) + "\n")


def cargar_jsonl_pares(ruta: Path) -> list[EjemploPairwise]:
    if not ruta.exists():
        return []
    out: list[EjemploPairwise] = []
    with ruta.open(encoding="utf-8") as f:
        for linea in f:
            linea = linea.strip()
            if not linea:
                continue
            d = json.loads(linea)
            out.append(EjemploPairwise(**d))
    return out


# ---------------------------------------------------------------------------
# Clasificador binario (cross-encoder)
# ---------------------------------------------------------------------------

def construir_clasificador(ruta_base: Path, *, max_length: int = 128):
    """Construye ``AutoModelForSequenceClassification`` (2 labels) + tokenizer.

    Devuelve ``(modelo, tokenizer)``. Usa ``roberta-base-biomedical-clinical-es``
    por defecto (dominio biomédico); también sirve BETO.
    """
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(str(ruta_base))
    modelo = AutoModelForSequenceClassification.from_pretrained(
        str(ruta_base), num_labels=2,
    )
    return modelo, tokenizer


class _DatasetPairwise:
    """Dataset torch para el clasificador.

    Tokeniza (texto_clinico, descripcion) **sin padear** (sólo truncación a
    ``max_length``); el padding dinámico por batch lo hace el
    ``DataCollatorWithPadding`` en el ``Trainer``. Esto acelera el
    entrenamiento cuando las secuencias son cortas (no se padea todo a 128).
    """

    def __init__(self, pares: list[EjemploPairwise], tokenizer, max_length: int = 128,
                 campo_desc: str = "descripcion_cups") -> None:
        self.pares = pares
        self.tokenizer = tokenizer
        self.max_length = max_length
        self.campo_desc = campo_desc

    def __len__(self) -> int:
        return len(self.pares)

    def __getitem__(self, idx: int) -> dict:
        p = self.pares[idx]
        desc = getattr(p, self.campo_desc) or p.descripcion_cups
        enc = self.tokenizer(
            p.texto_clinico, desc,
            truncation=True, max_length=self.max_length,
            # Sin padding aquí: lo hace el collator por batch (dinámico).
        )
        enc["labels"] = p.label
        return enc


def entrenar_clasificador(
    modelo,
    tokenizer,
    train: list[EjemploPairwise],
    *,
    epochs: int = 1,
    batch_size: int = 16,
    lr: float = 2e-5,
    max_length: int = 128,
    semilla: int = 42,
    campo_desc: str = "descripcion_cups",
) -> None:
    """Entrena el cross-encoder con HF Trainer en CPU.

    ``campo_desc`` selecciona la descripción usada en entrenamiento
    (``descripcion_cups`` original o ``descripcion_cups_normalizada``).
    """
    import torch
    from transformers import (DataCollatorWithPadding, TrainingArguments,
                              Trainer, set_seed)

    set_seed(semilla)
    usar_cuda = torch.cuda.is_available()
    ds = _DatasetPairwise(train, tokenizer, max_length=max_length, campo_desc=campo_desc)
    collator = DataCollatorWithPadding(tokenizer=tokenizer, pad_to_multiple_of=8)
    args = TrainingArguments(
        output_dir="./tmp_pairwise_cups",
        num_train_epochs=epochs,
        per_device_train_batch_size=batch_size,
        learning_rate=lr,
        warmup_ratio=0.1,
        seed=semilla,
        logging_steps=100,
        save_strategy="no",
        report_to=[],
        disable_tqdm=False,
        use_cpu=not usar_cuda,
        fp16=usar_cuda,
        dataloader_num_workers=2,
    )
    trainer = Trainer(
        model=modelo, args=args, train_dataset=ds, data_collator=collator,
    )
    trainer.train()


# ---------------------------------------------------------------------------
# Evaluación
# ---------------------------------------------------------------------------

@dataclass
class MetricasPairwise:
    n: int
    accuracy: float
    f1: float
    mcc: float
    precision: float
    recall: float
    tp: int
    fp: int
    tn: int
    fn: int
    pred_pos: int
    pred_neg: int


def evaluar_clasificador(
    modelo,
    tokenizer,
    test: list[EjemploPairwise],
    *,
    batch_size: int = 32,
    max_length: int = 128,
    campo_desc: str = "descripcion_cups",
) -> tuple[MetricasPairwise, list[dict]]:
    """Evalúa el clasificador: devuelve métricas + lista de ejemplos con
    predicción (para inspección de FP/FN).

    ``campo_desc`` selecciona qué descripción se alimenta al cross-encoder:
    ``"descripcion_cups"`` (original, variante A) o
    ``"descripcion_cups_normalizada"`` (normalizada, variante B). Permite
    comparar las dos variantes con el mismo modelo entrenado.
    """
    import torch
    from sklearn.metrics import (
        accuracy_score, f1_score, matthews_corrcoef,
        precision_score, recall_score,
    )

    usar_cuda = torch.cuda.is_available()
    device = torch.device("cuda" if usar_cuda else "cpu")
    if hasattr(modelo, "to"):
        modelo.to(device)
    modelo.eval()
    preds: list[int] = []
    with torch.no_grad():
        for i in range(0, len(test), batch_size):
            bloque = test[i:i + batch_size]
            texts_a = [p.texto_clinico for p in bloque]
            texts_b = [getattr(p, campo_desc) or p.descripcion_cups for p in bloque]
            enc = tokenizer(
                texts_a, texts_b, truncation=True, padding=True,
                max_length=max_length, return_tensors="pt",
            )
            if hasattr(enc, "to"):
                enc = enc.to(device)
            with torch.amp.autocast("cuda", enabled=usar_cuda):
                logits = modelo(**enc).logits
            preds.extend(logits.argmax(dim=-1).tolist())
    y_true = [p.label for p in test]
    tp = sum(1 for t, p in zip(y_true, preds) if t == 1 and p == 1)
    fp = sum(1 for t, p in zip(y_true, preds) if t == 0 and p == 1)
    tn = sum(1 for t, p in zip(y_true, preds) if t == 0 and p == 0)
    fn = sum(1 for t, p in zip(y_true, preds) if t == 1 and p == 0)
    metricas = MetricasPairwise(
        n=len(test),
        accuracy=accuracy_score(y_true, preds),
        f1=f1_score(y_true, preds, zero_division=0),
        mcc=matthews_corrcoef(y_true, preds) if len(set(y_true)) > 1 and len(set(preds)) > 1 else 0.0,
        precision=precision_score(y_true, preds, zero_division=0),
        recall=recall_score(y_true, preds, zero_division=0),
        tp=tp, fp=fp, tn=tn, fn=fn,
        pred_pos=sum(preds), pred_neg=len(preds) - sum(preds),
    )
    detalles = [
        {
            "id": p.id, "texto_clinico": p.texto_clinico,
            "descripcion_cups": p.descripcion_cups,
            "codigo_positivo": p.codigo_positivo, "codigo_cups": p.codigo_cups,
            "label": p.label, "pred": preds[i], "tipo_neg": p.tipo_neg,
            "dificultad": p.dificultad, "familia": p.familia,
            "atributo_dim": p.atributo_dim,
            "atributo_valor_cups": p.atributo_valor_cups,
            "atributo_valor_texto": p.atributo_valor_texto,
        }
        for i, p in enumerate(test)
    ]
    return metricas, detalles


def falsos(detalles: list[dict], *, tipo: str, n: int = 10) -> list[dict]:
    """``tipo='fp'`` o ``'fn'``: devuelve los primeros N falsos positivos/negativos."""
    if tipo == "fp":
        sel = [d for d in detalles if d["label"] == 0 and d["pred"] == 1]
    else:  # fn
        sel = [d for d in detalles if d["label"] == 1 and d["pred"] == 0]
    return sel[:n]


# ---------------------------------------------------------------------------
# Construcción v2: paráfrasis reales + hard/soft negatives del catálogo
# ---------------------------------------------------------------------------

def construir_pares_v2(
    catalogo: CatalogoCups,
    codigos: list[str],
    *,
    n_positivos: int = 4,
    n_hard: int = 2,
    n_soft: int = 1,
    semilla: int = 42,
) -> list[EjemploPairwise]:
    """Construye el dataset pairwise v2 anclado al catálogo CUPS 2026.

    Para cada ``codigo`` (que debe existir en el catálogo):
    - Genera ``n_positivos`` paráfrasis clínicas de su descripción oficial
      (variación real de marco verbal + contexto plausible, no sólo léxica).
    - Positivo (label 0, coinciden): ``(paraphrase, descripcion(codigo))``.
    - Hard negatives (label 1, no coinciden): ``n_hard`` CUPS vecinos del
      mismo grupo/subgrupo (semánticamente cercanos, procedimiento distinto).
    - Soft negatives (label 1, no coinciden): ``n_soft`` CUPS no relacionados.

    A diferencia de ``construir_pares`` (que recicla los contrastivos ya
    generados), esta v2 genera textos frescos con paráfrasis reales y toma los
    negatives directamente del catálogo (más variados y controlados).
    """
    from app.ml.retrieval_cups.negatives import negativos_para_retrieval
    from app.ml.retrieval_cups.paraphrase import paraphrase

    rng = random.Random(semilla)
    pares: list[EjemploPairwise] = []
    for codigo in codigos:
        c = catalogo.obtener(codigo)
        if c is None:
            continue
        desc = c.descripcion
        desc_norm = normalizar_descripcion_cups(desc)
        textos = paraphrase(desc, n=n_positivos, rng=rng)
        negs = negativos_para_retrieval(
            catalogo, codigo, n_hard=n_hard, n_soft=n_soft, rng=rng,
        )
        hard_codes = negs.hard_subgrupo + negs.hard_grupo
        soft_codes = negs.soft
        for i, texto in enumerate(textos):
            pid = f"v2-{codigo}-pos{i}"
            # Positivo (coinciden → CODIGO_NO_COINCIDE = 0)
            pares.append(EjemploPairwise(
                id=pid, texto_clinico=texto,
                descripcion_cups=desc, codigo_positivo=codigo,
                codigo_cups=codigo, label=0, dificultad="paraphrase",
                tipo_neg="positivo", tipo_positivo="paraphrase",
                descripcion_cups_normalizada=desc_norm,
            ))
            # Hard negatives (no coinciden → 1)
            for cod in hard_codes[:n_hard]:
                neg = catalogo.obtener(cod)
                if neg is None or cod == codigo:
                    continue
                pares.append(EjemploPairwise(
                    id=f"{pid}#hard#{cod}", texto_clinico=texto,
                    descripcion_cups=neg.descripcion, codigo_positivo=codigo,
                    codigo_cups=cod, label=1, dificultad="paraphrase",
                    tipo_neg="hard",
                    descripcion_cups_normalizada=normalizar_descripcion_cups(neg.descripcion),
                ))
            # Soft negatives (no coinciden → 1)
            for cod in soft_codes[:n_soft]:
                neg = catalogo.obtener(cod)
                if neg is None or cod == codigo:
                    continue
                pares.append(EjemploPairwise(
                    id=f"{pid}#soft#{cod}", texto_clinico=texto,
                    descripcion_cups=neg.descripcion, codigo_positivo=codigo,
                    codigo_cups=cod, label=1, dificultad="paraphrase",
                    tipo_neg="soft",
                    descripcion_cups_normalizada=normalizar_descripcion_cups(neg.descripcion),
                ))
    return pares


def construir_pares_v3(
    catalogo: CatalogoCups,
    codigos: list[str],
    *,
    n_positivos: int = 3,
    frac_subset: float = 0.4,
    n_hard: int = 2,
    n_soft: int = 1,
    semilla: int = 42,
) -> list[EjemploPairwise]:
    """Dataset pairwise v3 (Fase P5b).

    Mejoras sobre v2:
    - **Positivos mixtos**: una fracción ``frac_subset`` son positivos tipo
      ``texto ⊂ descripción`` (acortamiento fiel con contracciones, sin
      calificadores finales omitibles); el resto son paráfrasis con contexto
      (como v2). Esto enseña al modelo que un texto clínico más corto que la
      descripción oficial sigue siendo un match.
    - Cada par guarda **ambas** descripciones (original + normalizada) para
      comparar las variantes A (original) y B (normalizada) con el mismo
      modelo/split/dataset.
    - Mantiene hard negatives (vecinos del mismo grupo/subgrupo) y soft
      negatives (no relacionados): la normalización no borra esta dificultad
      porque los negativos siguen siendo procedimientos distintos.
    """
    from app.ml.retrieval_cups.negatives import negativos_para_retrieval
    from app.ml.retrieval_cups.paraphrase import paraphrase, subset_positivo

    rng = random.Random(semilla)
    pares: list[EjemploPairwise] = []
    for codigo in codigos:
        c = catalogo.obtener(codigo)
        if c is None:
            continue
        desc = c.descripcion
        desc_norm = normalizar_descripcion_cups(desc)
        n_subset = max(1, round(n_positivos * frac_subset))
        n_para = n_positivos - n_subset
        textos_para = paraphrase(desc, n=n_para, rng=rng) if n_para > 0 else []
        textos_sub = [subset_positivo(desc_norm, rng=rng) for _ in range(n_subset)]
        negs = negativos_para_retrieval(
            catalogo, codigo, n_hard=n_hard, n_soft=n_soft, rng=rng,
        )
        hard_codes = negs.hard_subgrupo + negs.hard_grupo
        soft_codes = negs.soft

        def _agregar_positivo(pid: str, texto: str, tipo_pos: str) -> None:
            pares.append(EjemploPairwise(
                id=pid, texto_clinico=texto,
                descripcion_cups=desc, codigo_positivo=codigo,
                codigo_cups=codigo, label=0, dificultad="paraphrase",
                tipo_neg="positivo", tipo_positivo=tipo_pos,
                descripcion_cups_normalizada=desc_norm,
            ))
            for cod in hard_codes[:n_hard]:
                neg = catalogo.obtener(cod)
                if neg is None or cod == codigo:
                    continue
                pares.append(EjemploPairwise(
                    id=f"{pid}#hard#{cod}", texto_clinico=texto,
                    descripcion_cups=neg.descripcion, codigo_positivo=codigo,
                    codigo_cups=cod, label=1, dificultad="paraphrase",
                    tipo_neg="hard",
                    descripcion_cups_normalizada=normalizar_descripcion_cups(neg.descripcion),
                ))
            for cod in soft_codes[:n_soft]:
                neg = catalogo.obtener(cod)
                if neg is None or cod == codigo:
                    continue
                pares.append(EjemploPairwise(
                    id=f"{pid}#soft#{cod}", texto_clinico=texto,
                    descripcion_cups=neg.descripcion, codigo_positivo=codigo,
                    codigo_cups=cod, label=1, dificultad="paraphrase",
                    tipo_neg="soft",
                    descripcion_cups_normalizada=normalizar_descripcion_cups(neg.descripcion),
                ))

        for i, t in enumerate(textos_para):
            _agregar_positivo(f"v3-{codigo}-par{i}", t, "paraphrase")
        for i, (t, _) in enumerate(textos_sub):
            _agregar_positivo(f"v3-{codigo}-sub{i}", t, "subset")
    return pares
