import { Component, input, output, signal } from '@angular/core';
import { LucideAngularModule, Upload } from 'lucide-angular';

/** Zona para soltar o elegir archivos. Solo los entrega; validar es del padre. */
@Component({
  selector: 'app-file-dropzone',
  imports: [LucideAngularModule],
  templateUrl: './file-dropzone.html',
  styleUrl: './file-dropzone.scss',
})
export class FileDropzone {
  readonly titulo = input.required<string>();
  readonly ayuda = input('');
  readonly multiple = input(false);
  readonly compacta = input(false);

  readonly archivos = output<File[]>();

  protected readonly encima = signal(false);
  protected readonly UploadIcon = Upload;

  protected elegir(evento: Event): void {
    const campo = evento.target as HTMLInputElement;
    this.emitir(campo.files);
    // Permite volver a elegir el mismo archivo.
    campo.value = '';
  }

  protected arrastrar(evento: DragEvent): void {
    evento.preventDefault();
    this.encima.set(true);
  }

  protected soltar(evento: DragEvent): void {
    evento.preventDefault();
    this.encima.set(false);
    this.emitir(evento.dataTransfer?.files ?? null);
  }

  private emitir(lista: FileList | null): void {
    const archivos = Array.from(lista ?? []);
    if (archivos.length) {
      this.archivos.emit(this.multiple() ? archivos : archivos.slice(0, 1));
    }
  }
}
