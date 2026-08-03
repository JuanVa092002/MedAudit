from Security.validation.file_validator import FileValidator


validator = FileValidator()


def test_archivo_csv_valido():
    result = validator.validate(
        filename="pacientes.csv",
        content=b"id_paciente,nombre\n1,Liliana\n",
        content_type="text/csv",
    )

    assert result.valid is True
    assert result.errors == ()


def test_archivo_xlsx_valido():
    result = validator.validate(
        filename="pacientes.xlsx",
        content=b"contenido",
        content_type=(
            "application/"
            "vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        ),
    )

    assert result.valid is True


def test_archivo_vacio():
    result = validator.validate(
        filename="pacientes.csv",
        content=b"",
        content_type="text/csv",
    )

    assert result.valid is False
    assert "El archivo está vacío." in result.errors


def test_extension_no_permitida():
    result = validator.validate(
        filename="pacientes.exe",
        content=b"contenido",
        content_type="application/octet-stream",
    )

    assert result.valid is False


def test_archivo_sin_extension():
    result = validator.validate(
        filename="pacientes",
        content=b"contenido",
        content_type="text/csv",
    )

    assert result.valid is False


def test_path_traversal():
    result = validator.validate(
        filename="../pacientes.csv",
        content=b"contenido",
        content_type="text/csv",
    )

    assert result.valid is False


def test_mime_no_permitido():
    result = validator.validate(
        filename="pacientes.csv",
        content=b"contenido",
        content_type="application/pdf",
    )

    assert result.valid is False