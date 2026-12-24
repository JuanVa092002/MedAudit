"""Sexo, diagnóstico, decisión del código y lo que el resumen entrega a la interfaz."""

from __future__ import annotations

import pytest
from sqlalchemy.orm import Session

from app.core.database import SesionLocal, inicializar_bd
from app.ml.knowledge import evaluar_relacion, incompatibilidad_por_sexo
from app.ml.retrieval_cups.compositor import Decision
from app.ml.service import servicio_modelos
from app.models.carga import Carga
from app.models.validacion import Validacion
from app.services.enriquecimiento import aplicar_flags_deterministicos, enriquecer_pairwise_carga
from app.services.validaciones import (
    convertir_a_lista,
    listar_validaciones_servicio,
    obtener_resumen,
)

CARGA = "carga-reglas"


# --- Sexo --------------------------------------------------------------------
@pytest.mark.parametrize(("sexo", "procedimiento"), [
    ("M", "Parto espontaneo vaginal"),
    ("M", "Ecografía obstétrica"),
    ("M", "Control prenatal"),
    ("M", "Cesárea segmentaria"),
    ("M", "Histerectomia abdominal total"),
    ("F", "Biopsia de próstata"),
    ("F", "Vasectomia"),
])
def test_procedimiento_imposible_para_el_sexo(sexo, procedimiento):
    assert incompatibilidad_por_sexo(sexo, [procedimiento])


@pytest.mark.parametrize(("sexo", "procedimiento"), [
    ("F", "Parto espontaneo vaginal"),
    ("M", "Biopsia de prostata"),
    ("M", "Apendicectomia"),
    ("M", "Consulta del departamento de partes blandas"),
    ("F", "Ecografia abdominal total"),
    (None, "Parto espontaneo vaginal"),
    ("", "Biopsia de prostata"),
])
def test_procedimiento_posible_o_sexo_desconocido(sexo, procedimiento):
    assert incompatibilidad_por_sexo(sexo, [procedimiento]) is None


def test_diagnostico_de_embarazo_en_un_hombre():
    assert incompatibilidad_por_sexo("M", ["Consulta"], cie10="O800")
    assert incompatibilidad_por_sexo("F", ["Consulta"], cie10="O800") is None
    assert incompatibilidad_por_sexo("F", ["Consulta"], cie10="N40")
    assert incompatibilidad_por_sexo("M", ["Consulta"], cie10="Z348")  # supervisión de embarazo
    assert incompatibilidad_por_sexo("M", ["Consulta"], cie10="Z380") is None  # recién nacido
    assert incompatibilidad_por_sexo("M", ["Consulta"], cie10="N390") is None  # vías urinarias


# --- Diagnóstico ---------------------------------------------------------------
@pytest.mark.parametrize(("diagnostico", "procedimiento", "cie10", "cups"), [
    ("Catarata senil", "Facoemulsificacion de catarata", "H259", "930878"),
    ("Apendicitis aguda", "Apendicectomia", "K359", "391121"),
    ("Lumbago no especificado", "Electrocardiograma", "M545", "890701"),
    ("Gastroenteritis", "Consulta de urgencias", "A09", "890701"),
    ("Catarata no especificada", "Facoemulsificacion con lente intraocular", "H269", "930878"),
    ("Trastorno de ansiedad generalizada", "Interconsulta psiquiatria", "F411", "990601"),
    ("Infeccion de vias urinarias", "Parcial de orina", "N390", "903875"),
    ("Catarata senil", "Glicemia basal", "H259", "903841"),
    ("Fractura de peroné", "Reduccion cerrada de fractura de peroné", "S824", None),
    ("Parto unico espontaneo", "Atencion del parto", "O800", "739001"),
])
def test_diagnostico_que_no_debe_alertar(diagnostico, procedimiento, cie10, cups):
    assert evaluar_relacion(diagnostico, procedimiento, cie10=cie10, cups=cups).estado != "NO_RELACIONADO"


