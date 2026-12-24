import { AuditDatasetType } from './source-dataset';

export interface UploadedFile {
  file: File;
  type: AuditDatasetType;
  name: string;
  size: number;
  extension: 'csv' | 'xlsx';
}