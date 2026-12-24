"""Lee los archivos como los entrega cada clínica y los deja en formato canónico.

Acepta CSV (UTF-8 o Windows, separado por coma, punto y coma, tabulador o barra)
y Excel. Los nombres de columna se comparan sin tildes ni mayúsculas, y cada
clínica puede traducir los suyos con sus ajustes. Un valor que no se entiende
rechaza el archivo: nunca se convierte en cero en silencio.

Ajustes de una clínica (todo opcional)::

    {"columnas": {"historia_clinica": {"id_atencion": "NUM_ADMISION"}},
     "valores": {"sexo": {"1": "M", "2": "F"}},
     "equivalencias": {"902210": ["cuadro hemático"]}}
"""

from __future__ import annotations

import csv
import io
import re
import unicodedata
from functools import lru_cache

import pandas as pd

from app.ml.retrieval_cups.catalogo import cargar_catalogo
from app.services.archivos import security_config, validar_nombre_y_tamano

# Columnas que el cruce necesita de verdad. El resto se completa vacío.
OBLIGATORIAS: dict[str, tuple[str, ...]] = {
    "pacientes": ("id_paciente", "sexo"),
    "atenciones": (
        "id_atencion", "id_paciente", "diagnostico_principal_cie10", "descripcion_diagnostico",
    ),
    "historia_clinica": (
        "id_atencion", "codigo_cups", "descripcion", "cantidad_realizada", "soporte_clinico",
    ),
    "prefactura": (
        "id_atencion", "codigo_cups_facturado", "descripcion_servicio_facturado",
        "cantidad_facturada", "valor_unitario",
    ),
    "unificado": (
        "id_atencion", "id_detalle", "id_prefactura", "codigo_cups", "codigo_cups_facturado",
        "cantidad_realizada", "cantidad_facturada",
    ),
}
# Identificador que no puede venir vacío en ninguna fila.
_LLAVE = {"pacientes": "id_paciente"}

_CANTIDADES = ("cantidad_realizada", "cantidad_facturada")
_DINERO = ("valor_unitario", "valor_total")
_CODIGOS = ("codigo_cups", "codigo_cups_facturado")
_SEXOS = ("sexo", "sexo_paciente")

_SI = {"si", "s", "1", "true", "verdadero", "x", "yes"}
_NO = {"no", "n", "0", "false", "falso"}
_SEXO = {"m": "M", "masculino": "M", "hombre": "M", "f": "F", "femenino": "F", "mujer": "F"}
_MILES_PUNTO = re.compile(r"^-?[1-9]\d{0,2}(\.\d{3})+$")
_MILES_COMA = re.compile(r"^-?[1-9]\d{0,2}(,\d{3})+$")
_EJEMPLOS = 3


def normalizar_nombre(texto: str) -> str:
    """``Número de Atención`` → ``numero_de_atencion``."""
    plano = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "_", plano.lower()).strip("_")


def _decodificar(contenido: bytes) -> str:
    if b"\x00" in contenido[:4096]:
        raise ValueError("El archivo no es un CSV de texto.")
    try:
        return contenido.decode("utf-8-sig")
    except UnicodeDecodeError:
        # Excel en Windows guarda así los CSV en español.
        return contenido.decode("cp1252", errors="strict")


def leer_tabla(nombre: str, contenido: bytes) -> pd.DataFrame:
    """Devuelve la tabla con todas las celdas como texto."""
    try:
        if nombre.lower().endswith(".xlsx"):
            tabla = pd.read_excel(io.BytesIO(contenido), dtype=str, engine="openpyxl")
        else:
            texto = _decodificar(contenido)
            cabecera = texto.lstrip().split("\n", 1)[0]
            separador = max(",;\t|", key=cabecera.count)
            tabla = pd.read_csv(
                io.StringIO(texto), sep=separador, dtype=str, keep_default_na=False,
                skip_blank_lines=True,
            )
    except ValueError:
        raise
    except (UnicodeDecodeError, csv.Error) as exc:
        raise ValueError("La codificación del archivo no se reconoce.") from exc
    except Exception as exc:
        raise ValueError("No se pudo leer el archivo. ¿Está dañado o protegido?") from exc

    if len(tabla) > security_config.MAX_ROWS:
        raise ValueError(f"Supera el máximo de {security_config.MAX_ROWS:,} filas.")
    if len(tabla.columns) > security_config.MAX_COLUMNS:
        raise ValueError(f"Supera el máximo de {security_config.MAX_COLUMNS} columnas.")
    tabla = tabla.fillna("")
    for columna in tabla.columns:
        tabla[columna] = tabla[columna].astype(str).str.strip()
    # Excel deja filas vacías al final de la hoja.
    return tabla[(tabla != "").any(axis=1)].reset_index(drop=True)


