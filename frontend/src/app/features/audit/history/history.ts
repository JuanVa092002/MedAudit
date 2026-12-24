import { Component } from '@angular/core';
import { RouterLink } from '@angular/router';
import { LucideAngularModule } from 'lucide-angular';

import { Cotejo } from '@shared/components/cotejo/cotejo';
import { HistoryBase } from './history.base';

@Component({
  selector: 'app-history',
  imports: [RouterLink, LucideAngularModule, Cotejo],
  templateUrl: './history.html',
  styleUrl: './history.scss',
})
export class History extends HistoryBase {}
