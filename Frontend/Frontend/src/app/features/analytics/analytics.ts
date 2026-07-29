import { Component, OnInit, inject } from '@angular/core';

import { ValidacionesApi } from '@core/services/validaciones-api';
import { ResumenValidaciones } from '@/app/models/api/validacion';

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

  ngOnInit(): void {
    this.validacionesApi.resumen().subscribe({
      next: (resumen) => {
        this.resumen = resumen;
      },
    });
  }

  formatNumber(value: number | null | undefined): string {
    if (value === null || value === undefined) {
      return '—';
    }
    return new Intl.NumberFormat('es-CO').format(value);
  }
}
