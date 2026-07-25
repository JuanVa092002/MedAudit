# Models (persistencia)

Tablas SQLAlchemy → SQLite en `storage/auditoria.db`.

| Tabla | Archivo | Descripción |
|-------|---------|-------------|
| `cargas` | `carga.py` | Historial de subidas IPS y estado ETL |
| `validaciones` | `validacion.py` | Dataset unificado por línea |
| `predicciones` | `prediccion.py` | Resultados de inferencia ML/DL |
