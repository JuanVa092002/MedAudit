/**
 * Normaliza lo que teclea el auditor al identificador que espera la API,
 * que compara por igualdad: «42», «atn-42» y «ATN-000042» → «ATN-000042».
 */
export function normalizarAtencion(texto: string): string | null {
  const valor = texto.trim();
  if (!valor) {
    return null;
  }
  const numero = /^(?:atn[-\s]?)?(\d{1,6})$/i.exec(valor)?.[1];
  return numero ? `ATN-${numero.padStart(6, '0')}` : valor.toUpperCase();
}