@pytest.mark.parametrize(("diagnostico", "procedimiento", "cie10", "cups"), [
    ("Lumbago no especificado", "Ecografia obstetrica", "M545", "881332"),
    ("Caries dental", "Hemodialisis", "K02", None),
    ("Catarata senil", "Angioplastia coronaria", "H259", "391201"),
])
def test_diagnostico_que_si_debe_alertar(diagnostico, procedimiento, cie10, cups):
    assert evaluar_relacion(diagnostico, procedimiento, cie10=cie10, cups=cups).estado == "NO_RELACIONADO"


# --- Decisión del código y resumen ------------------------------------------
@pytest.fixture()
def db() -> Session:
    inicializar_bd()
    session = SesionLocal()

    def limpiar():
        session.query(Validacion).delete()
        session.query(Carga).delete()
        session.commit()

    limpiar()
    session.add(Carga(id=CARGA, estado="lista", progreso=100, mensaje_usuario="t",
                      ia_estado="pendiente", activa=True))
    session.commit()
    yield session
    limpiar()
    session.close()


def _fila(db: Session, texto: str, cups: str, **kw) -> Validacion:
    datos = dict(
        carga_id=CARGA, id_atencion="ATN-1", estado_conciliacion="COINCIDE", inconsistencia="NO",
        validado=True, codigo_cups=cups, codigo_cups_facturado=cups, descripcion=texto,
        descripcion_servicio_facturado=texto, cantidad_realizada=1, cantidad_facturada=1,
        valor_total=1000,
    )
    datos.update(kw)
    fila = Validacion(**datos)
    db.add(fila)
    db.commit()
    return fila


def _modelo_que_rechaza(monkeypatch, rechazados: set[str]):
    def decidir(texto, cups, catalogo, modelo, tokenizer, **kw):
        no = int(texto in rechazados)
        return Decision(no, f"'{texto}' no describe el CUPS '{cups}'.", "revisar" if no else "aceptar")

    monkeypatch.setattr("app.ml.service.decidir", decidir)
    monkeypatch.setattr(type(servicio_modelos), "pairwise_model", property(lambda self: object()))
    monkeypatch.setattr(type(servicio_modelos), "pairwise_tokenizer", property(lambda self: object()))


def _enriquecer(db: Session):
    aplicar_flags_deterministicos(db, CARGA)
    db.commit()
    enriquecer_pairwise_carga(db, CARGA)
    db.expire_all()


def test_uso_habitual_de_la_ips_es_advertencia_y_texto_raro_es_hallazgo(db, monkeypatch):
    habituales = [_fila(db, "Electrocardiograma", "890701") for _ in range(6)]
    raro = _fila(db, "Transfusion de globulos rojos", "890701")
    _modelo_que_rechaza(monkeypatch, {"Electrocardiograma", "Transfusion de globulos rojos"})

    _enriquecer(db)

    assert all(not v.codigo_no_coincide and v.advertencia_codigo for v in habituales)
    assert "890701" in habituales[0].advertencia_codigo
    assert raro.codigo_no_coincide and raro.advertencia_codigo is None
    resumen = obtener_resumen(db)
    assert resumen.por_flag["CODIGO_NO_COINCIDE"] == 1
    assert [(a.cups, a.filas) for a in resumen.advertencias_codigo] == [("890701", 6)]


def test_con_codigos_distintos_el_modelo_opina_en_la_justificacion(db, monkeypatch):
    fila = _fila(db, "Ecografia abdominal total", "881201", codigo_cups_facturado="881332",
                 cantidad_realizada=2, cantidad_facturada=3)
    _modelo_que_rechaza(monkeypatch, {"Ecografia abdominal total"})

    _enriquecer(db)

    assert fila.codigo_no_coincide and not fila.cantidad_discordante
    assert "modelo semántico confirma" in fila.justificacion
    assert "se realizaron 2 y se facturaron 3" in fila.justificacion


