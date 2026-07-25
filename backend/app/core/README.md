# Core

Infraestructura compartida (sin reglas de negocio).

| Archivo | Funciones principales |
|---------|----------------------|
| `database.py` | `motor`, `SesionLocal`, `obtener_sesion_bd`, `inicializar_bd` |

`obtener_sesion_bd` se usa como dependencia FastAPI (`Depends`) en los endpoints.
