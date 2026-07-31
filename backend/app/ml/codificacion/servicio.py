"""Servicio de predicción de codificación clínica (TextCNN / BERT).

Expone la tarea DL de clasificación texto -> código CUPS/grupo (o capítulo
CIE-10) usando los artefactos entrenados. Carga perezosa y cacheada de los
modelos para no penalizar cada petición.

También expone la verificación predict-and-compare usada por el enriquecimiento
IA del export: predice el código CUPS esperado desde el texto clínico y lo
compara contra el código facturado (bandera CODIGO_NO_COINCIDE).
"""

from __future__ import annotations

from pathlib import Path

import torch

from app.ml.codificacion.bert_clasificador import cargar_bert, predecir_con_bert
from app.ml.codificacion.textcnn import cargar_textcnn, predecir_textcnn

DIR_ARTEFACTOS = Path(__file__).resolve().parents[1] / "models" / "codificacion"

UMBRAL_VERIFICACION = 0.5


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

    def predecir_lote(
        self, descripciones: list[str], *, modelo: str = "textcnn", batch: int = 64
    ) -> list[dict]:
        """Predicción por lotes (solo TextCNN) para verificación de alto volumen.

        Devuelve una lista de ``{clase_predicha, confianza, top_k}`` en el mismo
        orden que ``descripciones``. TextCNN es ~18x más rápido que BERT y por
        eso es el modelo por defecto del enriquecimiento IA del export.
        """
        if modelo != "textcnn":
            raise ValueError("predecir_lote solo soporta modelo='textcnn'")
        ruta = self.directorio / modelo
        if not ruta.exists():
            raise FileNotFoundError(
                f"Artefactos no entrenados para tarea='{self.tarea}' modelo='{modelo}': {ruta}"
            )
        modelo_obj, tokenizador, cfg = self._cargar(modelo)  # type: ignore[assignment]
        device = next(modelo_obj.parameters()).device
        clases = list(cfg["clases"])
        pad = tokenizador.pad_token_id or 0
        max_len = cfg["max_len"]

        salidas: list[dict] = []
        for inicio in range(0, len(descripciones), batch):
            lote = descripciones[inicio : inicio + batch]
            filas = []
            for texto in lote:
                ids = tokenizador.encode(texto, add_special_tokens=True)[:max_len]
                ids = ids + [pad] * (max_len - len(ids))
                filas.append(ids)
            x = torch.tensor(filas, dtype=torch.long, device=device)
            with torch.no_grad():
                probs = torch.softmax(modelo_obj(x), dim=1)
            for fila_probs in probs:
                top = int(fila_probs.argmax())
                salidas.append(
                    {
                        "clase_predicha": clases[top],
                        "confianza": round(float(fila_probs[top]), 4),
                        "top_k": [
                            {"clase": clases[i], "probabilidad": round(float(fila_probs[i]), 4)}
                            for i in torch.topk(fila_probs, k=min(5, len(clases))).indices.tolist()
                        ],
                    }
                )
        return salidas

    def verificar_codigos(
        self, pares: list[tuple[str, str]], *, modelo: str = "textcnn"
    ) -> list[dict]:
        """Verificación predict-and-compare para la bandera CODIGO_NO_COINCIDE.

        Cada par es ``(texto_clinico, codigo_facturado)``. El modelo re-deriva el
        código CUPS esperado desde el texto clínico y lo compara con el facturado:
        si predice con confianza ``>= UMBRAL_VERIFICACION`` un código distinto, el
        par se marca como discrepancia. Devuelve un dict por par con
        ``{coincide, codigo_esperado, confianza}``.
        """
        textos = [texto for texto, _ in pares]
        predicciones = self.predecir_lote(textos, modelo=modelo)
        resultados: list[dict] = []
        for (_, codigo_facturado), pred in zip(pares, predicciones):
            esperado = str(pred["clase_predicha"]).strip().upper()
            facturado = (codigo_facturado or "").strip().upper()
            discrepancia = esperado != facturado and pred["confianza"] >= UMBRAL_VERIFICACION
            resultados.append(
                {
                    "coincide": not discrepancia,
                    "codigo_esperado": esperado,
                    "confianza": pred["confianza"],
                }
            )
        return resultados
