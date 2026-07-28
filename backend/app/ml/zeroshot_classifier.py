"""Clasificador Zero-Shot de inconsistencias semánticas clínicas (Capa 2).

Usa RoBERTa biomédico-clínico español (familia MarIA / PlanTL) vía
sentence-transformers, sin fine-tuning supervisado.

Nota: PlanTL-GOB-ES/roberta-base-bne ya no publica pesos en el Hub.
Se usa la ruta local de roberta-base-biomedical-clinical-es.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from app.config import settings

logger = logging.getLogger(__name__)

VERSION_CLASIFICADOR = "zeroshot-roberta-biomedical-v1"

HIPOTESIS = {
    "DIAGNOSTICO_NO_RELACIONADO": (
        "El diagnostico medico no tiene relacion clinica con el procedimiento facturado"
    ),
    "CODIGO_NO_COINCIDE": (
        "El codigo del procedimiento facturado es diferente al codigo del "
        "procedimiento realizado en la historia clinica"
    ),
}


class ZeroShotSemanticClassifier:
    """
    Zero-Shot Classification por similitud de embeddings con hipotesis NLI.

    Flujo:
    1. Si cups_hc != cups_facturado → CODIGO_NO_COINCIDE (regla exacta).
    2. Si no, compara embeddings del par diagnostico-procedimiento vs hipotesis.
    3. Asigna semaforo ROJO / AMARILLO / VERDE segun confianza.
    """

    def __init__(
        self,
        ruta_modelo: Path | str | None = None,
        *,
        umbral_alta: float = 0.65,
        umbral_media: float = 0.50,
        umbral_minima: float = 0.40,
    ) -> None:
        self._ruta = Path(ruta_modelo or settings.dl_roberta_path)
        self.umbral_alta = umbral_alta
        self.umbral_media = umbral_media
        self.umbral_minima = umbral_minima
        self.hipotesis = dict(HIPOTESIS)
        self._modelo = None
        self._error_carga: str | None = None
        self._emb_hipotesis: dict[str, Any] | None = None

    @property
    def disponible(self) -> bool:
        if not self._ruta.exists():
            return False
        return (
            (self._ruta / "model.safetensors").exists()
            or (self._ruta / "pytorch_model.bin").exists()
        )

    @property
    def version(self) -> str:
        return VERSION_CLASIFICADOR

    def _construir_sentence_transformer(self):
        """Envuelve un checkpoint Transformers (no ST nativo) con mean pooling."""
        from sentence_transformers import SentenceTransformer, models

        transformer = models.Transformer(str(self._ruta), max_seq_length=256)
        dim = (
            transformer.get_embedding_dimension()
            if hasattr(transformer, "get_embedding_dimension")
            else transformer.get_word_embedding_dimension()
        )
        pooling = models.Pooling(dim, pooling_mode="mean")
        return SentenceTransformer(modules=[transformer, pooling])

    def _cargar(self) -> None:
        if self._modelo is not None:
            return
        if not self.disponible:
            raise FileNotFoundError(
                f"Modelo Zero-Shot no encontrado en {self._ruta}. "
                "Ejecuta: uv run python -m app.ml.scripts.descargar_modelo "
                "--modelo roberta-biomedical"
            )
        try:
            logger.info("Cargando Zero-Shot SentenceTransformer desde %s", self._ruta)
            self._modelo = self._construir_sentence_transformer()
            # Cache de embeddings de hipotesis (una sola vez)
            self._emb_hipotesis = {
                clase: self._modelo.encode(texto, convert_to_tensor=True)
                for clase, texto in self.hipotesis.items()
            }
            logger.info("Zero-Shot listo (hipotesis cacheadas)")
        except Exception as exc:  # noqa: BLE001
            self._error_carga = str(exc)
            logger.exception("Error cargando clasificador Zero-Shot")
            raise

    @staticmethod
    def _normalizar_cups(valor: str | None) -> str:
        return (valor or "").strip().upper()

    def _semaforo(self, confianza: float, clase: str) -> str:
        if clase == "CONSISTENTE":
            return "VERDE"
        if confianza >= self.umbral_alta:
            return "ROJO"
        if confianza >= self.umbral_media:
            return "AMARILLO"
        return "VERDE"

    def _clasificar_por_cups(
        self,
        cups_hc: str | None,
        cups_facturado: str | None,
    ) -> dict | None:
        """Override deterministico: CUPS distintos → CODIGO_NO_COINCIDE."""
        a = self._normalizar_cups(cups_hc)
        b = self._normalizar_cups(cups_facturado)
        if not a or not b:
            return None
        if a == b:
            return None
        return {
            "clase": "CODIGO_NO_COINCIDE",
            "confianza": 1.0,
            "scores": {
                "diagnostico": 0.0,
                "codigo": 1.0,
            },
            "semaforo": "ROJO",
            "fuente": "regla_cups",
            "modelo_usado": self.version,
        }

    def classify(
        self,
        diagnostico: str,
        procedimiento: str,
        *,
        cups_hc: str | None = None,
        cups_facturado: str | None = None,
    ) -> dict:
        """
        Clasifica el par diagnostico-procedimiento.

        Returns:
            {clase, confianza, scores, semaforo, fuente, modelo_usado}
        """
        diag = (diagnostico or "").strip()
        proc = (procedimiento or "").strip()
        if not diag or not proc:
            return {
                "clase": "ERROR",
                "confianza": 0.0,
                "scores": {"diagnostico": 0.0, "codigo": 0.0},
                "semaforo": "AMARILLO",
                "fuente": "validacion",
                "mensaje": "Diagnostico y procedimiento son requeridos",
                "modelo_usado": self.version,
            }

        # 1) Regla exacta de CUPS (world-class: no usar DL para igualdad de strings)
        regla = self._clasificar_por_cups(cups_hc, cups_facturado)
        if regla is not None:
            logger.info(
                "CODIGO_NO_COINCIDE por regla cups_hc=%s cups_facturado=%s",
                cups_hc,
                cups_facturado,
            )
            return regla

        try:
            self._cargar()
            assert self._modelo is not None and self._emb_hipotesis is not None

            from sentence_transformers import util

            texto_par = f"{diag} [SEP] {proc}"
            emb_par = self._modelo.encode(texto_par, convert_to_tensor=True)

            score_diag = float(
                util.cos_sim(
                    emb_par, self._emb_hipotesis["DIAGNOSTICO_NO_RELACIONADO"]
                ).item()
            )
            score_codigo = float(
                util.cos_sim(emb_par, self._emb_hipotesis["CODIGO_NO_COINCIDE"]).item()
            )

            if score_codigo > self.umbral_minima and score_codigo > score_diag:
                clase = "CODIGO_NO_COINCIDE"
                confianza = score_codigo
            elif score_diag > self.umbral_minima and score_diag > score_codigo:
                clase = "DIAGNOSTICO_NO_RELACIONADO"
                confianza = score_diag
            else:
                clase = "CONSISTENTE"
                confianza = float(max(0.0, min(1.0, 1.0 - max(score_diag, score_codigo))))

            resultado = {
                "clase": clase,
                "confianza": round(confianza, 4),
                "scores": {
                    "diagnostico": round(score_diag, 4),
                    "codigo": round(score_codigo, 4),
                },
                "semaforo": self._semaforo(confianza, clase),
                "fuente": "zeroshot_nli",
                "modelo_usado": self.version,
            }
            logger.debug("Zero-Shot classify → %s", resultado)
            return resultado
        except Exception as exc:  # noqa: BLE001
            logger.exception("Fallo en classify Zero-Shot")
            return {
                "clase": "ERROR",
                "confianza": 0.0,
                "scores": {"diagnostico": 0.0, "codigo": 0.0},
                "semaforo": "AMARILLO",
                "fuente": "error",
                "mensaje": str(exc),
                "modelo_usado": self.version,
            }

    def classify_batch(self, pares: list[dict]) -> list[dict]:
        """Clasifica una lista de pares {diagnostico, procedimiento, cups_*?}."""
        resultados: list[dict] = []
        for par in pares:
            resultados.append(
                self.classify(
                    par.get("diagnostico", ""),
                    par.get("procedimiento", ""),
                    cups_hc=par.get("cups_hc"),
                    cups_facturado=par.get("cups_facturado"),
                )
            )
        return resultados


_classifier_instance: ZeroShotSemanticClassifier | None = None


def get_classifier(
    ruta_modelo: Path | str | None = None,
) -> ZeroShotSemanticClassifier:
    """Singleton del clasificador Zero-Shot (carga el modelo una sola vez)."""
    global _classifier_instance
    if _classifier_instance is None:
        _classifier_instance = ZeroShotSemanticClassifier(ruta_modelo=ruta_modelo)
    return _classifier_instance


# --- Tests manuales (referencia; pytest vive en tests/) ---
# if __name__ == "__main__":
#     c = get_classifier()
#     print(c.classify("Infarto agudo del miocardio", "Angioplastia coronaria"))
#     print(c.classify("Lumbago", "Ecografia obstetrica"))
#     print(c.classify("Diabetes", "Glicemia", cups_hc="903841", cups_facturado="890701"))
