import { ResumenValidaciones } from '@/app/models/api/validacion';

/**
 * Cotejo entre historia clínica y prefactura, listo para dibujar.
 *
 * Las cuatro partes son disjuntas y suman `total`; las tres que no cuadran
 * suman exactamente las inconsistencias del resumen.
 */
export interface Cotejo {
  total: number;
  /** Realizado en la historia clínica, ausente en la prefactura. */
  soloHistoria: number;
  /** Cobrado en la prefactura, ausente en la historia clínica. */
  soloPrefactura: number;
  /** Está en ambas partes, pero tiene algún hallazgo (cantidad, código, soporte, diagnóstico o sexo). */
  conDiferencias: number;
  /** Está en ambas partes y sin hallazgos. */
  cuadran: number;
  enHistoria: number;
  enPrefactura: number;
}

export function mapResumenToCotejo(resumen: ResumenValidaciones): Cotejo {
  const soloHistoria = resumen.por_estado['SOLO_HISTORIA_CLINICA'] ?? 0;
  const soloPrefactura = resumen.por_estado['SOLO_PREFACTURA'] ?? 0;
  const enAmbas = resumen.por_estado['COINCIDE'] ?? 0;
  const conDiferencias = Math.min(
    enAmbas,
    Math.max(0, resumen.total_inconsistencias - soloHistoria - soloPrefactura)
  );

  return {
    total: soloHistoria + soloPrefactura + enAmbas,
    soloHistoria,
    soloPrefactura,
    conDiferencias,
    cuadran: enAmbas - conDiferencias,
    enHistoria: soloHistoria + enAmbas,
    enPrefactura: soloPrefactura + enAmbas,
  };
}
