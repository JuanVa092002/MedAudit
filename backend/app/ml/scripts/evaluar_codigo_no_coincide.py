"""Prototipo: deteccion DL de CODIGO_NO_COINCIDE por prediccion-y-comparacion.

Idea: el modelo fine-tuned de codificacion (BETO / TextCNN, tarea codigo_cups)
re-deriva el codigo CUPS esperado a partir del texto clinico de la historia
clinica (columna ``descripcion``) y lo compara contra el codigo facturado
(``codigo_cups_facturado``). Si el modelo esta seguro de otro codigo y el
facturado ni siquiera esta en el top-k, se emite CODIGO_NO_COINCIDE.

El dataset real tiene 0 discrepancias verdaderas (la regla de strings nunca
dispara), asi que la evaluacion inyecta discrepancias sinteticas:

  A. limpio            → texto original + codigo correcto   (esperado: 0 alertas)
  B. codigo corrupto   → texto original + codigo facturado cambiado (esperado: alerta)
  C. texto perturbado  → texto con typos + codigo correcto  (robustez DL)
  D. ambos             → texto con typos + codigo corrupto  (deteccion bajo ruido)

Uso:
  uv run python -m app.ml.scripts.evaluar_codigo_no_coincide
  uv run python -m app.ml.scripts.evaluar_codigo_no_coincide --modelo bert --fraccion 0.3
  uv run python -m app.ml.scripts.evaluar_codigo_no_coincide --umbral 0.6 --topk 1
"""

from __future__ import annotations

import argparse
import csv
import random
import sys
import time
from pathlib import Path

import torch

from app.ml.codificacion.bert_clasificador import cargar_bert
from app.ml.codificacion.dataset import RUTA_CSV_DEFAULT
from app.ml.codificacion.textcnn import TextCNN, cargar_textcnn

DIR_ARTEFACTOS = Path(__file__).resolve().parents[1] / "models" / "codificacion" / "codigo_cups"

CONSISTENTE = "CONSISTENTE"
CODIGO_NO_COINCIDE = "CODIGO_NO_COINCIDE"
REQUIERE_REVISION = "REQUIERE_REVISION"


def cargar_filas_evaluables(ruta_csv: Path) -> list[dict]:
    """Filas con texto clinico (HC) y codigo facturado: el universo del check."""
    filas: list[dict] = []
    with ruta_csv.open(encoding="utf-8-sig", newline="") as f:
        for fila in csv.DictReader(f):
            texto = (fila.get("descripcion") or "").strip()
            facturado = (fila.get("codigo_cups_facturado") or "").strip()
            if texto and facturado:
                filas.append({"texto": texto, "codigo_facturado": facturado})
    return filas


def perturbar_texto(texto: str, rng: random.Random, prob_palabra: float = 0.35) -> str:
    """Typos deterministas: swap de caracteres adyacentes, borrado o duplicado."""
    palabras = texto.split()
    salida: list[str] = []
    for palabra in palabras:
        if len(palabra) >= 4 and rng.random() < prob_palabra:
            i = rng.randint(1, len(palabra) - 2)
            tipo = rng.random()
            if tipo < 0.4:
                letras = list(palabra)
                letras[i], letras[i + 1] = letras[i + 1], letras[i]
                palabra = "".join(letras)
            elif tipo < 0.7:
                palabra = palabra[:i] + palabra[i + 1 :]
            else:
                palabra = palabra[:i] + palabra[i] + palabra[i:]
        salida.append(palabra)
    return " ".join(salida)


def decidir(prediccion: dict, codigo_facturado: str, *, umbral: float, topk: int) -> str:
    """Regla de decision del detector.

    - El top-1 coincide con el facturado → CONSISTENTE.
    - El modelo esta seguro de su prediccion y el codigo facturado no esta
      entre los top-k candidatos → CODIGO_NO_COINCIDE.
    - Cualquier otro desacuerdo → REQUIERE_REVISION (zona gris para humano).
    """
    if prediccion["clase_predicha"] == codigo_facturado:
        return CONSISTENTE
    candidatos = [e["clase"] for e in prediccion["top_k"][:topk]]
    if prediccion["confianza"] >= umbral and codigo_facturado not in candidatos:
        return CODIGO_NO_COINCIDE
    return REQUIERE_REVISION


