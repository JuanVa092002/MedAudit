from __future__ import annotations

import json

from sqlalchemy.orm import Session

from app.ml.adapters.dummy_ml import ModeloMlDummy
from app.ml.codificacion.servicio import ServicioCodificacion
from app.ml.knowledge import evaluar_relacion
from app.ml.registry import construir_registry, listar_disponibles, obtener_modelo
from app.ml.zeroshot_classifier import ZeroShotSemanticClassifier, get_classifier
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


_SEPARADOR_SEGMENTO = " | "


def _componer_auditoria_multilabel(
    *,
    cantidad_discordante: bool,
    no_facturado: bool,
    sin_soporte_clinico: bool,
    diagnostico_no_relacionado: bool,
    codigo_no_coincide: bool,
    cantidad_realizada: int,
    cantidad_facturada: int,
    cups_hc: str,
    cups_facturado: str,
    diagnostico: str,
    cie10: str,
    codigo_esperado_dl: str | None = None,
) -> tuple[str, str]:
    """Compone justificacion y accion recomendada a partir de las 5 inconsistencias.

    Las 5 inconsistencias son: CANTIDAD_DISCORDANTE, NO_FACTURADO,
    SIN_SOPORTE_CLINICO, DIAGNOSTICO_NO_RELACIONADO y CODIGO_NO_COINCIDE.
    Solo si las 5 estan en 0 se devuelve el texto de validacion consistente
    ("Proceda con la radicacion sin observaciones").
    """
    segmentos: list[str] = []
    acciones: list[str] = []

    if cantidad_discordante:
        segmentos.append(
            f"ALERTA: Cantidad realizada ({cantidad_realizada}) difiere de la "
            f"facturada ({cantidad_facturada})."
        )
        acciones.append("Verifique y concilie la cantidad antes de radicar.")

    if no_facturado:
        segmentos.append(
            "ALERTA: El procedimiento de la historia clinica no aparece en la "
            "prefactura."
        )
        acciones.append(
            "Genere la prefactura correspondiente o retire el detalle si no aplica."
        )

    if sin_soporte_clinico:
        segmentos.append(
            "ALERTA: La prefactura no tiene soporte clinico asociado en la "
            "historia clinica."
        )
        acciones.append("Adjunte el soporte clinico o retire el cobro.")

    if diagnostico_no_relacionado:
        segmentos.append(
            f"ALERTA: No existe relacion clinica esperada entre el codigo CUPS "
            f"({cups_facturado}) y el diagnostico '{diagnostico}' (CIE-10 {cie10})."
        )
        acciones.append(
            "Un auditor medico debe revisar manualmente la justificacion clinica "
            "antes de radicar."
        )

    if codigo_no_coincide:
        if codigo_esperado_dl:
            segmentos.append(
                f"ALERTA CRITICA: El codigo CUPS facturado '{cups_facturado}' no "
                f"coincide con el esperado segun la descripcion clinica "
                f"('{codigo_esperado_dl}', verificado por TextCNN)."
            )
        else:
            segmentos.append(
                f"ALERTA CRITICA: El codigo CUPS facturado '{cups_facturado}' no "
                f"coincide con el registrado en la Historia Clinica '{cups_hc}'."
            )
        acciones.append(
            "Verifique el codigo CUPS en la prefactura y corrija antes de radicar."
        )

    if not segmentos:
        return (
            "VALIDACION: Coincidencia estructural y semantica verificada.",
            "Proceda con la radicacion sin observaciones.",
        )
    return _SEPARADOR_SEGMENTO.join(segmentos), _SEPARADOR_SEGMENTO.join(acciones)


