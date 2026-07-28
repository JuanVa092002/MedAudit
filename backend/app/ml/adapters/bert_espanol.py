"""Adapter DL: BERT español de similitud semántica (Hugging Face).

Modelo: https://huggingface.co/hiiamsid/sentence_similarity_spanish_es
Compara textos de historia clínica vs prefactura y emite alertas preventivas.
"""

from __future__ import annotations

from pathlib import Path

from app.config import settings
from app.services.rules import construir_alertas_desde_registro

NOMBRE_MODELO = "sentence-similarity-spanish-es-v1"
UMBRAL_BAJA_SIMILITUD = 0.55
UMBRAL_MEDIA_SIMILITUD = 0.70


class ModeloDlBertEspanol:
    """
    Deep Learning real: embeddings en español + similitud coseno.

    - Si HC y prefactura tienen texto y la similitud es baja → alerta semántica.
    - Complementa (no reemplaza) las reglas estructurales del backend.
    """

    def __init__(self, ruta_modelo: Path | None = None) -> None:
        self._ruta = Path(ruta_modelo or settings.dl_model_path)
        self._modelo = None
        self._error_carga: str | None = None

    @property
    def nombre(self) -> str:
        return "bert-espanol"

    @property
    def disponible(self) -> bool:
        return self._ruta.exists() and (
            (self._ruta / "model.safetensors").exists()
            or (self._ruta / "pytorch_model.bin").exists()
        )

    @property
    def version(self) -> str:
        return NOMBRE_MODELO

    @property
    def descripcion(self) -> str:
        if not self.disponible:
            return (
                "Modelo no encontrado en disco. "
                "Ejecuta: uv run python -m app.ml.scripts.descargar_modelo"
            )
        if self._error_carga:
            return f"Error al cargar: {self._error_carga}"
        return (
            "BERT español (sentence-transformers) para similitud HC vs prefactura. "
            f"Fuente: hiiamsid/sentence_similarity_spanish_es. Umbral={UMBRAL_BAJA_SIMILITUD}."
        )

    def _cargar(self):
        if self._modelo is not None:
            return self._modelo
        if not self.disponible:
            raise FileNotFoundError(
                f"Modelo DL no encontrado en {self._ruta}. "
                "Ejecuta: uv run python -m app.ml.scripts.descargar_modelo"
            )
        try:
            from sentence_transformers import SentenceTransformer

            self._modelo = SentenceTransformer(str(self._ruta))
            return self._modelo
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

    def _similitud(self, texto_a: str, texto_b: str) -> float:
        modelo = self._cargar()
        embeddings = modelo.encode([texto_a, texto_b], convert_to_tensor=True)
        from sentence_transformers import util

        score = util.cos_sim(embeddings[0], embeddings[1]).item()
        return float(score)

    def _alerta_semantica(self, *, similitud: float, codigo: str | None) -> dict | None:
        if similitud >= UMBRAL_MEDIA_SIMILITUD:
            return None

        if similitud < UMBRAL_BAJA_SIMILITUD:
            severidad = "ALTA"
            titulo = "Descripcion clinica y facturada no coinciden"
            mensaje = (
                f"La IA detecto baja similitud semantica ({similitud:.2f}) entre "
                f"historia clinica y prefactura. Revisar antes de facturar."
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
        if alertas:
            resumen = f"Analisis DL (BERT-ES): {len(alertas)} alerta(s)"
            if similitud is not None:
                resumen += f". Similitud HC-prefactura={similitud:.2f}"
        else:
            resumen = "Analisis DL (BERT-ES): sin inconsistencias"
            if similitud is not None:
                resumen += f" (similitud={similitud:.2f})"

        # Score continuo: max(prob alertas, 1 - similitud si hay ambos textos)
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
