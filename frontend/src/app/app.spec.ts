import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';

import { App } from './app';
import { routes } from './app.routes';

describe('App', () => {
  beforeEach(() => {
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

  it('manda la ruta antigua del resultado al historial', async () => {
    await RouterTestingHarness.create('/audit/result');

    expect(TestBed.inject(Router).url).toBe('/audit/history');
  });
});
