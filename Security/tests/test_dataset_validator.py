import io

import pandas as pd

from Security.validation.dataset_validator import dataset_validator


def test_csv_valido():
    content = b"id_paciente,edad,sexo\n1,30,M\n"

    result = dataset_validator.validate(
        "pacientes.csv",
        content,
        required_columns={"id_paciente", "edad", "sexo"},
    )

    assert result.valid is True
    assert result.rows == 1
    assert result.columns == 3


def test_columnas_obligatorias_faltantes():
    content = b"id_paciente,edad\n1,30\n"

    result = dataset_validator.validate(
        "pacientes.csv",
        content,
        required_columns={"id_paciente", "edad", "sexo"},
    )

    assert result.valid is False
    assert "sexo" in result.errors[0]


def test_dataset_vacio():
    result = dataset_validator.validate(
        "pacientes.csv",
        b"",
    )

    assert result.valid is False


def test_extension_no_permitida():
    result = dataset_validator.validate(
        "pacientes.exe",
        b"contenido",
    )

    assert result.valid is False


def test_xlsx_valido():
    buffer = io.BytesIO()

    df = pd.DataFrame(
        {
            "id_paciente": [1],
            "edad": [30],
            "sexo": ["M"],
        }
    )

    df.to_excel(buffer, index=False)

    result = dataset_validator.validate(
        "pacientes.xlsx",
        buffer.getvalue(),
        required_columns={"id_paciente", "edad", "sexo"},
    )

    assert result.valid is True
    assert result.rows == 1
    assert result.columns == 3


def test_muchas_columnas():
    columns = [f"col_{i}" for i in range(101)]
    content = (
        (",".join(columns) + "\n")
        + (".".join(["x"] * 101) + "\n")
    ).encode()

    result = dataset_validator.validate(
        "datos.csv",
        content,
    )

    assert result.valid is False
    assert result.columns == 101


def test_csv_corrupto():
    content = b"a,b,c\n1,2\n3,4,5,6\n"

    result = dataset_validator.validate(
        "datos.csv",
        content,
    )

    assert result.valid is False
