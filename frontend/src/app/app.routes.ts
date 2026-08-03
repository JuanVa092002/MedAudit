import { Routes } from '@angular/router';

import { Shell } from '@layout/shell/shell';  
import { Home } from '@features/home/home';
import { NewAudit } from '@features/audit/new-audit/new-audit';
import { Processing } from '@features/audit/processing/processing';
import { History } from '@features/audit/history/history';
import { Result } from '@features/audit/result/result';
import { Analytics } from '@features/analytics/analytics';

export const routes: Routes = [
  {
    path: '',
    component: Shell,
    children: [

      {
        path: '',
        redirectTo: 'home',
        pathMatch: 'full'
      },

      {
        path: 'home',
        component: Home
      },

      {
        path: 'audit',
        children: [

          {
            path: 'new',
            component: NewAudit
          },

          {
            path: 'processing',
            component: Processing
          },

          {
            path: 'result',
            component: Result
          },

          {
            path: 'history',
            component: History
          }

        ]
      },

      {
        path: 'analytics',
        component: Analytics
      }

    ]
  }
];