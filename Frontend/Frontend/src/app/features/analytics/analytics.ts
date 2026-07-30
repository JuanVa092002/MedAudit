import { Component, OnInit, inject } from '@angular/core';

import { ValidacionesApi } from '@core/services/validaciones-api';
import { ResumenValidaciones } from '@/app/models/api/validacion';

interface BreakdownItem {
  label: string;
  value: number;
}

@Component({
  selector: 'app-analytics',
  standalone: true,
  imports: [],
  templateUrl: './analytics.html',
  styleUrl: './analytics.scss'
})
export class Analytics implements OnInit {

  private readonly validacionesApi = inject(ValidacionesApi);

  resumen: ResumenValidaciones | null = null;
  error: string | null = null;

  porFlag: BreakdownItem[] = [];
  porAlerta: BreakdownItem[] = [];
  porSeveridad: BreakdownItem[] = [];
  porEps: BreakdownItem[] = [];
  porEstado: BreakdownItem[] = [];

  ngOnInit(): void {
    this.validacionesApi.resumen().subscribe({
      next: (resumen) => {
        this.resumen = resumen;
        this.porFlag = this.toBreakdown(resumen.por_flag);
        this.porAlerta = this.toBreakdown(resumen.por_alerta);
        this.porSeveridad = this.toBreakdown(resumen.por_severidad);
        this.porEps = this.toBreakdown(resumen.por_eps);
        this.porEstado = this.toBreakdown(resumen.por_estado);
      },
      error: () => {
        this.error = 'No se pudo cargar el resumen de validaciones.';
      },
    });
  }

  formatNumber(value: number | null | undefined): string {
    if (value === null || value === undefined) {
      return '—';
    }
    return new Intl.NumberFormat('es-CO').format(value);
  }

  formatPercent(value: number | null | undefined): string {
    if (value === null || value === undefined) {
      return '—';
    }
    return `${value.toFixed(1)}%`;
  }

  barWidth(value: number, items: BreakdownItem[]): string {
    const max = Math.max(...items.map((item) => item.value), 1);
    return `${Math.round((value / max) * 100)}%`;
  }

  private toBreakdown(record: Record<string, number> | undefined): BreakdownItem[] {
    if (!record) {
      return [];
    }
    return Object.entries(record)
      .map(([label, value]) => ({ label, value }))
      .sort((a, b) => b.value - a.value);
  }
}
