export type FileDropzoneStatus =
  | 'empty'
  | 'validating'
  | 'valid'
  | 'invalid';

export interface FileDropzoneState {
  status: FileDropzoneStatus;
  file: File | null;
  error: string | null;
}