"""Generador del dataset definitivo (Fase P8c).

Produce pares ``(texto_clinico, descripcion_cups)`` cubriendo las 11 familias
formalizadas en ``familias.py`` (6 MATCH + 5 MISMATCH), anclados al catálogo
CUPS 2026. Los **negativos se extraen sólo del mismo conjunto de códigos**
(partición train o test) que el ancla, de modo que ningún CUPS aparece como
descripción emparejada en ambos splits — sin leakage de códigos.

Política conceptual P7 que rige las familias de atributos:

- Cualificador adicional en el CUPS **no contradicho** por el texto → ``0``.
- Valor **explícitamente incompatible** entre texto y CUPS → ``1``.

El modelo aprende "¿este texto describe el mismo procedimiento que esta
descripción CUPS?"; la política de atributos explícitos (regla de negocio
trazable, separada) decide cómo tratar las contradicciones. El compositor
(Fase P8g) combina ambas salidas.
"""

from __future__ import annotations

import random

from app.ml.retrieval_cups.atributos import (
    Atributo,
    Dimension,
    atributo_para_contradecir,
    base_sin_atributos,
    extraer_atributos,
    valor_opuesto,
)
from app.ml.retrieval_cups.catalogo import CatalogoCups
from app.ml.retrieval_cups.familias import (
    FamiliaMatch,
    FamiliaMismatch,
)
from app.ml.retrieval_cups.normalizacion import normalizar_descripcion_cups
from app.ml.retrieval_cups.pairwise import EjemploPairwise

# Contextos clínicamente irrelevantes (edad/síntoma genérico) que NO cambian
# el procedimiento. Para la familia match_parafrasis_contexto.
_CONTEXTOS_IRRELEVANTES = (
    "Paciente de 54 años, ",
    "Paciente de 70 años, ",
    "Paciente con dolor leve, ",
    "Paciente en buen estado general, ",
    "Paciente sin alergias conocidas, ",
)

_MARCOS = ("Se realiza", "Se practica", "Se solicita", "Se indica")


def _texto_lexico(desc_norm: str) -> str:
    return f"Se realiza {desc_norm}."


def _texto_base(base: str, rng: random.Random) -> str:
    """Texto clínico del procedimiento base (sin atributo) con marco verbal."""
    marco = rng.choice(_MARCOS)
    return f"{marco} {base}."


def _texto_base_con_atributo(base: str, valor: str, rng: random.Random) -> str:
    """Texto clínico del procedimiento base + un atributo explícito."""
    marco = rng.choice(_MARCOS)
    # Forma natural: "pancreatectomía total laparoscópica" (atributo como adjetivo final).
    return f"{marco} {base} {valor.lower()}."


def _es_combinado(desc: str) -> bool:
    """Detecta descripciones de procedimientos combinados."""
    d = desc.upper()
    return "COMBINADA" in d or "COMBINADO" in d or "TRIPLE" in d or " DOBLE" in d


def _base_combinado(desc: str) -> str:
    """Para un procedimiento combinado, devuelve la parte base (antes de
    'COMBINADA CON'/'CON ...'). Heurística conservadora."""
    import re
    norm = normalizar_descripcion_cups(desc)
    # Cortar en "combinada con" o "con cirugia" si aparece.
    norm = re.split(r"\bcombinada con\b|\bcon cirugia\b|\bcon colocacion\b", norm)[0]
    return norm.strip()


def _negativos(catalogo: CatalogoCups, codigo: str, codigos_permitidos: set[str],
               *, n_soft: int, n_grupo: int, n_subgrupo: int, rng: random.Random,
               ) -> tuple[list[str], list[str], list[str]]:
    """Devuelve (soft, grupo, subgrupo) códigos negativos, todos dentro de
    ``codigos_permitidos`` (misma partición que el ancla) y != ``codigo``."""
    ancla = catalogo.obtener(codigo)
    if ancla is None:
        return [], [], []
    # Subgrupo (mismo grupo + mismo subgrupo).
    cand_sub = [v.codigo for v in catalogo.vecinos_de_subgrupo(codigo)
                if v.codigo in codigos_permitidos]
    rng.shuffle(cand_sub)
    sub = cand_sub[:n_subgrupo]
    # Grupo (mismo grupo, distinto subgrupo si ya cubrimos subgrupo).
    vistos = set(sub)
    cand_grp = [v.codigo for v in catalogo.vecinos_de_grupo(codigo)
               if v.codigo in codigos_permitidos and v.codigo not in vistos]
    rng.shuffle(cand_grp)
    grp = cand_grp[:n_grupo]
    vistos |= set(grp)
    # Soft: grupos distintos, dentro de permitidos.
    cand_soft = [c.codigo for c in catalogo.codigos
                 if c.grupo != ancla.grupo and c.codigo in codigos_permitidos
                 and c.codigo not in vistos]
    rng.shuffle(cand_soft)
    soft = cand_soft[:n_soft]
    return soft, grp, sub


