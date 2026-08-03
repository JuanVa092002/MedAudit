from datetime import UTC, datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Validacion(Base):
    __tablename__ = "validaciones"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    carga_id: Mapped[str] = mapped_column(String(64), ForeignKey("cargas.id"), index=True)

    id_detalle: Mapped[str | None] = mapped_column(String(32), index=True, nullable=True)
    id_atencion: Mapped[str] = mapped_column(String(32), index=True)
    id_prefactura: Mapped[str | None] = mapped_column(String(32), nullable=True)

    tipo_item: Mapped[str | None] = mapped_column(String(32), nullable=True)
    codigo_cups: Mapped[str | None] = mapped_column(String(32), nullable=True)
    descripcion: Mapped[str | None] = mapped_column(Text, nullable=True)
    cantidad_realizada: Mapped[int] = mapped_column(Integer, default=0)
    fecha_registro: Mapped[str | None] = mapped_column(String(64), nullable=True)
    soporte_clinico: Mapped[str | None] = mapped_column(String(8), nullable=True)
    profesional_responsable: Mapped[str | None] = mapped_column(String(32), nullable=True)

    id_paciente_prefactura: Mapped[str | None] = mapped_column(String(32), nullable=True)
    codigo_cups_facturado: Mapped[str | None] = mapped_column(String(32), nullable=True)
    descripcion_servicio_facturado: Mapped[str | None] = mapped_column(Text, nullable=True)
    cantidad_facturada: Mapped[int] = mapped_column(Integer, default=0)
    valor_unitario: Mapped[float] = mapped_column(Float, default=0.0)
    valor_total: Mapped[float] = mapped_column(Float, default=0.0)
    fecha_facturacion: Mapped[str | None] = mapped_column(String(64), nullable=True)
    eps: Mapped[str | None] = mapped_column(String(64), nullable=True)

    codigo_cups_unificado: Mapped[str | None] = mapped_column(String(32), nullable=True)
    estado_conciliacion: Mapped[str] = mapped_column(String(32), index=True)
    inconsistencia: Mapped[str] = mapped_column(String(4), index=True, default="NO")
    descripcion_inconsistencia: Mapped[str | None] = mapped_column(Text, nullable=True)

    cantidad_discordante: Mapped[bool] = mapped_column(Boolean, default=False)
    no_facturado: Mapped[bool] = mapped_column(Boolean, default=False)
    sin_soporte_clinico: Mapped[bool] = mapped_column(Boolean, default=False)
    diagnostico_no_relacionado: Mapped[bool] = mapped_column(Boolean, default=False)
    codigo_no_coincide: Mapped[bool] = mapped_column(Boolean, default=False)
    validado: Mapped[bool] = mapped_column(Boolean, default=True)
    justificacion: Mapped[str | None] = mapped_column(Text, nullable=True)
    accion_recomendada: Mapped[str | None] = mapped_column(Text, nullable=True)

    id_paciente_atencion: Mapped[str | None] = mapped_column(String(32), nullable=True)
    fecha_atencion_atencion: Mapped[str | None] = mapped_column(String(64), nullable=True)
    tipo_atencion_atencion: Mapped[str | None] = mapped_column(String(32), nullable=True)
    diagnostico_principal_cie10_atencion: Mapped[str | None] = mapped_column(String(16), nullable=True)
    descripcion_diagnostico_atencion: Mapped[str | None] = mapped_column(Text, nullable=True)
    medico_tratante_atencion: Mapped[str | None] = mapped_column(String(32), nullable=True)
    sede_atencion: Mapped[str | None] = mapped_column(String(64), nullable=True)
    eps_atencion: Mapped[str | None] = mapped_column(String(64), nullable=True)

    id_paciente_unificado: Mapped[str | None] = mapped_column(String(32), nullable=True)
    tipo_documento_paciente: Mapped[str | None] = mapped_column(String(8), nullable=True)
    edad_paciente: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sexo_paciente: Mapped[str | None] = mapped_column(String(4), nullable=True)
    eps_paciente: Mapped[str | None] = mapped_column(String(64), nullable=True)
    tipo_afiliacion_paciente: Mapped[str | None] = mapped_column(String(32), nullable=True)
    ciudad_paciente: Mapped[str | None] = mapped_column(String(64), nullable=True)

    nota_auditor: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(UTC))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(UTC), onupdate=lambda: datetime.now(UTC)
    )

    carga = relationship("Carga", back_populates="validaciones")
