import { Directive, computed, inject, signal } from '@angular/core';
import { Router } from '@angular/router';
import {
  ArrowRight,
  CircleAlert,
  CircleCheck,
  CircleDashed,
  FileSpreadsheet,
  X,
} from 'lucide-angular';

import { AuditInputMode } from '@/app/models/audit/audit-input-mode';
import { AuditDatasetType, SourceDatasetType } from '@/app/models/data/source-dataset';
import { UploadedFile } from '@/app/models/data/uploaded-file';
import { VistaCsv, detectarBase, inspeccionarCsv } from '@/app/core/utils/csv';
import { formatNumber } from '@/app/core/utils/number';
import { ALERTAS } from '@core/labels/alertas';
import { AuditState } from '@core/services/audit-state';
import { FileValidation } from '@core/services/file-validation';

@Directive()
export abstract class NewAuditBase {
  private readonly router = inject(Router);
  private readonly auditState = inject(AuditState);
  private readonly validacion = inject(FileValidation);

  protected readonly iconos = { ArrowRight, CircleAlert, CircleCheck, CircleDashed, FileSpreadsheet, X };
  protected readonly comprobaciones = ALERTAS;
  protected readonly n = formatNumber;

  protected readonly bases: { tipo: SourceDatasetType; nombre: string; contenido: string }[] = [
    { tipo: 'pacientes', nombre: 'Pacientes', contenido: 'Datos demográficos y afiliación' },
    { tipo: 'atenciones', nombre: 'Atenciones', contenido: 'Fecha, sede, médico y diagnóstico' },
    {
      tipo: 'historia_clinica_detalle',
      nombre: 'Historia clínica',
      contenido: 'Procedimientos realizados en cada atención',
    },
    { tipo: 'prefactura', nombre: 'Prefactura', contenido: 'Servicios cobrados y sus valores' },
  ];

  // Los archivos se conservan si el usuario vuelve desde el procesamiento.
  protected readonly modo = signal<AuditInputMode>(this.auditState.getInputMode());
  protected readonly unificado = signal<UploadedFile | null>(this.auditState.getUnifiedFile());
  protected readonly separados = signal<Partial<Record<SourceDatasetType, UploadedFile>>>(
    this.auditState.getSeparatedFiles()
  );
  protected readonly vistas = signal<Partial<Record<AuditDatasetType, VistaCsv>>>({});
  protected readonly errores = signal<string[]>([]);

  protected readonly cargados = computed(() => Object.keys(this.separados()).length);
  protected readonly listo = computed(() =>
    this.modo() === 'unified' ? this.unificado() !== null : this.cargados() === this.bases.length
  );

  constructor() {
    const previos = [this.unificado(), ...Object.values(this.separados())];
    previos.forEach((archivo) => archivo && this.inspeccionar(archivo));
  }

  protected elegirModo(modo: AuditInputMode): void {
    if (modo === this.modo()) {
      return;
    }
    this.modo.set(modo);
    this.unificado.set(null);
    this.separados.set({});
    this.vistas.set({});
    this.errores.set([]);
    this.auditState.setInputMode(modo);
  }

  protected recibirUnificado([file]: File[]): void {
    this.errores.set([]);
    const archivo = this.validar(file, 'unified');
    if (archivo) {
      this.unificado.set(archivo);
      this.auditState.setUnifiedFile(archivo);
    }
  }

  /** Reparte varios archivos a la vez según su nombre. */
  protected recibirSeparados(files: File[]): void {
    this.errores.set([]);
    for (const file of files) {
      const tipo = detectarBase(file.name);
      const { valid, errors } = this.validacion.validate(file);
      if (!valid) {
        this.agregarError(`${file.name}: ${errors[0]}`);
      } else if (tipo) {
        this.asignar(tipo, file);
      } else {
        this.agregarError(`No sabemos a qué base corresponde «${file.name}». Elígela en la lista.`);
      }
    }
  }

  protected recibirBase(tipo: SourceDatasetType, evento: Event): void {
    const campo = evento.target as HTMLInputElement;
    const file = campo.files?.[0];
    campo.value = '';
    this.errores.set([]);
    if (file) {
      this.asignar(tipo, file);
    }
  }

  protected quitarUnificado(): void {
    this.unificado.set(null);
    this.auditState.setUnifiedFile(null);
  }

  protected quitarBase(tipo: SourceDatasetType): void {
    this.separados.update(({ [tipo]: _, ...resto }) => resto);
    this.auditState.removeSeparatedFile(tipo);
  }

  protected iniciar(): void {
    if (!this.listo()) {
      return;
    }
    this.auditState.setProcessStatus('ready');
    void this.router.navigate(['/audit/processing']);
  }

  protected tamano(bytes: number): string {
    return bytes < 1024 * 1024
      ? `${Math.max(1, Math.round(bytes / 1024))} KB`
      : `${(bytes / (1024 * 1024)).toFixed(1).replace('.', ',')} MB`;
  }

  protected asignar(tipo: SourceDatasetType, file: File): void {
    const archivo = this.validar(file, tipo);
    if (archivo) {
      this.separados.update((actual) => ({ ...actual, [tipo]: archivo }));
      this.auditState.setSeparatedFile(tipo, archivo);
    }
  }

  private validar(file: File, tipo: AuditDatasetType): UploadedFile | null {
    const { valid, extension, errors } = this.validacion.validate(file);
    if (!valid || !extension) {
      this.agregarError(`${file.name}: ${errors[0]}`);
      return null;
    }
    const archivo: UploadedFile = { file, type: tipo, name: file.name, size: file.size, extension };
    this.inspeccionar(archivo);
    return archivo;
  }

  private inspeccionar(archivo: UploadedFile): void {
    // Un Excel es binario: sus filas las cuenta el servidor.
    if (archivo.extension === 'xlsx') {
      return;
    }
    void archivo.file.text().then(
      (texto) =>
        this.vistas.update((vistas) => ({ ...vistas, [archivo.type]: inspeccionarCsv(texto) })),
      () => this.agregarError(`No se pudo leer ${archivo.name}. Vuelve a elegirlo.`)
    );
  }

  private agregarError(mensaje: string): void {
    this.errores.update((errores) => [...errores, mensaje]);
  }
}
