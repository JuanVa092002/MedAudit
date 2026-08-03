# Datos

> **`others/data/datos_unificados_validaciones.csv` es la única fuente de verdad.**

| Ruta | ¿Sistema? | Uso |
|------|-----------|-----|
| `others/data/datos_unificados_validaciones.csv` | Sí | Seed, API, BI, ML (~3.240 filas) |
| `others/data_entregada_IPS/*.csv` | No | Columnas de ejemplo al subir por `POST /cargas` |
| `storage/` | Runtime | BD local / uploads (gitignored) |

## Carga IPS (`POST /cargas`)

| Archivo en repo | Nombre al subir | Obligatorio |
|-----------------|-----------------|-------------|
| `01_pacientes.csv` | `pacientes.csv` | Sí |
| `02_atenciones.csv` | `atenciones.csv` | Sí |
| `03_historia_clinica_detalle.csv` | `historia_clinica.csv` | Sí |
| `04_prefactura.csv` | `prefactura.csv` | Sí |
| `05_cruce_validacion.csv` | `cruce_validacion.csv` | No |

No uses `data_entregada_IPS` como seed. El ETL (`app/services/etl.py`) lo convierte al formato unificado.

## Alertas (0/1)

| Columna | Significado |
|---------|-------------|
| `CANTIDAD_DISCORDANTE` | Cantidades HC ≠ facturada |
| `NO_FACTURADO` | En HC sin prefactura |
| `SIN_SOPORTE_CLINICO` | Facturado sin HC |
| `DIAGNOSTICO_NO_RELACIONADO` | CIE-10 vs CUPS (knowledge) |
| `CODIGO_NO_COINCIDE` | Código inconsistente (regla + pairwise) |
| `VALIDADO` | Sin problemas |

`estado_conciliacion`: `COINCIDE` | `SOLO_HISTORIA_CLINICA` | `SOLO_PREFACTURA`.

Columnas del unificado → [others/data/README.md](../../others/data/README.md)
