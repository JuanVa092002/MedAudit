import { Directive, OnInit, computed, inject, signal } from '@angular/core';
import { ArrowRight, CircleAlert, Plus, RotateCw } from 'lucide-angular';

import { RespuestaCarga } from '@/app/models/api/carga';
import { ResumenValidaciones } from '@/app/models/api/validacion';
import { iaCargaPendiente } from '@/app/core/mappers/audit-mapper';
import { mapResumenToCotejo } from '@/app/core/mappers/cotejo';
import { formatViewerDate, formatViewerDateTime } from '@/app/core/utils/date-time';
import { formatMoney } from '@/app/core/utils/money';
import { formatNumber, formatPercent } from '@/app/core/utils/number';
import { ALERTAS } from '@core/labels/alertas';
import { CargasApi } from '@core/services/cargas-api';
import { ValidacionesApi } from '@core/services/validaciones-api';
import { environment } from '@/environments/environment';

@Directive()
export abstract class HomeBase implements OnInit {
  private readonly validacionesApi = inject(ValidacionesApi);
  private readonly cargasApi = inject(CargasApi);

  protected readonly apiConfigured = environment.apiConfigured;
  protected readonly iconos = { ArrowRight, CircleAlert, Plus, RotateCw };

  protected readonly n = formatNumber;
  protected readonly pct = formatPercent;
  protected readonly dinero = formatMoney;
  protected readonly fecha = formatViewerDateTime;

  protected readonly estado = signal<'cargando' | 'ok' | 'vacio' | 'error'>('cargando');
  protected readonly resumen = signal<ResumenValidaciones | null>(null);
  protected readonly cargas = signal<RespuestaCarga[]>([]);
  protected readonly sinSoporte = computed(() => this.resumen()?.cobros_sin_soporte ?? []);
  protected readonly advertencias = computed(() => this.resumen()?.advertencias_codigo ?? []);

  protected readonly cotejo = computed(() => {
    const resumen = this.resumen();
    return resumen ? mapResumenToCotejo(resumen) : null;
  });

  protected readonly cargaActiva = computed(() => {
    const id = this.resumen()?.carga_activa;
    return this.cargas().find((c) => c.carga_id === id) ?? null;
  });

  protected readonly fechaActiva = computed(() => {
    const carga = this.cargaActiva();
    return carga ? formatViewerDate(carga.created_at) : null;
  });

  protected readonly hallazgos = computed(() => {
    const porFlag = this.resumen()?.por_flag ?? {};
    const filas = ALERTAS.map((alerta) => ({ ...alerta, total: porFlag[alerta.codigo] ?? 0 }));
    const maximo = Math.max(1, ...filas.map((f) => f.total));
    return filas
      .sort((a, b) => b.total - a.total)
      .map((fila) => ({ ...fila, ancho: (fila.total / maximo) * 100 }));
  });

  protected readonly valorSinSoporte = computed(() =>
    this.sinSoporte().reduce((suma, fila) => suma + fila.valor, 0)
  );

  ngOnInit(): void {
    this.cargar();
  }

  protected cargar(): void {
    this.estado.set('cargando');

    this.validacionesApi.resumen().subscribe({
      next: (resumen) => {
        this.resumen.set(resumen);
        this.estado.set(resumen.total_registros > 0 ? 'ok' : 'vacio');
      },
      error: () => this.estado.set('error'),
    });

    this.cargasApi.listar().subscribe({
      next: ({ items }) => this.cargas.set(items.slice(0, 5)),
      error: () => this.cargas.set([]),
    });
  }

  protected estadoCarga(carga: RespuestaCarga): { texto: string; clase: string } {
    if (carga.estado === 'error') {
      return { texto: 'Con error', clase: 'etiqueta--alta' };
    }
    if (carga.estado === 'lista' && !iaCargaPendiente(carga)) {
      return { texto: 'Completada', clase: 'etiqueta--ok' };
    }
    return { texto: 'En proceso', clase: 'etiqueta--media' };
  }
}
