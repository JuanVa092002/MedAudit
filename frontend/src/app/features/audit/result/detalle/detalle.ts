import { Component } from '@angular/core';
import { LucideAngularModule } from 'lucide-angular';

import { PanelBase } from './panel.base';

@Component({
  selector: 'app-detalle',
  imports: [LucideAngularModule],
  templateUrl: './detalle.html',
  styleUrl: './detalle.scss',
})
export class Detalle extends PanelBase {}
