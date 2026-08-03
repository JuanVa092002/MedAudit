"""Generador de paráfrasis clínicas para el dataset pairwise v2 (Fase P4b).

El ``GeneradorDeterminista`` original produce ``easy`` casi léxicos
("Se realiza {desc}."), lo que permite resolver la tarea por solapamiento
léxico. La v2 introduce **variación real de superficie** manteniendo el
procedimiento reconocible:

- **Marcos verbales distintos**: "Se realiza", "Se practica", "Se solicita",
  "Se indica", "Pendiente de", "Programado para", "Paciente sometido a",
  "Procedimiento de".
- **Contexto clínico plausible** (prefijo opcional, procedure-agnostic):
  "Paciente con dolor, ", "En contexto de urgencia, ", "Tras evaluación
  clínica, ", "Como parte del seguimiento, ", "En el postoperatorio, ".
- **Forma del nombre del procedimiento**: descripción oficial en minúsculas,
  con/sin el sufijo "SOD" (que es jerga administrativa, no clínica).

NO se altera la morfología del nombre del procedimiento (p.ej. "punción
cisternal" no se reescribe como "punción de la cisterna") porque eso requeriría
conocimiento lingüístico por código y arriesgaría corromper la etiqueta
positiva. La variación viene del **marco y el contexto**, no de manglear el
procedimiento. Esto da paráfrasis fieles pero con superficie distinta, justo
lo que necesitamos para comprobar que el modelo aprende semántica y no sólo
solapamiento léxico.

El generador es **determinista y reproducible** (semilla).
"""

from __future__ import annotations

import random
import re

# Marcos verbales: {p} se reemplaza por el nombre del procedimiento.
MARCOS = (
    "Se realiza {p}.",
    "Se practica {p}.",
    "Se solicita {p}.",
    "Se indica {p}.",
    "Pendiente de {p}.",
    "Programado para {p}.",
    "Paciente sometido a {p}.",
    "Procedimiento de {p}.",
)

# Contextos clínicos plausibles (prefijos, no cambian el procedimiento).
CONTEXTOS = (
    "",
    "Paciente con dolor, ",
    "En contexto de urgencia, ",
    "Tras evaluación clínica, ",
    "Como parte del seguimiento, ",
    "En el postoperatorio, ",
    "Paciente en vigilancia, ",
)


def _formas_procedimiento(descripcion: str) -> list[str]:
    """Formas reconocibles del nombre del procedimiento.

    - Descripción oficial en minúsculas.
    - Misma con el sufijo administrativo "SOD" retirado (la jerga "SOD" no
      aparece en texto clínico real).
    """
    base = descripcion.lower().strip()
    formas = [base]
    if base.endswith(" sod"):
        formas.append(base[: -len(" sod")].rstrip())
    return formas


def paraphrase(
    descripcion: str,
    *,
    n: int = 4,
    rng: random.Random | None = None,
) -> list[str]:
    """Genera ``n`` paráfrasis clínicas distintas de la descripción oficial.

    Combina (contexto, marco, forma del procedimiento) de forma
    determinista. Si ``n`` excede el espacio combinatorio, se repite con
    re-muestreo (poco probable para n<=5).
    """
    rng = rng or random.Random(0)
    formas = _formas_procedimiento(descripcion)
    combos: list[tuple[str, str, str]] = []
    for ctx in CONTEXTOS:
        for marco in MARCOS:
            for forma in formas:
                combos.append((ctx, marco, forma))
    rng.shuffle(combos)
    out: list[str] = []
    seen: set[str] = set()
    for ctx, marco, forma in combos:
        proc_text = marco.format(p=forma)
        texto = f"{ctx}{proc_text}"
        if texto in seen:
            continue
        seen.add(texto)
        out.append(texto)
        if len(out) >= n:
            break
    return out


def generar_paraphrases_por_cups(
    codigos_descripciones: list[tuple[str, str]],
    *,
    n_por_cups: int = 4,
    semilla: int = 42,
) -> list[tuple[str, str, str]]:
    """Para cada (codigo, descripcion), genera ``n_por_cups`` paráfrasis.

    Devuelve lista de (codigo, descripcion_oficial, texto_paraphrase).
    """
    rng = random.Random(semilla)
    out: list[tuple[str, str, str]] = []
    for codigo, desc in codigos_descripciones:
        for texto in paraphrase(desc, n=n_por_cups, rng=rng):
            out.append((codigo, desc, texto))
    return out


# Calificadores finales que se pueden omitir sin cambiar el procedimiento
# (p.ej. "marcapasos ARTIFICIAL" → "marcapasos"). Lista conservadora.
_CALIFICADORES_OMITIBLES = (
    "artificial", "convencional", "temporal", "permanente",
    "bilateral", "unilateral", "simple", "compleja", "complejo",
)


def _aplicar_contracciones(s: str) -> str:
    """Contracciones del español: 'de el' → 'del', 'a el' → 'al'."""
    s = re.sub(r"\bde el\b", "del", s)
    s = re.sub(r"\ba el\b", "al", s)
    return s


def subset_positivo(
    descripcion_normalizada: str,
    *,
    rng: random.Random | None = None,
) -> tuple[str, str]:
    """Genera un positivo tipo ``texto ⊂ descripción`` (Fase P5b).

    Devuelve ``(texto_clinico, tipo)`` donde el texto clínico es un acortamiento
    fiel de la descripción normalizada (sin calificadores finales omitibles,
    con contracciones del español y un marco verbal). El procedimiento sigue
    siendo reconocible: es un SUBCONJUNTO semántico de la descripción oficial,
    no una paráfrasis libre.

    Útil para enseñar al modelo que un texto clínico más corto que la
    descripción oficial (p.ej. "comprobación de impedancia del electrodo del
    marcapasos" vs "...DE MARCAPASOS ARTIFICIAL") sigue siendo un match.
    """
    rng = rng or random.Random(0)
    base = descripcion_normalizada.strip()
    # Omitir un calificador final omitible si está al final (palabra aislada).
    tokens = base.split()
    if tokens and tokens[-1] in _CALIFICADORES_OMITIBLES:
        base = " ".join(tokens[:-1])
    base = _aplicar_contracciones(base)
    marco = rng.choice(("Se realiza", "Se solicita", "Se practica", "Se indica"))
    return f"{marco} {base}.", "subset"
