import { Component } from '@angular/core';
import { RouterOutlet } from '@angular/router';

import { Topbar } from '../topbar/topbar';
import { Palette } from '../palette/palette';
import { ShellBase } from './shell.base';

@Component({
  selector: 'app-shell',
  imports: [RouterOutlet, Topbar, Palette],
  templateUrl: './shell.html',
  styleUrl: './shell.scss',
})
export class Shell extends ShellBase {}
