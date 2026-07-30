import { Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

import { environment } from '@/environments/environment';
import { RespuestaListaModelos } from '@/app/models/api/inferencia';

@Injectable({
  providedIn: 'root',
})
export class ModelosApi {
  private readonly baseUrl = `${environment.apiUrl}/modelos`;

  constructor(private readonly http: HttpClient) {}

  listar(): Observable<RespuestaListaModelos> {
    return this.http.get<RespuestaListaModelos>(this.baseUrl);
  }
}
