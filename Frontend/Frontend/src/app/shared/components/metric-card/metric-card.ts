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
}