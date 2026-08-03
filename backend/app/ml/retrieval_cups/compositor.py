"""Compositor de ``CODIGO_NO_COINCIDE`` (Fase P8g).

Implementa la **separación de responsabilidades** del componente:

    CUPS 2026 (catálogo) → fuente determinística de código y descripción
        ↓
    normalización → preprocesamiento determinístico
        ↓
    RoBERTa (cross-encoder) → comparación semántica "¿mismo procedimiento?"
        ↓
    política de atributos explícitos → regla de negocio trazable
        ↓
    compositor → CODIGO_NO_COINCIDE + justificacion + accion_recomendada
                + alertas + severidad

El modelo **no memoriza** los 13.640 códigos: aprende la pregunta
"¿este texto clínico describe el mismo procedimiento que esta descripción
CUPS?". La **política de atributos** decide explícitamente cómo tratar
contradicciones de atributos (vía/abordaje/lateralidad/modalidad) — es una
regla de negocio trazable, no un patrón aprendido.

Regla de composición (política conceptual P7):

- Si la política de atributos detecta **contradicción explícita** (misma
  dimensión, valores opuestos en texto y CUPS) → ``CODIGO_NO_COINCIDE=1``
  (determinístico, sin depender del modelo).
- En caso contrario, la decisión la toma el modelo: si la probabilidad de
  mismatch supera el umbral → ``1``; si no → ``0``.
- Un cualificador adicional en el CUPS **no contradicho** por el texto **no**
  dispara la política (coincide con la política P7).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.ml.retrieval_cups.atributos import (
    Atributo,
    extraer_atributos,
    valor_opuesto,
)
from app.ml.retrieval_cups.catalogo import CatalogoCups
from app.ml.retrieval_cups.normalizacion import normalizar_descripcion_cups


def _recortar(texto: str, max_len: int = 180) -> str:
    t = " ".join((texto or "").split())
    if len(t) <= max_len:
        return t
    return t[: max_len - 1].rstrip() + "…"


@dataclass
class Decision:
    """Decisión final del compositor para un par (texto, código facturado)."""

    codigo_no_coincide: int          # 0/1
    justificacion: str
    accion_recomendada: str          # "aceptar" | "revisar"
    severidad: str = "baja"          # "baja" | "media" | "alta"
    alertas: list[str] = field(default_factory=list)
    prob_mismatch: float = 0.0       # salida del modelo (prob de 1)
    atributos_texto: list[str] = field(default_factory=list)
    atributos_cups: list[str] = field(default_factory=list)
    contradiccion_dim: str = ""      # dimensión con contradicción (si la hay)
    fuente: str = ""                 # "politica_atributos" | "modelo" | "ambos"


def _contradiccion(atributos_texto: list[Atributo],
                   atributos_cups: list[Atributo]) -> tuple[str, Atributo, Atributo] | None:
    """Detecta contradicción explícita: misma dimensión, valores opuestos.

    Devuelve ``(dimension, attr_texto, attr_cups)`` si hay contradicción, o
    ``None``. Si ambos explicitan el MISMO valor (coincidente), no hay
    contradicción (refuerza el match).
    """
    por_dim_texto: dict[str, Atributo] = {a.dimension.value: a for a in atributos_texto}
    por_dim_cups: dict[str, Atributo] = {a.dimension.value: a for a in atributos_cups}
    for dim, at in por_dim_texto.items():
        ac = por_dim_cups.get(dim)
        if ac is None:
            continue
        if at.valor == ac.valor:
            continue  # coincidente: refuerza match
        # valores distintos en la misma dimensión → contradicción
        return (dim, at, ac)
    return None


def decidir(
    texto_clinico: str,
    codigo_cups_facturado: str,
    catalogo: CatalogoCups,
    modelo,
    tokenizer,
    *,
    umbral: float = 0.5,
    max_length: int = 128,
) -> Decision:
    """Trazo la decisión final para (texto_clinico, codigo_cups_facturado).

    1. Obtiene la descripción oficial del catálogo (determinístico).
    2. Normaliza la descripción (determinístico).
    3. Política de atributos: extrae atributos explícitos de texto y CUPS;
       si hay contradicción en una dimensión → ``1`` determinístico.
    4. Modelo: cross-encoder sobre (texto, descripción normalizada) → prob de
       mismatch; supera umbral → ``1``.
    5. Compone ambas fuentes en la decisión final.
    """
    import torch

    codigo = catalogo.obtener(codigo_cups_facturado)
    if codigo is None:
        texto = _recortar(texto_clinico)
        return Decision(
            codigo_no_coincide=1,
            justificacion=(
                f"Código CUPS facturado '{codigo_cups_facturado}' no existe en el "
                f"catálogo. Texto clinico: '{texto}'."
            ),
            accion_recomendada="revisar", alertas=["codigo_inexistente"],
            severidad="alta", fuente="catalogo",
        )
    desc_cups = codigo.descripcion
    desc_norm = normalizar_descripcion_cups(desc_cups)
    texto = _recortar(texto_clinico)
    desc_corta = _recortar(desc_cups, 120)

    # --- Política de atributos (regla de negocio trazable) ---
    attrs_texto = extraer_atributos(texto_clinico)
    attrs_cups = extraer_atributos(desc_cups)
    contra = _contradiccion(attrs_texto, attrs_cups)
    if contra is not None:
        dim, at, ac = contra
        return Decision(
            codigo_no_coincide=1,
            justificacion=(
                f"Contradicción explícita de atributo: el texto clinico '{texto}' "
                f"indica '{at.valor.lower()}' y el CUPS facturado "
                f"'{codigo_cups_facturado}' ('{desc_corta}') indica "
                f"'{ac.valor.lower()}' en la dimensión {dim}."
            ),
            accion_recomendada="revisar",
            alertas=[f"atributo_contradictorio:{dim}"],
            severidad="alta",
            atributos_texto=[a.valor for a in attrs_texto],
            atributos_cups=[a.valor for a in attrs_cups],
            contradiccion_dim=dim,
            fuente="politica_atributos",
        )

    # --- Modelo (comparación semántica) ---
    usar_cuda = torch.cuda.is_available()
    device = torch.device("cuda" if usar_cuda else "cpu")
    modelo.to(device)
    modelo.eval()
    with torch.no_grad():
        enc = tokenizer(texto_clinico, desc_norm, truncation=True,
                        padding=True, max_length=max_length, return_tensors="pt").to(device)
        with torch.amp.autocast("cuda", enabled=usar_cuda):
            logits = modelo(**enc).logits
        prob = torch.softmax(logits, dim=-1)[0, 1].item()

    pred = 1 if prob >= umbral else 0
    if pred == 1:
        return Decision(
            codigo_no_coincide=1,
            justificacion=(
                f"El modelo semántico indica que el texto clinico '{texto}' no "
                f"describe el mismo procedimiento que el CUPS facturado "
                f"'{codigo_cups_facturado}' ('{desc_corta}')."
            ),
            accion_recomendada="revisar",
            alertas=["mismatch_semantico"],
            severidad="media",
            prob_mismatch=prob,
            atributos_texto=[a.valor for a in attrs_texto],
            atributos_cups=[a.valor for a in attrs_cups],
            fuente="modelo",
        )
    return Decision(
        codigo_no_coincide=0,
        justificacion=(
            f"El texto clinico '{texto}' describe el mismo procedimiento que el "
            f"CUPS facturado '{codigo_cups_facturado}' ('{desc_corta}') "
            f"(sin contradicción de atributos)."
        ),
        accion_recomendada="aceptar",
        alertas=[],
        severidad="baja",
        prob_mismatch=prob,
        atributos_texto=[a.valor for a in attrs_texto],
        atributos_cups=[a.valor for a in attrs_cups],
        fuente="modelo",
    )
