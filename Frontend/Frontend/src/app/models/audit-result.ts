export interface AuditResultSummary {
  auditId: string;
  status: 'completed' | 'processing' | 'failed';

  totalRecords: number | null;
  consistentRecords: number | null;
  inconsistentRecords: number | null;

  cantidadDiscordante: number | null;
  noFacturado: number | null;
  sinSoporteClinico: number | null;
  codigoNoCoincide: number | null;
  diagnosticoNoRelacionado: number | null;

  validatedRecords: number | null;

  potentialLeakage: number | null;

  createdAt: string | null;
}