class PredictorLote:
    """Inferencia por lotes sobre los artefactos de codificacion codigo_cups."""

    def __init__(self, modelo: str, device: str | None = None) -> None:
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.nombre_modelo = modelo
        if modelo == "bert":
            self._modelo, self._tokenizador, self.cfg = cargar_bert(DIR_ARTEFACTOS / "bert", device=self.device)
        elif modelo == "textcnn":
            self._modelo, self._tokenizador, self.cfg = cargar_textcnn(DIR_ARTEFACTOS / "textcnn", device=self.device)
        else:
            raise ValueError(f"Modelo desconocido: {modelo}")
        self.clases: list[str] = list(self.cfg["clases"])

    @torch.no_grad()
    def predecir(self, textos: list[str], batch: int = 32) -> list[dict]:
        resultados: list[dict] = []
        for inicio in range(0, len(textos), batch):
            lote = textos[inicio : inicio + batch]
            if self.nombre_modelo == "bert":
                enc = self._tokenizador(
                    lote,
                    padding="max_length",
                    truncation=True,
                    max_length=self.cfg["max_len"],
                    return_tensors="pt",
                ).to(self.device)
                probs = torch.softmax(self._modelo(**enc).logits, dim=1)
            else:
                assert isinstance(self._modelo, TextCNN)
                pad = self._tokenizador.pad_token_id or 0
                filas_ids = []
                for texto in lote:
                    ids = self._tokenizador.encode(texto, add_special_tokens=True)[: self.cfg["max_len"]]
                    ids = ids + [pad] * (self.cfg["max_len"] - len(ids))
                    filas_ids.append(ids)
                x = torch.tensor(filas_ids, dtype=torch.long, device=self.device)
                probs = torch.softmax(self._modelo(x), dim=1)

            k = min(5, len(self.clases))
            for fila_probs in probs:
                top = int(fila_probs.argmax())
                idx_topk = torch.topk(fila_probs, k=k).indices.tolist()
                resultados.append(
                    {
                        "clase_predicha": self.clases[top],
                        "confianza": round(float(fila_probs[top]), 4),
                        "top_k": [
                            {"clase": self.clases[i], "probabilidad": round(float(fila_probs[i]), 4)}
                            for i in idx_topk
                        ],
                    }
                )
        return resultados


def evaluar_escenario(
    predictor: PredictorLote,
    filas: list[dict],
    *,
    umbral: float,
    topk: int,
    textos: list[str] | None = None,
    codigos: list[str] | None = None,
) -> dict:
    textos = textos or [f["texto"] for f in filas]
    codigos = codigos or [f["codigo_facturado"] for f in filas]
    t0 = time.perf_counter()
    predicciones = predictor.predecir(textos)
    segundos = time.perf_counter() - t0

    conteo = {CONSISTENTE: 0, CODIGO_NO_COINCIDE: 0, REQUIERE_REVISION: 0}
    aciertos_codigo = 0
    decisiones: list[str] = []
    for pred, codigo in zip(predicciones, codigos):
        decision = decidir(pred, codigo, umbral=umbral, topk=topk)
        decisiones.append(decision)
        conteo[decision] += 1
        if pred["clase_predicha"] == codigo:
            aciertos_codigo += 1

    n = len(filas)
    return {
        "n": n,
        "consistente": conteo[CONSISTENTE],
        "codigo_no_coincide": conteo[CODIGO_NO_COINCIDE],
        "requiere_revision": conteo[REQUIERE_REVISION],
        "accuracy_codigo": round(aciertos_codigo / n, 4) if n else None,
        "segundos": round(segundos, 2),
        "filas_por_segundo": round(n / segundos, 1) if segundos else None,
        "_decisiones": decisiones,
    }


def metricas_binarias(y_true: list[int], y_pred: list[int]) -> dict:
    tp = sum(1 for t, p in zip(y_true, y_pred) if t == 1 and p == 1)
    fp = sum(1 for t, p in zip(y_true, y_pred) if t == 0 and p == 1)
    fn = sum(1 for t, p in zip(y_true, y_pred) if t == 1 and p == 0)
    tn = sum(1 for t, p in zip(y_true, y_pred) if t == 0 and p == 0)
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "fpr": round(fp / (fp + tn), 4) if (fp + tn) else 0.0,
    }


