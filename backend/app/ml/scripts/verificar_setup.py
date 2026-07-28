"""Verifica que el entorno local esté listo (sin depender de otra persona).

Ejemplos:
  uv run python -m app.ml.scripts.verificar_setup
  uv run python -m app.ml.scripts.verificar_setup --rol dl
  uv run python -m app.ml.scripts.verificar_setup --rol frontend
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from app.config import CSV_UNIFICADO_OFICIAL, settings

MODELOS_REQUERIDOS = {
    "zeroshot-roberta (principal)": settings.dl_roberta_path,
    "bert-espanol": settings.dl_model_path,
    "beto": settings.dl_beto_path,
    "distilbert-multilingual": settings.dl_distilbert_path,
}


def _tiene_pesos(carpeta: Path) -> bool:
    if not carpeta.is_dir():
        return False
    return any(carpeta.glob("*.bin")) or any(carpeta.glob("*.safetensors"))


def verificar(*, rol: str = "dl", estricto: bool = True) -> int:
    """
    Devuelve 0 si todo OK, 1 si falta algo corregible con comandos locales.
    """
    errores: list[str] = []
    avisos: list[str] = []
    fixes: list[str] = []

    print("=== Verificacion de entorno — Auditor Medico ===\n")

    # Dataset (todos los roles)
    if not CSV_UNIFICADO_OFICIAL.exists():
        errores.append(f"Falta dataset oficial: {CSV_UNIFICADO_OFICIAL}")
        fixes.append("git pull origin main   # el CSV va en el repo")
    else:
        print(f"[OK] Dataset: {CSV_UNIFICADO_OFICIAL.name}")

    # .env opcional
    env_path = settings.storage_dir.parent / ".env"
    if not env_path.exists():
        avisos.append("No hay .env (opcional; usa defaults de .env.example)")
        fixes.append("cp .env.example .env")
    else:
        print("[OK] .env presente")

    # Modelos DL
    if rol in {"dl", "backend", "full"}:
        faltantes: list[str] = []
        for nombre, ruta in MODELOS_REQUERIDOS.items():
            if _tiene_pesos(ruta):
                print(f"[OK] Pesos: {nombre}")
            else:
                faltantes.append(nombre)
                print(f"[FALTA] Pesos: {nombre} -> {ruta}")

        if faltantes:
            errores.append(
                f"Faltan pesos de {len(faltantes)} modelo(s). "
                "No necesitas pedirle a nadie: descargalos tu mismo."
            )
            fixes.append("uv run python -m app.ml.scripts.descargar_modelo --todos")
            if not estricto and "zeroshot-roberta (principal)" not in faltantes:
                errores.pop()
                avisos.append("Solo faltan modelos secundarios; Zero-Shot OK.")

    # Import rapido DL
    if rol in {"dl", "backend", "full"} and not errores:
        try:
            from app.ml.zeroshot_classifier import get_classifier

            c = get_classifier()
            if c.disponible:
                print("[OK] ZeroShotSemanticClassifier disponible")
            else:
                errores.append("Clasificador Zero-Shot no disponible en disco")
                fixes.append("uv run python -m app.ml.scripts.descargar_modelo --modelo roberta-biomedical")
        except Exception as exc:  # noqa: BLE001
            errores.append(f"No se pudo importar el clasificador DL: {exc}")
            fixes.append("uv sync && uv run python -m app.ml.scripts.descargar_modelo --todos")

    print()
    if avisos:
        print("--- Avisos ---")
        for a in avisos:
            print(f"  • {a}")
        print()

    if errores:
        print("--- Problemas ---")
        for e in errores:
            print(f"  ✗ {e}")
        print("\n--- Solucion (ejecuta en backend/) ---")
        for i, cmd in enumerate(dict.fromkeys(fixes), 1):
            print(f"  {i}. {cmd}")
        print("\nSi acabas de clonar, corre primero:")
        print("  bash scripts/setup.sh        # Git Bash / Linux / Mac")
        print("  powershell -File scripts/setup.ps1   # Windows PowerShell")
        return 1

    print("=== Todo listo. Puedes trabajar sin depender de otra persona. ===")
    print("\nSiguiente paso:")
    print("  uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000")
    print("  http://localhost:8000/docs")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verifica setup local del proyecto")
    parser.add_argument(
        "--rol",
        choices=["dl", "frontend", "backend", "full"],
        default="dl",
        help="dl/full exigen pesos; frontend solo dataset",
    )
    parser.add_argument(
        "--relajado",
        action="store_true",
        help="Solo exige modelo Zero-Shot principal",
    )
    args = parser.parse_args(argv)
    rol = "frontend" if args.rol == "frontend" else args.rol
    if args.rol == "frontend":
        return verificar(rol="frontend", estricto=False)
    return verificar(rol=rol, estricto=not args.relajado)


if __name__ == "__main__":
    sys.exit(main())
