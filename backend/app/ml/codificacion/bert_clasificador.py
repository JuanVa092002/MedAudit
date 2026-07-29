"""Fine-tuning de BETO (transformer) como comparador SOTA de la TextCNN.

Ambos modelos comparten exactamente las mismas particiones y métricas;
esta comparación demuestra la relación costo/beneficio de una CNN ligera
con transfer learning frente a un transformer completo para el capstone.
"""

from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass
from pathlib import Path

import torch
from torch.utils.data import DataLoader, Dataset
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from app.ml.codificacion.dataset import DatosCodificacion, particionar
from app.ml.codificacion.textcnn import RUTA_BETO
from app.ml.metrics.clasificacion import calcular_metricas_multiclase

MAX_LEN = 32
EPOCHS = 6
PACIENTES = 2
BATCH = 16
LR = 2e-5


@dataclass
class ConfigBert:
    max_len: int = MAX_LEN
    epochs: int = EPOCHS
    batch: int = BATCH
    lr: float = LR
    pacientes: int = PACIENTES
    seed: int = 42
    agrupar_por_texto: bool = False


class _Conjunto(Dataset):
    def __init__(self, textos: list[str], etiquetas: list[int], tokenizador: AutoTokenizer, max_len: int) -> None:
        self.textos = textos
        self.etiquetas = etiquetas
        self.tokenizador = tokenizador
        self.max_len = max_len

    def __len__(self) -> int:
        return len(self.textos)

    def __getitem__(self, i: int) -> dict[str, torch.Tensor]:
        enc = self.tokenizador(
            self.textos[i],
            padding="max_length",
            truncation=True,
            max_length=self.max_len,
            return_tensors="pt",
        )
        return {
            "input_ids": enc["input_ids"].squeeze(0),
            "attention_mask": enc["attention_mask"].squeeze(0),
            "labels": torch.tensor(self.etiquetas[i], dtype=torch.long),
        }


def _evaluar(modelo: torch.nn.Module, cargas: dict[str, DataLoader], device: str) -> float:
    modelo.eval()
    yv, yp = [], []
    with torch.no_grad():
        for x in cargas["val"]:
            yp.extend(modelo(input_ids=x["input_ids"].to(device), attention_mask=x["attention_mask"].to(device)).logits.argmax(1).tolist())
            yv.extend(x["labels"].tolist())
    return calcular_metricas_multiclase(yv, yp)["f1_macro"]


def entrenar_bert(
    datos: DatosCodificacion,
    *,
    directorio_salida: Path,
    config: ConfigBert | None = None,
    directorio_beto: Path = RUTA_BETO,
    device: str | None = None,
    verbose: bool = True,
) -> dict:
    config = config or ConfigBert()
    torch.manual_seed(config.seed)
    device = device or ("cuda" if torch.cuda.is_available() else "cpu")

    if not directorio_beto.exists():
        raise FileNotFoundError(f"BETO no está local en: {directorio_beto}")
    tokenizador = AutoTokenizer.from_pretrained(str(directorio_beto))
    modelo = AutoModelForSequenceClassification.from_pretrained(
        str(directorio_beto), num_labels=len(datos.clases)
    ).to(device)

    indice = particionar(datos, seed=config.seed, agrupar_por_texto=config.agrupar_por_texto)
    conjuntos = {}
    for nombre in ("train", "val", "test"):
        idx = indice[nombre]
        conjuntos[nombre] = _Conjunto(
            [datos.textos[i] for i in idx],
            [datos.mapa_clases[datos.etiquetas[i]] for i in idx],
            tokenizador,
            config.max_len,
        )
    cargas = {
        nombre: DataLoader(conj, batch_size=config.batch, shuffle=(nombre == "train"))
        for nombre, conj in conjuntos.items()
    }

    optim = torch.optim.AdamW(modelo.parameters(), lr=config.lr)
    mejor_f1, mejores_estado, paciencia, history = -1.0, None, 0, []
    t0 = time.perf_counter()
    for epoca in range(1, config.epochs + 1):
        modelo.train()
        for x in cargas["train"]:
            optim.zero_grad()
            out = modelo(
                input_ids=x["input_ids"].to(device),
                attention_mask=x["attention_mask"].to(device),
                labels=x["labels"].to(device),
            )
            out.loss.backward()
            optim.step()
        f1 = _evaluar(modelo, cargas, device)
        history.append({"epoca": epoca, "f1_val": f1})
        if verbose:
            print(f"  epoca {epoca:2d} | f1_val={f1:.4f}")
        if f1 >= mejor_f1:
            mejor_f1, paciencia = f1, 0
            mejores_estado = {k: v.clone() for k, v in modelo.state_dict().items()}
        else:
            paciencia += 1
            if paciencia >= config.pacientes:
                break

    modelo.load_state_dict(mejores_estado)
    modelo.eval()
    yt, yp = [], []
    with torch.no_grad():
        for x in cargas["test"]:
            yp.extend(modelo(input_ids=x["input_ids"].to(device), attention_mask=x["attention_mask"].to(device)).logits.argmax(1).tolist())
            yt.extend(x["labels"].tolist())
    metricas = calcular_metricas_multiclase(yt, yp)
    metricas["segundos_entrenamiento"] = round(time.perf_counter() - t0, 2)
    metricas["epocas"] = len(history)

    directorio_salida.mkdir(parents=True, exist_ok=True)
    modelo.save_pretrained(directorio_salida)
    tokenizador.save_pretrained(directorio_salida)
    (directorio_salida / "config_entrenamiento.json").write_text(
        json.dumps(
            {
                **asdict(config),
                "clases": datos.clases,
                "mapa_clases": datos.mapa_clases,
                "base_pretrained": str(directorio_beto),
                "tarea": datos.tarea,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    return metricas


def cargar_bert(
    directorio: Path, device: str | None = None
) -> tuple[torch.nn.Module, AutoTokenizer, dict]:
    """Carga BETO fine-tuned + tokenizador + config (cacheable por el servicio)."""
    device = device or ("cuda" if torch.cuda.is_available() else "cpu")
    cfg = json.loads((directorio / "config_entrenamiento.json").read_text(encoding="utf-8"))
    modelo = AutoModelForSequenceClassification.from_pretrained(str(directorio)).to(device).eval()
    tokenizador = AutoTokenizer.from_pretrained(str(directorio))
    return modelo, tokenizador, cfg


@torch.no_grad()
def predecir_con_bert(
    modelo: torch.nn.Module,
    tokenizador: AutoTokenizer,
    cfg: dict,
    texto: str,
    device: str | None = None,
) -> dict:
    device = device or ("cuda" if torch.cuda.is_available() else "cpu")
    enc = tokenizador(
        texto, padding="max_length", truncation=True, max_length=cfg["max_len"], return_tensors="pt"
    ).to(device)
    probs = torch.softmax(modelo(**enc).logits, dim=1)[0]
    top = int(probs.argmax())
    clases = list(cfg["clases"])
    return {
        "clase_predicha": clases[top],
        "confianza": round(float(probs[top]), 4),
        "top_k": [
            {"clase": clases[i], "probabilidad": round(float(probs[i]), 4)}
            for i in torch.topk(probs, k=min(5, len(clases))).indices.tolist()
        ],
    }


def predecir_bert(directorio: Path, texto: str, device: str | None = None) -> dict:
    modelo, tokenizador, cfg = cargar_bert(directorio, device=device)
    return predecir_con_bert(modelo, tokenizador, cfg, texto, device=device)
