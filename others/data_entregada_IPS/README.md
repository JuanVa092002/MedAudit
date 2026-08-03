# Carga IPS — solo estructura

**No es data del sistema.** Documenta las columnas de `POST /api/v1/cargas`.

Dataset oficial → [`../data/datos_unificados_validaciones.csv`](../data/datos_unificados_validaciones.csv)

| Archivo en repo | Nombre al subir | Obligatorio |
|-----------------|-----------------|-------------|
| `01_pacientes.csv` | `pacientes.csv` | Sí |
| `02_atenciones.csv` | `atenciones.csv` | Sí |
| `03_historia_clinica_detalle.csv` | `historia_clinica.csv` | Sí |
| `04_prefactura.csv` | `prefactura.csv` | Sí |
| `05_cruce_validacion.csv` | `cruce_validacion.csv` | No |

## Columnas mínimas

- **pacientes:** `id_paciente`, `tipo_documento`, `edad`, `sexo`, `eps`, `tipo_afiliacion`, `ciudad`
- **atenciones:** `id_atencion`, `id_paciente`, `fecha_atencion`, `tipo_atencion`, `diagnostico_principal_cie10`, `descripcion_diagnostico`, `medico_tratante`, `sede`, `eps`
- **historia_clinica:** `id_detalle`, `id_atencion`, `tipo_item`, `codigo_cups`, `descripcion`, `cantidad_realizada`, `fecha_registro`, `soporte_clinico`, `profesional_responsable`
- **prefactura:** `id_prefactura`, `id_atencion`, `id_paciente`, `codigo_cups_facturado`, `descripcion_servicio_facturado`, `cantidad_facturada`, `valor_unitario`, `valor_total`, `fecha_facturacion`, `eps`

El ETL (`app/services/etl.py`) los convierte al formato unificado.
