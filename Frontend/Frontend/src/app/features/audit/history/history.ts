import { Component, OnInit, inject } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { forkJoin, of } from 'rxjs';
import { switchMap, map } from 'rxjs/operators';

import { CargasApi } from '@core/services/cargas-api';
import { ValidacionesApi } from '@core/services/validaciones-api';
import { AuditState } from '@core/services/audit-state';
import { RespuestaCarga } from '@/app/models/api/carga';
import { mapResumenToAuditResult, iaCargaPendiente } from '@/app/core/mappers/audit-mapper';
import {
  formatViewerDate,
  formatViewerTime,
  parseUtc,
} from '@/app/core/utils/date-time';

type AuditStatus = 'completed' | 'processing' | 'failed';

interface AuditHistoryItem {
  id: string;
  date: string;
  time: string;
  inputMode: 'unified' | 'separated';
  source: string;
  records: number;
  findings: number;
  status: AuditStatus;
}

@Component({
  selector: 'app-history',
  standalone: true,
  imports: [RouterLink, FormsModule],
  templateUrl: './history.html',
  styleUrl: './history.scss',
})
export class History implements OnInit {

  private readonly cargasApi = inject(CargasApi);
  private readonly validacionesApi = inject(ValidacionesApi);
  private readonly auditState = inject(AuditState);
  private readonly router = inject(Router);

  searchTerm = '';
  selectedStatus: 'all' | AuditStatus = 'all';

  audits: AuditHistoryItem[] = [];
  loading = true;

  ngOnInit(): void {
    this.cargasApi.listar().pipe(
      switchMap(({ items }) => {
        const audits = items.map((carga) => this.mapCarga(carga));
        const listas = items.filter(
          (c) => c.estado === 'lista' && !iaCargaPendiente(c)
        );

        if (listas.length === 0) {
          this.audits = audits;
          this.loading = false;
          return of(null);
        }

        return forkJoin(
          listas.map((c) => this.validacionesApi.resumen(c.carga_id))
        ).pipe(
          switchMap((resumenes) => {
            listas.forEach((carga, index) => {
              const audit = audits.find((a) => a.id === carga.carga_id);
              if (audit) {
                audit.records = resumenes[index].total_registros;
                audit.findings = resumenes[index].total_inconsistencias;
              }
            });
            this.audits = audits;
            this.loading = false;
            return of(null);
          })
        );
      })
    ).subscribe({
      error: () => {
        this.loading = false;
      },
    });
  }

  get filteredAudits(): AuditHistoryItem[] {
    const search = this.searchTerm.trim().toLowerCase();

    return this.audits.filter(audit => {
      const matchesSearch =
        !search ||
        audit.id.toLowerCase().includes(search) ||
        audit.source.toLowerCase().includes(search);

      const matchesStatus =
        this.selectedStatus === 'all' ||
        audit.status === this.selectedStatus;

      return matchesSearch && matchesStatus;
    });
  }

  get totalAudits(): number {
    return this.audits.length;
  }

  get completedAudits(): number {
    return this.audits.filter(audit => audit.status === 'completed').length;
  }

  get processingAudits(): number {
    return this.audits.filter(audit => audit.status === 'processing').length;
  }

  get failedAudits(): number {
    return this.audits.filter(audit => audit.status === 'failed').length;
  }

  setStatus(status: 'all' | AuditStatus): void {
    this.selectedStatus = status;
  }

  clearFilters(): void {
    this.searchTerm = '';
    this.selectedStatus = 'all';
  }

  verDetalle(auditId: string): void {
    this.cargasApi.obtener(auditId).pipe(
      switchMap((carga) =>
        this.validacionesApi.resumen(auditId).pipe(
          map((resumen) => mapResumenToAuditResult(resumen, auditId, carga.created_at))
        )
      )
    ).subscribe({
      next: (result) => {
        this.auditState.setResult(result);
        this.router.navigate(['/audit/result']);
      },
    });
  }

  statusLabel(status: AuditStatus): string {
    switch (status) {
      case 'completed':
        return 'Completada';
      case 'processing':
        return 'Procesando';
      case 'failed':
        return 'Error';
    }
  }

  formatNumber(value: number): string {
    return new Intl.NumberFormat('es-CO').format(value);
  }

  private mapCarga(carga: RespuestaCarga): AuditHistoryItem {
    const fecha = parseUtc(carga.created_at);
    const status: AuditStatus =
      carga.estado === 'error'
        ? 'failed'
        : carga.estado === 'lista' && !iaCargaPendiente(carga)
          ? 'completed'
          : 'processing';

    return {
      id: carga.carga_id,
      date: formatViewerDate(fecha),
      time: formatViewerTime(fecha),
      inputMode: carga.mensaje_usuario.toLowerCase().includes('unificado')
        ? 'unified'
        : 'separated',
      source: carga.mensaje_usuario || 'Carga IPS',
      records: 0,
      findings: 0,
      status,
    };
  }
}
