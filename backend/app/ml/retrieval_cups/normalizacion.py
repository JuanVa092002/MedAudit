"""Normalización de descripciones CUPS para el cross-encoder (Fase P5a).

La descripción oficial del catálogo CUPS 2026 a veces lleva contenido
**técnico/administrativo** que no aparece en el texto clínico real y que NO
cambia el procedimiento:

- Paréntesis con especificaciones técnicas: "RADIOGRAFIA DE TORAX (P.A. O
  A.P Y LATERAL DECUBITO LATERAL OBLICUAS O LATERAL CON BARIO)".
- Sufijo administrativo "SOD" (Sin Observación de Diferencia / jerga de
  facturación): "REVISION DE TRAQUEOSTOMIA SOD".

La normalización produce una representación más cercana al lenguaje clínico
para reducir falsas alarmas (FP) donde el modelo penaliza el contenido extra.
Es **conservadora**: no elimina información clínica del nombre del
procedimiento, sólo ruido administrativo. Se conserva siempre la descripción
original para comparar las dos variantes (A vs B).
"""

from __future__ import annotations

import re

# Tokens puramente administrativos/técnicos que se retiran al final.
_SUFIJOS_ADMIN = ("SOD", "SOD.", "SOD,")


def normalizar_descripcion_cups(descripcion: str) -> str:
    """Normaliza la descripción oficial del catálogo CUPS.

    Pasos (conservadores):
    1. Quitar el contenido entre paréntesis (especificaciones técnicas de
       vista/laterales/posiciones) — no cambia el procedimiento.
    2. Quitar el sufijo administrativo "SOD" (palabra aislada).
    3. Pasar a minúsculas, normalizar espacios y puntuación sobrante.
    """
    s = descripcion
    # 1. Paréntesis técnicos.
    s = re.sub(r"\([^)]*\)", " ", s)
    s = re.sub(r"\[[^\]]*\]", " ", s)
    # 2. Sufijo administrativo SOD (palabra aislada, no dentro de otra palabra).
    s = re.sub(r"\bSOD\b", " ", s, flags=re.IGNORECASE)
    # 3. Normalización de caso y puntuación.
    s = s.lower()
    # Conservar letras (incl. acentuadas y ñ), números y espacios.
    s = re.sub(r"[^a-záéíóúñ0-9\s]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def tiene_ruido_administrativo(descripcion: str) -> bool:
    """Indica si la descripción original tiene ruido que la normalización
    quita (paréntesis o SOD). Útil para categorizar FP como
    ``ruido_administrativo``."""
    return bool(re.search(r"\([^)]*\)|\bSOD\b", descripcion, flags=re.IGNORECASE))