def test_sin_modelo_la_carga_informa_el_fallo(db, monkeypatch):
    fila = _fila(db, "Consulta de control", "890301", codigo_cups_facturado="890201")

    def fallar(self):
        raise FileNotFoundError("Modelo pairwise no descargado")

    monkeypatch.setattr(type(servicio_modelos), "pairwise_model", property(fallar))
    _enriquecer(db)

    carga = db.get(Carga, CARGA)
    assert carga.ia_estado == "error"
    assert "no descargado" in carga.ia_mensaje
    assert fila.codigo_no_coincide  # la regla exacta se conserva


def test_modelo_real_rechaza_un_texto_ajeno_al_codigo():
    """Cross-encoder de verdad (sin simulación), si los pesos están montados."""
    try:
        modelo, tokenizer = servicio_modelos.pairwise_model, servicio_modelos.pairwise_tokenizer
    except (FileNotFoundError, OSError):
        pytest.skip("Pesos pairwise no disponibles")
    from app.ml.retrieval_cups.compositor import decidir

    catalogo = servicio_modelos.catalogo_cups
    oficial = catalogo.obtener("890201")
    assert decidir(oficial.descripcion, "890201", catalogo, modelo, tokenizer).codigo_no_coincide == 0
    assert decidir("Apendicectomia por laparoscopia", "890201", catalogo, modelo, tokenizer).codigo_no_coincide == 1


def test_resumen_y_filtros_de_las_alertas_nuevas(db, monkeypatch):
    _modelo_que_rechaza(monkeypatch, set())
    _fila(db, "Parto espontaneo vaginal", "735301", sexo_paciente="M", id_atencion="A")
    for valor in (500, 700):
        _fila(db, "Radiografia de torax", "871121", estado_conciliacion="SOLO_PREFACTURA",
              codigo_cups=None, sin_soporte_clinico=True, inconsistencia="SI", valor_total=valor,
              id_atencion="B")
    _fila(db, "Radiografia de torax", "871121", estado_conciliacion="SOLO_HISTORIA_CLINICA",
          codigo_cups_facturado=None, no_facturado=True, inconsistencia="SI", valor_total=0,
          valor_estimado=45000, id_atencion="C")

    _enriquecer(db)
    resumen = obtener_resumen(db)

    assert resumen.por_flag["INCOMPATIBLE_SEXO"] == 1
    assert resumen.valor_no_facturado_estimado == 45000
    assert resumen.no_facturado_sin_tarifa == 0
    assert [(c.cups, c.cobros, c.valor) for c in resumen.cobros_sin_soporte] == [("871121", 2, 1200)]
    assert resumen.por_severidad["ALTA"] == 4
    filas, total = listar_validaciones_servicio(db, alerta="INCOMPATIBLE_SEXO", carga_id=CARGA)
    assert total == 1
    registro = convertir_a_lista(filas)[0]
    assert registro.INCOMPATIBLE_SEXO == 1 and registro.severidad == "ALTA"
    assert "paciente es masculino" in registro.justificacion
    assert listar_validaciones_servicio(db, severidad="ALTA", carga_id=CARGA)[1] == 4


def test_sinonimo_clinico_no_genera_aviso_ni_hallazgo(db, monkeypatch):
    filas = [_fila(db, "Hemograma completo", "902210") for _ in range(6)]
    filas.append(_fila(db, "Glicemia basal", "903841"))
    _modelo_que_rechaza(monkeypatch, {"Hemograma completo", "Glicemia basal"})

    _enriquecer(db)

    assert not any(v.codigo_no_coincide or v.advertencia_codigo for v in filas)


def test_cobro_imposible_por_sexo_no_se_repite_como_diagnostico(db, monkeypatch):
    fila = _fila(db, "Control prenatal", "890415", sexo_paciente="M",
                 descripcion_diagnostico_atencion="Lumbago no especificado",
                 diagnostico_principal_cie10_atencion="M545")
    _modelo_que_rechaza(monkeypatch, set())

    _enriquecer(db)

    assert fila.incompatible_sexo and not fila.diagnostico_no_relacionado
