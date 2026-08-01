# Schemas (contratos de la API)

Modelos Pydantic = lo que Frontend, BI y ML ven en JSON.

| Archivo | Contenido |
|---------|-----------|
| `carga.py` | Respuestas de cargas y errores ETL |
| `validacion.py` | Registro unificado y resumen |
| `inferencia.py` | Estado de modelos (`/inferencia/status`) |
| `health.py` | Salud de la API |

> Si cambias un schema, avisa al equipo: puede romper clientes.
