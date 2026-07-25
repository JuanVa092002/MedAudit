from datetime import UTC, datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Prediccion(Base):
    __tablename__ = "predicciones"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    validacion_id: Mapped[int] = mapped_column(Integer, ForeignKey("validaciones.id"), index=True)
    id_atencion: Mapped[str] = mapped_column(String(32), index=True)
    modelo_usado: Mapped[str] = mapped_column(String(64))
    resultado: Mapped[str] = mapped_column(String(32))
    resumen: Mapped[str] = mapped_column(Text)
    alertas_json: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(UTC))

    validacion = relationship("Validacion", back_populates="predicciones")
