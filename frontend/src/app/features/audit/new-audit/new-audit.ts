import { Component } from '@angular/core';
import { LucideAngularModule } from 'lucide-angular';

import { FileDropzone } from '@shared/components/file-dropzone/file-dropzone';
import { NewAuditBase } from './new-audit.base';

@Component({
  selector: 'app-new-audit',
  imports: [FileDropzone, LucideAngularModule],
  templateUrl: './new-audit.html',
  styleUrl: './new-audit.scss',
})
export class NewAudit extends NewAuditBase {}
