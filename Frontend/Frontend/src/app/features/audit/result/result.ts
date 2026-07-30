import { Component, OnInit, inject } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router } from '@angular/router';

import { AuditResultSummary } from '@/app/models/audit-result';
import { RegistroValidacion } from '@/app/models/api/validacion';
import { RespuestaInferencia } from '@/app/models/api/inferencia';
import { AuditState } from '@core/services/audit-state';
import { ValidacionesApi } from '@core/services/validaciones-api';

@Component({
  selector: 'app-result',
  standalone: true,
  imports: [FormsModule],
  templateUrl: './result.html',
  styleUrl: './result.scss'
})
export class Result implements OnInit {

  private readonly router = inject(Router);
  private readonly auditState = inject(AuditState);
  private readonly validacionesApi = inject(ValidacionesApi);

  result: AuditResultSummary | null = null;

  validaciones: RegistroValidacion[] = [];
  totalValidaciones = 0;
  page = 1;
  pageSize = 20;
  totalPages = 1;

  filtroAlerta = '';
  filtroSeveridad = '';
  soloInconsistencias = true;

  loadingValidaciones = false;
  exportando = false;
  errorValidaciones: string | null = null;

  auditoriaActivaId: number | null = null;
  ultimaInferencia: RespuestaInferencia | null = null;
  errorAuditoria: string | null = null;

  ngOnInit(): void {
    this.result = this.auditState.getResult();

    if (!this.result) {
      this.router.navigate(['/audit/history']);
      return;
    }

    this.cargarValidaciones();
  }

  cargarValidaciones(): void {
    if (!this.result?.auditId) {
      return;
    }

    this.loadingValidaciones = true;
    this.errorValidaciones = null;

    this.validacionesApi
      .listar({
        carga_id: this.result.auditId,
        page: this.page,
        page_size: this.pageSize,
        inconsistencia: this.soloInconsistencias ? 'SI' : undefined,
        alerta: this.filtroAlerta || undefined,
        severidad: this.filtroSeveridad || undefined,
      })
      .subscribe({
        next: (respuesta) => {
          this.validaciones = respuesta.items;
          this.totalValidaciones = respuesta.total;
          this.totalPages = respuesta.total_pages;
          this.page = respuesta.page;
          this.loadingValidaciones = false;
        },
        error: () => {
          this.errorValidaciones = 'No se pudieron cargar las validaciones.';
          this.loadingValidaciones = false;
        },
      });
  }

  aplicarFiltros(): void {
    this.page = 1;
    this.cargarValidaciones();
  }

  paginaAnterior(): void {
    if (this.page <= 1) {
      return;
    }
    this.page -= 1;
    this.cargarValidaciones();
  }

  paginaSiguiente(): void {
    if (this.page >= this.totalPages) {
      return;
    }
    this.page += 1;
    this.cargarValidaciones();
  }

  exportar(format: 'csv' | 'json' = 'csv'): void {
    if (!this.result?.auditId || this.exportando) {
      return;
    }

    this.exportando = true;
    const descarga$ =
      format === 'csv'
        ? this.validacionesApi.exportarCompleto(this.result.auditId)
        : this.validacionesApi.exportar({
            carga_id: this.result.auditId,
            format,
            inconsistencia: this.soloInconsistencias ? 'SI' : undefined,
            alerta: this.filtroAlerta || undefined,
            severidad: this.filtroSeveridad || undefined,
          });

    descarga$.subscribe({
      next: (blob) => {
        const url = URL.createObjectURL(blob);
        const anchor = document.createElement('a');
        anchor.href = url;
        anchor.download =
          format === 'csv'
            ? `validaciones_completas_ia_${this.result?.auditId}.csv`
            : `validaciones_${this.result?.auditId}.${format}`;
        anchor.click();
        URL.revokeObjectURL(url);
        this.exportando = false;
      },
      error: () => {
        this.exportando = false;
      },
    });
  }

  auditar(validacion: RegistroValidacion): void {
    this.auditoriaActivaId = validacion.id;
    this.errorAuditoria = null;
    this.ultimaInferencia = null;

    this.validacionesApi.auditar(validacion.id).subscribe({
      next: (inferencia) => {
        this.ultimaInferencia = inferencia;
        this.auditoriaActivaId = null;
      },
      error: () => {
        this.errorAuditoria = `No se pudo auditar el registro #${validacion.id}.`;
        this.auditoriaActivaId = null;
      },
    });
  }

  revalidar(validacion: RegistroValidacion): void {
    this.validacionesApi.revalidar(validacion.id).subscribe({
      next: (actualizada) => {
        this.validaciones = this.validaciones.map((item) =>
          item.id === actualizada.id ? actualizada : item
        );
      },
    });
  }

  formatNumber(value: number | null | undefined): string {
    if (value === null || value === undefined) {
      return '—';
    }
    return new Intl.NumberFormat('es-CO').format(value);
  }

  formatMoney(value: number | null | undefined): string {
    if (value === null || value === undefined) {
      return '—';
    }
    return new Intl.NumberFormat('es-CO', {
      style: 'currency',
      currency: 'COP',
      maximumFractionDigits: 0,
    }).format(value);
  }

  goToAnalytics(): void {
    this.router.navigate(['/analytics']);
  }

  goToHistory(): void {
    this.router.navigate(['/audit/history']);
  }

  newAudit(): void {
    this.auditState.clear();
    this.router.navigate(['/audit/new']);
  }
}
