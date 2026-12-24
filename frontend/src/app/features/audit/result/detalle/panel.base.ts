import { Directive, ElementRef, effect, viewChild } from '@angular/core';

import { DetalleBase } from './detalle.base';

/** Detalle dentro de un <dialog> modal: se abre con el registro y se cierra con él. */
@Directive()
export abstract class PanelBase extends DetalleBase {
  private readonly panel = viewChild.required<ElementRef<HTMLDialogElement>>('panel');

  constructor() {
    super();
    effect(() => {
      const registro = this.registro();
      const panel = this.panel().nativeElement;
      if (registro && !panel.open) {
        panel.showModal();
      } else if (!registro && panel.open) {
        panel.close();
      }
    });
  }

  protected clicFondo(evento: MouseEvent): void {
    if (evento.target === this.panel().nativeElement) {
      this.cerrar.emit();
    }
  }
}
