import { Component } from '@angular/core';
import { RouterLink } from '@angular/router';
import { LucideAngularModule } from 'lucide-angular';

import { Cotejo } from '@shared/components/cotejo/cotejo';
import { Detalle } from './detalle/detalle';
import { ResultBase } from './result.base';

@Component({
  selector: 'app-result',
  imports: [RouterLink, LucideAngularModule, Cotejo, Detalle],
  templateUrl: './result.html',
  styleUrl: './result.scss',
})
export class Result extends ResultBase {}
