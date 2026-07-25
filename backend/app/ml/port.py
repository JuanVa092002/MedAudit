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
