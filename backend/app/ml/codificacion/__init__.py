"""Módulo DL de codificación clínica automática.

Tarea supervisada de clasificación: a partir de la descripción libre de un
procedimiento o diagnóstico, predecir su código CUPS (o grupo) / capítulo
CIE-10. Se comparan una CNN de texto con transfer learning (TextCNN sobre
embeddings BETO) y un transformer fine-tuned (BETO) en las mismas
particiones y métricas.
"""

from app.ml.codificacion.bert_clasificador import (
    ConfigBert,
    cargar_bert,
    entrenar_bert,
    predecir_bert,
    predecir_con_bert,
)
from app.ml.codificacion.dataset import (
    DatosCodificacion,
    construir_datos,
    particionar,
)
from app.ml.codificacion.servicio import ServicioCodificacion
from app.ml.codificacion.textcnn import (
    ConfigTextCNN,
    TextCNN,
    cargar_textcnn,
    entrenar_textcnn,
    predecir_textcnn,
)

__all__ = [
    "ConfigBert",
    "ConfigTextCNN",
    "DatosCodificacion",
    "ServicioCodificacion",
    "TextCNN",
    "cargar_bert",
    "cargar_textcnn",
    "construir_datos",
    "entrenar_bert",
    "entrenar_textcnn",
    "particionar",
    "predecir_bert",
    "predecir_con_bert",
    "predecir_textcnn",
]
