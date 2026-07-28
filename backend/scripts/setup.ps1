# Wrapper Windows PowerShell
# Uso: cd backend; powershell -ExecutionPolicy Bypass -File scripts/setup.ps1 [-SinModelos]
param([switch]$SinModelos)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $Root

$argsPython = @()
if ($SinModelos) { $argsPython += "--sin-modelos" }

uv run python -m app.ml.scripts.setup_equipo @argsPython
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
