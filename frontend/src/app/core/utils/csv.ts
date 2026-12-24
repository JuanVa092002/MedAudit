import { SourceDatasetType } from '@/app/models/data/source-dataset';

export interface VistaCsv {
  registros: number;
  columnas: number;
}

/** Cuenta registros y columnas sin partir los saltos de línea entre comillas. */
export function inspeccionarCsv(texto: string): VistaCsv {
  let registros = 0;
  let columnas = 0;
  let entreComillas = false;
  let lineaConDatos = false;
  let enCabecera = true;
  const separadores: Record<string, number> = { ',': 0, ';': 0, '\t': 0, '|': 0 };

  const cerrarLinea = (): void => {
    if (!lineaConDatos) {
      return;
    }
    if (enCabecera) {
      columnas = Math.max(...Object.values(separadores)) + 1;
      enCabecera = false;
    } else {
      registros += 1;
    }
    lineaConDatos = false;
  };

  for (const caracter of texto) {
    if (caracter === '"') {
      entreComillas = !entreComillas;
      lineaConDatos = true;
    } else if (caracter === '\n' && !entreComillas) {
      cerrarLinea();
    } else if (caracter !== '\r') {
      lineaConDatos = true;
      if (enCabecera && !entreComillas && caracter in separadores) {
        separadores[caracter] += 1;
      }
    }
  }
  cerrarLinea();

  return { registros, columnas };
}

/** Deduce a qué base corresponde un archivo por su nombre. */
export function detectarBase(nombre: string): SourceDatasetType | null {
  const limpio = nombre
    .normalize('NFD')
    .replace(/\p{Diacritic}/gu, '')
    .toLowerCase();

  if (/prefactura|factura/.test(limpio)) return 'prefactura';
  if (/historia|clinica/.test(limpio)) return 'historia_clinica_detalle';
  if (/atencion/.test(limpio)) return 'atenciones';
  if (/paciente/.test(limpio)) return 'pacientes';
  return null;
}
