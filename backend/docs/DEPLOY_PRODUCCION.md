# Deploy producción — Frontend (Vercel) + Backend/DL (AWS)

Checklist para conectar **https://auditor-medico-kamui.vercel.app** con la API en AWS.

## Arquitectura

```text
Vercel (Angular)          AWS (FastAPI + DL)
auditor-medico-kamui  →   ALB / API Gateway / EC2 :443
     │                         │
     └── API_URL ──────────────┘
     └── CORS ←────────────────┘
```

## 1. Frontend — Vercel

Proyecto: **auditor-medico-kamui**  
Dashboard: https://vercel.com/juan-carlos-pastas-valencias-projects/auditor-medico-kamui/settings/environment-variables

| Variable | Production | Ejemplo |
|----------|------------|---------|
| `API_URL` | **Sí** | `https://api.tudominio.com/api/v1` |
| `HEALTH_URL` | Opcional | `https://api.tudominio.com/health` (se deduce de `API_URL` si falta) |

Tras cambiar variables: **Deployments → Redeploy** (o push a `main` si Git está conectado).

El build ejecuta `scripts/set-env.mjs`, que escribe `environment.production.ts` y `public/config.json`.

### CLI (alternativa)

```bash
cd Frontend/Frontend
printf '%s' 'https://TU-API-AWS/api/v1' | npx vercel env add API_URL production
npx vercel deploy --prod
```

## 2. Backend — AWS

Variables mínimas en el servicio (ECS, EC2, Elastic Beanstalk, etc.):

| Variable | Valor |
|----------|-------|
| `CORS_ORIGINS` | `https://auditor-medico-kamui.vercel.app,http://localhost:4200` |
| `DATABASE_URL` | Postgres/RDS (no SQLite en producción) |
| `STORAGE_DIR` | Volumen persistente o S3 (uploads) |

Arranque:

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Detrás de ALB/API Gateway, expón HTTPS y usa esa URL en `API_URL` de Vercel.

### Modelos DL en AWS

Los pesos (~2 GB) no van en Git. En el servidor:

```bash
uv run python -m app.ml.scripts.setup_equipo
```

O monta los modelos en un volumen EFS y apunta `dl_*_path` en config.

## 3. Verificación end-to-end

1. `curl https://TU-API-AWS/health` → `{"status":"ok",...}`
2. Abre https://auditor-medico-kamui.vercel.app/home → badge **API** en verde
3. Nueva auditoría (CSV) → processing → result con datos reales

## 4. CORS — errores frecuentes

Si la UI carga pero las métricas fallan:

- Falta `https://auditor-medico-kamui.vercel.app` en `CORS_ORIGINS` del backend
- `API_URL` en Vercel apunta a `http://` en vez de `https://`
- El backend no es accesible públicamente (security group / firewall)

## 5. Orden recomendado de deploy

1. Desplegar backend + DL en AWS y anotar URL pública HTTPS
2. Configurar `CORS_ORIGINS` en AWS
3. Configurar `API_URL` en Vercel y redeploy
4. Probar flujo completo desde la UI
