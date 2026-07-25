from app.services.rules import construir_alertas_desde_registro


class ModeloDlDummy:
    """Modelo DL de prueba. El ingeniero DL reemplaza esta clase."""

    def predecir(self, registro: dict) -> dict:
        alertas = construir_alertas_desde_registro(registro, modelo_usado="dummy-dl-v0")
        for alerta in alertas:
            alerta["probabilidad"] = min(0.99, alerta.get("probabilidad", 0.85) + 0.05)
        resultado = "CON_INCONSISTENCIAS" if alertas else "SIN_INCONSISTENCIAS"
        resumen = (
            f"Análisis DL: {len(alertas)} alerta(s) detectada(s)"
            if alertas
            else "Análisis DL: sin inconsistencias"
        )
        return {
            "resultado": resultado,
            "resumen": resumen,
            "alertas": alertas,
            "modelo_usado": "dummy-dl-v0",
        }