def correr_evaluacion(
    modelo: str,
    *,
    fraccion: float,
    semilla: int,
    umbral: float,
    topk: int,
    prob_perturbacion: float,
    limite: int | None,
) -> dict:
    filas = cargar_filas_evaluables(RUTA_CSV_DEFAULT)
    if limite:
        filas = filas[:limite]
    rng = random.Random(semilla)

    predictor = PredictorLote(modelo)

    limpio = evaluar_escenario(predictor, filas, umbral=umbral, topk=topk)
    limpio.pop("_decisiones")

    codigos_corruptos: list[str] = []
    y_true: list[int] = []
    for fila in filas:
        if rng.random() < fraccion:
            opciones = [c for c in predictor.clases if c != fila["codigo_facturado"]]
            codigos_corruptos.append(rng.choice(opciones))
            y_true.append(1)
        else:
            codigos_corruptos.append(fila["codigo_facturado"])
            y_true.append(0)

    corrupto = evaluar_escenario(predictor, filas, umbral=umbral, topk=topk, codigos=codigos_corruptos)
    decisiones_corrupto = corrupto.pop("_decisiones")

    rng_pert = random.Random(semilla + 1)
    textos_perturbados = [perturbar_texto(f["texto"], rng_pert, prob_perturbacion) for f in filas]
    perturbado = evaluar_escenario(predictor, filas, umbral=umbral, topk=topk, textos=textos_perturbados)
    perturbado.pop("_decisiones")
    perturbado_corrupto = evaluar_escenario(
        predictor, filas, umbral=umbral, topk=topk, textos=textos_perturbados, codigos=codigos_corruptos
    )
    perturbado_corrupto.pop("_decisiones")

    y_pred = [1 if d == CODIGO_NO_COINCIDE else 0 for d in decisiones_corrupto]
    binarias = metricas_binarias(y_true, y_pred)

    return {
        "modelo": modelo,
        "artefacto": str(DIR_ARTEFACTOS / modelo),
        "parametros": {
            "umbral": umbral,
            "topk": topk,
            "fraccion_corrupta": fraccion,
            "prob_perturbacion": prob_perturbacion,
            "semilla": semilla,
            "n_filas": len(filas),
        },
        "escenarios": {
            "A_limpio": limpio,
            "B_codigo_corrupto": corrupto,
            "C_texto_perturbado": perturbado,
            "D_perturbado_y_corrupto": perturbado_corrupto,
        },
        "detector_binario_B_vs_limpio": binarias,
    }


def imprimir_reporte(resultado: dict) -> None:
    p = resultado["parametros"]
    print(f"\n=== {resultado['modelo'].upper()} (umbral={p['umbral']} topk={p['topk']} "
          f"fraccion_corrupta={p['fraccion_corrupta']} n={p['n_filas']}) ===")
    for nombre, esc in resultado["escenarios"].items():
        print(
            f"  {nombre:26s} CONSISTENTE={esc['consistente']:5d}  "
            f"CODIGO_NO_COINCIDE={esc['codigo_no_coincide']:5d}  "
            f"REQUIERE_REVISION={esc['requiere_revision']:5d}  "
            f"acc_codigo={esc['accuracy_codigo']}  "
            f"({esc['filas_por_segundo']} filas/s)"
        )
    b = resultado["detector_binario_B_vs_limpio"]
    print(
        f"  Detector (escenario B):  precision={b['precision']}  recall={b['recall']}  "
        f"f1={b['f1']}  FPR={b['fpr']}  [TP={b['tp']} FP={b['fp']} FN={b['fn']} TN={b['tn']}]"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Prototipo DL para CODIGO_NO_COINCIDE")
    parser.add_argument("--modelo", choices=["bert", "textcnn", "ambos"], default="ambos")
    parser.add_argument("--fraccion", type=float, default=0.25, help="Fraccion de filas con codigo corrupto")
    parser.add_argument("--semilla", type=int, default=42)
    parser.add_argument("--umbral", type=float, default=0.7, help="Confianza minima para emitir alerta")
    parser.add_argument("--topk", type=int, default=3, help="Top-k que salva de alerta (zona gris)")
    parser.add_argument("--prob-perturbacion", type=float, default=0.35, help="Prob. de typo por palabra")
    parser.add_argument("--limite", type=int, default=0, help="Limita filas (0 = todas)")
    args = parser.parse_args(argv)

    if not (DIR_ARTEFACTOS / "bert" / "config_entrenamiento.json").exists():
        print("Artefactos no entrenados. Corre: uv run python -m app.ml.codificacion.entrenar --tarea codigo_cups")
        return 1

    modelos = ["bert", "textcnn"] if args.modelo == "ambos" else [args.modelo]
    for modelo in modelos:
        resultado = correr_evaluacion(
            modelo,
            fraccion=args.fraccion,
            semilla=args.semilla,
            umbral=args.umbral,
            topk=args.topk,
            prob_perturbacion=args.prob_perturbacion,
            limite=args.limite or None,
        )
        imprimir_reporte(resultado)
    return 0


if __name__ == "__main__":
    sys.exit(main())
