import { HttpErrorResponse, HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { Router } from '@angular/router';
import { catchError, throwError } from 'rxjs';

import { SesionService } from '@core/services/sesion';
import { environment } from '@/environments/environment';

/** Añade el token a las llamadas a la API (y solo a ella) y atiende su caducidad. */
export const sesionInterceptor: HttpInterceptorFn = (peticion, siguiente) => {
  const sesion = inject(SesionService);
  const router = inject(Router);
  const propia = peticion.url.startsWith(`${environment.apiUrl}/`);
  const token = sesion.token();

  const enviada =
    propia && token
      ? peticion.clone({ setHeaders: { Authorization: `Bearer ${token}` } })
      : peticion;

  return siguiente(enviada).pipe(
    catchError((error: HttpErrorResponse) => {
      if (propia && token && error.status === 401 && !peticion.url.endsWith('/auth/ingresar')) {
        sesion.cerrar(router.url);
      }
      return throwError(() => error);
    })
  );
};
