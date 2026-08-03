import { Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

import { environment } from '@/environments/environment';
import {
  RespuestaCarga,
  RespuestaErrorCarga,
  RespuestaListaCargas,
} from '@/app/models/api/carga';

@Injectable({
  providedIn: 'root',
})
export class CargasApi {
  private readonly baseUrl = `${environment.apiUrl}/cargas`;

  constructor(private readonly http: HttpClient) {}

  crearSeparada(formData: FormData): Observable<RespuestaCarga> {
    return this.http.post<RespuestaCarga>(this.baseUrl, formData);
  }

  crearUnificada(file: File): Observable<RespuestaCarga> {
    const formData = new FormData();
    formData.append('file', file, file.name);
    return this.http.post<RespuestaCarga>(`${this.baseUrl}/unificado`, formData);
  }

  listar(): Observable<RespuestaListaCargas> {
    return this.http.get<RespuestaListaCargas>(this.baseUrl);
  }

  obtener(cargaId: string): Observable<RespuestaCarga> {
    return this.http.get<RespuestaCarga>(`${this.baseUrl}/${cargaId}`);
  }

  errores(cargaId: string): Observable<RespuestaErrorCarga> {
    return this.http.get<RespuestaErrorCarga>(`${this.baseUrl}/${cargaId}/errores`);
  }
}
