import { Directive, computed, effect, input, output, signal } from '@angular/core';
import { ChevronLeft, ChevronRight, X } from 'lucide-angular';

import { RegistroValidacion } from '@/app/models/api/validacion';
import { formatMoney } from '@/app/core/utils/money';
import { formatNumber } from '@/app/core/utils/number';
import { codigosAlerta, dividirPipe, etiquetaAlerta, severidadAlerta } from '@core/labels/alertas';

interface FilaCotejo {
  campo: string;
  historia: string | null;
  prefactura: string | null;
  difiere: boolean;
  codigo?: boolean;
}

/** Las fechas clínicas vienen sin zona: se muestran tal cual, sin convertir. */
function fechaSinZona(valor: string | null): string | null {
  const partes = /^(\d{4})-(\d{2})-(\d{2})/.exec(valor ?? '');
  if (!partes) {
    return null;
  }
  const fecha = new Date(Number(partes[1]), Number(partes[2]) - 1, Number(partes[3]));
  return new Intl.DateTimeFormat('es-CO', { day: 'numeric', month: 'short', year: 'numeric' }).format(fecha);
}

const minusculas = (texto: string): string => texto.charAt(0) + texto.slice(1).toLowerCase();

/** El mismo registro según la historia clínica y según la prefactura. */
@Directive()
export abstract class DetalleBase {
  readonly registro = input.required<RegistroValidacion | null>();
  readonly posicion = input(0);
  readonly total = input(0);

  readonly cerrar = output<void>();
  readonly mover = output<1 | -1>();

  protected readonly iconos = { ChevronLeft, ChevronRight, X };
  protected readonly n = formatNumber;

  /** Conserva el último registro para que el panel no se vacíe al cerrarse. */
  protected readonly visible = signal<RegistroValidacion | null>(null);

  constructor() {
    effect(() => {
      const registro = this.registro();
      if (registro) {
        this.visible.set(registro);
      }
    });
  }

  protected readonly enHistoria = computed(() => this.visible()?.estado_conciliacion !== 'SOLO_PREFACTURA');
  protected readonly enPrefactura = computed(() => this.visible()?.estado_conciliacion !== 'SOLO_HISTORIA_CLINICA');

  protected readonly filas = computed<FilaCotejo[]>(() => {
    const r = this.visible();
    if (!r) {
      return [];
    }
    const ambas = this.enHistoria() && this.enPrefactura();
    return [
      {
        campo: 'Procedimiento',
        historia: r.descripcion,
        prefactura: r.descripcion_servicio_facturado,
        difiere: false,
      },
      {
        campo: 'CUPS',
        historia: r.codigo_cups,
        prefactura: r.codigo_cups_facturado,
        difiere: ambas && r.codigo_cups !== r.codigo_cups_facturado,
        codigo: true,
      },
      {
        campo: 'Cantidad',
        historia: this.enHistoria() ? formatNumber(r.cantidad_realizada) : null,
        prefactura: this.enPrefactura() ? formatNumber(r.cantidad_facturada) : null,
        difiere: ambas && r.cantidad_realizada !== r.cantidad_facturada,
      },
      {
        campo: 'Fecha',
        historia: fechaSinZona(r.fecha_registro),
        prefactura: fechaSinZona(r.fecha_facturacion),
        difiere: false,
      },
      { campo: 'Documento', historia: r.id_detalle, prefactura: r.id_prefactura, difiere: false, codigo: true },
      {
        campo: 'Valor',
        historia: null,
        prefactura: this.enPrefactura() ? formatMoney(r.valor_total) : null,
        difiere: false,
      },
    ];
  });

  protected readonly hallazgos = computed(() => {
    const r = this.visible();
    if (!r) {
      return [];
    }
    const justificaciones = dividirPipe(r.justificacion);
    const acciones = dividirPipe(r.accion_recomendada);
    return codigosAlerta(r).map((codigo, i) => ({
      codigo,
      etiqueta: etiquetaAlerta(codigo),
      severidad: severidadAlerta(codigo),
      justificacion: (justificaciones[i] ?? justificaciones[0] ?? '').replace(/^ALERTA( CR[IÍ]TICA)?:\s*/i, ''),
      accion: acciones[i] ?? acciones[0] ?? '',
    }));
  });

  protected readonly contexto = computed(() => {
    const r = this.visible();
    if (!r) {
      return [];
    }
    const sexo = r.sexo_paciente === 'F' ? 'mujer' : r.sexo_paciente === 'M' ? 'hombre' : null;
    const paciente = [
      r.id_paciente_unificado ?? r.id_paciente_atencion,
      sexo,
      r.edad_paciente != null ? `${r.edad_paciente} años` : null,
    ];
    const diagnostico = [r.descripcion_diagnostico_atencion, r.diagnostico_principal_cie10_atencion];
    return [
      { campo: 'Diagnóstico', valor: diagnostico.filter(Boolean).join(', CIE-10 ') },
      { campo: 'Paciente', valor: paciente.filter(Boolean).join(', ') },
      { campo: 'EPS', valor: r.eps ?? r.eps_atencion ?? r.eps_paciente },
      { campo: 'Atención', valor: [r.tipo_atencion_atencion, r.sede_atencion].filter(Boolean).join(', ') },
      { campo: 'Fecha de atención', valor: fechaSinZona(r.fecha_atencion_atencion) },
      { campo: 'Médico tratante', valor: r.medico_tratante_atencion },
    ].filter((fila) => fila.valor);
  });

  protected severidadTexto(severidad: string): string {
    return minusculas(severidad);
  }

  protected tecla(evento: KeyboardEvent): void {
    if (evento.key === 'ArrowRight') {
      this.mover.emit(1);
    } else if (evento.key === 'ArrowLeft') {
      this.mover.emit(-1);
    }
  }
}
