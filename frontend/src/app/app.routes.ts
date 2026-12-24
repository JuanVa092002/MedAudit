import { Routes } from '@angular/router';

import { conAnalytics, conSesion } from '@core/guards/sesion';
import { Shell } from '@layout/shell/shell';

export const routes: Routes = [
  {
    path: 'ingresar',
    title: 'Ingresar · MedAudit',
    loadComponent: () => import('@features/login/login').then((m) => m.Login),
  },
  {
    path: '',
    component: Shell,
    canActivate: [conSesion],
    children: [
      { path: '', redirectTo: 'home', pathMatch: 'full' },
      {
        path: 'home',
        title: 'Inicio · MedAudit',
        loadComponent: () => import('@features/home/home').then((m) => m.Home),
      },
      {
        path: 'audit',
        children: [
          {
            path: 'new',
            title: 'Nueva auditoría · MedAudit',
            loadComponent: () => import('@features/audit/new-audit/new-audit').then((m) => m.NewAudit),
          },
          {
            path: 'processing',
            title: 'Procesando · MedAudit',
            loadComponent: () => import('@features/audit/processing/processing').then((m) => m.Processing),
          },
          {
            path: 'history',
            title: 'Auditorías · MedAudit',
            loadComponent: () => import('@features/audit/history/history').then((m) => m.History),
          },
          // Los filtros viven en la URL: ?alerta=&eps=&atencion=&estado=&page=
          {
            path: 'result/:id',
            title: 'Resultado · MedAudit',
            loadComponent: () => import('@features/audit/result/result').then((m) => m.Result),
          },
          { path: 'result', redirectTo: 'history', pathMatch: 'full' },
        ],
      },
      {
        path: 'analytics',
        title: 'Analytics · MedAudit',
        data: { marco: true },
        canActivate: [conAnalytics],
        loadComponent: () => import('@features/analytics/analytics').then((m) => m.Analytics),
      },
      { path: '**', redirectTo: 'home' },
    ],
  },
];
