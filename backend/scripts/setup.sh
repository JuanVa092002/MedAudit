#!/usr/bin/env bash
# Wrapper Linux / macOS / WSL / Git Bash (Windows)
# Uso: cd backend && bash scripts/setup.sh [--sin-modelos]
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
exec uv run python -m app.ml.scripts.setup_equipo "$@"
