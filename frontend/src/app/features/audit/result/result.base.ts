import { Directive, ElementRef, OnDestroy, computed, inject, signal, viewChild } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Params, Router } from '@angular/router';
import { Subscription, catchError, combineLatest, map, of, switchMap, tap } from 'rxjs';
import {
  ArrowRight,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  Download,
  LoaderCircle,
  Search,
  X,
} from 'lucide-angular';
import { toast } from 'ngx-sonner';

import { RespuestaCarga } from '@/app/models/api/carga';
import {
  FiltrosValidacion,
  RegistroValidacion,
  RespuestaListaValidaciones,
  ResumenValidaciones,
} from '@/app/models/api/validacion';
import { iaCargaPendiente } from '@/app/core/mappers/audit-mapper';
import { mapResumenToCotejo } from '@/app/core/mappers/cotejo';
import { normalizarAtencion } from '@/app/core/utils/atencion';
import { formatViewerDate } from '@/app/core/utils/date-time';
import { formatMoney } from '@/app/core/utils/money';
import { formatNumber } from '@/app/core/utils/number';
import { ALERTAS, codigosAlerta, etiquetaAlerta, severidadAlerta } from '@core/labels/alertas';
import { AuditApi } from '@core/services/audit-api';
import { ValidacionesApi } from '@core/services/validaciones-api';

type Exportacion = 'carga' | 'vista-csv' | 'vista-json';

const POR_PAGINA = 25;

@Directive({
  host: {
    '(document:click)': 'cerrarMenu($event)',
    '(document:keydown.escape)': 'menuAbierto.set(false)',
  },
})
export abstract class ResultBase implements OnDestroy {
  private readonly ruta = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly auditApi = inject(AuditApi);
  private readonly validacionesApi = inject(ValidacionesApi);

  protected readonly iconos = {
    ArrowRight, ChevronDown, ChevronLeft, ChevronRight, Download, LoaderCircle, Search, X,
  };
  protected readonly n = formatNumber;
  protected readonly dinero = formatMoney;
  protected readonly fecha = formatViewerDate;
  protected readonly codigos = codigosAlerta;
  protected readonly etiqueta = etiquetaAlerta;
  protected readonly severidad = severidadAlerta;

  private readonly menu = viewChild<ElementRef<HTMLElement>>('menu');
  private readonly registros = viewChild<ElementRef<HTMLElement>>('registros');

  protected readonly id = signal('');
  protected readonly carga = signal<RespuestaCarga | null>(null);
  protected readonly resumen = signal<ResumenValidaciones | null>(null);
  protected readonly fallo = signal(false);

  protected readonly filtros = signal<FiltrosValidacion>({});
  protected readonly lista = signal<RespuestaListaValidaciones | null>(null);
  protected readonly cargandoLista = signal(true);
  protected readonly falloLista = signal(false);

  protected readonly menuAbierto = signal(false);
  protected readonly exportando = signal(false);
  protected readonly abierto = signal<number | null>(null);

  /** La comparación de códigos puede seguir cuando ya hay resultados. */
  protected readonly analizando = computed(() => {
    const carga = this.carga();
    return carga ? iaCargaPendiente(carga) : false;
  });

  protected readonly cotejo = computed(() => {
    const resumen = this.resumen();
    return resumen ? mapResumenToCotejo(resumen) : null;
  });

  protected readonly opciones = computed(() => {
    const resumen = this.resumen();
    const porAlerta = resumen?.por_alerta ?? {};
    const total = Math.max(1, resumen?.total_registros ?? 0);
    const filas = [
      { codigo: '', texto: 'Todos los registros', total: resumen?.total_registros, tono: '' },
      { codigo: 'INCONSISTENTE', texto: 'Con hallazgos', total: resumen?.total_inconsistencias, tono: 'alta' },
      ...ALERTAS.map((alerta) => ({
        codigo: alerta.codigo,
        texto: alerta.etiqueta,
        total: porAlerta[alerta.codigo] ?? resumen?.por_flag[alerta.codigo] ?? 0,
        tono: alerta.severidad.toLowerCase(),
      })),
      { codigo: 'CONSISTENTE', texto: 'Sin hallazgos', total: porAlerta['CONSISTENTE'], tono: '' },
    ];
    return filas.map((fila) => ({ ...fila, ancho: ((fila.total ?? 0) / total) * 100 }));
  });

