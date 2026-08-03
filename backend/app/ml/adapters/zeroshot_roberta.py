"""Adapter DL: Zero-Shot RoBERTa biomédico (Capa 2 + reglas estructurales).

Integra el clasificador NLI con las alertas de Capa 1 sin modificar rules.py.
"""

from __future__ import annotations

from pathlib import Path

from app.config import settings
from app.ml.zeroshot_classifier import VERSION_CLASIFICADOR, get_classifier
from app.services.explainer import get_explainer
from app.services.rules import construir_alertas_desde_registro


class ModeloDlZeroshotRoberta:
    """Deep Learning Zero-Shot: diagnostico CIE-10 vs procedimiento CUPS."""

    def __init__(self, ruta_modelo: Path | None = None) -> None:
        self._ruta = Path(ruta_modelo or settings.dl_roberta_path)
        self._classifier = get_classifier(self._ruta)

    @property
    def nombre(self) -> str:
        return "zeroshot-roberta"

    @property
    def version(self) -> str:
        return VERSION_CLASIFICADOR

    @property
    def disponible(self) -> bool:
        return self._classifier.disponible

    @property
    def descripcion(self) -> str:
        if not self.disponible:
            return (
                "Modelo Zero-Shot no encontrado. "
                "Ejecuta: uv run python -m app.ml.scripts.descargar_modelo "
                "--modelo roberta-biomedical"
            )
        return (
            "Zero-Shot NLI con RoBERTa biomédico-clínico (PlanTL/MarIA). "
            "Detecta DIAGNOSTICO_NO_RELACIONADO y CODIGO_NO_COINCIDE. "
            f"Fuente local: {self._ruta.name}."
        )

    def predecir(self, registro: dict) -> dict:
        alertas = construir_alertas_desde_registro(registro, modelo_usado=self.version)
        for alerta in alertas:
            alerta["modelo_usado"] = self.version

        diagnostico = (
            registro.get("descripcion_diagnostico_atencion")
            or registro.get("diagnostico")
            or ""
        )
        procedimiento = (
            registro.get("descripcion_servicio_facturado")
            or registro.get("descripcion")
            or registro.get("procedimiento")
            or ""
        )
        cie10 = (
            registro.get("diagnostico_principal_cie10_atencion")
            or registro.get("cie10")
            or None
        )
        cups_hc = registro.get("codigo_cups")
        cups_pf = registro.get("codigo_cups_facturado") or registro.get("codigo_cups_unificado")

        zs = self._classifier.classify(
            str(diagnostico),
            str(procedimiento),
            cups_hc=str(cups_hc) if cups_hc else None,
            cups_facturado=str(cups_pf) if cups_pf else None,
            cie10=str(cie10) if cie10 else None,
        )

        explainer = get_explainer()
        just = explainer.generate_justificacion(
            clase=zs.get("clase", "ERROR"),
            confianza=float(zs.get("confianza", 0.0)),
            diagnostico=str(diagnostico),
            procedimiento=str(procedimiento),
            cups_facturado=str(cups_pf) if cups_pf else None,
            cups_hc=str(cups_hc) if cups_hc else None,
            semaforo_entrada=zs.get("semaforo"),
        )

        if just.clase_predicha in {"CODIGO_NO_COINCIDE", "DIAGNOSTICO_NO_RELACIONADO"}:
            severidad = "ALTA" if just.semaforo == "ROJO" else "MEDIA"
            alertas.append(
                {
                    "tipo": just.clase_predicha,
                    "severidad": severidad,
                    "titulo": (
                        "Codigo CUPS no coincide"
                        if just.clase_predicha == "CODIGO_NO_COINCIDE"
                        else "Diagnostico no relacionado con el procedimiento"
                    ),
                    "mensaje": just.justificacion,
                    "probabilidad": round(just.confianza, 3),
                    "modelo_usado": self.version,
                    "codigo_cups": cups_pf or cups_hc,
                    "similitud": zs.get("scores", {}).get("diagnostico"),
                    "semaforo": just.semaforo,
                    "accion_recomendada": just.accion_recomendada,
                }
            )
        elif just.clase_predicha == "REQUIERE_REVISION":
            alertas.append(
                {
                    "tipo": "REQUIERE_REVISION",
                    "severidad": "MEDIA",
                    "titulo": "Requiere revision humana",
                    "mensaje": just.justificacion,
                    "probabilidad": round(just.confianza, 3),
                    "modelo_usado": self.version,
                    "codigo_cups": cups_pf or cups_hc,
                    "semaforo": just.semaforo,
                    "accion_recomendada": just.accion_recomendada,
                }
            )

        resultado = "CON_INCONSISTENCIAS" if alertas else "SIN_INCONSISTENCIAS"
        if alertas:
            resumen = (
                f"Analisis Zero-Shot ({self.nombre}): {len(alertas)} alerta(s). "
                f"Clase semantica={just.clase_predicha} semaforo={just.semaforo}."
            )
            score = max(float(a.get("probabilidad", 0.8)) for a in alertas)
        else:
            resumen = (
                f"Analisis Zero-Shot ({self.nombre}): sin inconsistencias "
                f"(semaforo={just.semaforo})."
            )
            score = float(max(0.0, min(1.0, 1.0 - just.confianza)))

        return {
            "resultado": resultado,
            "resumen": resumen,
            "alertas": alertas,
            "modelo_usado": self.version,
            "clase_semantica": just.clase_predicha,
            "confianza_semantica": just.confianza,
            "semaforo": just.semaforo,
            "justificacion": just.justificacion,
            "accion_recomendada": just.accion_recomendada,
            "scores_zeroshot": zs.get("scores"),
            "score_inconsistencia": round(score, 4),
        }

    def score_inconsistencia(self, registro: dict, prediccion: dict | None = None) -> float:
        pred = prediccion or self.predecir(registro)
        return float(pred.get("score_inconsistencia", 0.0))
