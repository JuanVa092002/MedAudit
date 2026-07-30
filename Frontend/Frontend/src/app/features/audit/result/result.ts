import { Component, OnInit, inject } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router } from '@angular/router';

import { AuditResultSummary } from '@/app/models/audit-result';
import { RegistroValidacion } from '@/app/models/api/validacion';
import { AuditState } from '@core/services/audit-state';
import { ValidacionesApi } from '@core/services/validaciones-api';

interface AlertaDetalle {
  etiqueta: string;
  justificacion: string;
  accion: string;
}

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

  readonly alertasDisponibles = [
    'NO_FACTURADO',
    'SIN_SOPORTE_CLINICO',
    'CANTIDAD_DISCORDANTE',
    'CODIGO_NO_COINCIDE',
    'DIAGNOSTICO_NO_RELACIONADO',
    'CONSISTENTE',
    'INCONSISTENTE',
  ];
  alertasSeleccionadas: string[] = [];
  filtroSeveridad = '';

  loadingValidaciones = false;
  exportando = false;
  errorValidaciones: string | null = null;

  modalAbierto = false;
  modalItem: RegistroValidacion | null = null;
  modalDetalle: AlertaDetalle[] = [];

  ngOnInit(): void {
    this.result = this.auditState.getResult();

    if (!this.result) {
      this.router.navigate(['/audit/history']);
      return;
    }

    this.cargarValidaciones();
  }

  toggleAlerta(etiqueta: string): void {
    const idx = this.alertasSeleccionadas.indexOf(etiqueta);
    if (idx >= 0) {
      this.alertasSeleccionadas = this.alertasSeleccionadas.filter((a) => a !== etiqueta);
    } else {
      this.alertasSeleccionadas = [...this.alertasSeleccionadas, etiqueta];
    }
    this.aplicarFiltros();
  }

  limpiarAlertas(): void {
    this.alertasSeleccionadas = [];
    this.aplicarFiltros();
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
        alerta: this.alertasSeleccionadas.join(',') || undefined,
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

  onFiltroSeveridadChange(valor: string): void {
    this.filtroSeveridad = valor;
    this.aplicarFiltros();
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
            alerta: this.alertasSeleccionadas.join(',') || undefined,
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

  textoAlerta(item: RegistroValidacion): string {
    return item.alertas || item.alerta_principal || '—';
  }

  private dividirPipe(valor: string | null | undefined): string[] {
    if (!valor) {
      return [];
    }
    return valor
      .split('|')
      .map((p) => p.trim())
      .filter(Boolean);
  }

  abrirDetalle(item: RegistroValidacion): void {
    this.modalItem = item;
    const etiquetas = this.dividirPipe(item.alertas || item.alerta_principal);
    const justificaciones = this.dividirPipe(item.justificacion);
    const acciones = this.dividirPipe(item.accion_recomendada);

    if (etiquetas.length === 0) {
      this.modalDetalle = [{
        etiqueta: item.alertas || 'CONSISTENTE',
        justificacion: item.justificacion || '',
        accion: item.accion_recomendada || '',
      }];
    } else {
      this.modalDetalle = etiquetas.map((etiqueta, i) => ({
        etiqueta,
        justificacion: justificaciones[i] ?? justificaciones[0] ?? '',
        accion: acciones[i] ?? acciones[0] ?? '',
      }));
    }

    this.modalAbierto = true;
  }

  cerrarDetalle(): void {
    this.modalAbierto = false;
    this.modalItem = null;
    this.modalDetalle = [];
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
