# Deploy — Docker (GHCR) + EC2 + Vercel

```text
push main (backend/**) → GHCR → EC2 (Compose) → Cloudflare Tunnel
                                              ↑
                              Vercel (Angular) + Postgres (Neon/Supabase)
```

## Imagen

CI: [`.github/workflows/publish-medic-auditor-api.yml`](../../.github/workflows/publish-medic-auditor-api.yml)  
Tags: `latest`, `sha-<corto>`. Pesos DL **no** van en la imagen.

En el host: `uv sync` instala **torch+CUDA** (índice `pytorch-cu130`).  
En Docker/EC2 el Dockerfile fuerza **torch+cpu** (sin wheels nvidia ~4–6 GB).

```bash
# Build local (raíz del monorepo)
docker build -f backend/Dockerfile -t medic-auditor-api .
```

## EC2

Variables en `.env` junto al compose:

| Variable | Valor |
|----------|-------|
| `DATABASE_URL` | `postgresql+psycopg://...` (no SQLite) |
| `CORS_ORIGINS` | `https://auditor-medico-kamui.vercel.app,http://localhost:4200` |
| `DOWNLOAD_MODELS` | `1` solo el primer arranque si falta el volumen pairwise |

```bash
docker compose -f docker-compose.prod.yml pull
DOWNLOAD_MODELS=1 docker compose -f docker-compose.prod.yml up -d   # 1ª vez
docker compose -f docker-compose.prod.yml up -d
curl http://127.0.0.1:8000/health
```

## Vercel

| Variable | Ejemplo |
|----------|---------|
| `API_URL` | `https://tu-api/api/v1` |
| `HEALTH_URL` | `https://tu-api/health` (opcional) |

## Si falla CORS / API

- Origen de Vercel ausente en `CORS_ORIGINS`
- `API_URL` en `http://` en producción
- Tunnel / security group sin exponer el contenedor
