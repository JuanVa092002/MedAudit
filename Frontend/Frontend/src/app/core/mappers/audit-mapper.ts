import { ResumenValidaciones } from '@/app/models/api/validacion';
import { AuditResultSummary } from '@/app/models/audit-result';
import { RespuestaCarga } from '@/app/models/api/carga';

export function mapResumenToAuditResult(
  resumen: ResumenValidaciones,
  cargaId: string,
  createdAt: string | null = null
): AuditResultSummary {
  const consistentes =
    resumen.total_registros - resumen.total_inconsistencias;

  return {
    auditId: cargaId,
    status: 'completed',
    totalRecords: resumen.total_registros,
    consistentRecords: consistentes,
    inconsistentRecords: resumen.total_inconsistencias,
    cantidadDiscordante: resumen.por_flag['CANTIDAD_DISCORDANTE'] ?? 0,
    noFacturado: resumen.por_flag['NO_FACTURADO'] ?? 0,
    sinSoporteClinico: resumen.por_flag['SIN_SOPORTE_CLINICO'] ?? 0,
    codigoNoCoincide: resumen.por_flag['CODIGO_NO_COINCIDE'] ?? 0,
    diagnosticoNoRelacionado: resumen.por_flag['DIAGNOSTICO_NO_RELACIONADO'] ?? 0,
    validatedRecords: Math.round(
      (resumen.pct_validado / 100) * resumen.total_registros
    ),
    potentialLeakage: Math.round(resumen.valor_inconsistencias),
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
  return new Date(carga.created_at).toLocaleString('es-CO');
}
