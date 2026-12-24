import { Injectable } from '@angular/core';

export const FILE_UPLOAD_CONFIG = {
  maxSizeBytes: 50 * 1024 * 1024,
  allowedExtensions: ['csv', 'xlsx'] as const
};

export type AllowedFileExtension =
  typeof FILE_UPLOAD_CONFIG.allowedExtensions[number];

export interface FileValidationResult {
  valid: boolean;
  file: File | null;
  extension: AllowedFileExtension | null;
  errors: string[];
}

@Injectable({
  providedIn: 'root'
})
export class FileValidation {

  validate(file: File | null): FileValidationResult {

    if (!file) {
      return {
        valid: false,
        file: null,
        extension: null,
        errors: ['No se seleccionó ningún archivo.']
      };
    }

    const errors: string[] = [];
    const extension = this.getExtension(file.name);

    // ─────────────────────────────────────────
    // 1. Archivo vacío
    // ─────────────────────────────────────────

    if (file.size === 0) {
      errors.push('El archivo está vacío.');
    }

    // ─────────────────────────────────────────
    // 2. Tamaño máximo
    // ─────────────────────────────────────────

    if (file.size > FILE_UPLOAD_CONFIG.maxSizeBytes) {
      errors.push(
        `El archivo supera el tamaño máximo permitido de ${this.getMaxSizeInMb()} MB.`
      );
    }

    // ─────────────────────────────────────────
    // 3. Extensión
    // ─────────────────────────────────────────

    if (!extension || !this.isAllowedExtension(extension)) {
      errors.push(
        'Formato no permitido. Solo se aceptan archivos CSV o Excel (.xlsx).'
      );
    }

    return {
      valid: errors.length === 0,
      file,
      extension: this.isAllowedExtension(extension)
        ? extension
        : null,
      errors
    };
  }

  private getExtension(fileName: string): string | null {

    const normalizedName = fileName.trim();

    const lastDot = normalizedName.lastIndexOf('.');

    if (
      lastDot <= 0 ||
      lastDot === normalizedName.length - 1
    ) {
      return null;
    }

    return normalizedName
      .substring(lastDot + 1)
      .trim()
      .toLowerCase();
  }

  private isAllowedExtension(
    extension: string | null
  ): extension is AllowedFileExtension {

    return (
      extension !== null &&
      FILE_UPLOAD_CONFIG.allowedExtensions.includes(
        extension as AllowedFileExtension
      )
    );
  }

  private getMaxSizeInMb(): number {
    return FILE_UPLOAD_CONFIG.maxSizeBytes / (1024 * 1024);
  }
}