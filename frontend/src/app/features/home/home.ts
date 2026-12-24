import { Component } from '@angular/core';
import { RouterLink } from '@angular/router';
import { LucideAngularModule } from 'lucide-angular';

import { Cotejo } from '@shared/components/cotejo/cotejo';
import { HomeBase } from './home.base';

@Component({
  selector: 'app-home',
  imports: [RouterLink, LucideAngularModule, Cotejo],
  templateUrl: './home.html',
  styleUrl: './home.scss',
})
export class Home extends HomeBase {}
