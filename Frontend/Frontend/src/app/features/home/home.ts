import { Component, OnInit, inject } from '@angular/core';
import { RouterLink } from '@angular/router';
import { forkJoin } from 'rxjs';

import { PageHeader } from '@/app/shared/components/page-header/page-header';
import { MetricCard } from '@/app/shared/components/metric-card/metric-card';
import { ValidacionesApi, HealthApi } from '@core/services/validaciones-api';
import { CargasApi } from '@core/services/cargas-api';
import { RespuestaCarga } from '@/app/models/api/carga';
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
    forkJoin({
      resumen: this.validacionesApi.resumen(),
      cargas: this.cargasApi.listar(),
      salud: this.healthApi.salud(),
      inferencia: this.healthApi.inferenciaStatus(),
    }).subscribe({
      next: ({ resumen, cargas, salud, inferencia }) => {
        const completadas = cargas.items.filter((c) => c.estado === 'lista').length;
        this.metrics = {
          audits: completadas,
          inconsistencies: resumen.total_inconsistencias,
          consistent: resumen.total_registros - resumen.total_inconsistencias,
          potentialLeakage: Math.round(resumen.valor_inconsistencias),
        };
        this.recentCargas = cargas.items.slice(0, 5);
        this.apiStatus = salud.status === 'ok' ? 'ok' : 'error';
        this.mlStatus = inferencia.dl.disponible ? 'ok' : 'error';
        this.dataStatus = resumen.total_registros > 0 ? 'ok' : 'error';
      },
      error: () => {
        this.apiStatus = 'error';
        this.mlStatus = 'error';
        this.dataStatus = 'error';
      },
    });
  }

  formatFecha(carga: RespuestaCarga): string {
    if (!carga.created_at) {
      return '—';
    }
    return new Date(carga.created_at).toLocaleString('es-CO');
  }
}
