import { Directive, OnDestroy, OnInit, computed, inject, signal } from '@angular/core';
import { Router } from '@angular/router';
import { Subscription, interval } from 'rxjs';
import { Check, CircleAlert, LoaderCircle } from 'lucide-angular';

import { RespuestaCarga } from '@/app/models/api/carga';
import { iaCargaPendiente } from '@/app/core/mappers/audit-mapper';
import { mensajeDeError } from '@/app/core/utils/http-error';
import { AuditApi } from '@core/services/audit-api';
import { AuditState } from '@core/services/audit-state';

interface Etapa {
  id: string;
  titulo: string;
  descripcion: string;
}

const ETAPAS: readonly Etapa[] = [
  { id: 'upload', titulo: 'Recibir archivos', descripcion: 'Subimos los datos al servidor.' },
  { id: 'validation', titulo: 'Validar estructura', descripcion: 'Revisamos columnas y formatos.' },
  { id: 'integration', titulo: 'Unir las bases', descripcion: 'Relacionamos historia clínica y prefactura.' },
  { id: 'dataset', titulo: 'Preparar registros', descripcion: 'Dejamos una fila por procedimiento.' },
  { id: 'model', titulo: 'Analizar registros', descripcion: 'Evaluamos cada procedimiento.' },
  { id: 'rules', titulo: 'Aplicar reglas', descripcion: 'Facturación, soporte, cantidad y diagnóstico.' },
  { id: 'pairwise', titulo: 'Comparar códigos CUPS', descripcion: 'Contrastamos el texto clínico con el código facturado.' },
  { id: 'results', titulo: 'Consolidar resultados', descripcion: 'Reunimos los hallazgos.' },
];

const indiceDe = (id: string): number => ETAPAS.findIndex((etapa) => etapa.id === id);

@Directive()
export abstract class ProcessingBase implements OnInit, OnDestroy {
  private readonly router = inject(Router);
  private readonly auditState = inject(AuditState);
  private readonly auditApi = inject(AuditApi);

  private subscription: Subscription | null = null;
  private reloj: Subscription | null = null;
  private salida: ReturnType<typeof setTimeout> | null = null;

  protected readonly etapas = ETAPAS;
  protected readonly iconos = { Check, CircleAlert, LoaderCircle };

  protected readonly estado = signal<'procesando' | 'completada' | 'error'>('procesando');
  protected readonly etapaActual = signal(0);
  protected readonly mensaje = signal<string | null>(null);
  protected readonly error = signal<string | null>(null);
  protected readonly cargaId = signal<string | null>(null);
  protected readonly segundos = signal(0);

  protected readonly progreso = computed(() =>
    this.estado() === 'completada' ? 100 : Math.round((this.etapaActual() / ETAPAS.length) * 100)
  );

  protected readonly tiempo = computed(() => {
    const total = this.segundos();
    return `${Math.floor(total / 60)}:${String(total % 60).padStart(2, '0')}`;
  });

  ngOnInit(): void {
    if (this.auditState.getProcessStatus() !== 'ready') {
      void this.router.navigate(['/audit/new'], { replaceUrl: true });
      return;
    }
    this.iniciar();
  }

  ngOnDestroy(): void {
    this.detener();
  }

  protected iniciar(): void {
    this.detener();
    this.estado.set('procesando');
    this.etapaActual.set(0);
    this.mensaje.set(null);
    this.error.set(null);
    this.cargaId.set(null);
    this.segundos.set(0);
    this.auditState.setProcessStatus('processing');
    this.reloj = interval(1000).subscribe(() => this.segundos.update((s) => s + 1));

    this.subscription = this.auditApi
      .subirAuditoria(
        this.auditState.getInputMode(),
        this.auditState.getUnifiedFile(),
        this.auditState.getSeparatedFiles()
      )
      .subscribe({
        next: (carga) => {
          this.cargaId.set(carga.carga_id);
          this.auditState.setAuditId(carga.carga_id);
          this.actualizar(carga);
          this.seguir(carga.carga_id);
        },
        error: (error: unknown) =>
          this.fallar(mensajeDeError(error, 'No se pudieron subir los archivos.')),
      });
  }

  /** Antes de subir se puede abortar; después, el servidor sigue por su cuenta. */
  protected salir(): void {
    this.detener();
    this.auditState.clear();
    void this.router.navigate([this.cargaId() ? '/audit/history' : '/audit/new']);
  }

  private seguir(cargaId: string): void {
    this.subscription = this.auditApi.seguirProgreso(cargaId).subscribe({
      next: (carga) => {
        this.actualizar(carga);

        if (carga.estado === 'error') {
          this.auditApi.obtenerError(cargaId).subscribe({
            next: (mensaje) => this.fallar(mensaje),
            error: () => this.fallar('No se pudo procesar la auditoría.'),
          });
        } else if (carga.estado === 'lista' && !iaCargaPendiente(carga)) {
          this.completar(cargaId);
        }
      },
      error: (error: unknown) =>
        this.fallar(mensajeDeError(error, 'Se perdió el seguimiento de la auditoría.')),
    });
  }

  private actualizar(carga: RespuestaCarga): void {
    const comparando = carga.estado === 'lista' && iaCargaPendiente(carga);
    this.etapaActual.set(this.etapaDe(carga));
    this.mensaje.set((comparando ? carga.ia_mensaje : carga.mensaje_usuario) || null);
  }

  private etapaDe(carga: RespuestaCarga): number {
    if (carga.estado === 'lista') {
      return indiceDe(iaCargaPendiente(carga) ? 'pairwise' : 'results');
    }
    const progreso = carga.progreso ?? 0;
    if (progreso < 10) return indiceDe('upload');
    if (progreso < 30) return indiceDe('validation');
    if (progreso < 50) return indiceDe('integration');
    if (progreso < 70) return indiceDe('dataset');
    if (progreso < 90) return indiceDe('model');
    return indiceDe('rules');
  }

  private completar(cargaId: string): void {
    this.reloj?.unsubscribe();
    this.estado.set('completada');
    this.auditState.clear();
    // Un instante para ver las dos barras alineadas antes de abrir el resultado.
    this.salida = setTimeout(
      () => void this.router.navigate(['/audit/result', cargaId], { replaceUrl: true }),
      900
    );
  }

  private fallar(mensaje: string): void {
    this.reloj?.unsubscribe();
    this.estado.set('error');
    this.error.set(mensaje);
    this.auditState.setError(mensaje);
  }

  private detener(): void {
    this.subscription?.unsubscribe();
    this.reloj?.unsubscribe();
    if (this.salida) {
      clearTimeout(this.salida);
    }
  }
}
