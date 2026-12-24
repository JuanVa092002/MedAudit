export interface RespuestaBanderas {
  cantidad_discordante: boolean;
  no_facturado: boolean;
  sin_soporte_clinico: boolean;
  diagnostico_no_relacionado?: boolean;
  codigo_no_coincide?: boolean;
  incompatible_sexo?: boolean;
}

/** Cobros sin soporte agrupados por código, calculados sobre toda la carga. */
export interface CobroSinSoporte {
  cups: string;
  procedimiento: string;
  cobros: number;
  valor: number;
}

/** Código de la IPS que no corresponde a su descripción en el catálogo CUPS. */
export interface AdvertenciaCodigo {
  cups: string;
  detalle: string;
  filas: number;
}

export interface RegistroValidacion {
  id: number;
  carga_id: string;
  nota_auditor: string | null;

  CANTIDAD_DISCORDANTE: number;
  NO_FACTURADO: number;
  SIN_SOPORTE_CLINICO: number;
  DIAGNOSTICO_NO_RELACIONADO?: number;
  CODIGO_NO_COINCIDE?: number;
  INCOMPATIBLE_SEXO?: number;
  advertencia_codigo?: string | null;
  valor_estimado?: number;
  VALIDADO: number;

  flags: RespuestaBanderas;
  justificacion?: string | null;
  accion_recomendada?: string | null;

  id_detalle: string | null;
  id_atencion: string;
  tipo_item: string | null;
  codigo_cups: string | null;
  descripcion: string | null;
  cantidad_realizada: number;
  fecha_registro: string | null;
  soporte_clinico: string | null;
  profesional_responsable: string | null;

  id_prefactura: string | null;
  id_paciente_prefactura: string | null;
  codigo_cups_facturado: string | null;
  descripcion_servicio_facturado: string | null;
  cantidad_facturada: number;
  valor_unitario: number;
  valor_total: number;
  fecha_facturacion: string | null;
  eps: string | null;

  codigo_cups_unificado: string | null;
  estado_conciliacion: string;
  inconsistencia: string;
  descripcion_inconsistencia: string | null;

  id_paciente_atencion: string | null;
  fecha_atencion_atencion: string | null;
  tipo_atencion_atencion: string | null;
  diagnostico_principal_cie10_atencion: string | null;
  descripcion_diagnostico_atencion: string | null;
  medico_tratante_atencion: string | null;
  sede_atencion: string | null;
  eps_atencion: string | null;

  id_paciente_unificado: string | null;
  tipo_documento_paciente: string | null;
  edad_paciente: number | null;
  sexo_paciente: string | null;
  eps_paciente: string | null;
  tipo_afiliacion_paciente: string | null;
  ciudad_paciente: string | null;

  alerta_principal: string | null;
  alertas?: string | null;
  severidad: string | null;
}

export interface RespuestaListaValidaciones {
  page: number;
  page_size: number;
  total: number;
  total_pages: number;
  items: RegistroValidacion[];
}

export interface ResumenValidaciones {
  total_registros: number;
  total_atenciones: number;
  total_inconsistencias: number;
  total_atenciones_con_alerta: number;
  pct_validado: number;
  valor_inconsistencias: number;
  valor_no_facturado_estimado?: number;
  no_facturado_sin_tarifa?: number;
  cobros_sin_soporte?: CobroSinSoporte[];
  advertencias_codigo?: AdvertenciaCodigo[];
  carga_activa: string | null;
  por_estado: Record<string, number>;
  por_flag: Record<string, number>;
  por_alerta: Record<string, number>;
  por_severidad: Record<string, number>;
  por_eps: Record<string, number>;
}

export interface ActualizacionValidacion {
  cantidad_facturada?: number | null;
  cantidad_realizada?: number | null;
  soporte_clinico?: string | null;
  nota_auditor?: string | null;
}

export interface FiltrosValidacion {
  page?: number;
  page_size?: number;
  inconsistencia?: string;
  estado_conciliacion?: string;
  id_atencion?: string;
  carga_id?: string;
  no_facturado?: boolean;
  cantidad_discordante?: boolean;
  sin_soporte_clinico?: boolean;
  validado?: boolean;
  eps?: string;
  alerta?: string;
  severidad?: string;
  incluir_ia?: boolean;
  format?: 'csv' | 'json';
}

export interface RespuestaMeta {
  version: string;
  carga_activa: string | null;
  total_validaciones: number;
  modelos: Record<string, string>;
}

export interface RespuestaSalud {
  status: string;
  version: string;
}
