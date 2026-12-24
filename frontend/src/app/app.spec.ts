import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';

import { App } from './app';
import { routes } from './app.routes';
import { CLAVE_SESION } from '@core/services/sesion';

function iniciarSesion(analytics = true): void {
  localStorage.setItem(
    CLAVE_SESION,
    JSON.stringify({ token: 't', correo: 'a@b.co', nombre: 'A', rol: 'admin', organizacion: 'Demo', analytics })
  );
}

describe('App', () => {
  afterEach(() => localStorage.removeItem(CLAVE_SESION));

  beforeEach(() => {
    iniciarSesion();
    TestBed.configureTestingModule({
      imports: [App],
      providers: [provideRouter(routes), provideHttpClient(), provideHttpClientTesting()],
    });
  });

  it('se crea', () => {
    expect(TestBed.createComponent(App).componentInstance).toBeTruthy();
  });

  it('muestra el dashboard embebido en /analytics', async () => {
    const harness = await RouterTestingHarness.create('/analytics');
    const iframe = harness.routeNativeElement!.querySelector('iframe');

    expect(iframe?.src).toBe(
      'https://datastudio.google.com/embed/reporting/f6b95387-ba60-4a29-848f-7ff418b891a8/page/6zXD'
    );
    TestBed.inject(HttpTestingController).match(() => true);
  });

  it('sin sesión lleva al ingreso y recuerda a dónde se iba', async () => {
    localStorage.removeItem(CLAVE_SESION);
    await RouterTestingHarness.create('/audit/history');

    expect(TestBed.inject(Router).url).toBe('/ingresar?volver=%2Faudit%2Fhistory');
  });

  it('una clínica sin informe propio no ve el de la demostración', async () => {
    iniciarSesion(false);
    const harness = await RouterTestingHarness.create('/analytics');

    expect(TestBed.inject(Router).url).toBe('/home');
    expect(harness.routeNativeElement!.querySelector('iframe')).toBeNull();
    TestBed.inject(HttpTestingController).match(() => true);
  });

  it('manda la ruta antigua del resultado al historial', async () => {
    await RouterTestingHarness.create('/audit/result');

    expect(TestBed.inject(Router).url).toBe('/audit/history');
  });
});
