import { normalizarAtencion } from './atencion';
import { detectarBase, inspeccionarCsv } from './csv';

describe('normalizarAtencion', () => {
  it('acepta el número, el prefijo suelto y el código completo', () => {
    for (const texto of ['42', 'atn-42', 'ATN 000042', ' ATN-000042 ']) {
      expect(normalizarAtencion(texto)).toBe('ATN-000042');
    }
  });

  it('quita el filtro si está vacío y respeta otros formatos', () => {
    expect(normalizarAtencion('  ')).toBeNull();
    expect(normalizarAtencion('urg-7a')).toBe('URG-7A');
  });
});

describe('inspeccionarCsv', () => {
  it('cuenta registros sin contar cabecera ni líneas vacías', () => {
    expect(inspeccionarCsv('a,b,c\r\n1,2,3\r\n4,5,6\r\n\r\n')).toEqual({ registros: 2, columnas: 3 });
  });

  it('no parte los saltos de línea entre comillas', () => {
    expect(inspeccionarCsv('id;nota\n1;"dolor;\nagudo"\n2;ok')).toEqual({ registros: 2, columnas: 2 });
  });
});

describe('detectarBase', () => {
  it('reconoce los nombres que entrega la IPS', () => {
    expect(detectarBase('01_pacientes.csv')).toBe('pacientes');
    expect(detectarBase('02_atenciones.csv')).toBe('atenciones');
    expect(detectarBase('03_historia_clinica_detalle.csv')).toBe('historia_clinica_detalle');
    expect(detectarBase('04_prefactura.csv')).toBe('prefactura');
    expect(detectarBase('Historia Clínica.csv')).toBe('historia_clinica_detalle');
    expect(detectarBase('datos.csv')).toBeNull();
  });
});
