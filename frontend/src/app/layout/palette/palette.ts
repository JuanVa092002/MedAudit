import { Component, ElementRef, computed, effect, inject, model, signal, viewChild } from '@angular/core';
import { Router } from '@angular/router';
import {
  ChartColumn,
  FileClock,
  FileSpreadsheet,
  House,
  LucideAngularModule,
  LucideIconData,
  Plus,
  Search,
  SunMoon,
  UserSearch,
} from 'lucide-angular';

import { RespuestaCarga } from '@/app/models/api/carga';
import { formatViewerDate } from '@/app/core/utils/date-time';
import { normalizarAtencion } from '@/app/core/utils/atencion';
import { ALERTAS } from '@core/labels/alertas';
import { CargasApi } from '@core/services/cargas-api';
import { SesionService } from '@core/services/sesion';
import { TemaService } from '@core/services/tema';

interface Comando {
  id: string;
  texto: string;
  detalle?: string;
  icono: LucideIconData;
  ejecutar: () => void;
}

const sinTildes = (texto: string): string =>
  texto.normalize('NFD').replace(/\p{Diacritic}/gu, '').toLowerCase();

/** Buscador global (Ctrl K): ir a una página, a una carga o a una atención. */
@Component({
  selector: 'app-palette',
  imports: [LucideAngularModule],
  templateUrl: './palette.html',
  styleUrl: './palette.scss',
})
export class Palette {
  private readonly router = inject(Router);
  private readonly cargasApi = inject(CargasApi);
  private readonly tema = inject(TemaService);
  private readonly sesion = inject(SesionService);

  readonly abierta = model(false);

  protected readonly SearchIcon = Search;
  protected readonly consulta = signal('');
  protected readonly indice = signal(0);
  private readonly cargas = signal<RespuestaCarga[]>([]);

  private readonly dialogo = viewChild.required<ElementRef<HTMLDialogElement>>('dialogo');

  constructor() {
    effect(() => {
      const dialogo = this.dialogo().nativeElement;
      if (this.abierta() && !dialogo.open) {
        this.consulta.set('');
        this.indice.set(0);
        dialogo.showModal();
        this.cargasApi.listar().subscribe({
          next: ({ items }) => this.cargas.set(items),
          error: () => this.cargas.set([]),
        });
      } else if (!this.abierta() && dialogo.open) {
        dialogo.close();
      }
    });
  }

  protected readonly comandos = computed<Comando[]>(() => {
    const consulta = sinTildes(this.consulta().trim());
    const cargas = this.cargas();
    const activa = cargas.find((c) => c.activa) ?? cargas.find((c) => c.estado === 'lista');
    const ir = (ruta: unknown[], queryParams = {}) => () =>
      void this.router.navigate(ruta, { queryParams });

    const todos: Comando[] = [
      { id: 'nueva', texto: 'Nueva auditoría', icono: Plus, ejecutar: ir(['/audit/new']) },
      { id: 'inicio', texto: 'Ir a Inicio', icono: House, ejecutar: ir(['/home']) },
      { id: 'auditorias', texto: 'Ir a Auditorías', icono: FileClock, ejecutar: ir(['/audit/history']) },
    ];
    if (this.sesion.perfil()?.analytics) {
      todos.push({ id: 'analytics', texto: 'Ir a Analytics', icono: ChartColumn, ejecutar: ir(['/analytics']) });
    }
    todos.push({ id: 'tema', texto: 'Cambiar tema claro u oscuro', icono: SunMoon, ejecutar: () => this.tema.alternar() });

    if (activa) {
      todos.push(
        ...ALERTAS.map((alerta) => ({
          id: alerta.codigo,
          texto: `Ver hallazgos: ${alerta.etiqueta.toLowerCase()}`,
          detalle: activa.carga_id,
          icono: FileSpreadsheet,
          ejecutar: ir(['/audit/result', activa.carga_id], { alerta: alerta.codigo }),
        }))
      );
    }
    todos.push(
      ...cargas
        .filter((c) => c.estado === 'lista')
        .slice(0, 6)
        .map((carga) => ({
          id: carga.carga_id,
          texto: `Abrir carga ${carga.carga_id}`,
          detalle: formatViewerDate(carga.created_at),
          icono: FileSpreadsheet,
          ejecutar: ir(['/audit/result', carga.carga_id]),
        }))
    );

    if (!consulta) {
      return todos.slice(0, 5);
    }

    const resultado = todos.filter((c) =>
      sinTildes(`${c.texto} ${c.detalle ?? ''}`).includes(consulta)
    );
    if (activa && /^(atn[-\s]?)?\d{1,6}$/.test(consulta)) {
      const atencion = normalizarAtencion(consulta)!;
      resultado.unshift({
        id: 'atencion',
        texto: `Buscar atención ${atencion}`,
        detalle: activa.carga_id,
        icono: UserSearch,
        ejecutar: ir(['/audit/result', activa.carga_id], { atencion }),
      });
    }
    return resultado;
  });

  protected escribir(evento: Event): void {
    this.consulta.set((evento.target as HTMLInputElement).value);
    this.indice.set(0);
  }

  protected tecla(evento: KeyboardEvent): void {
    const total = this.comandos().length;
    if (evento.key === 'ArrowDown' && total) {
      evento.preventDefault();
      this.indice.update((i) => (i + 1) % total);
    } else if (evento.key === 'ArrowUp' && total) {
      evento.preventDefault();
      this.indice.update((i) => (i - 1 + total) % total);
    } else if (evento.key === 'Enter') {
      evento.preventDefault();
      this.elegir(this.comandos()[this.indice()]);
    }
  }

  protected elegir(comando: Comando | undefined): void {
    if (!comando) {
      return;
    }
    this.abierta.set(false);
    comando.ejecutar();
  }

  protected clicFondo(evento: MouseEvent): void {
    if (evento.target === this.dialogo().nativeElement) {
      this.abierta.set(false);
    }
  }
}
