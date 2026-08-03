"""Tests para ``compositor.py`` (Fase P8g).

Cubren la política de atributos determinística (contradicción explícita) y la
decisión final, con un modelo mock para la rama semántica.
"""

from __future__ import annotations

from app.ml.retrieval_cups.compositor import Decision, _contradiccion, decidir
from app.ml.retrieval_cups.atributos import Atributo, Dimension


def _attr(dim, valor):
    return Atributo(dimension=dim, valor=valor, token=valor)


def test_contradiccion_detecta_opuestos():
    contra = _contradiccion(
        [_attr(Dimension.VIA, "ABIERTA")],
        [_attr(Dimension.VIA, "LAPAROSCOPICA")],
    )
    assert contra is not None
    dim, at, ac = contra
    assert dim == "via_quirurgica"
    assert at.valor == "ABIERTA"
    assert ac.valor == "LAPAROSCOPICA"


def test_contradiccion_no_hay_si_coinciden():
    contra = _contradiccion(
        [_attr(Dimension.VIA, "ABIERTA")],
        [_attr(Dimension.VIA, "ABIERTA")],
    )
    assert contra is None


def test_contradiccion_no_hay_si_texto_no_menciona():
    contra = _contradiccion(
        [],  # texto sin atributos
        [_attr(Dimension.VIA, "ABIERTA")],
    )
    assert contra is None  # CUPS añade atributo no contradicho → 0


def test_contradiccion_no_hay_si_cups_no_menciona():
    contra = _contradiccion(
        [_attr(Dimension.VIA, "LAPAROSCOPICA")],
        [],  # CUPS sin atributos
    )
    assert contra is None  # texto especifica, CUPS general → no contradicción


def test_contradiccion_lateralidad():
    contra = _contradiccion(
        [_attr(Dimension.LATERALIDAD, "DERECHA")],
        [_attr(Dimension.LATERALIDAD, "IZQUIERDA")],
    )
    assert contra is not None
    assert contra[0] == "lateralidad"


class _MockModel:
    """Modelo mock: devuelve logits fijos para la rama semántica."""

    def __init__(self, prob_mismatch: float):
        self._prob = prob_mismatch

    def to(self, device):
        return self

    def eval(self):
        return self

    def __call__(self, **kwargs):
        import torch
        # logits para [batch=1]: [prob(0), prob(1)]
        return type("O", (), {"logits": torch.tensor([[1 - self._prob, self._prob]])})()


class _MockTok:
    def __call__(self, *args, **kwargs):
        import torch

        class _Enc(dict):
            def to(self, device):
                return self

        return _Enc({
            "input_ids": torch.zeros(1, 1, dtype=torch.long),
            "attention_mask": torch.ones(1, 1, dtype=torch.long),
        })


def _catalogo():
    from app.ml.retrieval_cups.catalogo import CatalogoCups, CodigoCups
    return CatalogoCups(codigos=[
        CodigoCups(codigo="123456", descripcion="PANCREATECTOMIA TOTAL VIA ABIERTA",
                    habilitado="", quirurgico="", cant_min="", cant_max="",
                    dx_requerido="", sexo="", ambito="", estancia="", cobertura=""),
    ])


def test_decidir_codigo_inexistente():
    d = decidir("texto", "999999", _catalogo(), _MockModel(0.0), _MockTok())
    assert d.codigo_no_coincide == 1
    assert "codigo_inexistente" in d.alertas
    assert d.fuente == "catalogo"


def test_decidir_contradiccion_atributo_sin_modelo():
    # El texto dice laparoscópica, el CUPS dice abierta → política decide 1.
    d = decidir("pancreatectomia total laparoscopica", "123456",
                _catalogo(), _MockModel(0.0), _MockTok())
    assert d.codigo_no_coincide == 1
    assert d.fuente == "politica_atributos"
    assert d.contradiccion_dim == "via_quirurgica"
    assert d.severidad == "alta"


def test_decidir_atributo_no_contradicado_es_0():
    # El texto no menciona vía; el CUPS dice abierta → no contradicción → modelo.
    # Mock con prob baja → 0.
    d = decidir("pancreatectomia total", "123456",
                _catalogo(), _MockModel(0.1), _MockTok())
    assert d.codigo_no_coincide == 0
    assert d.fuente == "modelo"


def test_decidir_modelo_mismatch():
    # Sin atributos en texto ni CUPS relevantes → decisión del modelo.
    # Aquí forzamos un CUPS sin atributos para aislar la rama del modelo.
    from app.ml.retrieval_cups.catalogo import CatalogoCups, CodigoCups
    cat = CatalogoCups(codigos=[
        CodigoCups(codigo="654321", descripcion="PUNCION CISTERNAL",
                    habilitado="", quirurgico="", cant_min="", cant_max="",
                    dx_requerido="", sexo="", ambito="", estancia="", cobertura=""),
    ])
    d = decidir("apendicectomia", "654321", cat, _MockModel(0.9), _MockTok())
    assert d.codigo_no_coincide == 1
    assert d.fuente == "modelo"
    assert d.severidad == "media"