  protected readonly listaEps = computed(() => Object.keys(this.resumen()?.por_eps ?? {}).sort());

  protected readonly hayFiltros = computed(() => {
    const { alerta, eps, id_atencion, estado_conciliacion } = this.filtros();
    return Boolean(alerta || eps || id_atencion || estado_conciliacion);
  });

  protected readonly tituloLista = computed(() => {
    const { alerta, estado_conciliacion } = this.filtros();
    if (alerta === 'INCONSISTENTE' && estado_conciliacion === 'COINCIDE') {
      return 'Facturados con diferencias';
    }
    return alerta ? etiquetaAlerta(alerta) : 'Todos los registros';
  });

  protected readonly registroAbierto = computed<RegistroValidacion | null>(() => {
    const indice = this.abierto();
    return indice === null ? null : (this.lista()?.items[indice] ?? null);
  });

  /** Posición del registro abierto dentro de todo el resultado filtrado. */
  protected readonly posicion = computed(() => {
    const lista = this.lista();
    return lista ? (lista.page - 1) * lista.page_size + (this.abierto() ?? 0) + 1 : 0;
  });

  /** Al cruzar de página desde el detalle, qué registro abrir cuando llegue. */
  private alLlegar: 'primero' | 'ultimo' | null = null;
  private seguimiento: Subscription | null = null;

  constructor() {
    this.ruta.paramMap
      .pipe(
        map((params) => params.get('id') ?? ''),
        takeUntilDestroyed()
      )
      .subscribe((id) => {
        this.id.set(id);
        this.cargar();
      });

    combineLatest([this.ruta.paramMap, this.ruta.queryParamMap])
      .pipe(
        map(([params, query]): FiltrosValidacion => ({
          carga_id: params.get('id') ?? '',
          alerta: query.get('alerta') ?? undefined,
          eps: query.get('eps') ?? undefined,
          id_atencion: query.get('atencion') ?? undefined,
          estado_conciliacion: query.get('estado') ?? undefined,
          page: Math.max(1, Number(query.get('page')) || 1),
          page_size: POR_PAGINA,
        })),
        tap((filtros) => this.filtros.set(filtros)),
        switchMap((filtros) => this.pedirLista(filtros)),
        takeUntilDestroyed()
      )
      .subscribe((lista) => this.recibirLista(lista));
  }

  ngOnDestroy(): void {
    this.seguimiento?.unsubscribe();
  }

  protected cargar(): void {
    this.fallo.set(false);
    this.resumen.set(null);
    this.carga.set(null);
    this.pedirResumen();

    this.seguimiento?.unsubscribe();
    let estabaAnalizando = false;
    this.seguimiento = this.auditApi.seguirEnriquecimientoIa(this.id()).subscribe({
      next: (carga) => {
        this.carga.set(carga);
        const pendiente = iaCargaPendiente(carga);
        if (estabaAnalizando && !pendiente) {
          this.pedirResumen();
          this.recargarLista();
        }
        estabaAnalizando = pendiente;
      },
      error: () => this.fallo.set(true),
    });
  }

  protected recargarLista(): void {
    this.pedirLista(this.filtros()).subscribe((lista) => this.recibirLista(lista));
  }

  /** Cambia filtros en la URL; cualquier cambio vuelve a la primera página. */
  protected filtrar(cambios: Params): void {
    this.abierto.set(null);
    void this.router.navigate([], {
      relativeTo: this.ruta,
      queryParams: { page: null, ...cambios },
      queryParamsHandling: 'merge',
      replaceUrl: true,
    });
  }

