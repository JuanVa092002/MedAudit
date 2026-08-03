export type ModeloCodificacion = 'textcnn' | 'bert';

export interface SolicitudCodificacion {
  descripcion: string;
  modelo?: ModeloCodificacion;
}

export interface ClaseProbabilidad {
  clase: string;
  probabilidad: number;
}

export interface RespuestaCodificacion {
  modelo: string;
  tarea: string;
  clase_predicha: string;
  confianza: number;
  top_k: ClaseProbabilidad[];
  artefacto: string;
}
