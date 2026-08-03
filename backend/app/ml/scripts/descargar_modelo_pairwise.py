"""Descarga y descomprime el cross-encoder pairwise definitivo (CODIGO_NO_COINCIDE).

El modelo entrenado (~485 MB) no se commitea en git: este script lo
descarga desde Google Drive durante el setup del equipo, de modo que un
clone fresco pueda inferir sin re-entrenar.

Usa ``gdown`` (no es dependencia permanente; el setup lo invoca con
``uv run --with gdown``).

Uso::

    uv run --with gdown python -m app.ml.scripts.descargar_modelo_pairwise
    uv run --with gdown python -m app.ml.scripts.descargar_modelo_pairwise --forzar
"""

from __future__ import annotations

import argparse
import shutil
import tempfile
import zipfile
from pathlib import Path

RAIZ_PROYECTO = Path(__file__).resolve().parents[4]
DESTINO = (
    RAIZ_PROYECTO / "others" / "data" / "cups_retrieval"
    / "pairwise_definitivo" / "modelo"
)

# https://drive.google.com/file/d/1VLIZUHPMg9-9Dpxo7hxsxKGNHWX8Tqw4/view?usp=sharing
FILE_ID = "1VLIZUHPMg9-9Dpxo7hxsxKGNHWX8Tqw4"

_ARCHIVOS_ESPERADOS = (
    "config.json",
    "model.safetensors",
    "tokenizer_config.json",
    "tokenizer.json",
)


def _ya_descargado(destino: Path) -> bool:
    return all((destino / f).exists() for f in _ARCHIVOS_ESPERADOS)


def descargar_modelo_pairwise(
    *, file_id: str = FILE_ID, destino: Path = DESTINO, forzar: bool = False
) -> Path:
    if _ya_descargado(destino) and not forzar:
        print(f"[pairwise] Modelo ya presente en {destino} - se omite la descarga.")
        return destino

    if forzar and destino.exists():
        print(f"[pairwise] --forzar: borrando {destino} previo...")
        shutil.rmtree(destino, ignore_errors=True)

    try:
        import gdown  # type: ignore[import-not-found]
    except ImportError as e:
        raise SystemExit(
            "[pairwise] Falta 'gdown'. Corre el setup con:\n"
            "  uv run --with gdown python -m app.ml.scripts.descargar_modelo_pairwise"
        ) from e

    destino.mkdir(parents=True, exist_ok=True)
    url = f"https://drive.google.com/uc?id={file_id}"
    zip_path = destino.parent / "modelo_pairwise.zip"

    print(f"[pairwise] Descargando cross-encoder desde Google Drive -> {destino}")
    gdown.download(url, str(zip_path), quiet=False)

    print("[pairwise] Descomprimiendo...")
    tmp = Path(tempfile.mkdtemp(prefix="pairwise_"))
    try:
        with zipfile.ZipFile(zip_path) as z:
            z.extractall(tmp)
        candidatos = list(tmp.rglob("model.safetensors"))
        if not candidatos:
            raise RuntimeError(
                f"Zip sin model.safetensors: {zip_path} (¿ID de Drive correcto?)"
            )
        src = candidatos[0].parent
        destino.mkdir(parents=True, exist_ok=True)
        for f in src.iterdir():
            shutil.move(str(f), str(destino / f.name))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        zip_path.unlink(missing_ok=True)

    if not _ya_descargado(destino):
        faltan = [f for f in _ARCHIVOS_ESPERADOS if not (destino / f).exists()]
        raise RuntimeError(f"[pairwise] Descarga incompleta, faltan: {faltan}")
    print(f"[pairwise] Listo: modelo en {destino}")
    return destino


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Descarga el cross-encoder pairwise desde Google Drive"
    )
    parser.add_argument(
        "--forzar",
        action="store_true",
        help="Re-descarga aunque model.safetensors ya exista",
    )
    args = parser.parse_args()
    descargar_modelo_pairwise(forzar=args.forzar)


if __name__ == "__main__":
    main()
