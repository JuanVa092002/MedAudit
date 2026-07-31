import { Component, OnDestroy, OnInit, inject } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router } from '@angular/router';

import { AuditResultSummary } from '@/app/models/audit-result';
import { RegistroValidacion } from '@/app/models/api/validacion';
import { formatViewerDateTime } from '@/app/core/utils/date-time';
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
export class Result implements OnInit, OnDestroy {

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
    { valor: '', etiqueta: 'Todas', severidad: '' },
    { valor: 'NO_FACTURADO', etiqueta: 'No facturado', severidad: 'ALTA' },
    { valor: 'SIN_SOPORTE_CLINICO', etiqueta: 'Sin soporte clínico', severidad: 'ALTA' },
    { valor: 'CANTIDAD_DISCORDANTE', etiqueta: 'Cantidad discordante', severidad: 'MEDIA' },
    { valor: 'DIAGNOSTICO_NO_RELACIONADO', etiqueta: 'Diagnóstico no relacionado', severidad: 'MEDIA' },
    { valor: 'CODIGO_NO_COINCIDE', etiqueta: 'Código no coincide', severidad: 'ALTA' },
    { valor: 'CONSISTENTE', etiqueta: 'Consistente', severidad: 'NINGUNA' },
    { valor: 'INCONSISTENTE', etiqueta: 'Inconsistente', severidad: 'MEDIA' },
  ];
  alertaSeleccionada = '';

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

    this.cargarConteosIa();
    this.cargarValidaciones();
  }

  /**
   * Los conteos de CODIGO_NO_COINCIDE y DIAGNOSTICO_NO_RELACIONADO no vienen
   * en el resumen del backend (los calcula el servicio de ML, no la BD).
   * Se obtienen del endpoint de export con incluir_ia=true y se rellenan
   * en el result para que los cards muestren números reales.
   */
  private cargarConteosIa(): void {
    if (!this.result?.auditId) {
      return;
    }
    this.validacionesApi.listarConIa(this.result.auditId).subscribe({
      next: (items) => {
        if (!this.result) {
          return;
        }
        const codigoNoCoincide = items.filter(
          (it) => Number(it.CODIGO_NO_COINCIDE) === 1
        ).length;
        const diagnosticoNoRelacionado = items.filter(
          (it) => Number(it.DIAGNOSTICO_NO_RELACIONADO) === 1
        ).length;
        this.result = {
          ...this.result,
          codigoNoCoincide,
          diagnosticoNoRelacionado,
        };
      },
    });
  }

  setAlerta(valor: string): void {
    this.alertaSeleccionada = valor;
    this.aplicarFiltros();
  }

  limpiarFiltros(): void {
    this.alertaSeleccionada = '';
    this.aplicarFiltros();
  }

  get hayFiltrosActivos(): boolean {
    return this.alertaSeleccionada !== '';
  }

  cargarValidaciones(): void {
    if (!this.result?.auditId) {
      return;
    }

    this.loadingValidaciones = true;
    this.errorValidaciones = null;

    const alerta = this.alertaSeleccionada;
    const esAlertaIa = alerta === 'CODIGO_NO_COINCIDE' || alerta === 'DIAGNOSTICO_NO_RELACIONADO';

    if (esAlertaIa) {
      this.validacionesApi.listarConIa(this.result.auditId).subscribe({
        next: (todos) => {
          const filtrados = todos.filter((item) => this.coincideConAlerta(item, alerta));
          this.totalValidaciones = filtrados.length;
          this.totalPages = Math.max(1, Math.ceil(filtrados.length / this.pageSize));
          const inicio = (this.page - 1) * this.pageSize;
          this.validaciones = filtrados.slice(inicio, inicio + this.pageSize);
          this.loadingValidaciones = false;
        },
        error: () => {
          this.errorValidaciones = 'No se pudieron cargar las validaciones.';
          this.loadingValidaciones = false;
        },
      });
      return;
    }

    this.validacionesApi
      .listar({
        carga_id: this.result.auditId,
        page: this.page,
        page_size: this.pageSize,
        alerta: alerta || undefined,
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

  private coincideConAlerta(item: RegistroValidacion, alerta: string): boolean {
    switch (alerta) {
      case 'CODIGO_NO_COINCIDE':
        return this.tieneCodigoNoCoincide(item);
      case 'DIAGNOSTICO_NO_RELACIONADO':
        return Number(item.DIAGNOSTICO_NO_RELACIONADO) === 1;
      default:
        return true;
    }
  }

  private tieneCodigoNoCoincide(item: RegistroValidacion): boolean {
    const a = (item.codigo_cups || '').trim().toUpperCase();
    const b = (item.codigo_cups_facturado || '').trim().toUpperCase();
    return Boolean(a) && Boolean(b) && a !== b;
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
            alerta: this.alertaSeleccionada || undefined,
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
    document.addEventListener('keydown', this.onEscapeKey);
  }

  cerrarDetalle(): void {
    this.modalAbierto = false;
    this.modalItem = null;
    this.modalDetalle = [];
    document.removeEventListener('keydown', this.onEscapeKey);
  }

  private readonly onEscapeKey = (event: KeyboardEvent): void => {
    if (event.key === 'Escape' && this.modalAbierto) {
      this.cerrarDetalle();
    }
  };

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

  formatFecha(value: string | null | undefined): string {
    return formatViewerDateTime(value);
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

  ngOnDestroy(): void {
    document.removeEventListener('keydown', this.onEscapeKey);
  }
}
