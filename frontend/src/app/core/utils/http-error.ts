import { HttpErrorResponse } from '@angular/common/http';

/** Mensaje legible de un fallo de la API, sin la URL ni el código técnico. */
export function mensajeDeError(error: unknown, respaldo: string): string {
  if (!(error instanceof HttpErrorResponse)) {
    return error instanceof Error && error.message ? error.message : respaldo;
  }
  if (error.status === 0) {
    return 'No hay conexión con el servidor. Revisa tu red e inténtalo de nuevo.';
  }
  const detalle: unknown = error.error?.detail;
  if (typeof detalle === 'string') {
    return detalle;
  }
  const mensaje: unknown = (detalle as { mensaje?: unknown } | null | undefined)?.mensaje;
  return typeof mensaje === 'string' ? mensaje : respaldo;
}