class ServicioModelos:
    def __init__(self) -> None:
        self._ml = ModeloMlDummy()
        self._registry = construir_registry()
        self._codificacion: ServicioCodificacion | None = None

    @property
    def codificacion(self) -> ServicioCodificacion:
        """Verificador TextCNN de CODIGO_NO_COINCIDE (carga perezosa y cacheada)."""
        if self._codificacion is None:
            self._codificacion = ServicioCodificacion(tarea="codigo_cups")
        return self._codificacion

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
            cie10=request.cie10,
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

    def enriquecer_registros_con_ia(self, registros: list[dict]) -> list[dict]:
        """Enriquece cada fila con etiquetas IA en formato multi-label.

        Por cada registro añade:
          - DIAGNOSTICO_NO_RELACIONADO (0/1, MAYUSCULAS, label binario)
          - CODIGO_NO_COINCIDE        (0/1, MAYUSCULAS, label binario)
          - justificacion             (minusculas, texto descriptivo)
          - accion_recomendada        (minusculas, texto descriptivo)

        CODIGO_NO_COINCIDE combina dos capas:
          1. Regla exacta (determinística): CUPS HC != CUPS facturado.
          2. Verificación DL (TextCNN de codificación, predict-and-compare): si la
             regla exacta no dispara, el modelo re-deriva el código CUPS esperado
             desde el texto clínico (``descripcion``) y lo compara con el facturado.
             Esto detecta facturación con código inconsistente aunque HC y prefactura
             traigan el mismo código. Si los artefactos no están entrenados, la capa
             DL se degrada silenciosamente y queda solo la regla exacta.

        La justificacion y la accion consideran las 5 inconsistencias
        binarias (CANTIDAD_DISCORDANTE, NO_FACTURADO, SIN_SOPORTE_CLINICO,
        DIAGNOSTICO_NO_RELACIONADO, CODIGO_NO_COINCIDE). Solo si las 5
        estan en 0 se devuelve el texto "Proceda con la radicacion sin
        observaciones". El orden final de las columnas en el CSV lo
        define el endpoint de export (``ORDEN_COLUMNAS_EXPORT``).
        """
        norm = ZeroShotSemanticClassifier._normalizar_cups
        estados: list[dict] = []
        pendientes_dl: list[tuple[int, str, str]] = []

        for idx, registro in enumerate(registros):
            cups_hc = registro.get("codigo_cups")
            cups_facturado = registro.get("codigo_cups_facturado")
            diagnostico = (registro.get("descripcion_diagnostico_atencion") or "").strip()
            procedimiento = (
                registro.get("descripcion_servicio_facturado")
                or registro.get("descripcion")
                or ""
            ).strip()
            cie10 = registro.get("diagnostico_principal_cie10_atencion")

            a, b = norm(cups_hc), norm(cups_facturado)
            cod_no_co = bool(a) and bool(b) and a != b

            cant_disc = bool(registro.get("CANTIDAD_DISCORDANTE"))
            no_fact = bool(registro.get("NO_FACTURADO"))
            sin_sop = bool(registro.get("SIN_SOPORTE_CLINICO"))

            if diagnostico and procedimiento:
                kb = evaluar_relacion(
                    diagnostico,
                    procedimiento,
                    cie10=cie10,
                    cups=cups_hc or cups_facturado,
                )
                diag_no_rel = kb.estado == "NO_RELACIONADO"
            else:
                diag_no_rel = False

            texto_clinico = (registro.get("descripcion") or "").strip()
            if not cod_no_co and texto_clinico and b:
                pendientes_dl.append((idx, texto_clinico, b))

            estados.append(
                {
                    "cant_disc": cant_disc,
                    "no_fact": no_fact,
                    "sin_sop": sin_sop,
                    "diag_no_rel": diag_no_rel,
                    "cod_no_co": cod_no_co,
                    "codigo_esperado_dl": None,
                    "cantidad_realizada": int(registro.get("cantidad_realizada") or 0),
                    "cantidad_facturada": int(registro.get("cantidad_facturada") or 0),
                    "cups_hc": str(cups_hc or ""),
                    "cups_facturado": str(cups_facturado or ""),
                    "diagnostico": diagnostico,
                    "cie10": str(cie10 or ""),
                }
            )

        if pendientes_dl:
            try:
                resultados = self.codificacion.verificar_codigos(
                    [(texto, codigo) for _, texto, codigo in pendientes_dl]
                )
            except FileNotFoundError:
                resultados = []
            for (idx, _, _), resultado in zip(pendientes_dl, resultados):
                if not resultado["coincide"]:
                    estados[idx]["cod_no_co"] = True
                    estados[idx]["codigo_esperado_dl"] = resultado["codigo_esperado"]

        for registro, estado in zip(registros, estados):
            justificacion, accion = _componer_auditoria_multilabel(
                cantidad_discordante=estado["cant_disc"],
                no_facturado=estado["no_fact"],
                sin_soporte_clinico=estado["sin_sop"],
                diagnostico_no_relacionado=estado["diag_no_rel"],
                codigo_no_coincide=estado["cod_no_co"],
                cantidad_realizada=estado["cantidad_realizada"],
                cantidad_facturada=estado["cantidad_facturada"],
                cups_hc=estado["cups_hc"],
                cups_facturado=estado["cups_facturado"],
                diagnostico=estado["diagnostico"],
                cie10=estado["cie10"],
                codigo_esperado_dl=estado["codigo_esperado_dl"],
            )

            registro["DIAGNOSTICO_NO_RELACIONADO"] = int(estado["diag_no_rel"])
            registro["CODIGO_NO_COINCIDE"] = int(estado["cod_no_co"])
            registro["justificacion"] = justificacion
            registro["accion_recomendada"] = accion
            registro["VALIDADO"] = int(
                not (
                    estado["cant_disc"]
                    or estado["no_fact"]
                    or estado["sin_sop"]
                    or estado["diag_no_rel"]
                    or estado["cod_no_co"]
                )
            )
        return registros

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
