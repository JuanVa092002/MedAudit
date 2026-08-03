import { Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

import { environment } from '@/environments/environment';
import {
  ModeloCodificacion,
  RespuestaCodificacion,
} from '@/app/models/api/codificacion';

@Injectable({
  providedIn: 'root',
})
export class CodificacionApi {
  private readonly baseUrl = `${environment.apiUrl}/codificacion`;

  constructor(private readonly http: HttpClient) {}

  predecir(
    descripcion: string,
    modelo: ModeloCodificacion = 'bert'
  ): Observable<RespuestaCodificacion> {
    return this.http.post<RespuestaCodificacion>(`${this.baseUrl}/predecir`, {
      descripcion,
      modelo,
    });
  }
}
