import { Injectable, inject } from '@angular/core';
import { Observable, interval, switchMap, takeWhile, map, throwError, startWith } from 'rxjs';

import { AuditInputMode } from '@/app/models/audit/audit-input-mode';
import { AuditResultSummary } from '@/app/models/audit-result';
import { RespuestaCarga } from '@/app/models/api/carga';
import { CargasApi } from '@core/services/cargas-api';
import { ValidacionesApi } from '@core/services/validaciones-api';
import { iaCargaPendiente, mapResumenToAuditResult } from '@/app/core/mappers/audit-mapper';
import { SourceDatasetType } from '@/app/models/data/source-dataset';
import { UploadedFile } from '@/app/models/data/uploaded-file';

@Injectable({
  providedIn: 'root',
})
export class AuditApi {
  private readonly cargasApi = inject(CargasApi);
  private readonly validacionesApi = inject(ValidacionesApi);

  subirAuditoria(
    mode: AuditInputMode,
    unifiedFile: UploadedFile | null,
    separatedFiles: Partial<Record<SourceDatasetType, UploadedFile>>
  ): Observable<RespuestaCarga> {
    if (mode === 'unified') {
      if (!unifiedFile) {
        return throwError(() => new Error('No hay archivo unificado para subir.'));
      }
      return this.cargasApi.crearUnificada(unifiedFile.file);
    }

    const formData = new FormData();
    const mapping: Record<SourceDatasetType, string> = {
      pacientes: 'pacientes',
      atenciones: 'atenciones',
      historia_clinica_detalle: 'historia_clinica',
      prefactura: 'prefactura',
    };

    for (const [frontendKey, backendKey] of Object.entries(mapping)) {
      const uploaded = separatedFiles[frontendKey as SourceDatasetType];
      if (!uploaded) {
        return throwError(
          () => new Error(`Falta el archivo requerido: ${frontendKey}`)
        );
      }
      formData.append(backendKey, uploaded.file, uploaded.name);
    }

    return this.cargasApi.crearSeparada(formData);
  }

  seguirProgreso(cargaId: string): Observable<RespuestaCarga> {
    return interval(1500).pipe(
      startWith(0),
      switchMap(() => this.cargasApi.obtener(cargaId)),
      takeWhile((carga) => {
        if (carga.estado === 'error') {
          return false;
        }
        if (carga.estado === 'recibida' || carga.estado === 'procesando') {
          return true;
        }
        // ETL lista pero pairwise aún corriendo → seguir en Processing
        return carga.estado === 'lista' && iaCargaPendiente(carga);
      }, true)
    );
  }

  /** Poll hasta que el pairwise termine (o falle). */
  seguirEnriquecimientoIa(cargaId: string): Observable<RespuestaCarga> {
    return interval(2000).pipe(
      startWith(0),
      switchMap(() => this.cargasApi.obtener(cargaId)),
      takeWhile((carga) => iaCargaPendiente(carga), true)
    );
  }

  obtenerResultado(cargaId: string, createdAt: string | null = null): Observable<AuditResultSummary> {
    return this.validacionesApi.resumen(cargaId).pipe(
      map((resumen) => mapResumenToAuditResult(resumen, cargaId, createdAt))
    );
  }

  obtenerError(cargaId: string): Observable<string> {
    return this.cargasApi.errores(cargaId).pipe(
      map((error) => error.mensaje_usuario)
    );
  }
}
