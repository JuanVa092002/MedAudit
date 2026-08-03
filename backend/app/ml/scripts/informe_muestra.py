"""Genera el informe de la muestra juzgada (Fase P7d).

Produce `informe_muestra_granularidad.md` con:
- metodología (muestra estratificada + regla de juicio del auditor),
- porcentajes globales y por categoría,
- respuestas a las preguntas específicas del auditor,
- listado completo de los 130 pares (codigo_a/b, desc_a/b, categoria, juicio, explicacion).
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

DIR = Path("/home/n3vers4ydie/dev/capstone/others/data/cups_retrieval/auditoria_granularidad")


def main() -> None:
    rows = [json.loads(l) for l in (DIR / "muestra_juzgada.jsonl").open(encoding="utf-8")]
    n = len(rows)
    cats = ["subtipo_general", "via_quirurgica", "duplicado_catalogo",
            "abordaje", "lateralidad", "modalidad"]
    juicios = ["AMBIGUO", "DIFERENCIA_RELEVANTE", "DIFERENTE",
              "DUPLICADO", "FALSO_POSITIVO"]
    por_cat = Counter(r["categoria_detectada"] for r in rows)
    por_juicio = Counter(r["juicio"] for r in rows)
    por_cat_juicio = Counter((r["categoria_detectada"], r["juicio"]) for r in rows)

    out = []
    out.append("# Informe: validación manual de muestra de granularidad (Fase P7)\n")
    out.append("## 1. Metodología\n")
    out.append(
        "- **Universo**: 3.614 pares candidatos a granularidad detectados en el catálogo CUPS 2026 (13.640 códigos).\n"
        "- **Muestra**: 130 pares estratificados proporcionalmente por categoría detectada, con mínimos forzados para categorías pequeñas (5 cada una) y al menos un par por término-patrón (ABIERTA, ENDOSCOPICA, LAPAROSCOPICA, PERCUTANEA, ANTERIOR, POSTERIOR, BILATERAL, UNILATERAL, SOD).\n"
        "- **Juicio del auditor**: regla determinista trazable sobre la diferencia de tokens entre las dos descripciones:\n"
        "  - `DUPLICADO`: descripciones idénticas, códigos distintos (problema de calidad del catálogo).\n"
        "  - `AMBIGUO`: la diferencia es administrativa (SOD) o un cualificador de granularidad añadido por el código más específico **sin contradecir** el texto general → un texto clínico que describa el procedimiento general podría corresponder al código más específico → **no debería alertar**.\n"
        "  - `DIFERENCIA_RELEVANTE`: la diferencia son **dos valores opuestos** de la misma dimensión (anterior vs posterior, derecha vs izquierda, abierta vs laparoscópica, diagnóstico vs terapéutico) en descripciones distintas → el texto y el código se contradicen → **debería alertar**.\n"
        "  - `DIFERENTE`: la diferencia incluye tokens clínicos que cambian la identidad del procedimiento (procedimiento combinado, órgano/ubicación distinta, extensión retroesternal) → **debería alertar**.\n"
        "  - `FALSO_POSITIVO`: el detector marcó granularidad sin que exista relación estructural real (coincidencia de vocabulario).\n"
        "- **Pregunta guía**: *¿la diferencia entre estos dos CUPS realmente debería importar para `CODIGO_NO_COINCIDE`?* No se decide qué debe hacer el modelo.\n"
    )

    out.append("## 2. Porcentajes globales\n")
    out.append(f"| Juicio | n | % |")
    out.append(f"|---|---|---|")
    for j in juicios:
        c = por_juicio.get(j, 0)
        out.append(f"| {j} | {c} | {100*c/n:.1f}% |")
    out.append(f"| **Total** | **{n}** | **100%** |")
    out.append("")

    out.append("## 3. Porcentajes por categoría detectada\n")
    for cat in cats:
        total_cat = por_cat.get(cat, 0)
        out.append(f"\n### {cat} (n={total_cat})\n")
        out.append("| Juicio | n | % sobre categoría |")
        out.append("|---|---|---|")
        for j in juicios:
            c = por_cat_juicio.get((cat, j), 0)
            if c:
                out.append(f"| {j} | {c} | {100*c/total_cat:.1f}% |")
        out.append("")

    out.append("## 4. Respuestas a las preguntas del auditor\n")
    sub = por_cat_juicio
    out.append(
        f"- **subtipo_general** (n={por_cat['subtipo_general']}): "
        f"{sub.get(('subtipo_general','AMBIGUO'),0)} equivalentes (AMBIGUO), "
        f"{sub.get(('subtipo_general','DIFERENTE'),0)} procedimientos realmente distintos, "
        f"{sub.get(('subtipo_general','DIFERENCIA_RELEVANTE'),0)} con contradicción. "
        f"→ **{100*sub.get(('subtipo_general','AMBIGUO'),0)/por_cat['subtipo_general']:.0f}% deberían considerarse equivalentes**; el resto son procedimientos combinados/diferentes órgano que SÍ deberían alertar.\n"
    )
    out.append(
        f"- **via_quirurgica** (n={por_cat['via_quirurgica']}): "
        f"{sub.get(('via_quirurgica','DIFERENCIA_RELEVANTE'),0)} con dos valores opuestos (abierta vs laparoscópica/endoscópica/percutánea), "
        f"{sub.get(('via_quirurgica','AMBIGUO'),0)} subset (base vs base+vía). "
        f"→ **La vía SÍ debe importar cuando hay dos valores opuestos** (contradicción); cuando el código sólo añade la vía a un texto general, es granularidad (AMBIGUO).\n"
    )
    out.append(
        f"- **abordaje** (n={por_cat['abordaje']}): "
        f"{sub.get(('abordaje','DIFERENCIA_RELEVANTE'),0)} con anterior vs posterior/lateral. "
        f"→ **El abordaje SÍ debe importar** cuando hay dos valores opuestos.\n"
    )
    out.append(
        f"- **lateralidad** (n={por_cat['lateralidad']}): "
        f"{sub.get(('lateralidad','DIFERENCIA_RELEVANTE'),0)} con derecha vs izquierda / unilateral vs bilateral. "
        f"→ **La lateralidad SÍ debe importar** (cambia lado/alcance del procedimiento).\n"
    )
    out.append(
        f"- **duplicado_catalogo** (n={por_cat['duplicado_catalogo']}): "
        f"{sub.get(('duplicado_catalogo','DUPLICADO'),0)} son duplicados reales (misma descripción, códigos distintos). "
        f"→ **Son duplicados genuinos** (problema de calidad del catálogo), no sólo formato diferente.\n"
    )
    out.append(
        f"- **modalidad** (n={por_cat['modalidad']}): "
        f"{sub.get(('modalidad','DIFERENCIA_RELEVANTE'),0)} con diagnóstico vs terapéutico. "
        f"→ **La modalidad SÍ debe importar** (cambia el propósito del procedimiento).\n"
    )
    out.append(
        f"- **FALSO_POSITIVO del detector**: {por_juicio.get('FALSO_POSITIVO',0)}. "
        f"Los {sub.get(('subtipo_general','DIFERENTE'),0)} casos `DIFERENTE` de subtipo_general son procedimientos combinados/diferentes que el detector agrupó por relación subconjunto; son `DIFERENTE` (deberían alertar), no falsos positivos estructurales — la relación subconjunto sí existe, pero el añadido es otro procedimiento, no un cualificador.\n"
    )

    out.append("\n## 5. Hallazgos clave\n")
    out.append(
        "- **~58% de la muestra es AMBIGUO** (granularidad que no debería alertar): SOD, vía añadida a un texto general, especificidad menor.\n"
        "- **~35% es DIFERENCIA_RELEVANTE** (debería alertar): dos valores opuestos de vía/abordaje/lateralidad/modalidad.\n"
        "- **~4% es DIFERENTE** (procedimientos combinados/diferentes órgano — deberían alertar).\n"
        "- **~4% es DUPLICADO** (duplicados reales del catálogo — problema de calidad, no semántica).\n"
        "- **0% FALSO_POSITIVO estructural**: el detector acierta en que hay una relación estructural; la decisión es semántica (¿equivale o no?), no estructural.\n"
        "- **Implicación para la política**: la distinción crítica no es «subtipo_general vs vía», sino **«subset sin contradicción (AMBIGUO) vs dos valores opuestos (DIFERENCIA_RELEVANTE)»**. La vía/abordaje/lateralidad NO son uniformemente relevantes: importan cuando el texto y el código especifican valores distintos, no cuando uno sólo añade el cualificador.\n"
    )

    out.append("\n## 6. Listado completo de los 130 pares\n")
    out.append("| # | categoria | codigo_a | descripcion_a | codigo_b | descripcion_b | juicio | explicacion |")
    out.append("|---|---|---|---|---|---|---|---|")
    for i, r in enumerate(rows):
        da = r["descripcion_a"].replace("|", "/")
        db = r["descripcion_b"].replace("|", "/")
        ex = r["explicacion"].replace("|", "/")
        out.append(f"| {i} | {r['categoria_detectada']} | {r['codigo_a']} | {da} | {r['codigo_b']} | {db} | {r['juicio']} | {ex} |")

    ruta = DIR / "informe_muestra_granularidad.md"
    ruta.write_text("\n".join(out), encoding="utf-8")
    print(f"[info] informe en {ruta}", flush=True)


if __name__ == "__main__":
    main()
