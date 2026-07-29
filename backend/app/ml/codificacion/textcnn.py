"""TextCNN para clasificación de codificación clínica.

CNN de texto (Kim 2014) sobre embeddings subword de BETO pre-entrenado
(transfer learning): convoluciones 1D con kernel 3/4/5, max-pooling global
y cabeza lineal multiclase. Modelo educativo de referencia para el capstone
y punto de comparación contra el transformer fine-tuned.
"""

from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass
from pathlib import Path

import torch
from torch import nn
from torch.utils.data import DataLoader, Dataset
from transformers import AutoModel, AutoTokenizer

from app.ml.codificacion.dataset import DatosCodificacion, particionar
from app.ml.metrics.clasificacion import calcular_metricas_multiclase

RUTA_BETO = Path(__file__).resolve().parents[1] / "models" / "bert_base_spanish_wwm_uncased"
MAX_LEN = 32
NUM_FILTROS = 100
KERNELS = (3, 4, 5)
DROPOUT = 0.5
EPOCHS = 25
PACIENTES = 4
BATCH = 32
LR = 1e-3


def cargar_beto_embeddings(directorio_beto: Path = RUTA_BETO) -> tuple[nn.Embedding, AutoTokenizer]:
    """Matriz de embeddings pre-entrenados de BETO (subword) + su tokenizador."""
    if not directorio_beto.exists():
        raise FileNotFoundError(f"BETO no está local en: {directorio_beto}")
    modelo = AutoModel.from_pretrained(str(directorio_beto))
    tokenizador = AutoTokenizer.from_pretrained(str(directorio_beto))
    matriz = modelo.embeddings.word_embeddings.weight.detach()
    embedding = nn.Embedding.from_pretrained(matriz, padding_idx=tokenizador.pad_token_id)
    del modelo
    return embedding, tokenizador


def _ids(tokenizador: AutoTokenizer, texto: str) -> list[int]:
    return tokenizador.encode(texto, add_special_tokens=True)


