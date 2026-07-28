from __future__ import annotations

import json

from sqlalchemy.orm import Session

from app.ml.adapters.dummy_ml import ModeloMlDummy
from app.ml.registry import construir_registry, listar_disponibles, obtener_modelo
from app.ml.zeroshot_classifier import get_classifier
from app.models.prediccion import Prediccion
from app.models.validacion import Validacion
from app.schemas.inferencia import (
    InfoModelo,
    RespuestaAlerta,
    RespuestaEstadoInferencia,
    RespuestaInferencia,
    RespuestaInferenciaSemantica,
    RespuestaListaModelos,
    SolicitudInferenciaSemantica,
)
from app.services.explainer import get_explainer
from app.services.rules import validacion_a_dict
from app.services.validaciones import obtener_validaciones_por_atencion, resolver_validacion


class ServicioModelos:
    def __init__(self) -> None:
        self._ml = ModeloMlDummy()
        self._registry = construir_registry()

    def predecir_ml(self, registro: dict) -> dict:
        return self._ml.predecir(registro)

    def predecir_dl(self, registro: dict, modelo: str | None = None) -> dict:
        adapter = obtener_modelo(modelo, self._registry)
        return adapter.predecir(registro)

    def predecir_ambos(self, registro: dict, modelo: str | None = None) -> dict:
        ml_result = self._ml.predecir(registro)
        dl_result = self.predecir_dl(registro, modelo=modelo)
        alertas = ml_result["alertas"] + dl_result["alertas"]
        resultado = "CON_INCONSISTENCIAS" if alertas else "SIN_INCONSISTENCIAS"
        return {
            "resultado": resultado,
            "resumen": f"ML+DL: {len(alertas)} alerta(s) en total",
            "alertas": alertas,
            "modelo_usado": dl_result.get("modelo_usado", "ml+dl"),
        }

    def inferir_semantica(self, request: SolicitudInferenciaSemantica) -> RespuestaInferenciaSemantica:
        classifier = get_classifier()
        zs = classifier.classify(
            request.diagnostico,
            request.procedimiento,
            cups_hc=request.cups_hc,
            cups_facturado=request.cups_facturado,
        )
        explainer = get_explainer()
        just = explainer.generate_justificacion(
            clase=zs.get("clase", "ERROR"),
            confianza=float(zs.get("confianza", 0.0)),
            diagnostico=request.diagnostico,
            procedimiento=request.procedimiento,
            cups_facturado=request.cups_facturado,
            cups_hc=request.cups_hc,
            semaforo_entrada=zs.get("semaforo"),
        )
        return RespuestaInferenciaSemantica(
            clase_predicha=just.clase_predicha,
            confianza=just.confianza,
            semaforo=just.semaforo,
            fuente=str(zs.get("fuente", "zeroshot_nli")),
            justificacion=just.justificacion,
            accion_recomendada=just.accion_recomendada,
            scores=zs.get("scores"),
            modelo_usado=str(zs.get("modelo_usado", classifier.version)),
        )

    def _info_dl_activo(self) -> InfoModelo:
        disponibles = listar_disponibles(self._registry)
        if disponibles:
            m = disponibles[0]
            return InfoModelo(
                nombre=m.nombre,
                version=m.version,
                disponible=True,
                descripcion=m.descripcion,
            )
        primer = next(iter(self._registry.values()))
        return InfoModelo(
            nombre=primer.nombre,
            version=primer.version,
            disponible=False,
            descripcion=primer.descripcion,
        )

    def status(self) -> RespuestaEstadoInferencia:
        return RespuestaEstadoInferencia(
            ml=InfoModelo(
                nombre="ml",
                version="dummy-ml-v0",
                disponible=True,
                descripcion="Modelo tabular dummy. Reemplazar con adapter MlModel.",
            ),
            dl=self._info_dl_activo(),
        )

    def list_modelos(self) -> RespuestaListaModelos:
        modelos = [
            InfoModelo(
                nombre="ml",
                version="dummy-ml-v0",
                disponible=True,
                descripcion="Modelo tabular dummy.",
            )
        ]
        for m in self._registry.values():
            modelos.append(
                InfoModelo(
                    nombre=m.nombre,
                    version=m.version,
                    disponible=m.disponible,
                    descripcion=m.descripcion,
                )
            )
        return RespuestaListaModelos(modelos=modelos)

    def _a_respuesta(self, id_atencion: str, id_validacion: int | None, result: dict) -> RespuestaInferencia:
        alertas = [
            RespuestaAlerta(
                tipo=a["tipo"],
                severidad=a["severidad"],
                titulo=a["titulo"],
                mensaje=a["mensaje"],
                probabilidad=a.get("probabilidad", 0.0),
                modelo_usado=a.get("modelo_usado", result.get("modelo_usado", "unknown")),
                codigo_cups=a.get("codigo_cups"),
                similitud=a.get("similitud"),
            )
            for a in result.get("alertas", [])
        ]
        return RespuestaInferencia(
            id_atencion=id_atencion,
            id_validacion=id_validacion,
            resultado=result["resultado"],
            resumen=result["resumen"],
            alertas=alertas,
        )

    def _guardar_prediccion(self, db: Session, validacion: Validacion, result: dict) -> None:
        prediccion = Prediccion(
            validacion_id=validacion.id,
            id_atencion=validacion.id_atencion,
            modelo_usado=result.get("modelo_usado", "unknown"),
            resultado=result["resultado"],
            resumen=result["resumen"],
            alertas_json=json.dumps(result.get("alertas", []), ensure_ascii=False),
        )
        db.add(prediccion)
        db.commit()

    def inferir_validacion(
        self,
        db: Session,
        validacion: Validacion,
        mode: str = "ml",
        save: bool = True,
        modelo: str | None = None,
    ) -> RespuestaInferencia:
        registro = validacion_a_dict(validacion)
        if mode == "dl":
            result = self.predecir_dl(registro, modelo=modelo)
        elif mode == "both":
            result = self.predecir_ambos(registro, modelo=modelo)
        else:
            result = self.predecir_ml(registro)
        if save:
            self._guardar_prediccion(db, validacion, result)
        return self._a_respuesta(validacion.id_atencion, validacion.id, result)

    def inferir_por_solicitud(
        self,
        db: Session,
        *,
        id_validacion: int | None = None,
        id_detalle: str | None = None,
        id_atencion: str | None = None,
        mode: str = "ml",
        modelo: str | None = None,
    ) -> RespuestaInferencia:
        if id_atencion and not id_validacion and not id_detalle:
            validaciones = obtener_validaciones_por_atencion(db, id_atencion)
            if not validaciones:
                raise ValueError(f"No se encontraron validaciones para atención {id_atencion}")
            all_alertas: list[RespuestaAlerta] = []
            for v in validaciones:
                resp = self.inferir_validacion(db, v, mode=mode, save=True, modelo=modelo)
                all_alertas.extend(resp.alertas)
            resultado = "CON_INCONSISTENCIAS" if all_alertas else "SIN_INCONSISTENCIAS"
            return RespuestaInferencia(
                id_atencion=id_atencion,
                resultado=resultado,
                resumen=f"Se analizaron {len(validaciones)} registro(s). {len(all_alertas)} alerta(s).",
                alertas=all_alertas,
            )

        validacion = resolver_validacion(db, id_validacion, id_detalle)
        if not validacion:
            raise ValueError("Validación no encontrada")
        return self.inferir_validacion(db, validacion, mode=mode, save=True, modelo=modelo)


servicio_modelos = ServicioModelos()