def _numero(texto: str, *, miles_por_defecto: bool) -> float | None:
    """``$ 1.234.567,50``, ``1,234,567.50`` y ``1234567.5`` → 1234567.5."""
    limpio = re.sub(r"[\s$]|cop", "", texto.lower())
    punto, coma = limpio.rfind("."), limpio.rfind(",")
    if punto >= 0 and coma >= 0:
        miles, decimal = (".", ",") if coma > punto else (",", ".")
        limpio = limpio.replace(miles, "").replace(decimal, ".")
    elif coma >= 0:
        es_miles = _MILES_COMA.match(limpio) and (limpio.count(",") > 1 or miles_por_defecto)
        limpio = limpio.replace(",", "" if es_miles else ".")
    elif punto >= 0:
        if _MILES_PUNTO.match(limpio) and (limpio.count(".") > 1 or miles_por_defecto):
            limpio = limpio.replace(".", "")
    try:
        numero = float(limpio)
    except ValueError:
        return None
    return numero if abs(numero) < 1e13 else None


def _texto_numero(numero: float) -> str:
    return str(int(numero)) if numero == int(numero) else str(numero)


def _fallos(columna: str, malos: list[tuple[int, str]]) -> str:
    ejemplos = ", ".join(f"fila {fila}: «{valor[:20]}»" for fila, valor in malos[:_EJEMPLOS])
    extra = f" y {len(malos) - _EJEMPLOS} más" if len(malos) > _EJEMPLOS else ""
    return f"{columna} tiene valores que no se entienden ({ejemplos}{extra})."


def _convertir(tabla: pd.DataFrame, columna: str, funcion, errores: list[str]) -> None:
    """Aplica ``funcion`` a cada celda no vacía; ``None`` = valor no válido."""
    malos: list[tuple[int, str]] = []
    nuevos: list[str] = []
    for fila, valor in enumerate(tabla[columna], start=2):  # la fila 1 son los títulos
        convertido = funcion(valor) if valor else ""
        if convertido is None:
            malos.append((fila, valor))
            convertido = ""
        nuevos.append(convertido)
    tabla[columna] = nuevos
    if malos:
        errores.append(_fallos(columna, malos))


@lru_cache(maxsize=1)
def _catalogo():
    return cargar_catalogo()


def _codigo(valor: str) -> str:
    codigo = valor.removesuffix(".0").upper()
    # Excel quita los ceros a la izquierda de los códigos CUPS.
    if codigo.isdigit() and len(codigo) < 6:
        catalogo = _catalogo()
        if catalogo.obtener(codigo) is None and catalogo.obtener(codigo.zfill(6)) is not None:
            return codigo.zfill(6)
    return codigo


def _conversor_sexo(valores: pd.Series, propios: dict[str, str]):
    mapa = dict(_SEXO)
    presentes = {normalizar_nombre(v) for v in valores if v}
    if "h" in presentes:  # convención Hombre / Mujer: aquí «M» es mujer
        mapa.update({"h": "M", "m": "F"})
    mapa.update({normalizar_nombre(k): v for k, v in propios.items()})
    # Otros valores (indeterminado, sin dato) no se evalúan.
    return lambda v: mapa.get(normalizar_nombre(v), "")


