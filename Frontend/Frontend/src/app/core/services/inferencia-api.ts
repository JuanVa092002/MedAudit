import { Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

import { environment } from '@/environments/environment';
import {
  RespuestaEstadoInferencia,
  RespuestaInferencia,
  RespuestaInferenciaSemantica,
  SolicitudInferencia,
  SolicitudInferenciaSemantica,
} from '@/app/models/api/inferencia';

@Injectable({
  providedIn: 'root',
})
export class InferenciaApi {
  private readonly baseUrl = `${environment.apiUrl}/inferencia`;

  constructor(private readonly http: HttpClient) {}

  combinada(request: SolicitudInferencia): Observable<RespuestaInferencia> {
    return this.http.post<RespuestaInferencia>(this.baseUrl, request);
  }

  ml(request: SolicitudInferencia): Observable<RespuestaInferencia> {
    return this.http.post<RespuestaInferencia>(`${this.baseUrl}/ml`, request);
  }

  dl(request: SolicitudInferencia): Observable<RespuestaInferencia> {
    return this.http.post<RespuestaInferencia>(`${this.baseUrl}/dl`, request);
  }

  semantica(
    request: SolicitudInferenciaSemantica
  ): Observable<RespuestaInferenciaSemantica> {
    return this.http.post<RespuestaInferenciaSemantica>(
      `${this.baseUrl}/semantica`,
      request
    );
  }

  status(): Observable<RespuestaEstadoInferencia> {
    return this.http.get<RespuestaEstadoInferencia>(`${this.baseUrl}/status`);
  }
}
