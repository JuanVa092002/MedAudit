# Schemas (contratos de la API)

Modelos Pydantic = lo que Frontend, BI y ML ven en JSON.

| Archivo | Contenido |
|---------|-----------|
| `carga.py` | Respuestas de cargas y errores ETL |
| `validacion.py` | Registro unificado, resumen, actualización |
| `inferencia.py` | Solicitud y respuesta de inferencia |
| `health.py` | Salud y metadata de la API |

> Si cambias un schema, avisa al equipo: puede romper clientes.
