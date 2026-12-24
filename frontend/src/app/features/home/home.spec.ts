import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { of } from 'rxjs';

import { ResumenValidaciones } from '@/app/models/api/validacion';
import { ALERTAS } from '@core/labels/alertas';
import { CargasApi } from '@core/services/cargas-api';
import { ValidacionesApi } from '@core/services/validaciones-api';
import { Home } from './home';

const resumen: ResumenValidaciones = {
  total_registros: 3116,
  total_atenciones: 1200,
  total_inconsistencias: 921,
  total_atenciones_con_alerta: 600,
  pct_validado: 70.4,
  valor_inconsistencias: 184_870_000,
  carga_activa: 'seed-inicial',
  por_estado: { COINCIDE: 2914, SOLO_HISTORIA_CLINICA: 142, SOLO_PREFACTURA: 60 },
  por_flag: { INCOMPATIBLE_SEXO: 388, CODIGO_NO_COINCIDE: 124 },
  por_alerta: {},
  por_severidad: {},
  por_eps: {},
};

function pintar(datos: Partial<ResumenValidaciones>): HTMLElement {
  TestBed.configureTestingModule({
    providers: [
      provideRouter([]),
      { provide: ValidacionesApi, useValue: { resumen: () => of({ ...resumen, ...datos }) } },
      { provide: CargasApi, useValue: { listar: () => of({ items: [], total: 0 }) } },
    ],
  });
  const vista = TestBed.createComponent(Home);
  vista.detectChanges();
  return vista.nativeElement as HTMLElement;
}

const texto = (nodo: Element | null): string => (nodo?.textContent ?? '').replace(/\s+/g, ' ').trim();

describe('Inicio', () => {
  it('muestra los cobros sin soporte y lo no facturado que calcula el servidor', () => {
    const pagina = pintar({
      valor_no_facturado_estimado: 67_211_000,
      cobros_sin_soporte: [
        { cups: '871111', procedimiento: 'Radiografia de torax', cobros: 2, valor: 1200 },
        { cups: '902210', procedimiento: 'Hemograma completo', cobros: 1, valor: 800 },
      ],
    });

    expect(texto(pagina.querySelector('#t-soporte'))).toContain('2.000');
    expect(pagina.querySelectorAll('.tabla tbody tr').length).toBe(2);
    expect(texto(pagina.querySelector('.titular dl'))).toContain('Sin facturar (estimado)');
  });

  it('avisa de los códigos que no cuadran con CUPS sin contarlos como hallazgos', () => {
    const pagina = pintar({
      advertencias_codigo: [{ cups: '890415', detalle: 'El código 890415 no existe.', filas: 530 }],
    });

    expect(texto(pagina.querySelector('#t-diccionario'))).toContain('1 código de la prefactura');
    expect(texto(pagina.querySelector('.diccionario li'))).toContain('530 registros');
  });

  it('oculta esas secciones cuando el servidor no las envía', () => {
    const pagina = pintar({});

    expect(pagina.querySelector('#t-soporte')).toBeNull();
    expect(pagina.querySelector('#t-diccionario')).toBeNull();
    expect(texto(pagina.querySelector('.titular dl'))).not.toContain('Sin facturar');
  });

  it('lista las seis alertas, con las nuevas en severidad alta', () => {
    const pagina = pintar({});

    expect(pagina.querySelectorAll('.ranking li').length).toBe(6);
    const alta = ALERTAS.filter((a) => a.severidad === 'ALTA').map((a) => a.codigo);
    expect(alta).toEqual(['NO_FACTURADO', 'SIN_SOPORTE_CLINICO', 'CODIGO_NO_COINCIDE', 'INCOMPATIBLE_SEXO']);
  });
});
