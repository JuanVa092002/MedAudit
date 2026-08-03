"""Tests del banco de plantillas de estilo (Fase 1 del plan de retrieval).

Verifican parseo de TSV (cabeceras, offsets), extracción de frases
alrededor de menciones, y persistencia/carga del banco. No descargan
corpus ni requieren red.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.ml.retrieval_cups.estilo import (
    DIR_CORPUS_DEFAULT,
    PlantillaEstilo,
    _frase_alrededor,
    _parse_codiesp_x_tsv,
    _parse_medprocner_tsv,
    cargar_banco,
    construir_banco_estilo,
    construir_o_cargar,
    guardar_banco,
)


def _escribir_tsv(ruta: Path, filas: list[list[str]]) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with ruta.open("w", encoding="utf-8", newline="") as f:
        for fila in filas:
            f.write("\t".join(fila) + "\n")


def test_parse_medprocner_tsv_salta_cabecera():
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        tsv = Path(d) / "subtask2.tsv"
        _escribir_tsv(tsv, [
            ["filename", "label", "start_span", "end_span", "text", "code"],
            ["doc1", "PROCEDIMIENTO", "10", "20", "tomografía", "449264008"],
            ["doc2", "PROCEDIMIENTO", "5", "15", "ecografía", "269919009"],
        ])
        filas = _parse_medprocner_tsv(tsv)
        assert len(filas) == 2
        assert filas[0]["article_id"] == "doc1"
        assert filas[0]["start"] == "10"
        assert filas[0]["code"] == "449264008"


def test_parse_codiesp_x_tsv_salta_cabecera():
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        tsv = Path(d) / "trainX.tsv"
        _escribir_tsv(tsv, [
            ["articleID", "label", "ICD10-code", "text-reference", "reference-position"],
            ["doc1", "PRO", "bw03zzz", "Rx tórax", "100 108"],
        ])
        filas = _parse_codiesp_x_tsv(tsv)
        assert len(filas) == 1
        assert filas[0]["article_id"] == "doc1"
        assert filas[0]["code"] == "bw03zzz"
        assert filas[0]["position"] == "100 108"


def test_frase_alrededor_extrae_frase_con_span():
    texto = "El paciente fue intervenido. Se realizó tomografía computarizada abdominal sin contraste. Evolución favorable."
    frase = _frase_alrededor(texto, 53, 75)  # "tomografía computarizada abdominal"
    assert frase is not None
    assert "tomografía" in frase


def test_frase_alrededor_descarta_frases_demasiado_largas_o_cortas():
    texto = "x" * 500  # sin puntuación, una sola "frase" enorme
    assert _frase_alrededor(texto, 0, 10) is None


def test_construir_banco_desde_corpus_mock(tmp_path):
    # Estructura mínima tipo medprocner
    raiz = tmp_path / "medprocner" / "medprocner_train"
    (raiz / "txt").mkdir(parents=True)
    (raiz / "tsv").mkdir(parents=True)
    (raiz / "txt" / "doc1.txt").write_text(
        "Paciente acude a urgencias. Se solicita tomografía computarizada abdominal. Alta.",
        encoding="utf-8",
    )
    _escribir_tsv(raiz / "tsv" / "medprocner_tsv_train_subtask2.tsv", [
        ["filename", "label", "start_span", "end_span", "text", "code"],
        ["doc1", "PROCEDIMIENTO", "44", "74", "tomografía computarizada abdominal", "449264008"],
    ])
    # Reapuntamos DIR_CORPUS_DEFAULT al tmp para que construir_banco_estilo lo encuentre.
    import app.ml.retrieval_cups.estilo as est
    original = est.CORPUS["medprocner"]["raiz_relativa"]
    est.CORPUS["medprocner"]["raiz_relativa"] = str(tmp_path / "medprocner")
    try:
        banco = construir_banco_estilo(directorio_corpus=tmp_path)
    finally:
        est.CORPUS["medprocner"]["raiz_relativa"] = original
    assert len(banco) == 1
    assert banco[0].fuente == "medprocner"
    assert banco[0].code_system == "SNOMED-CT"
    assert "tomografía" in banco[0].sentence


def test_guardar_y_cargar_banco(tmp_path):
    banco = [
        PlantillaEstilo("codiesp", "doc1", "Frase de prueba.", "Rx tórax", "bw03zzz", "ICD-10-PCS"),
    ]
    ruta = tmp_path / "banco.json"
    guardar_banco(banco, ruta)
    cargado = cargar_banco(ruta)
    assert len(cargado) == 1
    assert cargado[0].sentence == "Frase de prueba."
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    assert datos["n_plantillas"] == 1
    assert "NO son labels CUPS" in datos["nota"]


def test_construir_o_cargar_devuelve_vacio_sin_corpus(tmp_path):
    # Sin corpus local y sin descarga → banco vacío sin lanzar excepción.
    banco = construir_o_cargar(
        directorio_corpus=tmp_path,
        ruta_banco=tmp_path / "banco.json",
        descargar=False,
    )
    assert banco == []
