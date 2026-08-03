import { Component, OnDestroy, OnInit, inject } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router } from '@angular/router';
import { Subscription } from 'rxjs';

import { AuditResultSummary } from '@/app/models/audit-result';
import { RegistroValidacion } from '@/app/models/api/validacion';
import { formatViewerDateTime } from '@/app/core/utils/date-time';
import { formatMoney } from '@/app/core/utils/money';
import { AuditState } from '@core/services/audit-state';
import { AuditApi } from '@core/services/audit-api';
import { ValidacionesApi } from '@core/services/validaciones-api';
import { iaCargaPendiente } from '@/app/core/mappers/audit-mapper';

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
  private readonly auditApi = inject(AuditApi);
  private readonly validacionesApi = inject(ValidacionesApi);

  private iaPollSub: Subscription | null = null;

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
    { valor: 'CODIGO_NO_COINCIDE', etiqueta: 'Código no coincide', severidad: 'MEDIA' },
    { valor: 'CONSISTENTE', etiqueta: 'Consistente', severidad: 'NINGUNA' },
    { valor: 'INCONSISTENTE', etiqueta: 'Inconsistente', severidad: 'MEDIA' },
  ];
  alertaSeleccionada = '';

  loadingResumen = true;
  loadingValidaciones = false;
  exportando = false;
  errorValidaciones: string | null = null;
  /** Pairwise aún en curso (solo si se abrió el resultado antes de terminar). */
  codigoAnalizando = false;
  iaMensaje: string | null = null;

  modalAbierto = false;
  modalItem: RegistroValidacion | null = null;
  modalDetalle: AlertaDetalle[] = [];

  /** Filas skeleton de la tabla. */
  readonly skeletonRowIndexes = [0, 1, 2, 3, 4, 5];

  ngOnInit(): void {
    this.result = this.auditState.getResult();

    if (!this.result) {
      this.router.navigate(['/audit/history']);
      return;
    }

    this.refrescarResumen();
    this.cargarValidaciones();
    this.iniciarPollPairwise();
  }

  /** KPIs que cambian con pairwise → shimmer mientras analiza. */
  metricLoading(kind: 'structural' | 'pairwise' | 'any' = 'any'): boolean {
    if (this.loadingResumen) {
      return true;
    }
    if (kind === 'pairwise' || kind === 'any') {
      return this.codigoAnalizando;
    }
    return false;
  }

  private refrescarResumen(): void {
    if (!this.result?.auditId) {
      return;
    }
    const auditId = this.result.auditId;
    const createdAt = this.result.createdAt;
    this.loadingResumen = true;
    this.auditApi.obtenerResultado(auditId, createdAt).subscribe({
      next: (resumen) => {
        this.result = resumen;
        this.auditState.setResult(resumen);
        this.loadingResumen = false;
      },
      error: () => {
        this.loadingResumen = false;
      },
    });
  }

  private iniciarPollPairwise(): void {
    if (!this.result?.auditId) {
      return;
    }
    const auditId = this.result.auditId;
    this.iaPollSub?.unsubscribe();
    this.iaPollSub = this.auditApi.seguirEnriquecimientoIa(auditId).subscribe({
      next: (carga) => {
        const pendiente = iaCargaPendiente(carga);
        this.codigoAnalizando = pendiente;
        this.iaMensaje = carga.ia_mensaje ?? null;
        if (!pendiente) {
          this.refrescarResumen();
          this.cargarValidaciones();
        }
      },
      error: () => {
        this.codigoAnalizando = false;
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

    this.validacionesApi
      .listar({
        carga_id: this.result.auditId,
        page: this.page,
        page_size: this.pageSize,
        alerta: this.alertaSeleccionada || undefined,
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
    if (!this.result?.auditId || this.exportando || this.codigoAnalizando) {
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

  formatMoney = formatMoney;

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
    this.iaPollSub?.unsubscribe();
    document.removeEventListener('keydown', this.onEscapeKey);
  }
}
