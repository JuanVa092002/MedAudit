# Deploy producción — Docker (GHCR) + AWS EC2

Checklist para conectar el frontend en Vercel con la API en EC2.

## Arquitectura

```text
GitHub Actions (push main + paths backend/**)
        │
        ▼
   GHCR: medic-auditor-api
        │  docker pull
        ▼
   AWS EC2 (Docker Compose) :8000
        │  Cloudflare Tunnel + TLS
        ▼
   https://medic-auditor-api.<dominio>
        ▲
Vercel (Angular) ── API_URL / CORS
Supabase ──── DATABASE_URL
```

## 1. Imagen (`medic-auditor-api`)

Publicada automáticamente por [`.github/workflows/publish-medic-auditor-api.yml`](../../.github/workflows/publish-medic-auditor-api.yml) cuando hay push a `main` que toca:

- `backend/**`
- `others/data/cups.csv` o `datos_unificados_validaciones.csv`
- el propio workflow

Tags: `latest`, `sha-<corto>`.

```bash
# Build local (desde la raíz del monorepo)
docker build -f backend/Dockerfile -t medic-auditor-api .
```

Los pesos DL (~GB) **no** van en la imagen: se montan en un volumen o se descargan una vez con `DOWNLOAD_MODELS=1`.

## 2. Backend en EC2

### Variables (archivo `.env` junto al compose)

| Variable | Valor |
|----------|-------|
| `DATABASE_URL` | `postgresql+psycopg://...` (Supabase; no SQLite) |
| `CORS_ORIGINS` | `https://auditor-medico-kamui.vercel.app,http://localhost:4200` |
| `DOWNLOAD_MODELS` | `1` solo en el primer arranque si el volumen pairwise está vacío |

### Arranque

```bash
# En la instancia (Docker + Compose instalados)
mkdir -p ~/medic-auditor && cd ~/medic-auditor
# Copiá backend/docker-compose.prod.yml y creá .env

# Si el paquete GHCR es privado:
echo "$GHCR_TOKEN" | docker login ghcr.io -u TU_USUARIO --password-stdin

docker compose -f docker-compose.prod.yml pull
DOWNLOAD_MODELS=1 docker compose -f docker-compose.prod.yml up -d   # 1ª vez
docker compose -f docker-compose.prod.yml up -d                     # siguientes
```

Health: `curl http://127.0.0.1:8000/health`

Detrás de Cloudflare Tunnel (o ALB), exponé HTTPS y usá esa URL en Vercel (`API_URL`).

### Redeploy tras un nuevo push a `main`

```bash
docker compose -f docker-compose.prod.yml pull
docker compose -f docker-compose.prod.yml up -d
```

## 3. Frontend — Vercel

| Variable | Production | Ejemplo |
|----------|------------|---------|
| `API_URL` | **Sí** | `https://medic-auditor-api.tudominio/api/v1` |
| `HEALTH_URL` | Opcional | `https://medic-auditor-api.tudominio/health` |

Tras cambiar variables: Redeploy.

## 4. Verificación

1. `curl https://TU-API/health` → `{"status":"ok",...}`
2. UI en Vercel → badge API en verde
3. Nueva auditoría (CSV) → processing → result

## 5. CORS — errores frecuentes

- Falta el origen de Vercel en `CORS_ORIGINS`
- `API_URL` en `http://` en vez de `https://`
- Security group / Tunnel sin exponer el puerto del contenedor
