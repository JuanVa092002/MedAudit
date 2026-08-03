import { ResumenValidaciones } from '@/app/models/api/validacion';
import { AuditResultSummary } from '@/app/models/audit-result';
import { RespuestaCarga } from '@/app/models/api/carga';
import { formatViewerDateTime } from '@/app/core/utils/date-time';

/**
 * Mapper puro: campos del backend → modelo del frontend.
 *
 * DIAGNOSTICO_NO_RELACIONADO es determinístico y viene en por_flag tras el ETL.
 * CODIGO_NO_COINCIDE se persiste de forma incremental (exacto al ETL, pairwise después).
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
    codigoNoCoincide: resumen.por_flag['CODIGO_NO_COINCIDE'] ?? null,
    diagnosticoNoRelacionado: resumen.por_flag['DIAGNOSTICO_NO_RELACIONADO'] ?? null,
    validatedRecords: resumen.por_severidad['NINGUNA'] ?? null,
    potentialLeakage: resumen.valor_inconsistencias,
    createdAt,
  };
}

export function mapCargaEstadoToAuditStatus(
  carga: Pick<RespuestaCarga, 'estado' | 'ia_estado'>
): AuditResultSummary['status'] {
  if (carga.estado === 'error') {
    return 'failed';
  }
  if (carga.estado === 'lista' && !iaCargaPendiente(carga as RespuestaCarga)) {
    return 'completed';
  }
  return 'processing';
}

export function formatCargaFecha(carga: RespuestaCarga): string | null {
  if (!carga.created_at) {
    return null;
  }
  const formatted = formatViewerDateTime(carga.created_at);
  return formatted === '—' ? null : formatted;
}

export function iaCargaPendiente(carga: RespuestaCarga): boolean {
  const estado = carga.ia_estado ?? 'lista';
  return estado === 'pendiente' || estado === 'procesando';
}
