import { ResumenValidaciones } from '@/app/models/api/validacion';
import { mapResumenToCotejo } from './cotejo';

const resumen = (parcial: Partial<ResumenValidaciones>): ResumenValidaciones => ({
  total_registros: 0,
  total_atenciones: 0,
  total_inconsistencias: 0,
  total_atenciones_con_alerta: 0,
  pct_validado: 0,
  valor_inconsistencias: 0,
  carga_activa: null,
  por_estado: {},
  por_flag: {},
  por_alerta: {},
  por_severidad: {},
  por_eps: {},
  ...parcial,
});

describe('mapResumenToCotejo', () => {
  it('reparte los registros en partes disjuntas que suman las inconsistencias', () => {
    const cotejo = mapResumenToCotejo(
      resumen({
        total_registros: 3240,
        total_inconsistencias: 651,
        por_estado: { COINCIDE: 2790, SOLO_HISTORIA_CLINICA: 266, SOLO_PREFACTURA: 184 },
      })
    );

    expect(cotejo).toEqual({
      total: 3240,
      soloHistoria: 266,
      soloPrefactura: 184,
      conDiferencias: 201,
      cuadran: 2589,
      enHistoria: 3056,
      enPrefactura: 2974,
    });
  });

  it('no da negativos con un resumen vacío o incompleto', () => {
    const cotejo = mapResumenToCotejo(
      resumen({ total_inconsistencias: 1, por_estado: { SOLO_PREFACTURA: 4 } })
    );

    expect(cotejo.conDiferencias).toBe(0);
    expect(cotejo.cuadran).toBe(0);
  });
});
