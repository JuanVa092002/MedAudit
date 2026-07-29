import { Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

import { environment } from '@/environments/environment';
import {
  ResumenValidaciones,
  RespuestaMeta,
  RespuestaEstadoInferencia,
  RespuestaSalud,
} from '@/app/models/api/validacion';

@Injectable({
  providedIn: 'root',
})
export class ValidacionesApi {
  private readonly baseUrl = `${environment.apiUrl}/validaciones`;

  constructor(private readonly http: HttpClient) {}

  resumen(cargaId?: string): Observable<ResumenValidaciones> {
    const params = cargaId ? { carga_id: cargaId } : undefined;
    return this.http.get<ResumenValidaciones>(`${this.baseUrl}/resumen`, { params });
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
