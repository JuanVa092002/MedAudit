from pydantic import BaseModel, Field


class RespuestaBanderas(BaseModel):
    """Banderas booleanas de inconsistencia (formato anidado para la UI)."""

    cantidad_discordante: bool = False
    no_facturado: bool = False
    sin_soporte_clinico: bool = False
    diagnostico_no_relacionado: bool = False
    codigo_no_coincide: bool = False
    incompatible_sexo: bool = False


class CobroSinSoporte(BaseModel):
    cups: str
    procedimiento: str
    cobros: int
    valor: float


class AdvertenciaCodigo(BaseModel):
    cups: str
    detalle: str
    filas: int


class RegistroValidacion(BaseModel):
    """Fila unificada completa — misma estructura que datos_unificados_validaciones.csv."""

    # Extras de la API
    id: int
    carga_id: str
    nota_auditor: str | None = None

    # Banderas estilo CSV (0/1)
    CANTIDAD_DISCORDANTE: int = Field(0, description="0 o 1, como en el CSV")
    NO_FACTURADO: int = 0
    SIN_SOPORTE_CLINICO: int = 0
    DIAGNOSTICO_NO_RELACIONADO: int = 0
    CODIGO_NO_COINCIDE: int = 0
    INCOMPATIBLE_SEXO: int = 0
    advertencia_codigo: str | None = None
    valor_estimado: float = 0.0
    VALIDADO: int = 1
    justificacion: str | None = None
    accion_recomendada: str | None = None

    # Banderas anidadas (cómodas para la UI)
    flags: RespuestaBanderas

    # Historia clínica
    id_detalle: str | None = None
    id_atencion: str
    tipo_item: str | None = None
    codigo_cups: str | None = None
    descripcion: str | None = None
    cantidad_realizada: int = 0
    fecha_registro: str | None = None
    soporte_clinico: str | None = None
    profesional_responsable: str | None = None

    # Prefactura
    id_prefactura: str | None = None
    id_paciente_prefactura: str | None = None
    codigo_cups_facturado: str | None = None
    descripcion_servicio_facturado: str | None = None
    cantidad_facturada: int = 0
    valor_unitario: float = 0.0
    valor_total: float = 0.0
    fecha_facturacion: str | None = None
    eps: str | None = None

    # Conciliación
    codigo_cups_unificado: str | None = None
    estado_conciliacion: str
    inconsistencia: str
    descripcion_inconsistencia: str | None = None

    # Atención
    id_paciente_atencion: str | None = None
    fecha_atencion_atencion: str | None = None
    tipo_atencion_atencion: str | None = None
    diagnostico_principal_cie10_atencion: str | None = None
    descripcion_diagnostico_atencion: str | None = None
    medico_tratante_atencion: str | None = None
    sede_atencion: str | None = None
    eps_atencion: str | None = None

    # Paciente
    id_paciente_unificado: str | None = None
    tipo_documento_paciente: str | None = None
    edad_paciente: int | None = None
    sexo_paciente: str | None = None
    eps_paciente: str | None = None
    tipo_afiliacion_paciente: str | None = None
    ciudad_paciente: str | None = None

    # Ayudas derivadas para la UI (opcional)
    alerta_principal: str | None = None
    alertas: str | None = None
    severidad: str | None = None

    model_config = {"from_attributes": True}


class RespuestaListaValidaciones(BaseModel):
    """Lista paginada de validaciones."""

    page: int
    page_size: int
    total: int
    total_pages: int
    items: list[RegistroValidacion]


class ResumenValidaciones(BaseModel):
    """KPIs del dashboard."""

    total_registros: int
    total_atenciones: int
    total_inconsistencias: int
    total_atenciones_con_alerta: int
    pct_validado: float
    valor_inconsistencias: float = 0.0
    valor_no_facturado_estimado: float = 0.0
    no_facturado_sin_tarifa: int = 0
    cobros_sin_soporte: list[CobroSinSoporte] = Field(default_factory=list)
    advertencias_codigo: list[AdvertenciaCodigo] = Field(default_factory=list)
    carga_activa: str | None = None
    por_estado: dict[str, int]
    por_flag: dict[str, int]
    por_alerta: dict[str, int]
    por_severidad: dict[str, int]
    por_eps: dict[str, int]
