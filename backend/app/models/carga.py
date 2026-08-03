from datetime import UTC, datetime

from sqlalchemy import Boolean, DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Carga(Base):
    __tablename__ = "cargas"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    estado: Mapped[str] = mapped_column(String(32), default="recibida")
    progreso: Mapped[int] = mapped_column(Integer, default=0)
    mensaje_usuario: Mapped[str] = mapped_column(Text, default="")
    detalle_tecnico: Mapped[str | None] = mapped_column(Text, nullable=True)
    # pendiente | procesando | lista | error — pairwise CODIGO_NO_COINCIDE
    ia_estado: Mapped[str] = mapped_column(String(32), default="pendiente")
    ia_mensaje: Mapped[str | None] = mapped_column(Text, nullable=True)
    activa: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(UTC))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(UTC), onupdate=lambda: datetime.now(UTC)
    )

    validaciones = relationship("Validacion", back_populates="carga", cascade="all, delete-orphan")
