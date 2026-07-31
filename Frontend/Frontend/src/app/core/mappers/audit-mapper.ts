import { ResumenValidaciones } from '@/app/models/api/validacion';
import { AuditResultSummary } from '@/app/models/audit-result';
import { RespuestaCarga } from '@/app/models/api/carga';
import { formatViewerDateTime } from '@/app/core/utils/date-time';

/**
 * Mapper puro: solo mapea campos del backend al modelo del frontend.
 * Sin cálculos, sin redondeos, sin fallbacks a 0 que oculten datos faltantes.
 *
 * Los conteos de IA (CODIGO_NO_COINCIDE, DIAGNOSTICO_NO_RELACIONADO) no vienen
 * en el resumen del backend (los calcula el servicio de ML, no la BD), por eso
 * se dejan en null y se rellenan desde el endpoint de export con incluir_ia=true.
 */
export function mapResumenToAuditResult(
  resumen: ResumenValidaciones,
  cargaId: string,
  createdAt: string | null = null
): AuditResultSummary {
  return {
    auditId: cargaId,
    status: 'completed',
    totalRecords: resumen.total_registros,
    consistentRecords: resumen.por_alerta['CONSISTENTE'] ?? null,
    inconsistentRecords: resumen.total_inconsistencias,
    cantidadDiscordante: resumen.por_flag['CANTIDAD_DISCORDANTE'] ?? null,
    noFacturado: resumen.por_flag['NO_FACTURADO'] ?? null,
    sinSoporteClinico: resumen.por_flag['SIN_SOPORTE_CLINICO'] ?? null,
    codigoNoCoincide: null,
    diagnosticoNoRelacionado: null,
    validatedRecords: resumen.por_severidad['NINGUNA'] ?? null,
    potentialLeakage: resumen.valor_inconsistencias,
    createdAt,
  };
}

export function mapCargaEstadoToAuditStatus(
  estado: RespuestaCarga['estado']
): AuditResultSummary['status'] {
  switch (estado) {
    case 'lista':
      return 'completed';
    case 'error':
      return 'failed';
    default:
      return 'processing';
  }
}

export function formatCargaFecha(carga: RespuestaCarga): string | null {
  if (!carga.created_at) {
    return null;
  }
  const formatted = formatViewerDateTime(carga.created_at);
  return formatted === '—' ? null : formatted;
}
