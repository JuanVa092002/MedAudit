# Dataset oficial

**`datos_unificados_validaciones.csv`** — única fuente de verdad (~3.240 filas, UTF-8).

Una fila = una línea unificada (detalle HC ± prefactura). El backend lo usa como seed; la API y el export siguen esa estructura.

## Alertas (0/1)

`CANTIDAD_DISCORDANTE`, `NO_FACTURADO`, `SIN_SOPORTE_CLINICO`, `VALIDADO`

Más las semánticas que añade la IA en el export: `DIAGNOSTICO_NO_RELACIONADO`, `CODIGO_NO_COINCIDE`.

## Conciliación

`estado_conciliacion`: `COINCIDE` | `SOLO_HISTORIA_CLINICA` | `SOLO_PREFACTURA`  
`inconsistencia`: `SI` / `NO`

## Grupos de columnas

| Grupo | Ejemplos |
|-------|----------|
| HC | `id_detalle`, `id_atencion`, `codigo_cups`, `descripcion`, `cantidad_realizada` |
| Prefactura | `codigo_cups_facturado`, `cantidad_facturada`, `valor_*`, `eps` |
| Atención | `diagnostico_principal_cie10_atencion`, `tipo_atencion_atencion` |
| Paciente | `id_paciente_unificado`, `sexo_paciente`, `eps_paciente` |

Formato de carga IPS (CSV crudos) → [../data_entregada_IPS/README.md](../data_entregada_IPS/README.md)
