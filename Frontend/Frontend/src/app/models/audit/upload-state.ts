export type UploadStatus =
  | 'empty'
  | 'validating'
  | 'valid'
  | 'invalid'
  | 'uploading'
  | 'uploaded';

export interface UploadState {
  status: UploadStatus;
  file: File | null;
  error: string | null;
}