export interface SolicitudInferencia {
  id_validacion?: number | null;
  id_detalle?: string | null;
  id_atencion?: string | null;
  modelo?: string | null;
}

export interface SolicitudInferenciaSemantica {
  diagnostico: string;
  procedimiento: string;
  cups_hc?: string | null;
  cups_facturado?: string | null;
  cie10?: string | null;
}

export interface RespuestaAlerta {
  tipo: string;
  severidad: string;
  titulo: string;
  mensaje: string;
  probabilidad: number;
  modelo_usado: string;
  codigo_cups: string | null;
  similitud: number | null;
}

export interface RespuestaInferencia {
  id_atencion: string;
  id_validacion: number | null;
  resultado: string;
  resumen: string;
  alertas: RespuestaAlerta[];
}

export interface RespuestaInferenciaSemantica {
  clase_predicha: string;
  confianza: number;
  semaforo: string;
  fuente: string;
  justificacion: string;
  accion_recomendada: string;
  scores: Record<string, number> | null;
  modelo_usado: string;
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

export interface RespuestaListaModelos {
  modelos: InfoModelo[];
}
