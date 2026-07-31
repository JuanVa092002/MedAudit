import { Component, OnInit, inject } from '@angular/core';
import { RouterLink } from '@angular/router';
import { catchError, of } from 'rxjs';

import { PageHeader } from '@/app/shared/components/page-header/page-header';
import { MetricCard } from '@/app/shared/components/metric-card/metric-card';
import { ValidacionesApi, HealthApi } from '@core/services/validaciones-api';
import { CargasApi } from '@core/services/cargas-api';
import { RespuestaCarga } from '@/app/models/api/carga';
import { formatViewerDateTime } from '@/app/core/utils/date-time';
import { formatMoney } from '@/app/core/utils/money';
import { environment } from '@/environments/environment';

@Component({
  selector: 'app-home',
  standalone: true,
  imports: [
    RouterLink,
    PageHeader,
    MetricCard
  ],
  templateUrl: './home.html',
  styleUrl: './home.scss'
})
export class Home implements OnInit {

  readonly apiConfigured = environment.apiConfigured;

  private readonly validacionesApi = inject(ValidacionesApi);
  private readonly cargasApi = inject(CargasApi);
  private readonly healthApi = inject(HealthApi);

  metrics = {
    audits: null as number | null,
    inconsistencies: null as number | null,
    consistent: null as number | null,
    potentialLeakage: null as number | null
  };

  recentCargas: RespuestaCarga[] = [];
  apiStatus: 'ok' | 'error' | 'pending' = 'pending';
  mlStatus: 'ok' | 'error' | 'pending' = 'pending';
  dataStatus: 'ok' | 'error' | 'pending' = 'pending';

  ngOnInit(): void {
    this.healthApi.salud().pipe(catchError(() => of(null))).subscribe((salud) => {
      this.apiStatus = salud?.status === 'ok' ? 'ok' : 'error';
    });

    this.healthApi.inferenciaStatus().pipe(catchError(() => of(null))).subscribe((inferencia) => {
      const dlOk = Boolean(inferencia?.dl?.disponible);
      const mlOk = Boolean(inferencia?.ml?.disponible);
      this.mlStatus = dlOk || mlOk ? 'ok' : 'error';
    });

    this.validacionesApi.resumen().pipe(catchError(() => of(null))).subscribe((resumen) => {
      if (!resumen) {
        this.dataStatus = 'error';
        return;
      }
      this.metrics = {
        ...this.metrics,
        inconsistencies: resumen.total_inconsistencias ?? null,
        consistent:
          resumen.total_registros != null && resumen.total_inconsistencias != null
            ? resumen.total_registros - resumen.total_inconsistencias
            : null,
        potentialLeakage: resumen.valor_inconsistencias ?? null,
      };
      this.dataStatus = (resumen.total_registros ?? 0) > 0 ? 'ok' : 'error';
    });

    this.cargasApi.listar().pipe(catchError(() => of(null))).subscribe((cargas) => {
      if (!cargas) {
        return;
      }
      const completadas = cargas.items.filter((c) => c.estado === 'lista').length;
      this.metrics = {
        ...this.metrics,
        audits: completadas,
      };
      this.recentCargas = cargas.items.slice(0, 5);
    });
  }

  formatFecha(carga: RespuestaCarga): string {
    return formatViewerDateTime(carga.created_at);
  }

  formatMoney = formatMoney;

  formatNumber(value: number | null | undefined): string {
    if (value === null || value === undefined) {
      return '—';
    }
    return new Intl.NumberFormat('es-CO').format(value);
  }
}
