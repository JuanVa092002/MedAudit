import { Injectable } from '@angular/core';
import { SourceDatasetType } from '../../models/data/source-dataset';
import { UploadedFile } from '../../models/data/uploaded-file';

@Injectable({
  providedIn: 'root'
})
export class Audit {

  private readonly requiredDatasets: SourceDatasetType[] = [
    'prefactura',
    'historia_clinica_detalle',
    'atenciones',
    'pacientes'
  ];

  getRequiredDatasets(): readonly SourceDatasetType[] {
    return this.requiredDatasets;
  }

  isComplete(files: UploadedFile[]): boolean {
    return this.requiredDatasets.every(
      datasetType =>
        files.some(file => file.type === datasetType)
    );
  }

}