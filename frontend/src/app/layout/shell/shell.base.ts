import { Directive, OnInit, inject, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute, NavigationEnd, Router } from '@angular/router';
import { filter, map, startWith } from 'rxjs';
import { ChartColumn, FileClock, House, Moon, Plus, Search, Sun } from 'lucide-angular';

import { SaludService } from '@core/services/salud';
import { TemaService } from '@core/services/tema';

@Directive({ host: { '(document:keydown)': 'atajo($event)' } })
export abstract class ShellBase implements OnInit {
  private readonly router = inject(Router);
  private readonly ruta = inject(ActivatedRoute);

  protected readonly salud = inject(SaludService);
  protected readonly tema = inject(TemaService);

  protected readonly iconos = { Moon, Plus, Search, Sun };
  protected readonly secciones = [
    { ruta: '/home', texto: 'Inicio', icono: House },
    { ruta: '/audit/history', texto: 'Auditorías', icono: FileClock },
    { ruta: '/analytics', texto: 'Analytics', icono: ChartColumn },
  ];
  protected readonly teclaAtajo = /Mac|iPhone|iPad/.test(navigator.userAgent) ? '⌘K' : 'Ctrl K';

  protected readonly paletaAbierta = signal(false);

  /** El dashboard no trae márgenes propios: el shell le pone el marco. */
  protected readonly conMarco = toSignal(
    this.router.events.pipe(
      filter((evento) => evento instanceof NavigationEnd),
      startWith(null),
      map(() => {
        let hoja = this.ruta.snapshot;
        while (hoja.firstChild) {
          hoja = hoja.firstChild;
        }
        return hoja.data['marco'] === true;
      })
    ),
    { initialValue: false }
  );

  ngOnInit(): void {
    this.salud.verificar();
  }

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

  protected atajo(evento: KeyboardEvent): void {
    if ((evento.ctrlKey || evento.metaKey) && evento.key.toLowerCase() === 'k') {
      evento.preventDefault();
      this.paletaAbierta.update((abierta) => !abierta);
    }
  }
}
