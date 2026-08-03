import { Injectable } from '@angular/core';

import { AuditInputMode } from '@/app/models/audit/audit-input-mode';
import { AuditResultSummary } from '@/app/models/audit-result';
import { SourceDatasetType } from '@/app/models/data/source-dataset';
import { UploadedFile } from '@/app/models/data/uploaded-file';

export type AuditProcessStatus =
  | 'idle'
  | 'ready'
  | 'processing'
  | 'completed'
  | 'failed';

@Injectable({
  providedIn: 'root'
})
export class AuditState {

  private inputMode: AuditInputMode = 'unified';

  private unifiedFile: UploadedFile | null = null;

  private separatedFiles: Partial<
    Record<SourceDatasetType, UploadedFile>
  > = {};

  private processStatus: AuditProcessStatus = 'idle';

  private auditId: string | null = null;

  private result: AuditResultSummary | null = null;

  private errorMessage: string | null = null;


  // ─────────────────────────────────────────────
  // INPUT MODE
  // ─────────────────────────────────────────────

  setInputMode(mode: AuditInputMode): void {
    this.inputMode = mode;

    this.unifiedFile = null;
    this.separatedFiles = {};

    this.processStatus = 'idle';
    this.auditId = null;
    this.result = null;
    this.errorMessage = null;
  }

  getInputMode(): AuditInputMode {
    return this.inputMode;
  }


  // ─────────────────────────────────────────────
  // UNIFIED FILE
  // ─────────────────────────────────────────────

  setUnifiedFile(file: UploadedFile | null): void {
    this.unifiedFile = file;

    if (file) {
      this.processStatus = 'ready';
      this.errorMessage = null;
    }
  }

  getUnifiedFile(): UploadedFile | null {
    return this.unifiedFile;
  }


  // ─────────────────────────────────────────────
  // SEPARATED FILES
  // ─────────────────────────────────────────────

  setSeparatedFile(
    type: SourceDatasetType,
    file: UploadedFile
  ): void {
    this.separatedFiles[type] = file;

    this.processStatus = 'ready';
    this.errorMessage = null;
  }

  removeSeparatedFile(type: SourceDatasetType): void {
    delete this.separatedFiles[type];

    if (this.getUploadedCount() === 0) {
      this.processStatus = 'idle';
    }
  }

  getSeparatedFile(
    type: SourceDatasetType
  ): UploadedFile | null {
    return this.separatedFiles[type] ?? null;
  }

  getSeparatedFiles(): Partial<
    Record<SourceDatasetType, UploadedFile>
  > {
    return { ...this.separatedFiles };
  }

  getUploadedCount(): number {
    return Object.keys(this.separatedFiles).length;
  }


  // ─────────────────────────────────────────────
  // PROCESS STATUS
  // ─────────────────────────────────────────────

  setProcessStatus(status: AuditProcessStatus): void {
    this.processStatus = status;
  }

  getProcessStatus(): AuditProcessStatus {
    return this.processStatus;
  }


  // ─────────────────────────────────────────────
  // AUDIT ID
  // ─────────────────────────────────────────────

  setAuditId(auditId: string | null): void {
    this.auditId = auditId;
  }

  getAuditId(): string | null {
    return this.auditId;
  }


  // ─────────────────────────────────────────────
  // RESULT
  // ─────────────────────────────────────────────

  setResult(result: AuditResultSummary | null): void {
    this.result = result;

    if (result) {
      this.auditId = result.auditId;
      this.processStatus = result.status;
    }
  }

  getResult(): AuditResultSummary | null {
    return this.result;
  }


  // ─────────────────────────────────────────────
  // ERROR
  // ─────────────────────────────────────────────

  setError(message: string | null): void {
    this.errorMessage = message;

    if (message) {
      this.processStatus = 'failed';
    }
  }

  getError(): string | null {
    return this.errorMessage;
  }

  buildFormData(): FormData {

    const formData = new FormData();

    formData.append('mode', this.inputMode);

    if (this.inputMode === 'unified') {

        if (this.unifiedFile) {
        formData.append(
            'file',
            this.unifiedFile.file,
            this.unifiedFile.name
        );
        }

        return formData;
    }

    const mapping: Record<SourceDatasetType, string> = {
      pacientes: 'pacientes',
      atenciones: 'atenciones',
      historia_clinica_detalle: 'historia_clinica',
      prefactura: 'prefactura',
    };

    for (const [frontendKey, backendKey] of Object.entries(mapping)) {
      const uploadedFile = this.separatedFiles[frontendKey as SourceDatasetType];
      if (!uploadedFile) {
        continue;
      }
      formData.append(backendKey, uploadedFile.file, uploadedFile.name);
    }

    return formData;
  }

  // ─────────────────────────────────────────────
  // CLEAR
  // ─────────────────────────────────────────────

  clear(): void {
    this.inputMode = 'unified';

    this.unifiedFile = null;
    this.separatedFiles = {};

    this.processStatus = 'idle';

    this.auditId = null;
    this.result = null;
    this.errorMessage = null;
  }
}