from __future__ import annotations

import json

from sqlalchemy.orm import Session

from app.ml.adapters.dummy_dl import ModeloDlDummy
from app.ml.adapters.dummy_ml import ModeloMlDummy
from app.models.prediccion import Prediccion
from app.models.validacion import Validacion
from app.schemas.inferencia import RespuestaAlerta, RespuestaInferencia, RespuestaEstadoInferencia, InfoModelo, RespuestaListaModelos
from app.services.rules import validacion_a_dict
from app.services.validaciones import obtener_validaciones_por_atencion, resolver_validacion


class ServicioModelos:
    def __init__(self) -> None:
        self._ml = ModeloMlDummy()
        self._dl = ModeloDlDummy()

    def predecir_ml(self, registro: dict) -> dict:
        return self._ml.predecir(registro)

    def predecir_dl(self, registro: dict) -> dict:
        return self._dl.predecir(registro)

    def predecir_ambos(self, registro: dict) -> dict:
        ml_result = self._ml.predecir(registro)
        dl_result = self._dl.predecir(registro)
        alertas = ml_result["alertas"] + dl_result["alertas"]
        resultado = "CON_INCONSISTENCIAS" if alertas else "SIN_INCONSISTENCIAS"
        return {
            "resultado": resultado,
            "resumen": f"ML+DL: {len(alertas)} alerta(s) en total",
            "alertas": alertas,
            "modelo_usado": "ml+dl",
        }

    def status(self) -> RespuestaEstadoInferencia:
        return RespuestaEstadoInferencia(
            ml=InfoModelo(
                nombre="ml",
                version="dummy-ml-v0",
                disponible=True,
                descripcion="Modelo tabular dummy. Reemplazar con adapter MlModel.",
            ),
            dl=InfoModelo(
                nombre="dl",
                version="dummy-dl-v0",
                disponible=True,
                descripcion="Modelo DL dummy. Reemplazar con adapter DlModel.",
            ),
        )

    def list_modelos(self) -> RespuestaListaModelos:
        status = self.status()
        return RespuestaListaModelos(modelos=[status.ml, status.dl])

    def _a_respuesta(self, id_atencion: str, id_validacion: int | None, result: dict) -> RespuestaInferencia:
        alertas = [RespuestaAlerta(**a) for a in result.get("alertas", [])]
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
    ) -> RespuestaInferencia:
        registro = validacion_a_dict(validacion)
        if mode == "dl":
            result = self.predecir_dl(registro)
        elif mode == "both":
            result = self.predecir_ambos(registro)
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
    ) -> RespuestaInferencia:
        if id_atencion and not id_validacion and not id_detalle:
            validaciones = obtener_validaciones_por_atencion(db, id_atencion)
            if not validaciones:
                raise ValueError(f"No se encontraron validaciones para atención {id_atencion}")
            all_alertas: list[RespuestaAlerta] = []
            for v in validaciones:
                resp = self.inferir_validacion(db, v, mode=mode, save=True)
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
        return self.inferir_validacion(db, validacion, mode=mode, save=True)


servicio_modelos = ServicioModelos()
