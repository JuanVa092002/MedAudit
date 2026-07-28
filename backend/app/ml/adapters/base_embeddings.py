"""Base reutilizable: embeddings HF (AutoModel) + similitud coseno HC vs prefactura."""

from __future__ import annotations

from pathlib import Path

import torch
import torch.nn.functional as F
from transformers import AutoModel, AutoTokenizer

from app.services.rules import construir_alertas_desde_registro

UMBRAL_BAJA_SIMILITUD = 0.55
UMBRAL_MEDIA_SIMILITUD = 0.70


def mean_pooling(model_output, attention_mask: torch.Tensor) -> torch.Tensor:
    token_embeddings = model_output[0]
    mask = attention_mask.unsqueeze(-1).expand(token_embeddings.size()).float()
    summed = torch.sum(token_embeddings * mask, dim=1)
    counts = torch.clamp(mask.sum(dim=1), min=1e-9)
    return summed / counts


class ModeloDlEmbeddingsHf:
    """
    Adapter genérico para modelos Transformers (BERT/RoBERTa/DistilBERT).

    Subclases definen: nombre, version, ruta, repo_id, descripcion_corta.
    """

    nombre: str = "embeddings-hf"
    version: str = "embeddings-hf-v1"
    repo_id: str = ""
    descripcion_corta: str = ""

    def __init__(self, ruta_modelo: Path) -> None:
        self._ruta = Path(ruta_modelo)
        self._tokenizer = None
        self._modelo = None
        self._error_carga: str | None = None

    @property
    def disponible(self) -> bool:
        if not self._ruta.exists():
            return False
        return (
            (self._ruta / "model.safetensors").exists()
            or (self._ruta / "pytorch_model.bin").exists()
        )

    @property
    def descripcion(self) -> str:
        if not self.disponible:
            return (
                f"Modelo no encontrado en disco ({self.repo_id}). "
                "Ejecuta: uv run python -m app.ml.scripts.descargar_modelo --todos"
            )
        if self._error_carga:
            return f"Error al cargar: {self._error_carga}"
        return (
            f"{self.descripcion_corta} Fuente: {self.repo_id}. "
            f"Umbral similitud={UMBRAL_BAJA_SIMILITUD}."
        )

    def _cargar(self) -> None:
        if self._modelo is not None and self._tokenizer is not None:
            return
        if not self.disponible:
            raise FileNotFoundError(
                f"Modelo {self.nombre} no encontrado en {self._ruta}. "
                "Ejecuta: uv run python -m app.ml.scripts.descargar_modelo --todos"
            )
        try:
            self._tokenizer = AutoTokenizer.from_pretrained(str(self._ruta))
            self._modelo = AutoModel.from_pretrained(str(self._ruta))
            self._modelo.eval()
        except Exception as exc:  # noqa: BLE001
            self._error_carga = str(exc)
            raise

    def _texto_hc(self, registro: dict) -> str:
        partes = [
            registro.get("descripcion") or "",
            registro.get("descripcion_diagnostico_atencion") or "",
            registro.get("codigo_cups") or "",
        ]
        return " | ".join(p.strip() for p in partes if p and str(p).strip())

    def _texto_prefactura(self, registro: dict) -> str:
        partes = [
            registro.get("descripcion_servicio_facturado") or "",
            registro.get("codigo_cups_facturado")
            or registro.get("codigo_cups_unificado")
            or "",
        ]
        return " | ".join(p.strip() for p in partes if p and str(p).strip())

    def _embed(self, textos: list[str]) -> torch.Tensor:
        self._cargar()
        assert self._tokenizer is not None and self._modelo is not None
        encoded = self._tokenizer(
            textos,
            padding=True,
            truncation=True,
            max_length=256,
            return_tensors="pt",
        )
        with torch.no_grad():
            output = self._modelo(**encoded)
            embeddings = mean_pooling(output, encoded["attention_mask"])
            embeddings = F.normalize(embeddings, p=2, dim=1)
        return embeddings

    def _similitud(self, texto_a: str, texto_b: str) -> float:
        emb = self._embed([texto_a, texto_b])
        return float(torch.mm(emb[0:1], emb[1:2].T).item())

    def _alerta_semantica(self, *, similitud: float, codigo: str | None) -> dict | None:
        if similitud >= UMBRAL_MEDIA_SIMILITUD:
            return None

        if similitud < UMBRAL_BAJA_SIMILITUD:
            severidad = "ALTA"
            titulo = "Descripcion clinica y facturada no coinciden"
            mensaje = (
                f"{self.nombre} detecto baja similitud semantica ({similitud:.2f}) "
                "entre HC y prefactura. Revisar antes de facturar."
            )
            tipo = "DESCRIPCION_NO_RELACIONADA"
            probabilidad = min(0.98, 0.70 + (UMBRAL_BAJA_SIMILITUD - similitud))
        else:
            severidad = "MEDIA"
            titulo = "Posible discordancia semantica"
            mensaje = (
                f"Similitud moderada ({similitud:.2f}) entre HC y prefactura. "
                "Conviene revision humana preventiva."
            )
            tipo = "DESCRIPCION_DUDOSA"
            probabilidad = 0.75

        return {
            "tipo": tipo,
            "severidad": severidad,
            "titulo": titulo,
            "mensaje": mensaje,
            "probabilidad": round(probabilidad, 3),
            "modelo_usado": self.version,
            "codigo_cups": codigo,
            "similitud": round(similitud, 4),
        }

    def predecir(self, registro: dict) -> dict:
        alertas = construir_alertas_desde_registro(registro, modelo_usado=self.version)
        for alerta in alertas:
            alerta["modelo_usado"] = self.version

        texto_hc = self._texto_hc(registro)
        texto_pf = self._texto_prefactura(registro)
        codigo = registro.get("codigo_cups_unificado") or registro.get("codigo_cups")

        similitud: float | None = None
        if texto_hc and texto_pf:
            similitud = self._similitud(texto_hc, texto_pf)
            alerta_sem = self._alerta_semantica(similitud=similitud, codigo=codigo)
            if alerta_sem:
                alertas.append(alerta_sem)

        resultado = "CON_INCONSISTENCIAS" if alertas else "SIN_INCONSISTENCIAS"
        etiqueta = self.nombre
        if alertas:
            resumen = f"Analisis DL ({etiqueta}): {len(alertas)} alerta(s)"
            if similitud is not None:
                resumen += f". Similitud HC-prefactura={similitud:.2f}"
        else:
            resumen = f"Analisis DL ({etiqueta}): sin inconsistencias"
            if similitud is not None:
                resumen += f" (similitud={similitud:.2f})"

        if alertas:
            score = max(float(a.get("probabilidad", 0.8)) for a in alertas)
        elif similitud is not None:
            score = float(max(0.0, min(1.0, 1.0 - similitud)))
        else:
            score = 0.05

        return {
            "resultado": resultado,
            "resumen": resumen,
            "alertas": alertas,
            "modelo_usado": self.version,
            "similitud_semantica": round(similitud, 4) if similitud is not None else None,
            "score_inconsistencia": round(score, 4),
        }

    def score_inconsistencia(self, registro: dict, prediccion: dict | None = None) -> float:
        pred = prediccion or self.predecir(registro)
        return float(pred.get("score_inconsistencia", 0.0))
