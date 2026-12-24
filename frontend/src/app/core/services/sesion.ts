import { HttpClient } from '@angular/common/http';
import { Injectable, computed, inject, signal } from '@angular/core';
import { Router } from '@angular/router';
import { Observable, tap } from 'rxjs';

import { environment } from '@/environments/environment';

export interface Perfil {
  correo: string;
  nombre: string;
  rol: 'admin' | 'auditor';
  organizacion: string;
  /** El informe embebido lee los datos de la demostración: solo ella lo ve. */
  analytics: boolean;
}

export interface Sesion extends Perfil {
  token: string;
}

export const CLAVE_SESION = 'medaudit.sesion';

function leerGuardada(): Sesion | null {
  try {
    const sesion = JSON.parse(localStorage.getItem(CLAVE_SESION) ?? 'null') as Sesion | null;
    return sesion?.token ? sesion : null;
  } catch {
    return null;
  }
}

@Injectable({ providedIn: 'root' })
export class SesionService {
  private readonly http = inject(HttpClient);
  private readonly router = inject(Router);
  private readonly actual = signal<Sesion | null>(leerGuardada());

  readonly perfil = computed<Perfil | null>(() => this.actual());
  readonly token = computed(() => this.actual()?.token ?? null);

  ingresar(correo: string, clave: string): Observable<Sesion> {
    return this.http
      .post<Sesion>(`${environment.apiUrl}/auth/ingresar`, { correo, clave })
      .pipe(tap((sesion) => this.guardar(sesion)));
  }

  salir(): void {
    // El servidor invalida el token; si no responde, igual se cierra aquí.
    this.http.post(`${environment.apiUrl}/auth/salir`, null).subscribe({ error: () => undefined });
    this.cerrar();
  }

  /** Borra la sesión local y lleva al ingreso. */
  cerrar(volver?: string): void {
    this.guardar(null);
    void this.router.navigate(['/ingresar'], { queryParams: volver ? { volver } : {} });
  }

  private guardar(sesion: Sesion | null): void {
    this.actual.set(sesion);
    if (sesion) {
      localStorage.setItem(CLAVE_SESION, JSON.stringify(sesion));
    } else {
      localStorage.removeItem(CLAVE_SESION);
    }
  }
}