def construir_dataset_definitivo(
    catalogo: CatalogoCups,
    codigos: list[str],
    *,
    n_paraphrase: int = 2,
    n_hard_subgrupo: int = 1,
    n_hard_grupo: int = 1,
    n_soft: int = 1,
    semilla: int = 42,
) -> list[EjemploPairwise]:
    """Genera el dataset definitivo para un conjunto de códigos (una partición).

    Por cada código ancla ``c`` produce las 6 familias MATCH y las 5 familias
    MISMATCH (las de atributo sólo si ``c`` tiene atributos extraíbles; la de
    combinado sólo si aplica). Los negativos se restringen a ``codigos`` para
    evitar leakage entre splits.

    Devuelve una lista de ``EjemploPairwise`` con ``familia`` y, si aplica,
    ``atributo_dim``/``atributo_valor_cups``/``atributo_valor_texto``.
    """
    from app.ml.retrieval_cups.paraphrase import paraphrase, subset_positivo

    rng = random.Random(semilla)
    permitidos = set(codigos)
    pares: list[EjemploPairwise] = []
    for codigo in codigos:
        c = catalogo.obtener(codigo)
        if c is None:
            continue
        desc = c.descripcion
        desc_norm = normalizar_descripcion_cups(desc)
        attrs = extraer_atributos(desc)
        attr_contrad = atributo_para_contradecir(desc)  # atributo con opuesto claro
        base = base_sin_atributos(desc) if attrs else desc_norm
        combinado = _es_combinado(desc)

        soft, grp, sub = _negativos(
            catalogo, codigo, permitidos,
            n_soft=n_soft, n_grupo=n_hard_grupo, n_subgrupo=n_hard_subgrupo, rng=rng,
        )

        def _add(texto: str, codigo_cups: str, label: int, familia: str,
                 dificultad: str, *, attr_dim: str = "", attr_cups: str = "",
                 attr_texto: str = "") -> None:
            cc = catalogo.obtener(codigo_cups)
            if cc is None:
                return  # código negativo inexistente en el catálogo
            # Nota: en mismatch_atributo_contradictorio el texto describe la
            # variante opuesta y se empareja con el CUPS del propio ancla
            # (codigo_cups == codigo, label=1): es válido y deseado.
            desc_cups = cc.descripcion
            pares.append(EjemploPairwise(
                id=f"def-{codigo}-{familia}-{len(pares)}",
                texto_clinico=texto, descripcion_cups=desc_cups,
                codigo_positivo=codigo, codigo_cups=codigo_cups,
                label=label, dificultad=dificultad, tipo_neg="positivo" if label == 0 else "hard",
                tipo_positivo=familia, descripcion_cups_normalizada=normalizar_descripcion_cups(desc_cups),
                familia=familia, atributo_dim=attr_dim,
                atributo_valor_cups=attr_cups, atributo_valor_texto=attr_texto,
            ))

        # --- MATCH (label=0) ---
        # 1. Léxico
        _add(_texto_lexico(desc_norm), codigo, 0, FamiliaMatch.LEXICO.value, "lexico")
        # 2. Paráfrasis (n_paraphrase)
        for t in paraphrase(desc, n=n_paraphrase, rng=rng):
            _add(t, codigo, 0, FamiliaMatch.PARAFRASIS.value, "paraphrase")
        # 3. Paráfrasis + contexto irrelevante
        ctx = rng.choice(_CONTEXTOS_IRRELEVANTES)
        _add(f"{ctx}{_texto_base(base, rng)}".capitalize(), codigo, 0,
             FamiliaMatch.PARAFRASIS_CONTEXTO.value, "paraphrase_contexto")
        # 4. Subset (texto más corto)
        t_sub, _ = subset_positivo(desc_norm, rng=rng)
        _add(t_sub, codigo, 0, FamiliaMatch.SUBSET.value, "subset")
        # 5. Atributo no contradicho (CUPS añade atributo, texto no lo menciona)
        if attrs:
            _add(_texto_base(base, rng), codigo, 0,
                 FamiliaMatch.ATRIBUTO_NO_CONTRADICHO.value, "atributo",
                 attr_dim=attrs[0].dimension.value, attr_cups=attrs[0].valor, attr_texto="")
        # 6. Atributo coincidente (ambos explicitan el mismo atributo)
        if attrs:
            _add(_texto_base_con_atributo(base, attrs[0].valor, rng), codigo, 0,
                 FamiliaMatch.ATRIBUTO_COINCIDENTE.value, "atributo",
                 attr_dim=attrs[0].dimension.value, attr_cups=attrs[0].valor,
                 attr_texto=attrs[0].valor)

        # --- MISMATCH (label=1) ---
        # 1. Procedimiento diferente (soft)
        for cod in soft:
            _add(_texto_lexico(desc_norm), cod, 1,
                 FamiliaMismatch.PROCEDIMIENTO_DIFERENTE.value, "soft")
        # 2. Relacionado pero diferente (grupo)
        for cod in grp:
            _add(_texto_lexico(desc_norm), cod, 1,
                 FamiliaMismatch.RELACIONADO_DIFERENTE.value, "hard_grupo")
        # 3. Hard mismo subgrupo
        for cod in sub:
            _add(_texto_lexico(desc_norm), cod, 1,
                 FamiliaMismatch.HARD_MISMO_GRUPO.value, "hard_subgrupo")
        # 4. Atributo contradictorio (texto explicita valor opuesto al CUPS)
        if attr_contrad is not None:
            opp = valor_opuesto(attr_contrad.valor)
            _add(_texto_base_con_atributo(base, opp, rng), codigo, 1,
                 FamiliaMismatch.ATRIBUTO_CONTRADICTORIO.value, "atributo",
                 attr_dim=attr_contrad.dimension.value, attr_cups=attr_contrad.valor,
                 attr_texto=opp)
        # 5. Combinado vs simple
        if combinado:
            base_comb = _base_combinado(desc)
            if base_comb and base_comb != desc_norm:
                _add(_texto_base(base_comb, rng), codigo, 1,
                     FamiliaMismatch.COMBINADO_VS_SIMPLE.value, "combinado")
    return pares
