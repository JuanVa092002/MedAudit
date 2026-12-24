import { Component, inject, output } from '@angular/core';
import { RouterLink, RouterLinkActive } from '@angular/router';
import {
  ChartColumn,
  FileClock,
  House,
  LucideAngularModule,
  Moon,
  Plus,
  Search,
  Sun,
} from 'lucide-angular';

import { SaludService } from '@core/services/salud';
import { TemaService } from '@core/services/tema';

@Component({
  selector: 'app-topbar',
  imports: [RouterLink, RouterLinkActive, LucideAngularModule],
  templateUrl: './topbar.html',
  styleUrl: './topbar.scss',
})
export class Topbar {
  protected readonly salud = inject(SaludService);
  protected readonly tema = inject(TemaService);

  readonly buscar = output<void>();

  protected readonly iconos = { Moon, Plus, Search, Sun };

  protected readonly secciones = [
    { ruta: '/home', texto: 'Inicio', icono: House },
    { ruta: '/audit/history', texto: 'Auditorías', icono: FileClock },
    { ruta: '/analytics', texto: 'Analytics', icono: ChartColumn },
  ];

  protected readonly teclaAtajo = /Mac|iPhone|iPad/.test(navigator.userAgent) ? '⌘K' : 'Ctrl K';

  protected get textoSalud(): string {
    switch (this.salud.estado()) {
      case 'ok':
        return 'API en línea';
      case 'error':
        return 'API sin respuesta';
      default:
        return 'Verificando API';
    }
  }
}
