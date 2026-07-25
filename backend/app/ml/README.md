# ML / DL

El backend no entrena modelos. Solo define el **contrato** y llama adapters.

| Archivo | Quién lo toca |
|---------|---------------|
| `port.py` | Contrato `PuertoModeloAuditor` (no cambiar sin avisar) |
| `service.py` | Orquestación + guardado de predicciones |
| `adapters/dummy_ml.py` | MLE → reemplazar por modelo real |
| `adapters/dummy_dl.py` | DLE → reemplazar por modelo real |

## Pasos para el MLE

1. Implementar `predecir(registro: dict) -> dict` como en el dummy.
2. Registrar la clase en `service.py`.
3. No tocar `app/api/v1/inferencia.py`.

## Formato de respuesta de `predecir`

```python
{
    "resultado": "CON_INCONSISTENCIAS" | "SIN_INCONSISTENCIAS",
    "resumen": "texto corto para la UI",
    "alertas": [...],
    "modelo_usado": "nombre-version",
}
```
