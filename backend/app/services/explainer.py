"""Motor de justificaciones determinísticas (Capa 3).

Plantillas fijas basadas en la clase predicha. Sin LLMs ni generación libre.
"""

from __future__ import annotations

import logging
from dataclasses import asdict, dataclass
from typing import Any

logger = logging.getLogger(__name__)

PLANTILLAS_JUSTIFICACION = {
    "CODIGO_NO_COINCIDE": (
        "ALERTA CRITICA: El codigo CUPS facturado '{cups_facturado}' no coincide "
        "con el codigo CUPS registrado en la Historia Clinica '{cups_hc}'. "
        "Procedimiento: '{texto_proc}'. "
        "ACCION: Verifique el codigo CUPS en la prefactura y corrija antes de radicar."
    ),
    "DIAGNOSTICO_NO_RELACIONADO": (
        "ALERTA CRITICA: El diagnostico '{texto_diag}' no justifica clinicamente "
        "la realizacion del procedimiento '{texto_proc}'. "
        "ACCION: Revise el soporte clinico en la historia clinica. Si no hay relacion, "
        "retire el procedimiento de la factura o adjunte justificacion medica."
    ),
    "CONSISTENTE": (
        "VALIDACION AUTOMATICA: Coincidencia estructural y semantica verificada. "
        "El diagnostico '{texto_diag}' justifica clinicamente el procedimiento '{texto_proc}'. "
        "ACCION: Proceda con la radicacion sin observaciones."
    ),
    "REQUIERE_REVISION": (
        "REQUIERE REVISION HUMANA: El sistema no tiene suficiente confianza "
        "para clasificar automaticamente (confianza: {confianza:.0%}). "
        "ACCION: Un auditor medico debe revisar manualmente este caso."
    ),
    "ERROR": (
        "ERROR DE VALIDACION: No fue posible clasificar el caso. "
        "ACCION: Verifique que diagnostico y procedimiento tengan texto valido e intente de nuevo."
    ),
}


@dataclass
class JustificacionResultado:
    """Resultado estructurado de la justificación."""

    clase_predicha: str
    confianza: float
    justificacion: str
    accion_recomendada: str
    semaforo: str


class ExplainerService:
    """Genera justificaciones con plantillas fijas (sin LLM)."""

    def __init__(self) -> None:
        self.plantillas = dict(PLANTILLAS_JUSTIFICACION)

    @staticmethod
    def _semaforo(confianza: float, clase: str) -> str:
        if clase in {"CONSISTENTE"}:
            return "VERDE"
        if clase == "ERROR":
            return "AMARILLO"
        if confianza >= 0.65:
            return "ROJO"
        if confianza >= 0.50:
            return "AMARILLO"
        return "VERDE"

    def generate_justificacion(
        self,
        clase: str,
        confianza: float,
        diagnostico: str,
        procedimiento: str,
        cups_facturado: str | None = None,
        cups_hc: str | None = None,
        *,
        semaforo_entrada: str | None = None,
    ) -> JustificacionResultado:
        """
        Genera justificación determinística basada en la clase predicha.

        Si la confianza es baja (< 0.50) y la clase es inconsistente,
        se reclasifica a REQUIERE_REVISION para no saturar con falsas alertas.
        """
        clase_final = clase
        if (
            clase_final not in {"CONSISTENTE", "REQUIERE_REVISION", "ERROR", "CODIGO_NO_COINCIDE"}
            and confianza < 0.50
        ):
            clase_final = "REQUIERE_REVISION"
            logger.info(
                "Reclasificado a REQUIERE_REVISION (confianza=%.3f, clase_original=%s)",
                confianza,
                clase,
            )

        plantilla = self.plantillas.get(clase_final, self.plantillas["REQUIERE_REVISION"])
        try:
            justificacion = plantilla.format(
                texto_diag=(diagnostico or "N/A").strip(),
                texto_proc=(procedimiento or "N/A").strip(),
                cups_facturado=cups_facturado or "N/A",
                cups_hc=cups_hc or "N/A",
                confianza=confianza,
            )
        except (KeyError, ValueError) as exc:
            logger.warning("Fallo formateando plantilla %s: %s", clase_final, exc)
            justificacion = plantilla

        accion = ""
        if "ACCION:" in justificacion:
            accion = justificacion.split("ACCION:", 1)[1].strip()

        semaforo = semaforo_entrada or self._semaforo(confianza, clase_final)
        return JustificacionResultado(
            clase_predicha=clase_final,
            confianza=float(confianza),
            justificacion=justificacion,
            accion_recomendada=accion,
            semaforo=semaforo,
        )

    def to_dict(self, resultado: JustificacionResultado) -> dict[str, Any]:
        """Convierte a diccionario serializable JSON."""
        return asdict(resultado)


_explainer_instance: ExplainerService | None = None


def get_explainer() -> ExplainerService:
    """Singleton del servicio de explicaciones."""
    global _explainer_instance
    if _explainer_instance is None:
        _explainer_instance = ExplainerService()
    return _explainer_instance
