from pathlib import Path

import pytest

from Security.storage.secure_storage import (
    SecureStorage,
    SecureStorageError,
)


storage = SecureStorage()


def test_guardar_archivo_valido(tmp_path: Path):
    upload_dir = tmp_path / "carga-001"
    content = b"id_paciente,nombre\n1,Liliana\n"

    result = storage.save(
        upload_dir=upload_dir,
        filename="pacientes.csv",
        content=content,
    )

    assert result.exists()
    assert result.read_bytes() == content
    assert result.parent == upload_dir


def test_rechaza_nombre_con_ruta(tmp_path: Path):
    with pytest.raises(SecureStorageError):
        storage.save(
            upload_dir=tmp_path,
            filename="../pacientes.csv",
            content=b"contenido",
        )


def test_rechaza_ruta_absoluta(tmp_path: Path):
    with pytest.raises(SecureStorageError):
        storage.save(
            upload_dir=tmp_path,
            filename="/tmp/pacientes.csv",
            content=b"contenido",
        )


def test_rechaza_archivo_vacio(tmp_path: Path):
    with pytest.raises(SecureStorageError):
        storage.save(
            upload_dir=tmp_path,
            filename="pacientes.csv",
            content=b"",
        )


def test_crea_directorio_de_carga(tmp_path: Path):
    upload_dir = tmp_path / "carga-001"

    result = storage.save(
        upload_dir=upload_dir,
        filename="pacientes.csv",
        content=b"contenido",
    )

    assert upload_dir.exists()
    assert result.exists()


def test_no_sale_del_directorio_de_carga(tmp_path: Path):
    upload_dir = tmp_path / "carga-001"

    with pytest.raises(SecureStorageError):
        storage.save(
            upload_dir=upload_dir,
            filename="subdir/../../pacientes.csv",
            content=b"contenido",
        )
