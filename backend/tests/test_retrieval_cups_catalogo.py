"""Tests del catálogo CUPS 2026 (Fase 0 del plan de retrieval).

Verifican carga, limpieza, indexación por grupo y derivación de vecinos
(hard negatives estructurales). No descargan nada ni cargan modelos DL.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.ml.retrieval_cups.catalogo import (
    CatalogoCups,
    CodigoCups,
    RUTA_CUPS_DEFAULT,
    cargar_catalogo,
    documento_retrieval,
    guardar_catalogo,
    limpiar_catalogo,
)


def _mini_filas() -> list[dict[str, str]]:
    return [
        {
            "codigo": "890201",
            "descripcion": "CONSULTA DE PRIMERA VEZ POR MEDICINA GENERAL",
            "habilitado": "SECCION 01 PROCEDIMIENTOS NO QUIRURGICOS",
            "quirurgico": "AP", "cant_min": "S", "cant_max": "1",
            "dx_requerido": "1", "sexo": "S", "ambito": "Z",
            "estancia": "Z", "cobertura": "Z",
        },
        {
            "codigo": "890301",
            "descripcion": "CONSULTA DE CONTROL O DE SEGUIMIENTO POR MEDICINA GENERAL",
            "habilitado": "SECCION 01 PROCEDIMIENTOS NO QUIRURGICOS",
            "quirurgico": "AP", "cant_min": "S", "cant_max": "1",
            "dx_requerido": "1", "sexo": "S", "ambito": "Z",
            "estancia": "Z", "cobertura": "Z",
        },
        {
            "codigo": "890201",  # duplicado
            "descripcion": "OTRA DESCRIPCION",
            "habilitado": "SECCION 01 PROCEDIMIENTOS NO QUIRURGICOS",
            "quirurgico": "AP", "cant_min": "S", "cant_max": "1",
            "dx_requerido": "1", "sexo": "S", "ambito": "Z",
            "estancia": "Z", "cobertura": "Z",
        },
        {
            "codigo": "871111",
            "descripcion": "RADIOGRAFIA DE REJA COSTAL",
            "habilitado": "SECCIO4R 00 PROCEDIMIENTOS QUIRURGICOS",  # typo
            "quirurgico": "AP", "cant_min": "S", "cant_max": "1",
            "dx_requerido": "1", "sexo": "S", "ambito": "Z",
            "estancia": "Z", "cobertura": "Z",
        },
        {
            "codigo": "",
            "descripcion": "SIN CODIGO",
            "habilitado": "SECCION 01 PROCEDIMIENTOS NO QUIRURGICOS",
            "quirurgico": "", "cant_min": "", "cant_max": "",
            "dx_requerido": "", "sexo": "", "ambito": "",
            "estancia": "", "cobertura": "",
        },
        {
            "codigo": "902210",
            "descripcion": "",  # sin descripción
            "habilitado": "SECCION 01 PROCEDIMIENTOS NO QUIRURGICOS",
            "quirurgico": "", "cant_min": "", "cant_max": "",
            "dx_requerido": "", "sexo": "", "ambito": "",
            "estancia": "", "cobertura": "",
        },
        {
            "codigo": "903875",
            "descripcion": "FOSFORO EN ORINA PARCIAL",
            "habilitado": "NULL",  # sentinela
            "quirurgico": "", "cant_min": "", "cant_max": "",
            "dx_requerido": "", "sexo": "", "ambito": "",
            "estancia": "", "cobertura": "",
        },
    ]


def test_limpiar_catalogo_descarta_duplicados_y_vacios():
    cat = limpiar_catalogo(_mini_filas())
    assert cat.n_total == 4  # 890201, 890301, 871111, 903875
    assert "890201" in cat.por_codigo
    assert "902210" not in cat.por_codigo  # sin descripción
    reporte = cat.reporte_calidad  # type: ignore[attr-defined]
    assert "890201" in reporte["duplicados"]
    assert "902210" in reporte["sin_descripcion"]


def test_limpiar_catalogo_corrige_typo_y_null():
    cat = limpiar_catalogo(_mini_filas())
    habilitados = {c.habilitado for c in cat.codigos}
    assert "SECCIO4R 00 PROCEDIMIENTOS QUIRURGICOS" not in habilitados
    assert "SECCION 00 PROCEDIMIENTOS QUIRURGICOS" in habilitados
    assert "NULL" not in habilitados
    # 903875 tenía NULL → ahora vacío pero el código se conserva
    assert "903875" in cat.por_codigo
    assert cat.obtener("903875").habilitado == ""


def test_grupo_y_subgrupo():
    cat = limpiar_catalogo(_mini_filas())
    c = cat.obtener("890201")
    assert c.grupo == "89"
    assert c.subgrupo == "890"
    assert c.codigo == "890201"


def test_vecinos_de_grupo_devuelve_hard_negatives_estructurales():
    cat = limpiar_catalogo(_mini_filas())
    vecinos = cat.vecinos_de_grupo("890201")
    codigos_vecinos = {v.codigo for v in vecinos}
    assert "890301" in codigos_vecinos  # mismo grupo 89
    assert "890201" not in codigos_vecinos  # no se incluye a sí mismo
    assert "871111" not in codigos_vecinos  # grupo 87, no es vecino de 89


def test_vecinos_de_subgrupo_mas_fino():
    cat = limpiar_catalogo(_mini_filas())
    vecinos_sub = cat.vecinos_de_subgrupo("890201")
    codigos_sub = {v.codigo for v in vecinos_sub}
    assert "890301" in codigos_sub  # subgrupo 890
    assert "890201" not in codigos_sub


def test_cargar_catalogo_real_si_existe():
    if not RUTA_CUPS_DEFAULT.exists():
        pytest.skip("Catálogo CUPS real no disponible")
    cat = cargar_catalogo()
    assert cat.n_total > 1000  # el catálogo real tiene ~13.640
    assert len(cat.grupos) >= 8
    # 890201 debe existir con su descripción oficial real
    c = cat.obtener("890201")
    assert c is not None
    assert "PRIMERA VEZ" in c.descripcion.upper()
    assert "MEDICINA GENERAL" in c.descripcion.upper()


def test_cargar_catalogo_filtro_por_grupo():
    if not RUTA_CUPS_DEFAULT.exists():
        pytest.skip("Catálogo CUPS real no disponible")
    cat = cargar_catalogo(grupo_prefijo="89")
    assert cat.n_total > 0
    assert all(c.codigo.startswith("89") for c in cat.codigos)


def test_documento_retrieval_formato_estable():
    c = CodigoCups(
        codigo="010100",
        descripcion="PUNCION CISTERNAL SOD",
        habilitado="SECCION 00 PROCEDIMIENTOS QUIRURGICOS",
        quirurgico="AP", cant_min="S", cant_max="1", dx_requerido="1",
        sexo="S", ambito="Z", estancia="Z", cobertura="Z",
    )
    doc = documento_retrieval(c)
    assert doc == "[CUPS] 010100\n[DESCRIPCION] PUNCION CISTERNAL SOD"


def test_guardar_y_recargar_catalogo(tmp_path):
    cat = limpiar_catalogo(_mini_filas())
    ruta = tmp_path / "catalogo_canonico.json"
    guardar_catalogo(cat, ruta)
    import json
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    assert datos["n_total"] == cat.n_total
    assert len(datos["codigos"]) == cat.n_total


def test_catalogo_no_inventa_valores_para_metadatos_vacios():
    filas = [
        {
            "codigo": "999999", "descripcion": "PROCEDIMIENTO SIN METADATOS",
            "habilitado": "SECCION 04 SERVICIOS DE SALUD",
            "quirurgico": "", "cant_min": "", "cant_max": "",
            "dx_requerido": "", "sexo": "", "ambito": "",
            "estancia": "", "cobertura": "",
        }
    ]
    cat = limpiar_catalogo(filas)
    c = cat.obtener("999999")
    assert c.quirurgico == ""
    assert c.cant_min == ""
    assert c.dx_requerido == ""
