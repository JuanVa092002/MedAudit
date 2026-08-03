import {
  Component,
  OnDestroy,
  OnInit,
  inject
} from '@angular/core';

import { Router } from '@angular/router';
import { Subscription } from 'rxjs';

import { AuditState } from '@core/services/audit-state';
import { AuditApi } from '@core/services/audit-api';
import { RespuestaCarga } from '@/app/models/api/carga';
import { iaCargaPendiente } from '@/app/core/mappers/audit-mapper';

type ProcessingStageStatus =
  | 'pending'
  | 'active'
  | 'completed'
  | 'error';

interface ProcessingStage {
  id: string;
  title: string;
  description: string;
  status: ProcessingStageStatus;
}

@Component({
  selector: 'app-processing',
  standalone: true,
  imports: [],
  templateUrl: './processing.html',
  styleUrl: './processing.scss'
})
export class Processing implements OnInit, OnDestroy {

  private readonly router = inject(Router);
  private readonly auditState = inject(AuditState);
  private readonly auditApi = inject(AuditApi);

  private subscription: Subscription | null = null;

  stages: ProcessingStage[] = [
    {
      id: 'upload',
      title: 'Archivos recibidos',
      description: 'Información preparada para procesamiento.',
      status: 'pending'
    },
    {
      id: 'validation',
      title: 'Validación inicial',
      description: 'Verificando estructura y consistencia básica.',
      status: 'pending'
    },
    {
      id: 'integration',
      title: 'Integración de datos',
      description: 'Relacionando las bases clínicas y administrativas.',
      status: 'pending'
    },
    {
      id: 'dataset',
      title: 'Preparación del dataset',
      description: 'Generando el dataset para el procesamiento.',
      status: 'pending'
    },
    {
      id: 'model',
      title: 'Ejecución del modelo',
      description: 'Analizando los registros mediante el modelo.',
      status: 'pending'
    },
    {
      id: 'rules',
      title: 'Reglas determinísticas',
      description: 'Aplicando las validaciones definidas para auditoría.',
      status: 'pending'
    },
    {
      id: 'pairwise',
      title: 'Análisis CUPS (pairwise)',
      description: 'Comparando texto clínico con códigos facturados…',
      status: 'pending'
    },
    {
      id: 'results',
      title: 'Generación de resultados',
      description: 'Consolidando los hallazgos de la auditoría.',
      status: 'pending'
    }
  ];

  currentStageIndex = -1;

  isProcessing = false;

  isCompleted = false;

  errorMessage: string | null = null;


  ngOnInit(): void {
    if (this.auditState.getProcessStatus() !== 'ready') {
      this.router.navigate(['/audit/new']);
    }
  }


  startProcessing(): void {

    if (this.isProcessing) {
      return;
    }

    this.isProcessing = true;
    this.isCompleted = false;
    this.errorMessage = null;
    this.auditState.setProcessStatus('processing');
    this.resetStages();

    const mode = this.auditState.getInputMode();
    const unifiedFile = this.auditState.getUnifiedFile();
    const separatedFiles = this.auditState.getSeparatedFiles();

    this.subscription = this.auditApi
      .subirAuditoria(mode, unifiedFile, separatedFiles)
      .subscribe({
        next: (carga) => {
          this.auditState.setAuditId(carga.carga_id);
          this.actualizarEtapas(carga);
          this.escucharProgreso(carga.carga_id);
        },
        error: (error: Error) => {
          this.marcarError(error.message);
        },
      });
  }


  private escucharProgreso(cargaId: string): void {
    this.subscription?.unsubscribe();
    this.subscription = this.auditApi.seguirProgreso(cargaId).subscribe({
      next: (carga) => {
        this.actualizarEtapas(carga);

        if (carga.estado === 'error') {
          this.auditApi.obtenerError(cargaId).subscribe({
            next: (mensaje) => this.marcarError(mensaje),
            error: () => this.marcarError('No se pudo procesar la auditoría.'),
          });
          return;
        }

        // Completada solo cuando ETL + pairwise terminaron
        if (carga.estado === 'lista' && !iaCargaPendiente(carga)) {
          this.finalizarConExito(carga);
        }
      },
      error: (error: Error) => this.marcarError(error.message),
    });
  }


  private finalizarConExito(carga: RespuestaCarga): void {
    this.auditApi.obtenerResultado(carga.carga_id, carga.created_at).subscribe({
      next: (result) => {
        this.isProcessing = false;
        this.isCompleted = true;
        this.auditState.setResult(result);
        this.actualizarEtapas({ ...carga, estado: 'lista', progreso: 100 });

        setTimeout(() => {
          this.router.navigate(['/audit/result']);
        }, 1200);
      },
      error: (error: Error) => this.marcarError(error.message),
    });
  }


  private actualizarEtapas(carga: RespuestaCarga): void {
    const progreso = carga.progreso ?? 0;
    const stageIndex = this.progresoAEtapa(progreso, carga);

    this.stages.forEach((stage, index) => {
      if (index < stageIndex) {
        stage.status = 'completed';
      } else if (index === stageIndex) {
        stage.status = carga.estado === 'error' ? 'error' : 'active';
        if (stage.id === 'pairwise' && iaCargaPendiente(carga)) {
          stage.description =
            carga.ia_mensaje ||
            'Comparando texto clínico con códigos facturados…';
        } else {
          stage.description = carga.mensaje_usuario || stage.description;
        }
      } else {
        stage.status = 'pending';
      }
    });

    this.currentStageIndex = stageIndex;
  }


  private progresoAEtapa(progreso: number, carga: RespuestaCarga): number {
    const pairwiseIdx = this.stages.findIndex((s) => s.id === 'pairwise');
    const resultsIdx = this.stages.length - 1;

    if (carga.estado === 'lista' && !iaCargaPendiente(carga)) {
      return resultsIdx;
    }
    // ETL listo, pairwise en curso → quedarse en "Procesando"
    if (carga.estado === 'lista' && iaCargaPendiente(carga)) {
      return pairwiseIdx >= 0 ? pairwiseIdx : resultsIdx - 1;
    }
    if (progreso < 10) {
      return 0;
    }
    if (progreso < 30) {
      return 1;
    }
    if (progreso < 50) {
      return 2;
    }
    if (progreso < 70) {
      return 3;
    }
    if (progreso < 90) {
      return 4;
    }
    // Reglas determinísticas (antes del pairwise)
    return pairwiseIdx > 0 ? pairwiseIdx - 1 : 5;
  }


  private marcarError(mensaje: string): void {
    this.isProcessing = false;
    this.isCompleted = false;
    this.errorMessage = mensaje;
    this.auditState.setError(mensaje);
    this.stages.forEach((stage, index) => {
      if (index === this.currentStageIndex || stage.status === 'active') {
        stage.status = 'error';
      }
    });
  }


  cancel(): void {
    this.subscription?.unsubscribe();
    this.isProcessing = false;
    this.auditState.clear();
    this.router.navigate(['/home']);
  }


  goToResult(): void {
    if (!this.isCompleted) {
      return;
    }
    this.router.navigate(['/audit/result']);
  }


  getProgress(): number {
    if (this.isCompleted) {
      return 100;
    }

    const completed = this.stages.filter(
      stage => stage.status === 'completed'
    ).length;

    return Math.round((completed / this.stages.length) * 100);
  }


  private resetStages(): void {
    this.stages.forEach(stage => {
      stage.status = 'pending';
    });
    this.currentStageIndex = -1;
  }


  ngOnDestroy(): void {
    this.subscription?.unsubscribe();
  }
}
