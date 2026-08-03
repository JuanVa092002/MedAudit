import { Component, EventEmitter, Input, Output, inject} from '@angular/core';
import { FileValidation } from '@core/services/file-validation';
import type { FileValidationResult } from '@core/services/file-validation';

@Component({
  selector: 'app-file-dropzone',
  standalone: true,
  templateUrl: './file-dropzone.html',
  styleUrl: './file-dropzone.scss'
})
export class FileDropzone {

  @Input({ required: true })
  label!: string;

  @Input()
  description = 'CSV o XLSX · Máximo 10 MB';

  @Input()
  showHeader = true;

  @Output()
  fileValidated = new EventEmitter<FileValidationResult>();

  private readonly fileValidation = inject(FileValidation);

  state: 'empty' | 'validating' | 'valid' | 'invalid' = 'empty';

  selectedFile: File | null = null;

  errorMessage: string | null = null;

  onFileSelected(event: Event): void {

    const input = event.target as HTMLInputElement;

    const file = input.files?.[0] ?? null;

    this.validateFile(file);

    // Permite volver a seleccionar el mismo archivo
    input.value = '';
  }

  onDragOver(event: DragEvent): void {

    event.preventDefault();
    event.stopPropagation();
  }

  onDrop(event: DragEvent): void {

    event.preventDefault();
    event.stopPropagation();

    const file = event.dataTransfer?.files?.[0] ?? null;

    this.validateFile(file);
  }

  removeFile(): void {

    this.selectedFile = null;
    this.errorMessage = null;
    this.state = 'empty';

    this.fileValidated.emit({
      valid: false,
      file: null,
      extension: null,
      errors: []
    });
  }

  private validateFile(file: File | null): void {

    this.errorMessage = null;

    const result = this.fileValidation.validate(file);

    if (result.valid && result.file) {

      this.selectedFile = result.file;
      this.state = 'valid';

    } else {

      this.selectedFile = null;
      this.state = 'invalid';

      this.errorMessage = result.errors[0] ?? 'No se pudo validar el archivo.';
    }

    this.fileValidated.emit(result);
  }

  formatFileSize(bytes: number): string {

    if (bytes < 1024) {
      return `${bytes} B`;
    }

    if (bytes < 1024 * 1024) {
      return `${(bytes / 1024).toFixed(1)} KB`;
    }

    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  }
}