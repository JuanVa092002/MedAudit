"""Servicio de predicción de codificación clínica (TextCNN / BERT).

Expone la tarea DL de clasificación texto -> código CUPS/grupo (o capítulo
CIE-10) usando los artefactos entrenados. Carga perezosa y cacheada de los
modelos para no penalizar cada petición.
"""

from __future__ import annotations

from pathlib import Path

from app.ml.codificacion.bert_clasificador import cargar_bert, predecir_con_bert
from app.ml.codificacion.textcnn import cargar_textcnn, predecir_textcnn

DIR_ARTEFACTOS = Path(__file__).resolve().parents[1] / "models" / "codificacion"


class ServicioCodificacion:
    def __init__(self, tarea: str = "grupo_cups", directorio: Path | None = None) -> None:
        self.tarea = tarea
        self.directorio = directorio or DIR_ARTEFACTOS / tarea
        self._cache: dict[str, object] = {}

    @property
    def disponible(self) -> bool:
        return (self.directorio / "bert" / "config_entrenamiento.json").exists() or (
            self.directorio / "textcnn" / "textcnn.pt"
        ).exists()

    def _cargar(self, modelo: str) -> object:
        if modelo not in self._cache:
            ruta = self.directorio / modelo
            if modelo == "bert":
                self._cache[modelo] = cargar_bert(ruta)
            else:
                self._cache[modelo] = cargar_textcnn(ruta)
        return self._cache[modelo]

    def predecir(self, descripcion: str, *, modelo: str = "bert") -> dict:
        """Clasifica una descripción libre y devuelve clase + confianza + top-k."""
        if modelo not in ("textcnn", "bert"):
            raise ValueError(f"Modelo desconocido: {modelo}")
        ruta = self.directorio / modelo
        if not ruta.exists():
            raise FileNotFoundError(
                f"Artefactos no entrenados para tarea='{self.tarea}' modelo='{modelo}': {ruta}"
            )
        if modelo == "bert":
            modelo_obj, tokenizador, cfg = self._cargar("bert")  # type: ignore[assignment]
            resultado = predecir_con_bert(modelo_obj, tokenizador, cfg, descripcion)
        else:
            modelo_obj, tokenizador, cfg = self._cargar("textcnn")  # type: ignore[assignment]
            resultado = predecir_textcnn(modelo_obj, tokenizador, descripcion, cfg)
        return {
            "modelo": f"{modelo}-codificacion",
            "tarea": self.tarea,
            "artefacto": str(ruta),
            **resultado,
        }
