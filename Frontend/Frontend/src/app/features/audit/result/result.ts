import { Component, OnInit, inject } from '@angular/core';
import { Router } from '@angular/router';

import { AuditResultSummary } from '@/app/models/audit-result';
import { AuditState } from '@core/services/audit-state';

@Component({
  selector: 'app-result',
  standalone: true,
  imports: [],
  templateUrl: './result.html',
  styleUrl: './result.scss'
})
export class Result implements OnInit {

  private readonly router = inject(Router);
  private readonly auditState = inject(AuditState);

  result: AuditResultSummary | null = null;

  ngOnInit(): void {
    this.result = this.auditState.getResult();

    if (!this.result) {
      this.router.navigate(['/audit/history']);
    }
  }

  goToAnalytics(): void {
    this.router.navigate(['/analytics']);
  }

  goToHistory(): void {
    this.router.navigate(['/audit/history']);
  }

  newAudit(): void {
    this.auditState.clear();
    this.router.navigate(['/audit/new']);
  }
}
