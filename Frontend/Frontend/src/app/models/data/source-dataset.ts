export type SourceDatasetType =
  | 'prefactura'
  | 'historia_clinica_detalle'
  | 'atenciones'
  | 'pacientes';

export type AuditDatasetType =
  | SourceDatasetType
  | 'unified';