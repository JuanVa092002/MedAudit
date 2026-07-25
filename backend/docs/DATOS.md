# Datos del proyecto

Reglas claras sobre qué archivo usar y para qué.

## Regla de oro

> **`others/data/datos_unificados_validaciones.csv` es la única fuente de verdad del sistema.**

Todo lo demás (API, seed, BI, ML, schemas) se alinea con ese archivo.

## Inventario de carpetas

| Ruta | ¿Data del sistema? | Propósito |
|------|-------------------|-----------|
| `others/data/datos_unificados_validaciones.csv` | **Sí** | Dataset procesado listo para auditoría |
| `others/data_entregada_IPS/*.csv` | **No** | Referencia de estructura de archivos que sube la IPS |
| `storage/auditoria.db` | Runtime | Base generada al correr el backend |
| `storage/uploads/` | Runtime | CSV crudos de cada carga IPS |

## Dataset oficial: `datos_unificados_validaciones.csv`

| Propiedad | Valor |
|-----------|-------|
| Ubicación | `others/data/datos_unificados_validaciones.csv` |
| Filas | ~3.240 registros |
| Granularidad | Una fila = una línea unificada (detalle HC ± prefactura) |
| Uso en backend | Seed automático si la BD está vacía |
| Uso en API | Misma estructura que devuelve `GET /api/v1/validaciones` |

Documentación detallada de columnas → [../../others/data/README.md](../../others/data/README.md).

## Referencia IPS: `data_entregada_IPS/`

Archivos de **ejemplo** con la estructura que debe traer cada CSV al subir por `POST /api/v1/cargas`.

| Archivo en repo | Nombre al subir | Obligatorio |
|-----------------|-----------------|-------------|
| `01_pacientes.csv` | `pacientes.csv` | Sí |
| `02_atenciones.csv` | `atenciones.csv` | Sí |
| `03_historia_clinica_detalle.csv` | `historia_clinica.csv` | Sí |
| `04_prefactura.csv` | `prefactura.csv` | Sí |
| `05_cruce_validacion.csv` | `cruce_validacion.csv` | No |

> **No uses esta carpeta como dataset de desarrollo ni como seed.** Solo para entender columnas y probar el ETL.

Documentación de columnas → [../../others/data_entregada_IPS/README.md](../../others/data_entregada_IPS/README.md).

## Estados de conciliación

Valores en `estado_conciliacion` del dataset unificado:

| Estado | Significado |
|--------|-------------|
| `COINCIDE` | HC y prefactura emparejados (mismo `id_atencion` + CUPS) |
| `SOLO_HISTORIA_CLINICA` | Detalle en HC sin prefactura → flag `NO_FACTURADO` |
| `SOLO_PREFACTURA` | Línea facturada sin detalle HC → flag `SIN_SOPORTE_CLINICO` |

## Banderas de inconsistencia

| Columna CSV | Tipo | Significado |
|-------------|------|-------------|
| `CANTIDAD_DISCORDANTE` | 0/1 | Cantidades HC vs facturada no coinciden |
| `NO_FACTURADO` | 0/1 | Procedimiento en HC sin facturar |
| `SIN_SOPORTE_CLINICO` | 0/1 | Facturado sin soporte en HC |
| `VALIDADO` | 0/1 | Sin problemas detectados |
| `inconsistencia` | SI/NO | Resumen binario |

En la API también existen como objeto anidado `flags` (booleanos) y campos derivados `alerta_principal` / `severidad`.

## Flujo ETL (carga IPS → unificado)

```text
pacientes.csv ──────┐
atenciones.csv ─────┤
historia_clinica.csv├──► merge por id_atencion + codigo_cups ──► formato unificado
prefactura.csv ─────┘
```

Implementación: `app/services/etl.py`

## Cómo consumir los datos

| Rol | Cómo obtener los datos |
|-----|------------------------|
| Frontend | `GET /api/v1/validaciones`, `/resumen` |
| ML | `GET /api/v1/validaciones/export?format=csv` |
| BI | Misma URL de export o conectar a la API |
| Análisis local | Leer directamente `others/data/datos_unificados_validaciones.csv` |
