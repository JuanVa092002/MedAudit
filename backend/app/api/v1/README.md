# API HTTP v1

Endpoints que consume el Frontend (flujo de auditoría).

| Archivo | Responsabilidad |
|---------|-----------------|
| `router.py` | Monta todos los routers |
| `health.py` | Salud (`/health`) |
| `cargas.py` | Upload IPS + estado ETL |
| `validaciones.py` | Lista, resumen, export (con IA) |
| `inferencia.py` | Estado de modelos (`/status`) |

Contratos JSON → [`app/schemas/`](../../schemas/README.md)

Documentación interactiva → http://localhost:8000/docs
