import { Component, inject } from '@angular/core';
import { Router } from '@angular/router';

import { FileDropzone } from '@/app/shared/components/file-dropzone/file-dropzone';
import { FileValidationResult } from '@core/services/file-validation';
import { AuditState } from '@core/services/audit-state';

import { AuditInputMode } from '@/app/models/audit/audit-input-mode';
import { SourceDatasetType } from '@/app/models/data/source-dataset';
import { UploadedFile } from '@/app/models/data/uploaded-file';

@Component({
  selector: 'app-new-audit',
  standalone: true,
  imports: [
    FileDropzone
  ],
  templateUrl: './new-audit.html',
  styleUrl: './new-audit.scss'
})
export class NewAudit {

  private readonly router = inject(Router);
  private readonly auditState = inject(AuditState);

  inputMode: AuditInputMode = 'unified';

  unifiedFile: UploadedFile | null = null;

  separatedFiles: Partial<
    Record<SourceDatasetType, UploadedFile>
  > = {};

  readonly datasets: {
    type: SourceDatasetType;
    label: string;
    description: string;
  }[] = [
    {
      type: 'pacientes',
      label: 'Pacientes',
      description: 'Información de pacientes y datos demográficos.'
    },
    {
      type: 'prefactura',
      label: 'Prefactura',
      description: 'Información administrativa y de facturación.'
    },
    {
      type: 'historia_clinica_detalle',
      label: 'Historia clínica detalle',
      description: 'Información clínica detallada.'
    },
    {
      type: 'atenciones',
      label: 'Atenciones',
      description: 'Información relacionada con las atenciones.'
    }
  ];


  selectMode(mode: AuditInputMode): void {
    this.inputMode = mode;

    this.unifiedFile = null;
    this.separatedFiles = {};

    this.auditState.setInputMode(mode);
  }


  onUnifiedFile(result: FileValidationResult): void {

    if (!result.valid || !result.extension || !result.file) {
      this.unifiedFile = null;
      this.auditState.setUnifiedFile(null);
      return;
    }

    const uploadedFile: UploadedFile = {
      file: result.file,
      type: 'unified',
      name: result.file.name,
      size: result.file.size,
      extension: result.extension
    };

    this.unifiedFile = uploadedFile;

    this.auditState.setUnifiedFile(uploadedFile);
  }


  onDatasetFile(
    type: SourceDatasetType,
    result: FileValidationResult
  ): void {

    if (!result.valid || !result.extension || !result.file) {
      delete this.separatedFiles[type];
      this.auditState.removeSeparatedFile(type);
      return;
    }

    const uploadedFile: UploadedFile = {
      file: result.file,
      type,
      name: result.file.name,
      size: result.file.size,
      extension: result.extension
    };

    this.separatedFiles[type] = uploadedFile;

    this.auditState.setSeparatedFile(
      type,
      uploadedFile
    );
  }


  isSeparatedComplete(): boolean {
    return this.datasets.every(
      dataset => !!this.separatedFiles[dataset.type]
    );
  }


  canContinue(): boolean {

    if (this.inputMode === 'unified') {
      return this.unifiedFile !== null;
    }

    return this.isSeparatedComplete();
  }


  getUploadedCount(): number {
    return Object.keys(this.separatedFiles).length;
  }


  continueAudit(): void {

    if (!this.canContinue()) {
      return;
    }

    this.auditState.setProcessStatus('ready');

    this.router.navigate(['/audit/processing']);
  }


  goBack(): void {
    this.router.navigate(['/home']);
  }
}