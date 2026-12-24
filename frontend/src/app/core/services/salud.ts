import { Injectable, inject, signal } from '@angular/core';

import { HealthApi } from '@core/services/validaciones-api';

/** Estado real de la API, compartido por la barra superior y las páginas. */
@Injectable({ providedIn: 'root' })
export class SaludService {
  private readonly healthApi = inject(HealthApi);

  readonly estado = signal<'verificando' | 'ok' | 'error'>('verificando');
  readonly version = signal<string | null>(null);

  verificar(): void {
    this.estado.set('verificando');
    this.healthApi.salud().subscribe({
      next: (salud) => {
        this.estado.set(salud.status === 'ok' ? 'ok' : 'error');
        this.version.set(salud.version);
      },
      error: () => this.estado.set('error'),
    });
  }
}
