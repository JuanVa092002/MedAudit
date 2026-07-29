export interface ResumenValidaciones {
  total_registros: number;
  total_atenciones: number;
  total_inconsistencias: number;
  total_atenciones_con_alerta: number;
  pct_validado: number;
  valor_inconsistencias: number;
  carga_activa: string | null;
  por_estado: Record<string, number>;
  por_flag: Record<string, number>;
  por_alerta: Record<string, number>;
  por_severidad: Record<string, number>;
  por_eps: Record<string, number>;
}

export interface RespuestaMeta {
  version: string;
  carga_activa: string | null;
  total_validaciones: number;
  modelos: Record<string, string>;
}

export interface InfoModelo {
  nombre: string;
  version: string;
  disponible: boolean;
  descripcion: string;
}

export interface RespuestaEstadoInferencia {
  ml: InfoModelo;
  dl: InfoModelo;
}

export interface RespuestaSalud {
  status: string;
  version: string;
}
