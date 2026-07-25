from app.services.rules import construir_alertas_desde_registro


class ModeloMlDummy:
    """Modelo tabular de prueba. El ingeniero ML reemplaza esta clase."""

    def predecir(self, registro: dict) -> dict:
        alertas = construir_alertas_desde_registro(registro, modelo_usado="dummy-ml-v0")
        resultado = "CON_INCONSISTENCIAS" if alertas else "SIN_INCONSISTENCIAS"
        resumen = (
            f"Se encontraron {len(alertas)} problema(s)"
            if alertas
            else "No se detectaron inconsistencias"
        )
        return {
            "resultado": resultado,
            "resumen": resumen,
            "alertas": alertas,
            "modelo_usado": "dummy-ml-v0",
        }
