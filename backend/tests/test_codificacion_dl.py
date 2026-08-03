"""Tests del módulo DL de codificación clínica (TextCNN vs BERT).

Cubre el contrato de datos (dataset estratificado y reproducible), la
arquitectura TextCNN (formas, retropropagación, padding con pad_token),
las métricas multiclase y la persistencia de artefactos. Los tests rápidos
no cargan pesos ni descargan modelos; los de entrenamiento están marcados
``slow``.
"""

from __future__ import annotations

import json

import numpy as np
import pytest
import torch
from torch import nn

from app.ml.codificacion import (
    ConfigTextCNN,
    ServicioCodificacion,
    TextCNN,
    construir_datos,
    particionar,
    predecir_textcnn,
)
from app.ml.codificacion.dataset import cargar_datos, guardar_datos
from app.ml.codificacion.textcnn import (
    _Conjunto,
    cargar_beto_embeddings,
    cargar_textcnn,
    entrenar_textcnn,
)
from app.ml.metrics.clasificacion import calcular_metricas_multiclase

ARTEFACTOS = __import__("app.ml.codificacion.entrenar", fromlist=["DIR_MODELOS"]).DIR_MODELOS


# ---------------------------------------------------------------------------
# Dataset
# ---------------------------------------------------------------------------
def test_dataset_grupo_cups_estructura():
    datos = construir_datos(tarea="grupo_cups")
    assert datos.n_total >= 2000
    assert set(datos.clases) >= {"89", "90", "88", "39", "93", "87", "99", "73"}
    assert datos.mapa_clases["89"] == 0
    assert len(datos.textos) == len(datos.etiquetas) == datos.n_total
    assert all(len(t.split()) >= 1 for t in datos.textos)


def test_dataset_capitulo_cie10_y_codigo():
    cap = construir_datos(tarea="capitulo_cie10")
    assert len(cap.clases) >= 8
    assert "I" in cap.clases and "M" in cap.clases
    cod = construir_datos(tarea="codigo_cups")
    assert len(cod.clases) >= 15


def test_dataset_filtra_texto_y_etiqueta_vacias(tmp_path):
    csv = tmp_path / "mini.csv"
    csv.write_text(
        "codigo_cups_unificado,descripcion,estado_conciliacion\n"
        "890201,Consulta,\n"
        ",Sin codigo,\n"
        "391201,,,\n"
        "391201,Angioplastia,\n",
        encoding="utf-8",
    )
    datos = construir_datos(tarea="grupo_cups", ruta_csv=csv, min_ejemplos_por_clase=1)
    assert datos.n_total == 2
    assert datos.textos == ["Consulta", "Angioplastia"]


def test_dataset_tarea_invalida():
    with pytest.raises(ValueError):
        construir_datos(tarea="no-existe")


def test_particion_estratificada_y_reproducible():
    datos = construir_datos(tarea="grupo_cups")
    a = particionar(datos, seed=42)
    b = particionar(datos, seed=42)
    assert a == b
    conjunto = sorted(a["train"] + a["val"] + a["test"])
    assert conjunto == list(range(datos.n_total))
    for nombre in ("train", "val", "test"):
        etiquetas = [datos.etiquetas[i] for i in a[nombre]]
        assert len(set(etiquetas)) == len(datos.clases), f"{nombre} no estratificado"


def test_guardar_y_cargar_datos(tmp_path):
    datos = construir_datos(tarea="grupo_cups")
    indice = particionar(datos)
    guardar_datos(datos, indice, tmp_path / "datos")
    cargado, indice2 = cargar_datos(tmp_path / "datos")
    assert cargado.clases == datos.clases
    assert indice2 == indice


def test_particion_por_texto_no_fuga():
    datos = construir_datos(tarea="grupo_cups")
    indice = particionar(datos, agrupar_por_texto=True)
    train_textos = {datos.textos[i] for i in indice["train"]}
    test_textos = {datos.textos[i] for i in indice["test"]}
    assert train_textos.isdisjoint(test_textos)
    assert len(test_textos) >= 1
    assert sorted(indice["train"] + indice["val"] + indice["test"]) == list(range(datos.n_total))


