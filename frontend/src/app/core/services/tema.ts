import { DOCUMENT, Injectable, inject, signal } from '@angular/core';

type Tema = 'light' | 'dark';

/** Tema claro/oscuro. index.html aplica el inicial antes del primer pintado. */
@Injectable({ providedIn: 'root' })
export class TemaService {
  private readonly raiz = inject(DOCUMENT).documentElement;

  readonly actual = signal<Tema>(this.raiz.dataset['theme'] === 'dark' ? 'dark' : 'light');

  alternar(): void {
    const siguiente: Tema = this.actual() === 'dark' ? 'light' : 'dark';
    this.raiz.dataset['theme'] = siguiente;
    this.actual.set(siguiente);
    try {
      localStorage.setItem('medaudit-tema', siguiente);
    } catch {
      // Sin almacenamiento disponible: el tema dura lo que la sesión.
    }
  }
}
