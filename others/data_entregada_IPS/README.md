# Formato de carga IPS — solo referencia de estructura

> **Este directorio NO es data del sistema.**  
> Sirve para documentar qué columnas debe traer cada CSV cuando la cajera sube archivos por `POST /api/v1/cargas`.

El dataset oficial del proyecto está en → [`../data/datos_unificados_validaciones.csv`](../data/datos_unificados_validaciones.csv)

## Archivos y nombres al subir

Los archivos en esta carpeta tienen prefijo numérico (`01_`, `02_`, …). Al subirlos por la API, deben renombrarse:

| Archivo en esta carpeta | Nombre en `POST /cargas` | Obligatorio |
|-------------------------|--------------------------|-------------|
| `01_pacientes.csv` | `pacientes.csv` | Sí |
| `02_atenciones.csv` | `atenciones.csv` | Sí |
| `03_historia_clinica_detalle.csv` | `historia_clinica.csv` | Sí |
| `04_prefactura.csv` | `prefactura.csv` | Sí |
| `05_cruce_validacion.csv` | `cruce_validacion.csv` | No |

## Columnas por archivo

### `pacientes.csv`

| Columna | Tipo | Ejemplo |
|---------|------|---------|
| `id_paciente` | string | `PAC-00001` |
| `tipo_documento` | string | `CC`, `TI`, `CE` |
| `edad` | int | `51` |
| `sexo` | string | `M`, `F` |
| `eps` | string | `Nueva EPS` |
| `tipo_afiliacion` | string | `Subsidiado`, `Contributivo` |
| `ciudad` | string | `Medellin` |

### `atenciones.csv`

| Columna | Tipo | Ejemplo |
|---------|------|---------|
| `id_atencion` | string | `ATN-000001` |
| `id_paciente` | string | `PAC-00295` |
| `fecha_atencion` | datetime/string | `2026-01-12` |
| `tipo_atencion` | string | `Urgencias` |
| `diagnostico_principal_cie10` | string | `I219` |
| `descripcion_diagnostico` | string | Texto CIE-10 |
| `medico_tratante` | string | `MED-037` |
| `sede` | string | `Sede Urgencias` |
| `eps` | string | `Nueva EPS` |

### `historia_clinica.csv`

| Columna | Tipo | Ejemplo |
|---------|------|---------|
| `id_detalle` | string | `DET-0000001` |
| `id_atencion` | string | `ATN-000001` |
| `tipo_item` | string | `consulta`, `examen`, `tratamiento` |
| `codigo_cups` | string | `890201` |
| `descripcion` | string | Descripción del procedimiento |
| `cantidad_realizada` | int | `1` |
| `fecha_registro` | datetime/string | `2026-01-12 06:00` |
| `soporte_clinico` | string | `SI`, `NO` |
| `profesional_responsable` | string | `MED-037` |

### `prefactura.csv`

| Columna | Tipo | Ejemplo |
|---------|------|---------|
| `id_prefactura` | string | `PF-0000001` |
| `id_atencion` | string | `ATN-000001` |
| `id_paciente` | string | `PAC-00295` |
| `codigo_cups_facturado` | string | `890201` |
| `descripcion_servicio_facturado` | string | Descripción facturada |
| `cantidad_facturada` | int | `1` |
| `valor_unitario` | float | `45000` |
| `valor_total` | float | `45000` |
| `fecha_facturacion` | date/string | `2026-01-15` |
| `eps` | string | `Nueva EPS` |

### `cruce_validacion.csv` (opcional)

| Columna | Tipo | Ejemplo |
|---------|------|---------|
| `id_cruce` | string | `CRZ-0000001` |
| `id_atencion` | string | `ATN-000001` |
| `id_prefactura` | string | `PF-0000001` |
| `id_detalle_hc` | string | `DET-0000001` |
| `resultado` | string | `INCONSISTENTE` |
| `tipo_alerta` | string | `CANTIDAD_DISCORDANTE` |
| `severidad` | string | `ALTA`, `MEDIA` |
| `descripcion_alerta` | string | Texto explicativo |

## Qué hace el backend al recibirlos

```text
POST /api/v1/cargas  (multipart)
        │
        ▼
Guarda en storage/uploads/{carga_id}/
        │
        ▼
ETL (app/services/etl.py) — en background
        │
        ▼
Registros con formato de datos_unificados_validaciones.csv
        │
        ▼
Disponibles en GET /api/v1/validaciones
```

## Ejemplo curl (prueba local)

```bash
curl -X POST http://localhost:8000/api/v1/cargas \
  -F "pacientes=@01_pacientes.csv;filename=pacientes.csv" \
  -F "atenciones=@02_atenciones.csv;filename=atenciones.csv" \
  -F "historia_clinica=@03_historia_clinica_detalle.csv;filename=historia_clinica.csv" \
  -F "prefactura=@04_prefactura.csv;filename=prefactura.csv"
```

Ejecutar desde esta carpeta o ajustar las rutas `@`.

## Quién debe leer esto

| Rol | Para qué |
|-----|----------|
| **Frontend** | Diseñar formulario de upload con los 4–5 archivos correctos |
| **Data Engineer** | Validar que el ETL mapea bien cada columna |
| **QA** | Casos de prueba con archivos de muestra |
| **PM** | Entender qué entrega la IPS vs qué ve el auditor en el dashboard |