def normalizar_tabla(tabla: pd.DataFrame, tipo: str, ajustes: dict | None = None) -> pd.DataFrame:
    """Renombra columnas y normaliza valores. Lanza ``ValueError`` explicando qué falla."""
    ajustes = ajustes or {}
    propios = {
        normalizar_nombre(origen): canonica
        for canonica, origen in (ajustes.get("columnas", {}).get(tipo) or {}).items()
    }
    originales = [str(c) for c in tabla.columns]
    nombres = [propios.get(normalizar_nombre(c), normalizar_nombre(c)) for c in originales]
    repetidas = sorted({n for n in nombres if nombres.count(n) > 1})
    if repetidas:
        raise ValueError(f"Hay columnas repetidas: {', '.join(repetidas)}.")
    tabla = tabla.copy()
    tabla.columns = nombres

    faltan = [c for c in OBLIGATORIAS[tipo] if c not in tabla.columns]
    if faltan:
        raise ValueError(
            f"Faltan columnas obligatorias: {', '.join(faltan)}. "
            f"El archivo trae: {', '.join(originales[:30])}."
        )
    if tabla.empty:
        raise ValueError("El archivo no tiene filas de datos.")

    errores: list[str] = []
    llave = _LLAVE.get(tipo, "id_atencion")
    vacias = [i + 2 for i, v in enumerate(tabla[llave]) if not v]
    if vacias:
        filas = ", ".join(map(str, vacias[:_EJEMPLOS]))
        errores.append(f"{llave} está vacío en {len(vacias)} fila(s) (p. ej. {filas}).")

    valores = ajustes.get("valores", {})
    for columna in tabla.columns:
        if propio := valores.get(columna):
            if columna not in _SEXOS:
                tabla[columna] = tabla[columna].map(lambda v, m=propio: m.get(v, v))
        if columna in _CANTIDADES or columna in _DINERO:
            miles = columna in _DINERO

            def numero(v, miles=miles):
                n = _numero(v, miles_por_defecto=miles)
                return None if n is None else _texto_numero(n)

            _convertir(tabla, columna, numero, errores)
        elif columna in _CODIGOS:
            _convertir(tabla, columna, _codigo, errores)
        elif columna == "soporte_clinico":
            def si_no(v):
                plano = normalizar_nombre(v)
                return "SI" if plano in _SI else "NO" if plano in _NO else None

            _convertir(tabla, columna, si_no, errores)
            if not any(tabla[columna]):
                errores.append("soporte_clinico viene vacío: todo saldría sin soporte.")
        elif columna in _SEXOS:
            propio_sexo = valores.get("sexo", {})
            _convertir(tabla, columna, _conversor_sexo(tabla[columna], propio_sexo), errores)

    if errores:
        raise ValueError(" ".join(errores))
    return tabla


def _completar(tabla: pd.DataFrame, tipo: str, columnas: list[str]) -> pd.DataFrame:
    """Añade las columnas opcionales y los identificadores de línea que falten."""
    prefijo = {"historia_clinica": ("id_detalle", "L"), "prefactura": ("id_prefactura", "F")}
    propias = [prefijo[tipo][0]] if tipo in prefijo else []
    propias += ["valor_total"] if tipo == "prefactura" else []
    for columna in [*columnas, *propias]:
        if columna not in tabla.columns:
            tabla[columna] = ""
    if tipo in prefijo:
        columna, letra = prefijo[tipo]
        tabla[columna] = [v or f"{letra}{i:07d}" for i, v in enumerate(tabla[columna], start=1)]
    if tipo == "prefactura":
        tabla["valor_total"] = [
            total or _texto_numero(float(unitario or 0) * float(cantidad or 0))
            for total, unitario, cantidad in zip(
                tabla["valor_total"], tabla["valor_unitario"], tabla["cantidad_facturada"]
            )
        ]
    return tabla


def preparar_archivo(
    nombre: str | None,
    contenido: bytes,
    tipo: str,
    *,
    columnas: list[str] | None = None,
    ajustes: dict | None = None,
) -> bytes:
    """Valida un archivo y lo devuelve como CSV canónico (UTF-8, coma)."""
    validar_nombre_y_tamano(nombre, contenido)
    try:
        tabla = normalizar_tabla(leer_tabla(nombre, contenido), tipo, ajustes)
    except ValueError as exc:
        raise ValueError(f"{nombre}: {exc}") from exc
    return _completar(tabla, tipo, list(columnas or ())).to_csv(index=False).encode("utf-8")


def verificar_cruce(historia: bytes, prefactura: bytes) -> None:
    """Sin ninguna atención en común, los archivos o las columnas están mal."""
    leer = lambda b: set(pd.read_csv(io.BytesIO(b), dtype=str, usecols=["id_atencion"])["id_atencion"])
    if not leer(historia) & leer(prefactura):
        raise ValueError(
            "Ninguna atención de la prefactura aparece en la historia clínica. "
            "Revisa que los dos archivos sean del mismo periodo."
        )