  protected elegirAlerta(codigo: string): void {
    this.filtrar({ alerta: codigo || null, estado: null });
  }

  protected buscarAtencion(evento: Event, texto: string): void {
    evento.preventDefault();
    this.filtrar({ atencion: normalizarAtencion(texto) });
  }

  protected limpiar(): void {
    this.filtrar({ alerta: null, eps: null, atencion: null, estado: null });
  }

  protected irAPagina(pagina: number): void {
    this.filtrar({ page: pagina > 1 ? pagina : null });
    this.registros()?.nativeElement.scrollIntoView({ block: 'start' });
  }

  /** Abre el primer registro sin que nadie lo pida. */
  protected abrirPrimero(): void {
    const primero = this.lista()?.items[0];
    if (primero) {
      this.abierto.set(0);
    }
  }

  protected mover(paso: 1 | -1): void {
    const lista = this.lista();
    const actual = this.abierto();
    if (!lista || actual === null || this.cargandoLista()) {
      return;
    }
    const destino = actual + paso;
    if (lista.items[destino]) {
      this.abierto.set(destino);
    } else if (paso === 1 ? lista.page < lista.total_pages : lista.page > 1) {
      this.alLlegar = paso === 1 ? 'primero' : 'ultimo';
      void this.router.navigate([], {
        relativeTo: this.ruta,
        queryParams: { page: lista.page + paso },
        queryParamsHandling: 'merge',
        replaceUrl: true,
      });
    }
  }

  protected exportar(tipo: Exportacion): void {
    this.menuAbierto.set(false);
    if (this.exportando()) {
      return;
    }
    this.exportando.set(true);

    const { page: _page, page_size: _size, ...filtros } = this.filtros();
    const format = tipo === 'vista-json' ? 'json' : 'csv';
    const nombre =
      tipo === 'carga'
        ? `validaciones_completas_ia_${this.id()}.csv`
        : `validaciones_${this.id()}.${format}`;
    const descarga$ =
      tipo === 'carga'
        ? this.validacionesApi.exportarCompleto(this.id())
        : this.validacionesApi.exportar({ ...filtros, format });

    const aviso = toast.loading('Preparando la descarga…');
    descarga$.subscribe({
      next: (blob) => {
        const url = URL.createObjectURL(blob);
        const enlace = document.createElement('a');
        enlace.href = url;
        enlace.download = nombre;
        enlace.click();
        URL.revokeObjectURL(url);
        this.exportando.set(false);
        toast.success('Descarga lista', { id: aviso, description: nombre });
      },
      error: () => {
        this.exportando.set(false);
        toast.error('No se pudo exportar', {
          id: aviso,
          description: 'Vuelve a intentarlo en unos segundos.',
        });
      },
    });
  }

  protected cerrarMenu(evento: Event): void {
    if (!this.menu()?.nativeElement.contains(evento.target as Node)) {
      this.menuAbierto.set(false);
    }
  }

  private pedirResumen(): void {
    this.validacionesApi.resumen(this.id()).subscribe({
      next: (resumen) => this.resumen.set(resumen),
      error: () => this.fallo.set(true),
    });
  }

  private pedirLista(filtros: FiltrosValidacion) {
    this.cargandoLista.set(true);
    this.falloLista.set(false);
    return this.validacionesApi.listar(filtros).pipe(catchError(() => of(null)));
  }

  private recibirLista(lista: RespuestaListaValidaciones | null): void {
    this.cargandoLista.set(false);
    this.falloLista.set(lista === null);
    this.lista.set(lista);
    if (this.alLlegar && lista?.items.length) {
      this.abierto.set(this.alLlegar === 'primero' ? 0 : lista.items.length - 1);
    }
    this.alLlegar = null;
  }
}
