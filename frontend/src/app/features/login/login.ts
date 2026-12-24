import { HttpErrorResponse } from '@angular/common/http';
import { Component, inject, signal } from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';

import { SesionService } from '@core/services/sesion';

@Component({
  selector: 'app-login',
  templateUrl: './login.html',
  styleUrl: './login.scss',
})
export class Login {
  private readonly sesion = inject(SesionService);
  private readonly router = inject(Router);
  private readonly ruta = inject(ActivatedRoute);

  protected readonly enviando = signal(false);
  protected readonly error = signal('');

  protected entrar(evento: Event, correo: string, clave: string): void {
    evento.preventDefault();
    if (this.enviando()) return;
    if (!correo.trim() || !clave) {
      this.error.set('Escribe tu correo y tu clave.');
      return;
    }
    this.enviando.set(true);
    this.error.set('');
    this.sesion.ingresar(correo.trim(), clave).subscribe({
      next: () => {
        const volver = this.ruta.snapshot.queryParamMap.get('volver');
        // Solo rutas internas: un enlace no puede mandar a otro sitio tras ingresar.
        void this.router.navigateByUrl(volver?.startsWith('/') && !volver.startsWith('//') ? volver : '/home');
      },
      error: (fallo: HttpErrorResponse) => {
        this.enviando.set(false);
        this.error.set(
          fallo.error?.detail?.mensaje ?? 'No pudimos conectar con el servidor. Inténtalo de nuevo.'
        );
      },
    });
  }
}
