/**
 * Formato de dinero del producto: número completo es-CO + sufijo COP.
 * Ejemplo: 110.556.000 COP
 */
export function formatMoney(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return '—';
  }

  const amount = new Intl.NumberFormat('es-CO', {
    maximumFractionDigits: 0,
  }).format(value);

  return `${amount} COP`;
}
