@echo off
REM Setup backend — Windows CMD (sin PowerShell)
cd /d "%~dp0.."
uv run python -m app.ml.scripts.setup_equipo %*
