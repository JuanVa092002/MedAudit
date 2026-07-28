from pathlib import Path
import re
import unicodedata

import pandas as pd


# ============================================================
# CONFIGURACIÓN DE RUTAS
# ============================================================
RUTA_DATOS_UNIFICADOS = Path(
    "datos/datos_unificados/datos_unificados.csv"
)

RUTA_SALIDA = Path(
    "datos/datos_unificados/datos_unificados_validaciones.csv"
)



# ============================================================
# COLUMNAS REQUERIDAS
# ============================================================
COLUMNAS_UNIFICADO = [
    "cantidad_realizada",
    "cantidad_facturada",
    "id_prefactura",
    "id_detalle",
]


COLUMNAS_VALIDACION = [
    "CANTIDAD_DISCORDANTE",
    "NO_FACTURADO",
    "SIN_SOPORTE_CLINICO",
    "VALIDADO",
]


# ============================================================
# FUNCIONES DE LIMPIEZA Y LECTURA
# ============================================================
def limpiar_nombre_columna(valor: object) -> str:
    """
    Limpia el nombre de una columna sin cambiar su significado.
    """
    return (
        str(valor)
        .replace("\ufeff", "")
        .replace("\u00a0", " ")
        .replace("\u200b", "")
        .strip()
    )


def limpiar_encabezados(df: pd.DataFrame) -> pd.DataFrame:
    """
    Elimina BOM, espacios y caracteres invisibles de los encabezados.
    """
    df = df.copy()
    df.columns = [
        limpiar_nombre_columna(columna)
        for columna in df.columns
    ]
    return df


def cargar_csv(
    ruta: Path,
    columnas_esperadas: list[str],
) -> pd.DataFrame:
    """
    Carga un CSV como texto y prueba varias codificaciones y separadores.

    Una lectura solo se acepta cuando contiene todas las columnas esperadas.
    No se eliminan ni se omiten filas con errores.
    """
    if not ruta.exists():
        raise FileNotFoundError(
            f"No se encontró el archivo: {ruta.resolve()}"
        )

    codificaciones = (
        "utf-8-sig",
        "utf-8",
        "cp1252",
        "latin1",
    )

    # Se prueban primero los separadores explícitos para evitar que una
    # detección automática incorrecta acepte una estructura equivocada.
    separadores = (
        ",",
        ";",
        "\t",
        "|",
        None,
    )

    errores = []

    for codificacion in codificaciones:
        for separador in separadores:
            try:
                df = pd.read_csv(
                    ruta,
                    dtype=str,
                    encoding=codificacion,
                    sep=separador,
                    engine="python",
                    keep_default_na=True,
                    on_bad_lines="error",
                )

                df = limpiar_encabezados(df)

                faltantes = [
                    columna
                    for columna in columnas_esperadas
                    if columna not in df.columns
                ]

                if faltantes:
                    errores.append(
                        f"encoding={codificacion}, "
                        f"sep={repr(separador)}: "
                        f"faltan columnas {faltantes}"
                    )
                    continue

                separador_mostrado = (
                    "automático"
                    if separador is None
                    else repr(separador)
                )

                print(
                    f"Archivo leído correctamente: {ruta} "
                    f"(codificación: {codificacion}, "
                    f"separador: {separador_mostrado})"
                )

                return df

            except (
                UnicodeDecodeError,
                pd.errors.ParserError,
                ValueError,
            ) as error:
                errores.append(
                    f"encoding={codificacion}, "
                    f"sep={repr(separador)}: {error}"
                )

    detalle = "\n - ".join(errores[-12:])

    raise ValueError(
        f"No fue posible leer correctamente el archivo {ruta}.\n"
        "Se probaron distintas codificaciones y separadores, "
        "pero ninguna lectura produjo las columnas esperadas.\n"
        f"Últimos intentos:\n - {detalle}"
    )


def limpiar_texto(serie: pd.Series) -> pd.Series:
    """
    Limpia texto y convierte valores nulos en cadena vacía.
    """
    return (
        serie.astype("string")
        .fillna("")
        .str.replace("\ufeff", "", regex=False)
        .str.replace("\u00a0", " ", regex=False)
        .str.replace("\u200b", "", regex=False)
        .str.strip()
    )


def normalizar_texto(valor: object) -> str:
    """
    Normaliza una descripción para comparación:

    - elimina tildes;
    - convierte a mayúsculas;
    - reduce espacios repetidos;
    - limpia espacios al inicio y al final.
    """
    if pd.isna(valor):
        return ""

    texto = (
        str(valor)
        .replace("\ufeff", "")
        .replace("\u00a0", " ")
        .replace("\u200b", "")
        .strip()
        .upper()
    )

    texto = "".join(
        caracter
        for caracter in unicodedata.normalize("NFKD", texto)
        if not unicodedata.combining(caracter)
    )

    return re.sub(r"\s+", " ", texto).strip()


def convertir_numero_sin_forzar_cero(
    serie: pd.Series,
) -> pd.Series:
    """
    Convierte valores válidos a número.

    Los vacíos o valores no numéricos permanecen como NaN para evitar
    tratarlos erróneamente como cero.
    """
    texto = limpiar_texto(serie)
    texto = texto.str.replace(",", ".", regex=False)

    return pd.to_numeric(
        texto.replace("", pd.NA),
        errors="coerce",
    )


def validar_columnas(
    df: pd.DataFrame,
    requeridas: list[str],
    nombre_archivo: str,
) -> None:
    """
    Verifica que existan todas las columnas requeridas.
    """
    faltantes = [
        columna
        for columna in requeridas
        if columna not in df.columns
    ]

    if faltantes:
        raise ValueError(
            f"En {nombre_archivo} faltan las columnas: {faltantes}"
        )