def test_particion_por_defecto_si_permite_memorizacion():
    datos = construir_datos(tarea="grupo_cups")
    indice = particionar(datos)
    train_textos = {datos.textos[i] for i in indice["train"]}
    test_textos = {datos.textos[i] for i in indice["test"]}
    assert train_textos & test_textos, "el split estándar espera textos repetidos (dataset sintético)"


# ---------------------------------------------------------------------------
# Servicio de predicción
# ---------------------------------------------------------------------------
def test_servicio_codificacion_sin_artefactos(tmp_path):
    servicio = ServicioCodificacion(tarea="no-existe", directorio=tmp_path)
    assert not servicio.disponible
    with pytest.raises(FileNotFoundError):
        servicio.predecir("Consulta", modelo="bert")
    with pytest.raises(ValueError):
        servicio.predecir("Consulta", modelo="otro")


def test_servicio_codificacion_predecir_si_artefactos():
    servicio = ServicioCodificacion(tarea="grupo_cups")
    if not servicio.disponible:
        pytest.skip("Artefactos DL no entrenados aún")
    resultado = servicio.predecir("Radiografia de torax", modelo="bert")
    assert resultado["tarea"] == "grupo_cups"
    assert resultado["clase_predicha"] in {"89", "90", "88", "39", "93", "87", "99", "73"}
    assert 0.0 < resultado["confianza"] <= 1.0
    assert len(resultado["top_k"]) >= 1


def test_servicio_predecir_lote_errores(tmp_path):
    servicio = ServicioCodificacion(tarea="codigo_cups", directorio=tmp_path)
    with pytest.raises(ValueError):
        servicio.predecir_lote(["Consulta"], modelo="bert")
    with pytest.raises(FileNotFoundError):
        servicio.predecir_lote(["Consulta"])


def test_servicio_predecir_lote_y_verificar_codigos_si_artefactos():
    servicio = ServicioCodificacion(tarea="codigo_cups")
    ruta_cfg = servicio.directorio / "textcnn" / "config_entrenamiento.json"
    if not (servicio.directorio / "textcnn" / "textcnn.pt").exists():
        pytest.skip("Artefacto TextCNN de codigo_cups no entrenado")
    clases = set(json.loads(ruta_cfg.read_text(encoding="utf-8"))["clases"])

    predicciones = servicio.predecir_lote(["Angioplastia coronaria", "Hemograma completo"])
    assert len(predicciones) == 2
    for pred in predicciones:
        assert pred["clase_predicha"] in clases
        assert 0.0 < pred["confianza"] <= 1.0
        assert len(pred["top_k"]) >= 1

    resultados = servicio.verificar_codigos(
        [
            ("Angioplastia coronaria", "391201"),
            ("Angioplastia coronaria", "881332"),
        ]
    )
    assert resultados[0]["coincide"] is True
    assert resultados[1]["coincide"] is False
    assert resultados[1]["codigo_esperado"] == "391201"
    assert resultados[1]["confianza"] >= 0.5


# ---------------------------------------------------------------------------
# Tokenización y TextCNN
# ---------------------------------------------------------------------------
def test_conjunto_pad_con_pad_token():
    _, tokenizador = cargar_beto_embeddings()
    conj = _Conjunto(["Consulta"], [0], tokenizador, max_len=6)
    ids, _ = conj[0]
    assert ids[-1].item() == tokenizador.pad_token_id
    assert ids[0].item() != tokenizador.pad_token_id
    assert ids.shape == (6,)


