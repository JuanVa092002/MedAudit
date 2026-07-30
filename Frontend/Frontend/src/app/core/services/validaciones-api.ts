import { Injectable } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';

import { environment } from '@/environments/environment';
import {
  ActualizacionValidacion,
  FiltrosValidacion,
  RegistroValidacion,
  RespuestaListaValidaciones,
  ResumenValidaciones,
  RespuestaMeta,
  RespuestaSalud,
} from '@/app/models/api/validacion';
import {
  RespuestaEstadoInferencia,
  RespuestaInferencia,
} from '@/app/models/api/inferencia';

function buildParams(filters?: FiltrosValidacion): HttpParams {
  let params = new HttpParams();
  if (!filters) {
    return params;
  }

  for (const [key, value] of Object.entries(filters)) {
    if (value === undefined || value === null || value === '') {
      continue;
    }
    params = params.set(key, String(value));
  }

  return params;
}

@Injectable({
  providedIn: 'root',
})
export class ValidacionesApi {
  private readonly baseUrl = `${environment.apiUrl}/validaciones`;

  constructor(private readonly http: HttpClient) {}

  listar(filters?: FiltrosValidacion): Observable<RespuestaListaValidaciones> {
    return this.http.get<RespuestaListaValidaciones>(this.baseUrl, {
      params: buildParams(filters),
    });
  }

  resumen(cargaId?: string): Observable<ResumenValidaciones> {
    const params = cargaId ? { carga_id: cargaId } : undefined;
    return this.http.get<ResumenValidaciones>(`${this.baseUrl}/resumen`, { params });
  }

  esquema(): Observable<Record<string, unknown>> {
    return this.http.get<Record<string, unknown>>(`${this.baseUrl}/schema`);
  }

  exportar(filters?: FiltrosValidacion): Observable<Blob> {
    const format = filters?.format ?? 'csv';
    return this.http.get(`${this.baseUrl}/export`, {
      params: buildParams({ ...filters, format }),
      responseType: 'blob',
    });
  }

  /** Descarga CSV completo con enriquecimiento IA (incluir_ia=true). */
  exportarCompleto(cargaId?: string): Observable<Blob> {
    const params = cargaId ? new HttpParams().set('carga_id', cargaId) : undefined;
    return this.http.get(`${this.baseUrl}/export/completo`, {
      params,
      responseType: 'blob',
    });
  }

  obtener(id: number | string): Observable<RegistroValidacion> {
    return this.http.get<RegistroValidacion>(`${this.baseUrl}/${id}`);
  }

  actualizar(
    id: number | string,
    patch: ActualizacionValidacion
  ): Observable<RegistroValidacion> {
    return this.http.patch<RegistroValidacion>(`${this.baseUrl}/${id}`, patch);
  }

  revalidar(id: number | string): Observable<RegistroValidacion> {
    return this.http.post<RegistroValidacion>(`${this.baseUrl}/${id}/revalidar`, {});
  }

  auditar(id: number | string): Observable<RespuestaInferencia> {
    return this.http.post<RespuestaInferencia>(`${this.baseUrl}/${id}/auditar`, {});
  }
}

@Injectable({
  providedIn: 'root',
})
export class HealthApi {
  constructor(private readonly http: HttpClient) {}

  salud(): Observable<RespuestaSalud> {
    return this.http.get<RespuestaSalud>(environment.healthUrl);
  }

  meta(): Observable<RespuestaMeta> {
    return this.http.get<RespuestaMeta>(`${environment.apiUrl}/meta`);
  }

  inferenciaStatus(): Observable<RespuestaEstadoInferencia> {
    return this.http.get<RespuestaEstadoInferencia>(
      `${environment.apiUrl}/inferencia/status`
    );
  }
}
