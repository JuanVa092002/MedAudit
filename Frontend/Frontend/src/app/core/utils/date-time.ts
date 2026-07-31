/**
 * Fechas Mode A (viewer-local):
 * - El backend guarda/emite instantes en UTC.
 * - El frontend renderiza en la zona del navegador del viewer.
 * - No se fuerza America/Bogota ni Europe/Lisbon.
 */

/** Parsea un ISO del backend como instante UTC (tolera strings naive sin Z). */
export function parseUtc(value: string | null | undefined): Date | null {
  if (!value) {
    return null;
  }

  const trimmed = value.trim();
  if (!trimmed) {
    return null;
  }

  // Si ya trae zona (Z o ±HH:MM), Date lo interpreta bien.
  const hasZone = /(?:[zZ]|[+-]\d{2}:?\d{2})$/.test(trimmed);
  const normalized = hasZone
    ? trimmed
    : trimmed.includes('T')
      ? `${trimmed}Z`
      : `${trimmed.replace(' ', 'T')}Z`;

  const date = new Date(normalized);
  return Number.isNaN(date.getTime()) ? null : date;
}

/** Fecha+hora en la zona local del viewer (locale es-CO solo para formato). */
export function formatViewerDateTime(value: string | Date | null | undefined): string {
  const date = value instanceof Date ? value : parseUtc(value);
  if (!date) {
    return '—';
  }

  return new Intl.DateTimeFormat('es-CO', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  }).format(date);
}

/** Solo fecha en zona del viewer. */
export function formatViewerDate(value: string | Date | null | undefined): string {
  const date = value instanceof Date ? value : parseUtc(value);
  if (!date) {
    return '—';
  }

  return new Intl.DateTimeFormat('es-CO', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
  }).format(date);
}

/** Solo hora en zona del viewer. */
export function formatViewerTime(value: string | Date | null | undefined): string {
  const date = value instanceof Date ? value : parseUtc(value);
  if (!date) {
    return '—';
  }

  return new Intl.DateTimeFormat('es-CO', {
    hour: '2-digit',
    minute: '2-digit',
  }).format(date);
}