# ============================================================
# VALIDACIONES
# ============================================================
def validar_cantidad_discordante(
    datos: pd.DataFrame,
) -> pd.Series:
    """
    Regla 2 — CANTIDAD_DISCORDANTE

    1 cuando cantidad_realizada es diferente de cantidad_facturada.
    0 cuando son iguales.

    Si ambos valores son numéricos, se comparan numéricamente.
    Si alguno no es numérico, se comparan como texto limpio para no
    convertir silenciosamente valores inválidos en cero.
    """
    realizada_texto = limpiar_texto(
        datos["cantidad_realizada"]
    )
    facturada_texto = limpiar_texto(
        datos["cantidad_facturada"]
    )

    realizada_numero = convertir_numero_sin_forzar_cero(
        datos["cantidad_realizada"]
    )
    facturada_numero = convertir_numero_sin_forzar_cero(
        datos["cantidad_facturada"]
    )

    ambas_numericas = (
        realizada_numero.notna()
        & facturada_numero.notna()
    )

    iguales = pd.Series(
        False,
        index=datos.index,
        dtype=bool,
    )

    iguales.loc[ambas_numericas] = (
        realizada_numero.loc[ambas_numericas]
        == facturada_numero.loc[ambas_numericas]
    )

    iguales.loc[~ambas_numericas] = (
        realizada_texto.loc[~ambas_numericas]
        == facturada_texto.loc[~ambas_numericas]
    )

    return (~iguales).astype("int8")


def validar_no_facturado(
    datos: pd.DataFrame,
) -> pd.Series:
    """
    Regla 4 — NO_FACTURADO

    1 cuando id_prefactura está vacío.
    0 cuando id_prefactura contiene algún valor.
    """
    return (
        limpiar_texto(datos["id_prefactura"])
        .eq("")
        .astype("int8")
    )


def validar_sin_soporte_clinico(
    datos: pd.DataFrame,
) -> pd.Series:
    """
    Regla 5 — SIN_SOPORTE_CLINICO

    1 cuando id_detalle está vacío.
    0 cuando id_detalle contiene algún valor.
    """
    return (
        limpiar_texto(datos["id_detalle"])
        .eq("")
        .astype("int8")
    )


def construir_validaciones(
    datos: pd.DataFrame,
) -> pd.DataFrame:
    """
    Conserva exactamente una fila por registro original y agrega una
    columna binaria por validación.

    Las validaciones de error se evalúan de forma independiente.
    VALIDADO es 1 únicamente cuando CANTIDAD_DISCORDANTE,
    NO_FACTURADO y SIN_SOPORTE_CLINICO son 0.
    """
    datos = limpiar_encabezados(datos).copy()

    validar_columnas(
        datos,
        COLUMNAS_UNIFICADO,
        "datos_unificados.csv",
    )

    filas_entrada = len(datos)

    # Limpia los valores originales sin eliminar columnas.
    for columna in datos.columns:
        datos[columna] = limpiar_texto(datos[columna])

    datos["_fila_origen"] = range(1, filas_entrada + 1)

    datos["CANTIDAD_DISCORDANTE"] = (
        validar_cantidad_discordante(datos)
    )

    datos["NO_FACTURADO"] = validar_no_facturado(datos)

    datos["SIN_SOPORTE_CLINICO"] = (
        validar_sin_soporte_clinico(datos)
    )

    columnas_error = [
        "CANTIDAD_DISCORDANTE",
            "NO_FACTURADO",
        "SIN_SOPORTE_CLINICO",
    ]

    # Regla 6 — VALIDADO:
    # 1 solo cuando ninguna validación anterior está activa.
    datos["VALIDADO"] = (
        datos[columnas_error]
        .sum(axis=1)
        .eq(0)
        .astype("int8")
    )

    # Garantía: el proceso no puede abrir ni duplicar filas.
    if len(datos) != filas_entrada:
        raise ValueError(
            "La cantidad de filas cambió durante las validaciones. "
            f"Entrada: {filas_entrada:,}; resultado: {len(datos):,}."
        )

    columnas_inicio = [
        "_fila_origen",
        *COLUMNAS_VALIDACION,
    ]

    columnas_ordenadas = columnas_inicio + [
        columna
        for columna in datos.columns
        if columna not in columnas_inicio
    ]

    return datos[columnas_ordenadas]


# ============================================================
# PROCESO PRINCIPAL
# ============================================================
def ejecutar_validaciones() -> pd.DataFrame:
    """
    Lee los archivos, aplica las reglas y genera el CSV final.
    """
    RUTA_SALIDA.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    datos_unificados = cargar_csv(
        RUTA_DATOS_UNIFICADOS,
        COLUMNAS_UNIFICADO,
    )

    resultado = construir_validaciones(
        datos_unificados,
    )

    resultado.to_csv(
        RUTA_SALIDA,
        index=False,
        encoding="utf-8-sig",
    )

    resumen = {
        columna: int(resultado[columna].sum())
        for columna in COLUMNAS_VALIDACION
    }

    columnas_error = [
        "CANTIDAD_DISCORDANTE",
            "NO_FACTURADO",
        "SIN_SOPORTE_CLINICO",
    ]

    filas_multiples = int(
        resultado[columnas_error]
        .sum(axis=1)
        .gt(1)
        .sum()
    )

    print("\nProceso de validación finalizado correctamente.")
    print(f"Filas de entrada: {len(datos_unificados):,}")
    print(f"Filas de salida: {len(resultado):,}")
    print(
        "Filas con más de una validación activa: "
        f"{filas_multiples:,}"
    )
    print(f"Resumen de validaciones: {resumen}")
    print(f"Archivo generado en: {RUTA_SALIDA}")

    return resultado


if __name__ == "__main__":
    ejecutar_validaciones()
