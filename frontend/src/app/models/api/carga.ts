export type EstadoCarga = 'recibida' | 'procesando' | 'lista' | 'error';
export type EstadoIaCarga = 'pendiente' | 'procesando' | 'lista' | 'error';

export interface RespuestaCarga {
  carga_id: string;
  estado: EstadoCarga;
  mensaje_usuario: string;
  progreso: number;
  activa: boolean;
  ia_estado?: EstadoIaCarga;
  ia_mensaje?: string | null;
  created_at: string | null;
  updated_at: string | null;
}

export interface RespuestaListaCargas {
  items: RespuestaCarga[];
  total: number;
}

export interface RespuestaErrorCarga {
  carga_id: string;
  estado: 'error';
  mensaje_usuario: string;
  detalle_tecnico: string | null;
}
