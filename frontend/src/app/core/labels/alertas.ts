export interface AlertaInfo {
  codigo: string;
  /** Nombre corto para tablas y filtros. */
  etiqueta: string;
  /** Qué significa, en una frase. */
  descripcion: string;
  severidad: 'ALTA' | 'MEDIA';
}

/** Hallazgos que emite el motor, en el orden en que conviene revisarlos. */
export const ALERTAS: readonly AlertaInfo[] = [
  {
    codigo: 'NO_FACTURADO',
    etiqueta: 'No facturado',
    descripcion: 'Se realizó, pero no aparece en la prefactura.',
    severidad: 'ALTA',
  },
  {
    codigo: 'SIN_SOPORTE_CLINICO',
    etiqueta: 'Sin soporte clínico',
    descripcion: 'Se cobra, pero la historia clínica no lo respalda.',
    severidad: 'ALTA',
  },
  {
    codigo: 'CODIGO_NO_COINCIDE',
    etiqueta: 'Código no coincide',
    descripcion: 'El CUPS facturado no corresponde a lo que dice la historia clínica.',
    severidad: 'ALTA',
  },
  {
    codigo: 'INCOMPATIBLE_SEXO',
    etiqueta: 'Incompatible con el sexo',
    descripcion: 'El procedimiento no puede corresponder al sexo del paciente.',
    severidad: 'ALTA',
  },
  {
    codigo: 'CANTIDAD_DISCORDANTE',
    etiqueta: 'Cantidad discordante',
    descripcion: 'La cantidad realizada y la facturada son distintas.',
    severidad: 'MEDIA',
  },
  {
    codigo: 'DIAGNOSTICO_NO_RELACIONADO',
    etiqueta: 'Diagnóstico no relacionado',
    descripcion: 'El procedimiento no corresponde al diagnóstico CIE-10.',
    severidad: 'MEDIA',
  },
];

const ETIQUETAS: Record<string, string> = {
  ...Object.fromEntries(ALERTAS.map((a) => [a.codigo, a.etiqueta])),
  CONSISTENTE: 'Sin hallazgos',
  INCONSISTENTE: 'Con hallazgos',
};

export function etiquetaAlerta(codigo: string): string {
  return ETIQUETAS[codigo] ?? codigo.replaceAll('_', ' ').toLowerCase();
}

export function severidadAlerta(codigo: string): 'ALTA' | 'MEDIA' | null {
  return ALERTAS.find((a) => a.codigo === codigo)?.severidad ?? null;
}

/** El backend separa los valores múltiples con «|». */
export function dividirPipe(valor: string | null | undefined): string[] {
  return (valor ?? '')
    .split('|')
    .map((parte) => parte.trim())
    .filter(Boolean);
}

/** Códigos de hallazgo de un registro; vacío si es consistente. */
export function codigosAlerta(item: {
  alertas?: string | null;
  alerta_principal?: string | null;
}): string[] {
  return dividirPipe(item.alertas || item.alerta_principal).filter(
    (codigo) => codigo !== 'CONSISTENTE'
  );
}
