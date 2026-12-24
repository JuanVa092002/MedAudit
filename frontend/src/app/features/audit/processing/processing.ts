import { Component } from '@angular/core';
import { RouterLink } from '@angular/router';
import { LucideAngularModule } from 'lucide-angular';

import { ProcessingBase } from './processing.base';

@Component({
  selector: 'app-processing',
  imports: [LucideAngularModule, RouterLink],
  templateUrl: './processing.html',
  styleUrl: './processing.scss',
})
export class Processing extends ProcessingBase {}
