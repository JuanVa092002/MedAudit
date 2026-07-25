# API HTTP v1

Endpoints que consumen Frontend, BI y herramientas externas.

| Archivo | Responsabilidad |
|---------|-----------------|
| `router.py` | Monta todos los routers |
| `health.py` | Salud y metadata |
| `cargas.py` | Upload IPS + estado ETL |
| `validaciones.py` | Data, resumen, schema, export, CRUD |
| `inferencia.py` | Predicciones ML/DL |
| `modelos.py` | Catálogo de modelos |

Contratos JSON → [`app/schemas/`](../../schemas/README.md)

Documentación interactiva → http://localhost:8000/docs