class TextCNN(nn.Module):
    def __init__(
        self,
        vocab_size: int,
        embed_dim: int,
        num_clases: int,
        *,
        kernels: tuple[int, ...] = KERNELS,
        num_filtros: int = NUM_FILTROS,
        dropout: float = DROPOUT,
        pretrained: nn.Embedding | None = None,
        padding_idx: int = 0,
    ) -> None:
        super().__init__()
        self.embedding = (
            pretrained if pretrained is not None else nn.Embedding(vocab_size, embed_dim, padding_idx=padding_idx)
        )
        embed_dim = self.embedding.embedding_dim
        self.convs = nn.ModuleList(
            nn.Conv1d(embed_dim, num_filtros, k, padding=k // 2) for k in kernels
        )
        self.dropout = nn.Dropout(dropout)
        self.classifier = nn.Linear(num_filtros * len(kernels), num_clases)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        emb = self.embedding(x).transpose(1, 2)  # (B, embed_dim, seq)
        pooled = [torch.relu(conv(emb)).max(dim=2).values for conv in self.convs]
        cat = torch.cat(pooled, dim=1)
        return self.classifier(self.dropout(cat))


@dataclass
class ConfigTextCNN:
    max_len: int = MAX_LEN
    num_filtros: int = NUM_FILTROS
    kernels: tuple[int, ...] = KERNELS
    dropout: float = DROPOUT
    epochs: int = EPOCHS
    batch: int = BATCH
    lr: float = LR
    pacientes: int = PACIENTES
    seed: int = 42
    agrupar_por_texto: bool = False


class _Conjunto(Dataset):
    def __init__(self, textos: list[str], etiquetas: list[int], tokenizador: AutoTokenizer, max_len: int) -> None:
        self.tokenizador = tokenizador
        self.ids = [
            _ids(tokenizador, texto)[:max_len] for texto in textos
        ]
        self.etiquetas = etiquetas
        self.max_len = max_len

    def __len__(self) -> int:
        return len(self.ids)

    def __getitem__(self, i: int) -> tuple[torch.Tensor, torch.Tensor]:
        ids = self.ids[i] + [self.pad_id] * (self.max_len - len(self.ids[i]))
        return torch.tensor(ids, dtype=torch.long), torch.tensor(self.etiquetas[i], dtype=torch.long)

    @property
    def pad_id(self) -> int:
        return self.tokenizador.pad_token_id or 0


def entrenar_textcnn(
    datos: DatosCodificacion,
    *,
    directorio_salida: Path,
    config: ConfigTextCNN | None = None,
    directorio_beto: Path = RUTA_BETO,
    device: str | None = None,
    verbose: bool = True,
) -> dict:
    """Entrena TextCNN sobre BETO y reporta métricas de test. Retorna dict de métricas."""
    config = config or ConfigTextCNN()
    torch.manual_seed(config.seed)
    device = device or ("cuda" if torch.cuda.is_available() else "cpu")

    embedding, tokenizador = cargar_beto_embeddings(directorio_beto)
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

    modelo = TextCNN(
        vocab_size=embedding.num_embeddings,
        embed_dim=embedding.embedding_dim,
        num_clases=len(datos.clases),
        pretrained=embedding,
    ).to(device)
    optim = torch.optim.AdamW(modelo.parameters(), lr=config.lr)
    criterio = nn.CrossEntropyLoss()
    cargas = {
        nombre: DataLoader(conj, batch_size=config.batch, shuffle=(nombre == "train"))
        for nombre, conj in conjuntos.items()
    }

    mejor_f1, mejores_estado, paciencia, history = -1.0, None, 0, []
    t0 = time.perf_counter()
    for epoca in range(1, config.epochs + 1):
        modelo.train()
        for x, y in cargas["train"]:
            x, y = x.to(device), y.to(device)
            optim.zero_grad()
            loss = criterio(modelo(x), y)
            loss.backward()
            optim.step()

        modelo.eval()
        with torch.no_grad():
            yv, yp = [], []
            for x, y in cargas["val"]:
                x = x.to(device)
                yp.extend(torch.softmax(modelo(x), dim=1).argmax(1).tolist())
                yv.extend(y.tolist())
        m = calcular_metricas_multiclase(yv, yp)
        history.append({"epoca": epoca, "f1_val": m["f1_macro"]})
        if verbose:
            print(f"  epoca {epoca:2d} | f1_val={m['f1_macro']:.4f} | loss={loss.item():.4f}")
        if m["f1_macro"] >= mejor_f1:
            mejor_f1, paciencia = m["f1_macro"], 0
            mejores_estado = {k: v.clone() for k, v in modelo.state_dict().items()}
        else:
            paciencia += 1
            if paciencia >= config.pacientes:
                break

    modelo.load_state_dict(mejores_estado)
    modelo.eval()
    yt, yp = [], []
    with torch.no_grad():
        for x, y in cargas["test"]:
            x = x.to(device)
            yp.extend(torch.softmax(modelo(x), dim=1).argmax(1).tolist())
            yt.extend(y.tolist())
    metricas = calcular_metricas_multiclase(yt, yp)
    metricas["segundos_entrenamiento"] = round(time.perf_counter() - t0, 2)
    metricas["epocas"] = len(history)

    directorio_salida.mkdir(parents=True, exist_ok=True)
    torch.save(modelo.state_dict(), directorio_salida / "textcnn.pt")
    tokenizador.save_pretrained(directorio_salida)
    (directorio_salida / "config_entrenamiento.json").write_text(
        json.dumps(
            {
                **asdict(config),
                "kernels": list(config.kernels),
                "clases": datos.clases,
                "mapa_clases": datos.mapa_clases,
                "embedding_origen": str(directorio_beto),
                "tarea": datos.tarea,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    return metricas


def cargar_textcnn(directorio: Path, device: str | None = None) -> tuple[TextCNN, AutoTokenizer, dict]:
    device = device or ("cuda" if torch.cuda.is_available() else "cpu")
    cfg = json.loads((directorio / "config_entrenamiento.json").read_text(encoding="utf-8"))
    tokenizador = AutoTokenizer.from_pretrained(str(directorio))
    modelo = TextCNN(
        vocab_size=tokenizador.vocab_size,
        embed_dim=768,
        num_clases=len(cfg["clases"]),
        kernels=tuple(cfg["kernels"]),
        num_filtros=cfg["num_filtros"],
        dropout=cfg["dropout"],
    )
    modelo.load_state_dict(torch.load(directorio / "textcnn.pt", map_location=device, weights_only=True))
    modelo.to(device).eval()
    return modelo, tokenizador, cfg


@torch.no_grad()
def predecir_textcnn(modelo: TextCNN, tokenizador: AutoTokenizer, texto: str, cfg: dict, device: str | None = None) -> dict:
    device = device or ("cuda" if torch.cuda.is_available() else "cpu")
    ids = _ids(tokenizador, texto)[: cfg["max_len"]]
    ids = ids + [tokenizador.pad_token_id or 0] * (cfg["max_len"] - len(ids))
    x = torch.tensor([ids], dtype=torch.long, device=device)
    probs = torch.softmax(modelo(x), dim=1)[0]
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
