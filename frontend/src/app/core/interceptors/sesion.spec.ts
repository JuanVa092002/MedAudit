import { HttpClient, provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';

import { sesionInterceptor } from './sesion';
import { CLAVE_SESION, SesionService } from '@core/services/sesion';
import { environment } from '@/environments/environment';

describe('sesionInterceptor', () => {
  let http: HttpClient;
  let backend: HttpTestingController;

  beforeEach(() => {
    localStorage.setItem(CLAVE_SESION, JSON.stringify({ token: 'secreto' }));
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        provideHttpClient(withInterceptors([sesionInterceptor])),
        provideHttpClientTesting(),
      ],
    });
    http = TestBed.inject(HttpClient);
    backend = TestBed.inject(HttpTestingController);
  });

  afterEach(() => localStorage.removeItem(CLAVE_SESION));

  it('manda el token a la API y a nadie más', () => {
    http.get(`${environment.apiUrl}/cargas`).subscribe();
    http.get('https://otro.example/dato').subscribe();

    const propia = backend.expectOne(`${environment.apiUrl}/cargas`);
    expect(propia.request.headers.get('Authorization')).toBe('Bearer secreto');
    expect(backend.expectOne('https://otro.example/dato').request.headers.has('Authorization')).toBeFalse();
  });

  it('cierra la sesión cuando la API la rechaza', () => {
    const navegar = spyOn(TestBed.inject(Router), 'navigate').and.resolveTo(true);
    http.get(`${environment.apiUrl}/cargas`).subscribe({ error: () => undefined });

    backend.expectOne(`${environment.apiUrl}/cargas`).flush(null, { status: 401, statusText: 'x' });

    expect(TestBed.inject(SesionService).token()).toBeNull();
    expect(navegar).toHaveBeenCalled();
  });
});
