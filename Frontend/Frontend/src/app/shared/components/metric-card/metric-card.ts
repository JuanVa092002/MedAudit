import { Component, Input } from '@angular/core';

@Component({
  selector: 'app-metric-card',
  standalone: true,
  templateUrl: './metric-card.html',
  styleUrl: './metric-card.scss'
})
export class MetricCard {
  @Input() label = '';
  @Input() value: string | number | null = null;
  @Input() description = '';
  @Input() trend = '';
  @Input() variant: 'default' | 'success' | 'warning' | 'danger' = 'default';
  /** Valor largo en una sola línea con tipografía ajustada (montos COP). */
  @Input() nowrap = false;
  /** Muestra shimmer en lugar del valor (evita confundir 0 / — con dato real). */
  @Input() loading = false;
}