import { AuditInputMode } from './audit-input-mode';
import { UploadedFile } from '../data/uploaded-file';

export interface AuditRequest {
  mode: AuditInputMode;
  files: UploadedFile[];
}