def test_textcnn_forward_y_backward():
    torch.manual_seed(0)
    pretrained = nn.Embedding.from_pretrained(
        torch.randn(50, 16), padding_idx=1, freeze=False
    )
    modelo = TextCNN(
        vocab_size=50,
        embed_dim=16,
        num_clases=4,
        pretrained=pretrained,
        kernels=(3, 4),
        num_filtros=8,
    )
    x = torch.tensor([[1, 2, 3, 1], [1, 5, 6, 7]])
    out = modelo(x)
    assert out.shape == (2, 4)
    loss = nn.CrossEntropyLoss()(out, torch.tensor([0, 3]))
    loss.backward()
    assert modelo.embedding.weight.grad is not None
    assert modelo.classifier.weight.grad is not None


def test_textcnn_preserva_embeddings_pretrained_al_inicio():
    pretrained = nn.Embedding.from_pretrained(torch.arange(50).float().view(50, 1), freeze=False)
    modelo = TextCNN(vocab_size=50, embed_dim=1, num_clases=2, pretrained=pretrained, kernels=(3,), num_filtros=2)
    with torch.no_grad():
        assert torch.equal(modelo.embedding.weight, pretrained.weight)


# ---------------------------------------------------------------------------
# Métricas multiclase
# ---------------------------------------------------------------------------
def test_metricas_multiclase_manual():
    y_true = [0, 0, 1, 1, 2, 2, 2]
    y_pred = [0, 0, 1, 2, 2, 2, 2]
    m = calcular_metricas_multiclase(y_true, y_pred, clases=["a", "b", "c"])
    assert m["n_muestras"] == 7
    assert m["accuracy"] == 6 / 7
    assert len(m["matriz_confusion"]) == 3
    assert m["por_clase"][0]["f1"] == 1.0
    assert m["por_clase"][2]["recall"] == 1.0
    assert 0.0 <= m["f1_macro"] <= 1.0


def test_metricas_multiclase_consistencia_sklearn():
    rng = np.random.default_rng(0)
    yt = rng.integers(0, 4, 200)
    yp = rng.integers(0, 4, 200)
    m = calcular_metricas_multiclase(yt, yp)
    from sklearn.metrics import f1_score
    assert m["f1_macro"] == pytest.approx(f1_score(yt, yp, average="macro"))
    assert m["matriz_confusion"][0][0] == int(((yt == 0) & (yp == 0)).sum())


# ---------------------------------------------------------------------------
# Persistencia y predicción
# ---------------------------------------------------------------------------
def test_cargar_textcnn_desde_artefacto_si_existe():
    ruta = ARTEFACTOS / "grupo_cups" / "textcnn"
    if not (ruta / "textcnn.pt").exists():
        pytest.skip("Artefacto TextCNN no entrenado aún")
    modelo, tokenizador, cfg = cargar_textcnn(ruta)
    res = predecir_textcnn(modelo, tokenizador, "Radiografia de torax", cfg)
    assert res["clase_predicha"] in cfg["clases"]
    assert 0.0 < res["confianza"] <= 1.0
    assert len(res["top_k"]) >= 1


@pytest.mark.slow
def test_entrenamiento_textcnn_minimo():
    datos = construir_datos(tarea="grupo_cups")
    muestras = np.random.RandomState(0).choice(len(datos.textos), 240, replace=False)
    datos.textos = [datos.textos[i] for i in muestras]
    datos.etiquetas = [datos.etiquetas[i] for i in muestras]
    datos.n_total = len(datos.textos)
    cfg = ConfigTextCNN(epochs=1, batch=32, pacientes=10, max_len=16)
    metricas = entrenar_textcnn(
        datos, directorio_salida=ARTEFACTOS / "_smoke_textcnn", config=cfg
    )
    assert 0.0 < metricas["accuracy"] <= 1.0
    assert metricas["epocas"] == 1
    assert (ARTEFACTOS / "_smoke_textcnn" / "textcnn.pt").exists()
    cfg_guardado = json.loads((ARTEFACTOS / "_smoke_textcnn" / "config_entrenamiento.json").read_text(encoding="utf-8"))
    assert cfg_guardado["tarea"] == "grupo_cups"
