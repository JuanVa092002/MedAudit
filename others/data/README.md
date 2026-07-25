# Dataset oficial — `datos_unificados_validaciones.csv`

**Única fuente de verdad** del proyecto. El backend, la API, BI y ML deben alinearse con este archivo.

## Archivo

| Propiedad | Valor |
|-----------|-------|
| Ruta | `others/data/datos_unificados_validaciones.csv` |
| Filas | ~3.240 |
| Encoding | UTF-8 |
| Separador | coma (`,`) |
| Granularidad | **Una fila = una línea unificada** (detalle HC ± prefactura) |

## Uso en el sistema

| Consumidor | Cómo lo usa |
|------------|-------------|
| Backend (seed) | Carga automática al arrancar si `auditoria.db` está vacía |
| API | `GET /api/v1/validaciones` devuelve la misma estructura + campos extra (`id`, `carga_id`, `flags`) |
| BI | `GET /api/v1/validaciones/export?format=csv` |
| ML | Export CSV/JSON o lectura directa del archivo |
| Frontend | Consume la API (no leer el CSV directamente en producción) |

## Columnas

### Banderas (0 o 1)

| Columna | Descripción |
|---------|-------------|
| `CANTIDAD_DISCORDANTE` | Cantidad HC ≠ cantidad facturada |
| `NO_FACTURADO` | Detalle clínico sin prefactura |
| `SIN_SOPORTE_CLINICO` | Prefactura sin detalle HC |
| `VALIDADO` | Sin problemas detectados |

### Historia clínica

| Columna | Descripción |
|---------|-------------|
| `id_detalle` | ID del detalle HC (ej. `DET-0000001`) |
| `id_atencion` | ID de la atención (ej. `ATN-000001`) |
| `tipo_item` | consulta, examen, tratamiento, etc. |
| `codigo_cups` | Código CUPS del procedimiento |
| `descripcion` | Descripción del procedimiento |
| `cantidad_realizada` | Cantidad registrada en HC |
| `fecha_registro` | Fecha del registro clínico |
| `soporte_clinico` | `SI` / `NO` |
| `profesional_responsable` | ID del profesional |

### Prefactura

| Columna | Descripción |
|---------|-------------|
| `id_prefactura` | ID de la línea de prefactura |
| `id_paciente_prefactura` | Paciente facturado |
| `codigo_cups_facturado` | CUPS facturado |
| `descripcion_servicio_facturado` | Descripción facturada |
| `cantidad_facturada` | Cantidad facturada |
| `valor_unitario` | Valor unitario |
| `valor_total` | Valor total línea |
| `fecha_facturacion` | Fecha de facturación |
| `eps` | EPS de la factura |

### Conciliación

| Columna | Descripción |
|---------|-------------|
| `codigo_cups_unificado` | CUPS de referencia unificado |
| `estado_conciliacion` | `COINCIDE`, `SOLO_HISTORIA_CLINICA`, `SOLO_PREFACTURA` |
| `inconsistencia` | `SI` / `NO` |
| `descripcion_inconsistencia` | Texto explicativo |

### Atención

| Columna | Descripción |
|---------|-------------|
| `id_paciente_atencion` | Paciente de la atención |
| `fecha_atencion_atencion` | Fecha de atención |
| `tipo_atencion_atencion` | Urgencias, consulta externa, etc. |
| `diagnostico_principal_cie10_atencion` | Código CIE-10 |
| `descripcion_diagnostico_atencion` | Descripción del diagnóstico |
| `medico_tratante_atencion` | Médico tratante |
| `sede_atencion` | Sede |
| `eps_atencion` | EPS de la atención |

### Paciente

| Columna | Descripción |
|---------|-------------|
| `id_paciente_unificado` | ID paciente unificado |
| `tipo_documento_paciente` | CC, TI, CE, etc. |
| `edad_paciente` | Edad |
| `sexo_paciente` | M / F |
| `eps_paciente` | EPS del paciente |
| `tipo_afiliacion_paciente` | Contributivo, Subsidiado, etc. |
| `ciudad_paciente` | Ciudad |

### Metadatos

| Columna | Descripción |
|---------|-------------|
| `_fila_origen` | Número de fila en el proceso ETL original |

## Campos extra en la API (no están en el CSV)

| Campo API | Descripción |
|-----------|-------------|
| `id` | ID numérico en SQLite |
| `carga_id` | Carga a la que pertenece el registro |
| `nota_auditor` | Nota editable por el auditor |
| `flags` | Objeto `{ cantidad_discordante, no_facturado, sin_soporte_clinico }` |
| `alerta_principal` | Etiqueta derivada para la UI |
| `severidad` | `ALTA`, `MEDIA`, `NINGUNA` |

Catálogo programático → `GET /api/v1/validaciones/schema`

## Distribución aproximada

| `estado_conciliacion` | ~Filas |
|-----------------------|--------|
| `COINCIDE` | 2.790 |
| `SOLO_HISTORIA_CLINICA` | 266 |
| `SOLO_PREFACTURA` | 184 |

## Relación con carga IPS

Los CSV crudos que sube la cajera (estructura en `others/data_entregada_IPS/`) pasan por el ETL del backend y **deben producir registros con esta misma forma**.

Ver → [../data_entregada_IPS/README.md](../data_entregada_IPS/README.md)
