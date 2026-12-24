import {
  ApplicationConfig,
  provideBrowserGlobalErrorListeners,
  provideZoneChangeDetection,
} from '@angular/core';
import { provideHttpClient, withInterceptors } from '@angular/common/http';
import {
  ActivatedRouteSnapshot,
  provideRouter,
  withInMemoryScrolling,
  withViewTransitions,
} from '@angular/router';

import { sesionInterceptor } from '@core/interceptors/sesion';
import { routes } from './app.routes';

function hoja(ruta: ActivatedRouteSnapshot): ActivatedRouteSnapshot {
  return ruta.firstChild ? hoja(ruta.firstChild) : ruta;
}

export const appConfig: ApplicationConfig = {
  providers: [
    provideBrowserGlobalErrorListeners(),
    provideZoneChangeDetection({ eventCoalescing: true }),
    provideHttpClient(withInterceptors([sesionInterceptor])),
    provideRouter(
      routes,
      withInMemoryScrolling({ scrollPositionRestoration: 'enabled' }),
      withViewTransitions({
        skipInitialTransition: true,
        // Filtrar dentro de la misma página debe ser inmediato, sin fundido.
        onViewTransitionCreated: ({ transition, from, to }) => {
          if (hoja(from).routeConfig === hoja(to).routeConfig) {
            transition.skipTransition();
          }
        },
      })
    ),
  ],
};
