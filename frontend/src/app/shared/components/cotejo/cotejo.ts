import { Component, computed, input } from '@angular/core';
import { RouterLink } from '@angular/router';

import { Cotejo as DatosCotejo } from '@/app/core/mappers/cotejo';
import { formatNumber } from '@/app/core/utils/number';

/**
 * Historia clínica y prefactura como dos barras a la misma escala.
 *
 * Donde se solapan, cuadran. Lo que sobresale por la izquierda se hizo y no se
 * cobró; lo que sobresale por la derecha se cobró y no tiene soporte.
 */
@Component({
  selector: 'app-cotejo',
  imports: [RouterLink],
  templateUrl: './cotejo.html',
  styleUrl: './cotejo.scss',
  host: { '[class.mini]': 'mini()' },
})
export class Cotejo {
  readonly datos = input.required<DatosCotejo>();
  /** Carga a la que llevan los tramos; sin ella el gráfico no es interactivo. */
  readonly cargaId = input<string | null>(null);
  /** Versión para filas de tabla: solo las barras. */
  readonly mini = input(false);

  protected readonly n = formatNumber;

  protected readonly columnas = computed(() => {
    const { soloHistoria, cuadran, conDiferencias, soloPrefactura } = this.datos();
    return [soloHistoria, cuadran, conDiferencias, soloPrefactura]
      .map((valor) => (valor > 0 ? `minmax(${this.mini() ? 2 : 8}px, ${valor}fr)` : '0'))
      .join(' ');
  });

  protected readonly resumen = computed(() => {
    const d = this.datos();
    return (
      `De ${this.n(d.total)} registros, ${this.n(d.cuadran)} cuadran, ` +
      `${this.n(d.soloHistoria)} se realizaron y no se facturaron, ` +
      `${this.n(d.soloPrefactura)} se facturaron sin soporte clínico y ` +
      `${this.n(d.conDiferencias)} están en ambas partes con diferencias.`
    );
  });
}
