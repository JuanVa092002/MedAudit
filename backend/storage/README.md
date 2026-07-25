# Storage (no es código)

Datos locales generados en runtime. **No subas esto al repo.**

| Ruta | Descripción |
|------|-------------|
| `auditoria.db` | Base SQLite generada al arrancar |
| `uploads/{carga_id}/` | CSV crudos subidos por la IPS |

En Render u otros hosts con filesystem efímero, estos archivos se pierden al reiniciar. Para producción usar Postgres u otro almacenamiento persistente.
