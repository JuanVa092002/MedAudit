"""Extracción de atributos explícitos de una descripción CUPS (Fase P8b).

Un atributo explícito es un cualificador clínicamente relevante que aparece
literalmente en la descripción oficial: vía quirúrgica, abordaje, lateralidad
o modalidad. La **política de atributos explícitos** (regla de negocio
trazable, separada del modelo) decide si una contradicción entre el valor del
texto clínico y el del CUPS constituye ``CODIGO_NO_COINCIDE=1``.

Este módulo es **determinista** y no usa el modelo: sólo tokeniza la
descripción y busca tokens conocidos. Sirve para:

- generar las familias ``match_atributo_no_contradicado``,
  ``match_atributo_coincidente`` y ``mismatch_atributo_contradictorio``;
- implementar la regla de negocio de contradicción de atributos en el
  compositor.

No se "normaliza eliminando" atributos: se conservan y se exponen con su
dimensión y valor, para que la política decida explícitamente.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum


class Dimension(str, Enum):
    VIA = "via_quirurgica"
    ABORDAJE = "abordaje"
    LATERALIDAD = "lateralidad"
    MODALIDAD = "modalidad"


@dataclass(frozen=True)
class Atributo:
    dimension: Dimension
    valor: str        # valor canónico (p. ej. "ABIERTA")
    token: str        # token tal como aparece en la descripción


# Token -> (dimensión, valor canónico). Un token pertenece a una sola dimensión.
_TOKENS: dict[str, tuple[Dimension, str]] = {
    # Vía quirúrgica
    "ABIERTA": (Dimension.VIA, "ABIERTA"), "ABIERTO": (Dimension.VIA, "ABIERTA"),
    "LAPAROSCOPICA": (Dimension.VIA, "LAPAROSCOPICA"),
    "LAPAROSCOPICO": (Dimension.VIA, "LAPAROSCOPICA"),
    "ENDOSCOPICA": (Dimension.VIA, "ENDOSCOPICA"),
    "ENDOSCOPICO": (Dimension.VIA, "ENDOSCOPICA"),
    "PERCUTANEA": (Dimension.VIA, "PERCUTANEA"),
    "PERCUTANEO": (Dimension.VIA, "PERCUTANEA"),
    "ROBOTIZADA": (Dimension.VIA, "ROBOTIZADA"),
    "ROBOTIZADO": (Dimension.VIA, "ROBOTIZADA"),
    "ROBOTICA": (Dimension.VIA, "ROBOTIZADA"),
    "ROBOTICO": (Dimension.VIA, "ROBOTIZADA"),
    # Abordaje
    "ANTERIOR": (Dimension.ABORDAJE, "ANTERIOR"),
    "POSTERIOR": (Dimension.ABORDAJE, "POSTERIOR"),
    "LATERAL": (Dimension.ABORDAJE, "LATERAL"),
    "MEDIAL": (Dimension.ABORDAJE, "MEDIAL"),
    # Lateralidad
    "DERECHA": (Dimension.LATERALIDAD, "DERECHA"),
    "IZQUIERDA": (Dimension.LATERALIDAD, "IZQUIERDA"),
    "BILATERAL": (Dimension.LATERALIDAD, "BILATERAL"),
    "UNILATERAL": (Dimension.LATERALIDAD, "UNILATERAL"),
    # Modalidad
    "DIAGNOSTICA": (Dimension.MODALIDAD, "DIAGNOSTICA"),
    "DIAGNOSTICO": (Dimension.MODALIDAD, "DIAGNOSTICA"),
    "TERAPEUTICA": (Dimension.MODALIDAD, "TERAPEUTICA"),
    "TERAPEUTICO": (Dimension.MODALIDAD, "TERAPEUTICA"),
}

# Valor canónico -> valor opuesto (para contradicción). Sólo pares con
# oposición clínica clara. Los valores sin opuesto claro (TRANSORAL, etc.)
# no se usan para generar contradicciones.
_OPUESTOS: dict[str, str] = {
    # Vía
    "ABIERTA": "LAPAROSCOPICA",
    "LAPAROSCOPICA": "ABIERTA",
    "ENDOSCOPICA": "ABIERTA",
    "PERCUTANEA": "ABIERTA",
    "ROBOTIZADA": "ABIERTA",
    # Abordaje
    "ANTERIOR": "POSTERIOR",
    "POSTERIOR": "ANTERIOR",
    "LATERAL": "MEDIAL",
    "MEDIAL": "LATERAL",
    # Lateralidad
    "DERECHA": "IZQUIERDA",
    "IZQUIERDA": "DERECHA",
    "BILATERAL": "UNILATERAL",
    "UNILATERAL": "BILATERAL",
    # Modalidad
    "DIAGNOSTICA": "TERAPEUTICA",
    "TERAPEUTICA": "DIAGNOSTICA",
}

# Tokens de vía que suelen ir precedidos de "VIA" en la descripción; se retienen
# del mapeo porque el token "VIA" por sí solo no es un valor.
_TOKEN_VIA = "VIA"


def _tokens(desc: str) -> list[str]:
    return re.findall(r"[A-ZÁÉÍÓÚÑ0-9]+", desc.upper())


def extraer_atributos(descripcion: str) -> list[Atributo]:
    """Extrae los atributos explícitos de una descripción CUPS (original).

    Devuelve una lista de ``Atributo`` (dimensión, valor canónico, token).
    Si la descripción no tiene atributos reconocidos, devuelve ``[]``.
    """
    out: list[Atributo] = []
    vistos: set[tuple[Dimension, str]] = set()
    for tok in _tokens(descripcion):
        if tok == _TOKEN_VIA:
            continue
        entry = _TOKENS.get(tok)
        if entry is None:
            continue
        dim, valor = entry
        clave = (dim, valor)
        if clave in vistos:
            continue
        vistos.add(clave)
        out.append(Atributo(dim, valor, tok))
    return out


def valor_opuesto(valor: str) -> str | None:
    """Valor opuesto canónico de un valor, o ``None`` si no hay oposición clara."""
    return _OPUESTOS.get(valor)


def base_sin_atributos(descripcion: str) -> str:
    """Descripción (normalizada, minúsculas) sin los tokens de atributos.

    Conserva el nombre del procedimiento base. No "normaliza eliminando"
    atributos para el modelo: es una herramienta de generación para construir
    textos clínicos que no mencionan el atributo (familia
    ``match_atributo_no_contradicado``) o que mencionan el opuesto
    (familia ``mismatch_atributo_contradictorio``).
    """
    from app.ml.retrieval_cups.normalizacion import normalizar_descripcion_cups
    norm = normalizar_descripcion_cups(descripcion)
    tokens_attr = {t for t in _tokens(descripcion) if t in _TOKENS or t == _TOKEN_VIA}
    out_tokens = [w for w in norm.split() if w.upper() not in tokens_attr]
    return " ".join(out_tokens).strip()


def atributo_para_contradecir(descripcion: str) -> Atributo | None:
    """Elige un atributo de la descripción apto para generar contradicción
    (con opuesto claro). Devuelve el primero encontrado, o ``None``."""
    for a in extraer_atributos(descripcion):
        if valor_opuesto(a.valor) is not None:
            return a
    return None
