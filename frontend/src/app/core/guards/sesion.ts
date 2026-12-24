import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';

import { SesionService } from '@core/services/sesion';

export const conSesion: CanActivateFn = (_ruta, estado) =>
  inject(SesionService).token()
    ? true
    : inject(Router).createUrlTree(['/ingresar'], { queryParams: { volver: estado.url } });

export const conAnalytics: CanActivateFn = () =>
  inject(SesionService).perfil()?.analytics ? true : inject(Router).createUrlTree(['/home']);
