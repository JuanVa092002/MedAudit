# Empieza aquí — sin depender de Juan

Guía de **5 minutos** para Windows, Linux (cualquier distro), macOS y WSL.

## Regla de oro

| En GitHub | En tu PC (una vez) |
|-----------|-------------------|
| Código, datos, scripts | `setup` (ver tabla abajo) |
| **No** pesos de modelos (~2 GB) | El script los baja de Hugging Face |

**No hace falta que nadie suba `.bin` a Git.** Cada quien descarga con el script oficial del repo.

---

## Paso 0 — Instalar `uv` (solo la primera vez)

| Sistema | Comando |
|---------|---------|
| **Linux** (Ubuntu, Debian, Fedora, Arch, etc.) | `curl -LsSf https://astral.sh/uv/install.sh \| sh` |
| **WSL** (Ubuntu en Windows) | Igual que Linux ↑ |
| **macOS** | Igual que Linux ↑ |
| **Windows PowerShell** | `irm https://astral.sh/uv/install.ps1 \| iex` |
| **Windows Git Bash** | Igual que Linux ↑ |

Cierra y abre la terminal después. Verifica: `uv --version`

Docs: https://docs.astral.sh/uv/getting-started/installation/

---

## Paso 1 — Setup del proyecto (elige tu terminal)

Todos hacen lo mismo por dentro (`setup_equipo.py`). Elige **una** fila:

| Sistema | Terminal | Comando (desde `backend/`) |
|---------|----------|---------------------------|
| Linux | bash / zsh / fish | `bash scripts/setup.sh` |
| WSL | bash | `bash scripts/setup.sh` |
| macOS | Terminal | `bash scripts/setup.sh` |
| Windows | **PowerShell** | `powershell -ExecutionPolicy Bypass -File scripts\setup.ps1` |
| Windows | **Git Bash** | `bash scripts/setup.sh` |
| Windows | **CMD** | `scripts\setup.bat` |

**Comando universal** (funciona en todos si ya tienes `uv`):

```bash
cd backend
uv run python -m app.ml.scripts.setup_equipo
```

Eso hace: `uv sync` → `.env` → descarga 4 modelos → verificación.

### Sin modelos DL (frontend / data / BI)

Añade `--sin-modelos` (o `-SinModelos` en PowerShell):

```bash
bash scripts/setup.sh --sin-modelos
uv run python -m app.ml.scripts.setup_equipo --sin-modelos
```

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1 -SinModelos
```

---

## ¿Algo falló?

```bash
cd backend
uv run python -m app.ml.scripts.verificar_setup
```

El script te dice **exactamente qué comando correr**. No llames a nadie para “subir pesos”.

| Problema | Solución |
|----------|----------|
| Faltan modelos | `uv run python -m app.ml.scripts.descargar_modelo --todos` |
| Falta `uv` | Tabla del Paso 0 |
| Falta dataset | `git pull origin main` |
| `setup.sh: bad interpreter` en Windows | Usa Git Bash o PowerShell; el repo fuerza LF en `.sh` |
| Error compilando paquetes en Linux | `sudo apt install build-essential` (Debian/Ubuntu) o equivalente en tu distro |
| API no arranca | `uv sync` + `verificar_setup` |

---

## Arrancar la API (igual en todos los SO)

```bash
cd backend
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

| Recurso | URL |
|---------|-----|
| Swagger | http://localhost:8000/docs |
| Inferencia semántica | `POST /api/v1/inferencia/semantica` |
| Inferencia por atención | `POST /api/v1/inferencia/dl` |

---

## Arrancar el frontend (Angular)

Con la API en `:8000`, en otra terminal:

```bash
cd Frontend/Frontend
npm install
npm start
```

| Recurso | URL |
|---------|-----|
| App | http://localhost:4200 |
| Nueva auditoría | Upload CSV (unificado o 4 archivos IPS) → processing → resultado |

El frontend llama a `http://localhost:8000/api/v1` (CORS ya incluye `:4200`). Solo se aceptan archivos **CSV**.

---

## Más documentación

- [backend/docs/SETUP_EQUIPO.md](backend/docs/SETUP_EQUIPO.md) — detalle técnico y Git
- [backend/docs/INFERENCIA_ZEROSHOT.md](backend/docs/INFERENCIA_ZEROSHOT.md) — Capa 2 Zero-Shot
- [backend/app/ml/README.md](backend/app/ml/README.md) — modelos y evaluación
