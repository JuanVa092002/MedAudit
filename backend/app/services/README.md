# Lógica de negocio

Sin FastAPI aquí: solo reglas y orquestación.

| Archivo | Responsabilidad |
|---------|-----------------|
| `cargas.py` | Crear carga, guardar archivos, lanzar ETL |
| `etl.py` | Transformar CSV crudos → registros unificados |
| `seed.py` | Sembrar BD desde `others/data/datos_unificados_validaciones.csv` |
| `validaciones.py` | Consultas, filtros, resumen, mapeo a schemas |
| `rules.py` | Banderas de inconsistencia y alertas por reglas |

Inferencia de modelos → [`app/ml/`](../ml/README.md)
