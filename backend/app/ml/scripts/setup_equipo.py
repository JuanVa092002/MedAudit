"""Setup cross-platform del backend (Windows, Linux, macOS, WSL).

Un solo comando en cualquier SO (solo requiere tener `uv` instalado):

  cd backend
  uv run python -m app.ml.scripts.setup_equipo

Opciones:
  --sin-modelos   Omite descarga de pesos HF (~2 GB)
"""

from __future__ import annotations

import argparse
import platform
import shutil
import subprocess
import sys
from pathlib import Path

RAIZ_BACKEND = Path(__file__).resolve().parents[3]


def _mensaje_instalar_uv() -> None:
    sistema = platform.system()
    print("\nERROR: 'uv' no esta en el PATH.")
    print("Instala uv una sola vez: https://docs.astral.sh/uv/getting-started/installation/\n")
    if sistema == "Windows":
        print("  PowerShell (Windows nativo):")
        print('    powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"')
        print("\n  Git Bash / WSL (mismo comando que Linux):")
        print('    curl -LsSf https://astral.sh/uv/install.sh | sh')
    else:
        print("  Linux / macOS / WSL:")
        print("    curl -LsSf https://astral.sh/uv/install.sh | sh")
        print("\n  O con pipx:")
        print("    pipx install uv")
        print("\n  Distros Debian/Ubuntu (alternativa):")
        print("    sudo apt update && sudo apt install -y curl")
        print('    curl -LsSf https://astral.sh/uv/install.sh | sh')
    print("\nCierra y abre la terminal, luego vuelve a correr el setup.")


def _run(cmd: list[str], *, cwd: Path) -> None:
    print(f"  $ {' '.join(cmd)}")
    subprocess.run(cmd, cwd=cwd, check=True)


def setup(*, sin_modelos: bool = False) -> int:
    print("==============================================")
    print(" Setup Auditor Medico — backend/")
    print(f" SO: {platform.system()} {platform.release()} ({platform.machine()})")
    print("==============================================")

    if shutil.which("uv") is None:
        _mensaje_instalar_uv()
        return 1

    print("\n[1/4] Instalando dependencias (uv sync)...")
    _run(["uv", "sync"], cwd=RAIZ_BACKEND)

    print("\n[2/4] Configuracion .env...")
    env_path = RAIZ_BACKEND / ".env"
    ejemplo = RAIZ_BACKEND / ".env.example"
    if not env_path.exists():
        if not ejemplo.exists():
            print("  AVISO: no hay .env.example; continuando con defaults")
        else:
            env_path.write_text(ejemplo.read_text(encoding="utf-8"), encoding="utf-8")
            print("  Creado .env desde .env.example")
    else:
        print("  .env ya existe")

    if sin_modelos:
        print("\n[3/4] Omitiendo modelos (--sin-modelos)")
        rol = "frontend"
    else:
        print("\n[3/4] Descargando modelos Deep Learning (~2 GB, 5-15 min)...")
        print("      (Desde Hugging Face — no necesitas pesos en Git)")
        _run(
            ["uv", "run", "python", "-m", "app.ml.scripts.descargar_modelo", "--todos"],
            cwd=RAIZ_BACKEND,
        )
        print("\n      Descargando cross-encoder pairwise (~485 MB, Google Drive)...")
        print("      (Modelo fine-tuneado CODIGO_NO_COINCIDE — no se commitea en Git)")
        _run(
            [
                "uv", "run", "--with", "gdown", "python",
                "-m", "app.ml.scripts.descargar_modelo_pairwise",
            ],
            cwd=RAIZ_BACKEND,
        )
        rol = "dl"

    print("\n[4/4] Verificando entorno...")
    _run(
        ["uv", "run", "python", "-m", "app.ml.scripts.verificar_setup", "--rol", rol],
        cwd=RAIZ_BACKEND,
    )

    print("\nListo. Arranca la API:")
    print("  uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000")
    print("  http://localhost:8000/docs")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Setup cross-platform del backend (Windows, Linux, WSL)"
    )
    parser.add_argument(
        "--sin-modelos",
        action="store_true",
        help="Omite descarga de pesos HF (frontend/data)",
    )
    args = parser.parse_args(argv)
    try:
        return setup(sin_modelos=args.sin_modelos)
    except subprocess.CalledProcessError as exc:
        print(f"\nERROR: fallo el comando (codigo {exc.returncode})")
        print("Revisa el mensaje arriba o corre:")
        print("  uv run python -m app.ml.scripts.verificar_setup")
        return exc.returncode or 1
    except KeyboardInterrupt:
        print("\nCancelado.")
        return 130


if __name__ == "__main__":
    sys.exit(main())
