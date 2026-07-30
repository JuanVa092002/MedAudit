import pandas as pd

from Security.validation.schema_validator import schema_validator


def test_pacientes_valido():
    df = pd.DataFrame({
        "id_paciente": ["P001", "P002"],
        "edad": [30, 45],
    })

    result = schema_validator.validate("pacientes", df)

    assert result.valid is True
    assert result.errors == ()


def test_atenciones_valido():
    df = pd.DataFrame({
        "id_atencion": ["A001"],
        "id_paciente": ["P001"],
    })

    result = schema_validator.validate("atenciones", df)

    assert result.valid is True


def test_historia_clinica_valido():
    df = pd.DataFrame({
        "id_atencion": ["A001"],
        "id_paciente": ["P001"],
        "codigo_cups": ["890201"],
    })

    result = schema_validator.validate("historia_clinica", df)

    assert result.valid is True


def test_prefactura_valido():
    df = pd.DataFrame({
        "id_atencion": ["A001"],
        "id_paciente": ["P001"],
        "codigo_cups_facturado": ["890201"],
    })

    result = schema_validator.validate("prefactura", df)

    assert result.valid is True


def test_columna_obligatoria_faltante():
    df = pd.DataFrame({
        "id_atencion": ["A001"],
    })

    result = schema_validator.validate("atenciones", df)

    assert result.valid is False
    assert "id_paciente" in result.errors[0]


def test_clave_vacia():
    df = pd.DataFrame({
        "id_paciente": ["P001", "", None],
    })

    result = schema_validator.validate("pacientes", df)

    assert result.valid is False
    assert "id_paciente" in result.errors[0]


def test_dataset_no_reconocido():
    df = pd.DataFrame({
        "id": ["001"],
    })

    result = schema_validator.validate("desconocido", df)

    assert result.valid is False
    assert "Dataset no reconocido" in result.errors[0]
