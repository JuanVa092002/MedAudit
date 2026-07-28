# Setup para el equipo — qué está en Git y qué descargar

Guía para que **Frontend, DL, Data y Backend** trabajen sin depender de tu máquina local.

## Qué SÍ está en GitHub (todos lo tienen al clonar)

| Área | Contenido |
|------|-----------|
| **Código backend** | API FastAPI, reglas, adapters DL, Zero-Shot, tests |
| **Dataset oficial** | `others/data/datos_unificados_validaciones.csv` (~1.3 MB) |
| **Data IPS (referencia)** | `others/data_entregada_IPS/*.csv` |
| **Scripts ETL / validación** | `others/important/*.py`, `TablaReferencia_CUPS__1.xlsx` |
| **Metadatos de modelos** | `config.json`, `vocab`, `tokenizer` en cada carpeta bajo `app/ml/models/` |
| **Script de descarga** | `app/ml/scripts/descargar_modelo.py` |
| **Benchmark de referencia** | `app/ml/results/reference/` (métricas acordadas del equipo) |
| **Docs** | `backend/docs/`, `app/ml/README.md`, `INFERENCIA_ZEROSHOT.md` |
| **Dependencias** | `pyproject.toml`, `uv.lock` |

## Qué NO está en Git (y por qué)

| Qué | Por qué | Cómo lo obtiene el equipo |
|-----|---------|---------------------------|
| **Pesos HF** (`*.bin`, `*.safetensors`) | ~2 GB total; GitHub rechaza archivos >100 MB | Ver sección abajo |
| `.env` | Secretos | Copiar de `.env.example` |
| `backend/storage/*.db` | BD local de cada dev | Se crea al arrancar la API |
| Reportes `eval_*.json` locales | Corridas personales | Opcional; benchmark en `reference/` |

## Onboarding rápido (cualquier rol)

### Requisito previo (una vez por máquina)

| SO | Instalar `uv` |
|----|---------------|
| Linux / WSL / macOS / Git Bash | `curl -LsSf https://astral.sh/uv/install.sh \| sh` |
| Windows PowerShell | `irm https://astral.sh/uv/install.ps1 \| iex` |

### Setup (elige tu terminal)

| SO | Comando en `backend/` |
|----|------------------------|
| Linux (Ubuntu, Fedora, Arch, …) | `bash scripts/setup.sh` |
| WSL | `bash scripts/setup.sh` |
| Windows PowerShell | `powershell -ExecutionPolicy Bypass -File scripts\setup.ps1` |
| Windows Git Bash | `bash scripts/setup.sh` |
| Windows CMD | `scripts\setup.bat` |
| **Cualquiera** | `uv run python -m app.ml.scripts.setup_equipo` |

```bash
git clone https://github.com/Team-Kamui/Capstone_Project.git
cd Capstone_Project/backend
bash scripts/setup.sh
```

Frontend / Data sin modelos DL: añade `--sin-modelos` (o `-SinModelos` en PowerShell).

Si algo falla, **no llames a nadie para subir archivos** — corre el verificador:

```bash
uv run python -m app.ml.scripts.verificar_setup
```

Te indica el comando exacto (descarga HF, `git pull`, etc.).

### Problemas frecuentes cross-platform

| Síntoma | Causa | Fix |
|---------|-------|-----|
| `bad interpreter` al correr `.sh` en Windows | CRLF en el script | Usa Git Bash o PowerShell; el repo tiene `.gitattributes` con LF |
| `uv: command not found` tras instalar | PATH no actualizado | Cierra terminal y abre otra |
| Fallo al instalar dependencias en Linux | Falta compilador | Debian/Ubuntu: `sudo apt install build-essential` |
| Descarga HF lenta o timeout | Red / firewall | Reintentar; opcional `export HF_HUB_ENABLE_HF_TRANSFER=1` |

### Manual (equivalente al script)

```bash
git clone https://github.com/Team-Kamui/Capstone_Project.git
cd Capstone_Project/backend
uv sync
cp .env.example .env   # si hace falta
```

### Equipo Deep Learning (obligatorio tras clonar)

```bash
cd backend
uv run python -m app.ml.scripts.descargar_modelo --todos
```

Esto baja ~2 GB en `app/ml/models/` (4 modelos). Sin esto, inferencia y tests `@slow` fallan.

Modelos:

| ID | Repo HF |
|----|---------|
| `zeroshot-roberta` | PlanTL-GOB-ES/roberta-base-biomedical-clinical-es |
| `bert-espanol` | hiiamsid/sentence_similarity_spanish_es |
| `beto` | dccuchile/bert-base-spanish-wwm-uncased |
| `distilbert-multilingual` | distilbert/distilbert-base-multilingual-cased |

### Verificar instalación DL

```bash
uv run python -m app.ml.scripts.verificar_setup
uv run python -m app.ml.scripts.evaluar_modelos --listar
uv run pytest tests/test_zeroshot_classifier.py -q -m "not slow"
uv run uvicorn app.main:app --reload
```

### Frontend

```bash
# API en http://localhost:8000/docs
curl http://localhost:8000/api/v1/validaciones/resumen
curl -X POST http://localhost:8000/api/v1/inferencia/semantica \
  -H "Content-Type: application/json" \
  -d '{"diagnostico":"Infarto agudo del miocardio","procedimiento":"Angioplastia coronaria"}'
```

### Data / export

```bash
curl "http://localhost:8000/api/v1/validaciones/export?format=csv" -o export.csv
```

## Subir cambios sin bloquear al equipo

```bash
git add -A
git status   # confirmar que NO aparecen .bin, .safetensors, .env, .venv
git commit -m "tu mensaje"
git push origin main
```

## Si el equipo necesita pesos en Git (opcional avanzado)

Solo si todos acuerdan y tienen Git LFS:

```bash
git lfs install
git lfs track "backend/app/ml/models/**/*.bin"
git lfs track "backend/app/ml/models/**/*.safetensors"
```

Sin LFS, **el script de descarga es el camino oficial** del proyecto.
