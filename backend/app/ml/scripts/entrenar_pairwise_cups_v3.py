"""Entrena el clasificador pairwise v3 para CODIGO_NO_COINCIDE (Fase P5e).

Tercera iteración, corrigiendo los errores de v2:
- **Normalización** de la descripción oficial (quita paréntesis técnicos y
  sufijo SOD). Se conservan ambas descripciones (original + normalizada).
- **Positivos mixtos**: paráfrasis con contexto (como v2) + positivos tipo
  ``texto ⊂ descripción`` (acortamiento fiel con contracciones).
- **Hard negatives** conservados (la normalización no los borra).
- **Casos subtipo/general** clasificados como ``granularidad_subtipo_general``
  y reportados aparte: métrica global **y** métrica excluyendo granularidad
  ambigua (sin que la segunda sustituya a la primera).
- **Un solo modelo** entrenado sobre la descripción normalizada (objetivo de
  producción). Se evalúa con dos variantes de entrada:
  - **A)** descripción original.
  - **B)** descripción normalizada.
  Mismo split, mismo dataset, mismo modelo → aísla el efecto de la
  normalización en inferencia.
- **Adversarial ampliado** (info irrelevante correcta + vocabulario engañoso).
- **Sin reglas de escape** (no se ocultan errores del modelo).

Convención ``CODIGO_NO_COINCIDE``: 0 = coinciden, 1 = no coinciden (alerta).
Las métricas se reportan sobre la clase alerta (label 1).

Uso::

    uv run python -m app.ml.scripts.entrenar_pairwise_cups_v3
    uv run python -m app.ml.scripts.entrenar_pairwise_cups_v3 --n-codigos 200 --epochs 1

Salidas en ``others/data/cups_retrieval/pairwise_v3/``.
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from app.config import settings
from app.ml.retrieval_cups.adversarial import construir_adversarial
from app.ml.retrieval_cups.analisis_errores import (
    analizar_errores,
    calcular_metricas_sobre,
    filtrar_granularidad_ambigua,
)
from app.ml.retrieval_cups.auditoria_granularidad import es_granularidad_de_enfoque
from app.ml.retrieval_cups.catalogo import CatalogoCups, cargar_catalogo
from app.ml.retrieval_cups.pairwise import (
    construir_clasificador,
    construir_pares_v3,
    entrenar_clasificador,
    evaluar_clasificador,
    guardar_jsonl_pares,
    particionar_por_codigo,
)

DIR_DATOS_DEFAULT = (
    Path(__file__).resolve().parents[4] / "others" / "data" / "cups_retrieval"
)
DIR_SALIDA_DEFAULT = DIR_DATOS_DEFAULT / "pairwise_v3"
ENCODERS = {
    "roberta-biomedical": Path(settings.dl_roberta_path),
    "beto": Path(settings.dl_beto_path),
}


def _seleccionar_codigos(catalogo: CatalogoCups, n: int, excluir: set[str], semilla: int) -> list[str]:
    import random
    rng = random.Random(semilla)
    candidatos = [
        c.codigo for c in catalogo.codigos
        if c.codigo not in excluir and len(catalogo.vecinos_de_grupo(c.codigo)) >= 3
    ]
    rng.shuffle(candidatos)
    return candidatos[:n]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir-salida", type=Path, default=DIR_SALIDA_DEFAULT)
    parser.add_argument("--base", default="roberta-biomedical", choices=list(ENCODERS))
    parser.add_argument("--n-codigos", type=int, default=200)
    parser.add_argument("--n-pos", type=int, default=3)
    parser.add_argument("--frac-subset", type=float, default=0.4)
    parser.add_argument("--n-hard", type=int, default=2)
    parser.add_argument("--n-soft", type=int, default=1)
    parser.add_argument("--pct-test", type=float, default=0.2)
    parser.add_argument("--epochs", type=int, default=1)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--max-length", type=int, default=128)
    parser.add_argument("--semilla", type=int, default=42)
    args = parser.parse_args()

    args.dir_salida.mkdir(parents=True, exist_ok=True)
    catalogo = cargar_catalogo()
    print(f"[info] Catálogo: {catalogo.n_total} códigos", flush=True)

    adversarial = construir_adversarial(catalogo)
    codigos_adv = {p.codigo_cups for p in adversarial}
    print(f"[info] Set adversarial: {len(adversarial)} pares", flush=True)

    codigos = _seleccionar_codigos(catalogo, args.n_codigos, codigos_adv, args.semilla)
    pares = construir_pares_v3(
        catalogo, codigos,
        n_positivos=args.n_pos, frac_subset=args.frac_subset,
        n_hard=args.n_hard, n_soft=args.n_soft, semilla=args.semilla,
    )
    n_pos = sum(1 for p in pares if p.label == 0)
    n_neg = sum(1 for p in pares if p.label == 1)
    n_sub = sum(1 for p in pares if p.label == 0 and p.tipo_positivo == "subset")
    n_par = sum(1 for p in pares if p.label == 0 and p.tipo_positivo == "paraphrase")
    print(f"[info] {len(pares)} pares (coinciden={n_pos} [subset={n_sub} "
          f"paraphrase={n_par}] no_coinciden={n_neg})", flush=True)

    split = particionar_por_codigo(pares, pct_test=args.pct_test, semilla=args.semilla)
    print(f"[info] Split: TRAIN={len(split.train)} ({len(split.codigos_train)} "
          f"CUPS) TEST={len(split.test)} ({len(split.codigos_test)} CUPS no vistos)",
          flush=True)
    guardar_jsonl_pares(split.train, args.dir_salida / "pares_train.jsonl")
    guardar_jsonl_pares(split.test, args.dir_salida / "pares_test.jsonl")
    guardar_jsonl_pares(adversarial, args.dir_salida / "pares_adversarial.jsonl")

    ruta_base = ENCODERS[args.base]
    if not ruta_base.exists():
        raise SystemExit(f"Modelo '{args.base}' no descargado en {ruta_base}")
    print(f"[info] Encoder base: {args.base} (entrenado sobre descripción NORMALIZADA)",
          flush=True)
    modelo, tokenizer = construir_clasificador(ruta_base, max_length=args.max_length)
    t0 = time.time()
    entrenar_clasificador(
        modelo, tokenizer, split.train,
        epochs=args.epochs, batch_size=args.batch_size,
        max_length=args.max_length, semilla=args.semilla,
        campo_desc="descripcion_cups_normalizada",
    )
    print(f"[info] Entrenamiento completado en {time.time() - t0:.1f}s", flush=True)

    resultados: dict = {"encoder": args.base, "n_codigos": args.n_codigos,
                        "epochs": args.epochs, "variantes": {}}

    for etiqueta, campo in (("A_original", "descripcion_cups"),
                            ("B_normalizada", "descripcion_cups_normalizada")):
        print(f"\n=== TEST — variante {etiqueta} ===", flush=True)
        metricas, detalles = evaluar_clasificador(
            modelo, tokenizer, split.test,
            max_length=args.max_length, campo_desc=campo,
        )
        _imprimir("TEST", etiqueta, metricas)
        analisis = _analizar_y_guardar(
            detalles, catalogo, args.dir_salida, f"test_{etiqueta}", args.base)
        _imprimir_granularidad(detalles, catalogo, metricas)
        _imprimir_enfoque(detalles, catalogo)
        _imprimir_errores(analisis)
        # Guardar detalles completos (para reproducir la métrica diagnóstica).
        _guardar_detalles(detalles, args.dir_salida, f"detalles_test_{etiqueta}")

        print(f"\n=== ADVERSARIAL — variante {etiqueta} ===", flush=True)
        m_adv, d_adv = evaluar_clasificador(
            modelo, tokenizer, adversarial,
            max_length=args.max_length, campo_desc=campo,
        )
        _imprimir("ADVERSARIAL", etiqueta, m_adv)
        a_adv = _analizar_y_guardar(
            d_adv, catalogo, args.dir_salida, f"adv_{etiqueta}", args.base)
        _imprimir_errores(a_adv)
        _guardar_detalles(d_adv, args.dir_salida, f"detalles_adv_{etiqueta}")

        resultados["variantes"][etiqueta] = {
            "test": _m_dict(metricas),
            "test_excl_granularidad": _m_dict_excl(detalles, catalogo),
            "test_excl_enfoque": _m_dict_excl_enfoque(detalles, catalogo),
            "adversarial": _m_dict(m_adv),
            "analisis_test": _analisis_resumen(analisis),
            "analisis_adv": _analisis_resumen(a_adv),
        }

    (args.dir_salida / f"metricas_{args.base}.json").write_text(
        json.dumps(resultados, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n[OK] Métricas en {args.dir_salida / f'metricas_{args.base}.json'}",
          flush=True)


def _m_dict(m) -> dict:
    return {"n": m.n, "accuracy": m.accuracy, "f1": m.f1, "mcc": m.mcc,
            "precision": m.precision, "recall": m.recall,
            "tp": m.tp, "fp": m.fp, "tn": m.tn, "fn": m.fn}


def _m_dict_excl(detalles, catalogo) -> dict:
    filtrados = filtrar_granularidad_ambigua(detalles, catalogo)
    return calcular_metricas_sobre(filtrados)


def _m_dict_excl_enfoque(detalles, catalogo) -> dict:
    """Métrica diagnóstica excluyendo pares de granularidad de **enfoque**
    (vía quirúrgica / abordaje / subtipo-general). No sustituye a la global."""
    filtrados = [d for d in detalles if not es_granularidad_de_enfoque(d, catalogo)]
    return calcular_metricas_sobre(filtrados)


def _guardar_detalles(detalles, dir_salida, nombre) -> None:
    """Guarda los detalles completos (con predicción) para reproducir la
    métrica diagnóstica sin re-entrenar."""
    ruta = dir_salida / f"{nombre}.jsonl"
    with ruta.open("w", encoding="utf-8") as f:
        for d in detalles:
            f.write(json.dumps(d, ensure_ascii=False, default=str) + "\n")


def _analisis_resumen(a) -> dict:
    return {"fp": a["fp"], "fn": a["fn"],
            "n_granularidad_ambigua": a["n_granularidad_ambigua"]}


def _imprimir(conjunto: str, variante: str, m) -> None:
    print(f"  {conjunto} [{variante}] (n={m.n}): accuracy={m.accuracy:.4f} "
          f"F1(no-coinciden)={m.f1:.4f} MCC={m.mcc:.4f} "
          f"precision={m.precision:.4f} recall={m.recall:.4f}", flush=True)
    print(f"    matriz: TP(no-coinciden)={m.tp} FP={m.fp} "
          f"TN(coinciden)={m.tn} FN={m.fn}", flush=True)


def _imprimir_granularidad(detalles, catalogo, m_global) -> None:
    filtrados = filtrar_granularidad_ambigua(detalles, catalogo)
    m_excl = calcular_metricas_sobre(filtrados)
    n_amb = len(detalles) - len(filtrados)
    print(f"    [global] accuracy={m_global.accuracy:.4f} F1={m_global.f1:.4f} "
          f"FN={m_global.fn}  ({n_amb} pares de granularidad ambigua excluidos "
          f"en la métrica siguiente)", flush=True)
    print(f"    [excl. granularidad] n={m_excl['n']} accuracy={m_excl['accuracy']:.4f} "
          f"F1={m_excl['f1']:.4f} FN={m_excl['fn']}", flush=True)


def _imprimir_enfoque(detalles, catalogo) -> None:
    """Métrica diagnóstica: excluyendo granularidad de enfoque (vía/abordaje).
    Separada claramente de la global — no la sustituye."""
    filtrados = [d for d in detalles if not es_granularidad_de_enfoque(d, catalogo)]
    m = calcular_metricas_sobre(filtrados)
    n_excl = len(detalles) - len(filtrados)
    print(f"    [excl. granularidad de ENFOQUE] n={m['n']} "
          f"accuracy={m['accuracy']:.4f} F1={m['f1']:.4f} FN={m['fn']}  "
          f"({n_excl} pares de enfoque excluidos — métrica DIAGNÓSTICA, no "
          f"desempeño real)", flush=True)


def _analizar_y_guardar(detalles, catalogo, dir_salida, tag, base) -> dict:
    analisis = analizar_errores(detalles, catalogo, n_ejemplos=3)
    (dir_salida / f"analisis_errores_{base}_{tag}.json").write_text(
        json.dumps(analisis, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8")
    return analisis


def _imprimir_errores(analisis) -> None:
    print(f"  Errores: FP={analisis['n_fp']} FN={analisis['n_fn']} "
          f"(granularidad_ambigua={analisis['n_granularidad_ambigua']})", flush=True)
    if analisis["fn"]:
        print("  FN por categoría:", flush=True)
        for cat, n in sorted(analisis["fn"].items(), key=lambda x: -x[1]):
            print(f"    [{cat}] {n}", flush=True)
            for d in analisis["ejemplos_fn"].get(cat, []):
                print(f"      q='{d['texto_clinico'][:60]}' | cups="
                      f"'{d['descripcion_cups'][:38]}' | cod_desc="
                      f"{d.get('codigo_positivo','?')} cod_cups={d['codigo_cups']}",
                      flush=True)
    if analisis["fp"]:
        print("  FP por categoría:", flush=True)
        for cat, n in sorted(analisis["fp"].items(), key=lambda x: -x[1]):
            print(f"    [{cat}] {n}", flush=True)
            for d in analisis["ejemplos_fp"].get(cat, []):
                print(f"      q='{d['texto_clinico'][:60]}' | cups="
                      f"'{d['descripcion_cups'][:38]}' | cod={d['codigo_cups']}",
                      flush=True)


if __name__ == "__main__":
    main()
