from typing import Protocol


class PuertoModeloAuditor(Protocol):
    """Contrato que debe implementar cualquier modelo ML/DL."""

    def predecir(self, registro: dict) -> dict:
        """
        Devuelve un dict con:
        - resultado
        - resumen
        - alertas
        - modelo_usado
        """
        ...


class PuertoModeloDl(Protocol):
    """Contrato para adapters Deep Learning registrados."""

    @property
    def nombre(self) -> str: ...

    @property
    def version(self) -> str: ...

    @property
    def disponible(self) -> bool: ...

    @property
    def descripcion(self) -> str: ...

    def predecir(self, registro: dict) -> dict: ...

    def score_inconsistencia(self, registro: dict, prediccion: dict | None = None) -> float: ...
