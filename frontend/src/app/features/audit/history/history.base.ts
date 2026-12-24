import { Directive, OnInit, computed, inject, signal } from '@angular/core';
import { catchError, forkJoin, map, of, switchMap } from 'rxjs';
import { ChevronRight, Plus, Search } from 'lucide-angular';

import { RespuestaCarga } from '@/app/models/api/carga';
import { ResumenValidaciones } from '@/app/models/api/validacion';
import { iaCargaPendiente } from '@/app/core/mappers/audit-mapper';
import { Cotejo as DatosCotejo, mapResumenToCotejo } from '@/app/core/mappers/cotejo';
import { formatViewerDate, formatViewerTime } from '@/app/core/utils/date-time';
import { formatMoney } from '@/app/core/utils/money';
import { formatNumber } from '@/app/core/utils/number';
import { CargasApi } from '@core/services/cargas-api';
import { ValidacionesApi } from '@core/services/validaciones-api';

type Estado = 'completada' | 'proceso' | 'error';
type Filtro = 'todas' | Estado;

interface Fila {
  id: string;
  mensaje: string;
  fecha: string;
  hora: string;
  activa: boolean;
  estado: Estado;
  registros: number | null;
  hallazgos: number | null;
  valor: number | null;
  cotejo: DatosCotejo | null;
}

@Directive()
export abstract class HistoryBase implements OnInit {
  private readonly cargasApi = inject(CargasApi);
  private readonly validacionesApi = inject(ValidacionesApi);

  protected readonly iconos = { ChevronRight, Plus, Search };
  protected readonly n = formatNumber;
  protected readonly dinero = formatMoney;

  protected readonly estado = signal<'cargando' | 'ok' | 'error'>('cargando');
  protected readonly filas = signal<Fila[]>([]);
  protected readonly busqueda = signal('');
  protected readonly filtro = signal<Filtro>('todas');

  protected readonly filtros = computed(() => {
    const contar = (estado: Estado) => this.filas().filter((f) => f.estado === estado).length;
    return [
      { valor: 'todas' as Filtro, texto: 'Todas', total: this.filas().length },
      { valor: 'completada' as Filtro, texto: 'Completadas', total: contar('completada') },
      { valor: 'proceso' as Filtro, texto: 'En proceso', total: contar('proceso') },
      { valor: 'error' as Filtro, texto: 'Con error', total: contar('error') },
    ];
  });

  protected readonly visibles = computed(() => {
    const texto = this.busqueda().trim().toLowerCase();
    return this.filas().filter(
      (fila) =>
        (this.filtro() === 'todas' || fila.estado === this.filtro()) &&
        `${fila.id} ${fila.mensaje}`.toLowerCase().includes(texto)
    );
  });

  protected readonly etiquetas: Record<Estado, { texto: string; clase: string }> = {
    completada: { texto: 'Completada', clase: 'etiqueta--ok' },
    proceso: { texto: 'En proceso', clase: 'etiqueta--media' },
    error: { texto: 'Con error', clase: 'etiqueta--alta' },
  };

  ngOnInit(): void {
    this.cargar();
  }

  protected cargar(): void {
    this.estado.set('cargando');
    this.cargasApi
      .listar()
      .pipe(
        switchMap(({ items }) =>
          items.length ? forkJoin(items.map((carga) => this.conResumen(carga))) : of([])
        )
      )
      .subscribe({
        next: (filas) => {
          this.filas.set(filas);
          this.estado.set('ok');
        },
        error: () => this.estado.set('error'),
      });
  }

  protected limpiar(): void {
    this.busqueda.set('');
    this.filtro.set('todas');
  }

  protected escribir(evento: Event): void {
    this.busqueda.set((evento.target as HTMLInputElement).value);
  }

  /** Si falla el resumen de una carga, la fila se muestra igual, sin cifras. */
  private conResumen(carga: RespuestaCarga) {
    const completada = carga.estado === 'lista' && !iaCargaPendiente(carga);
    const resumen$ = completada
      ? this.validacionesApi.resumen(carga.carga_id).pipe(catchError(() => of(null)))
      : of(null);
    return resumen$.pipe(map((resumen) => this.aFila(carga, resumen, completada)));
  }

  private aFila(
    carga: RespuestaCarga,
    resumen: ResumenValidaciones | null,
    completada: boolean
  ): Fila {
    return {
      id: carga.carga_id,
      mensaje: carga.mensaje_usuario,
      fecha: formatViewerDate(carga.created_at),
      hora: formatViewerTime(carga.created_at),
      activa: carga.activa,
      estado: carga.estado === 'error' ? 'error' : completada ? 'completada' : 'proceso',
      registros: resumen?.total_registros ?? null,
      hallazgos: resumen?.total_inconsistencias ?? null,
      valor: resumen?.valor_inconsistencias ?? null,
      cotejo: resumen ? mapResumenToCotejo(resumen) : null,
    };
  }
}
