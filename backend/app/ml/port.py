from typing import Protocol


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
