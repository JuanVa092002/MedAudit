from pathlib import Path
import pandas as pd


# ============================================================
# CONFIGURACIÓN
# ============================================================
RUTA_ENTRADA = Path("datos/datos_crudos")
RUTA_SALIDA = Path("datos/datos_unificados")
ARCHIVO_SALIDA = RUTA_SALIDA / "datos_unificados.csv"
ARCHIVO_INCONSISTENCIAS = RUTA_SALIDA / "inconsistencias_facturacion.csv"

ARCHIVOS = {
    "pacientes": RUTA_ENTRADA / "01_pacientes.csv",
    "atenciones": RUTA_ENTRADA / "02_atenciones.csv",
    "historia": RUTA_ENTRADA / "03_historia_clinica_detalle.csv",
    "prefactura": RUTA_ENTRADA / "04_prefactura.csv",
}

COLUMNAS_NUMERICAS = {
    "pacientes": ["edad"],
    "atenciones": [],
    "historia": ["cantidad_realizada"],
    "prefactura": [
        "cantidad_facturada",
        "valor_unitario",
        "valor_total",
    ],
}

COLUMNAS_FECHA = {
    "pacientes": [],
    "atenciones": ["fecha_atencion"],
    "historia": ["fecha_registro"],
    "prefactura": ["fecha_facturacion"],
}


# ============================================================
# FUNCIONES DE EXTRACCIÓN Y LIMPIEZA
# ============================================================
def cargar_csv(ruta: Path) -> pd.DataFrame:
    """
    Carga cada CSV inicialmente como texto para evitar que pandas:
    - cambie identificadores;
    - elimine ceros a la izquierda;
    - interprete fechas de manera incorrecta.
    """
    if not ruta.exists():
        raise FileNotFoundError(f"No se encontró el archivo: {ruta}")

    return pd.read_csv(
        ruta,
        dtype=str,
        encoding="utf-8-sig",
        keep_default_na=True,
        low_memory=False,
    )


def limpiar_encabezados(df: pd.DataFrame) -> pd.DataFrame:
    """Elimina espacios y caracteres invisibles de los encabezados."""
    df = df.copy()

    df.columns = (
        df.columns.astype(str)
        .str.replace("\ufeff", "", regex=False)
        .str.replace("\u00a0", " ", regex=False)
        .str.replace("\u200b", "", regex=False)
        .str.strip()
    )

    return df


def limpiar_texto_serie(serie: pd.Series) -> pd.Series:
    """Limpia espacios y caracteres invisibles en los valores de texto."""
    return (
        serie.astype("string")
        .str.replace("\ufeff", "", regex=False)
        .str.replace("\u00a0", " ", regex=False)
        .str.replace("\u200b", "", regex=False)
        .str.strip()
        .fillna("")
    )


def limpiar_fecha_sin_perder_datos(serie: pd.Series) -> pd.Series:
    """
    Normaliza fechas cuando sea posible.

    Si una fecha no puede convertirse, conserva el valor original
    para evitar pérdida de información.
    """
    original = limpiar_texto_serie(serie)

    try:
        fechas = pd.to_datetime(
            original.replace("", pd.NA),
            errors="coerce",
            format="mixed",
            dayfirst=False,
        )
    except TypeError:
        fechas = pd.to_datetime(
            original.replace("", pd.NA),
            errors="coerce",
            infer_datetime_format=True,
            dayfirst=False,
        )

    fechas_formateadas = fechas.dt.strftime("%Y-%m-%d %H:%M:%S")

    return fechas_formateadas.where(
        fechas.notna(),
        original,
    ).fillna("")


def limpiar_dataframe(
    df: pd.DataFrame,
    columnas_numericas: list[str],
    columnas_fecha: list[str],
) -> pd.DataFrame:
    """
    Aplica la limpieza general:
    - encabezados sin espacios ocultos;
    - texto sin espacios iniciales o finales;
    - numéricos convertidos con errores en 0;
    - textos nulos convertidos en vacío;
    - fechas normalizadas sin perder el valor original.
    """
    df = limpiar_encabezados(df)

    for columna in df.columns:
        df[columna] = limpiar_texto_serie(df[columna])

    for columna in columnas_numericas:
        if columna in df.columns:
            df[columna] = pd.to_numeric(
                df[columna].replace("", pd.NA),
                errors="coerce",
            ).fillna(0)

    for columna in columnas_fecha:
        if columna in df.columns:
            df[columna] = limpiar_fecha_sin_perder_datos(
                df[columna]
            )

    return df


def validar_columnas(
    df: pd.DataFrame,
    columnas_requeridas: list[str],
    nombre_archivo: str,
) -> None:
    """Valida que el archivo tenga todas las columnas necesarias."""
    faltantes = [
        columna
        for columna in columnas_requeridas
        if columna not in df.columns
    ]

    if faltantes:
        raise ValueError(
            f"En {nombre_archivo} faltan las columnas: {faltantes}"
        )


def validar_clave_unica(
    df: pd.DataFrame,
    columnas_clave: list[str],
    nombre_tabla: str,
) -> None:
    """
    Valida claves que obligatoriamente deben ser únicas.

    Se utiliza en pacientes y atenciones porque duplicarlas
    multiplicaría los registros durante el enriquecimiento.
    """
    duplicados = df.duplicated(
        subset=columnas_clave,
        keep=False,
    )

    if duplicados.any():
        ejemplos = (
            df.loc[duplicados, columnas_clave]
            .drop_duplicates()
            .head(10)
            .to_dict("records")
        )

        raise ValueError(
            f"{nombre_tabla} contiene claves duplicadas en "
            f"{columnas_clave}. Ejemplos: {ejemplos}"
        )


def completar_nulos_finales(
    df: pd.DataFrame,
    columnas_numericas: list[str],
) -> pd.DataFrame:
    """
    Completa los nulos generados por los cruces:
    - columnas numéricas: 0;
    - columnas de texto y fecha: vacío.
    """
    df = df.copy()

    for columna in df.columns:
        if columna in columnas_numericas:
            df[columna] = pd.to_numeric(
                df[columna],
                errors="coerce",
            ).fillna(0)
        else:
            df[columna] = limpiar_texto_serie(df[columna])

    return df


# ============================================================
# CONCILIACIÓN HISTORIA CLÍNICA VS. PREFACTURA
# ============================================================
def conciliar_historia_prefactura(
    historia: pd.DataFrame,
    prefactura: pd.DataFrame,
) -> pd.DataFrame:
    """
    Realiza una unión FULL OUTER entre historia clínica y prefactura
    usando:

        id_atencion + código CUPS

    Conserva:
    - todos los detalles de historia clínica;
    - todas las filas de prefactura;
    - las coincidencias entre ambas fuentes.

    Las claves pueden repetirse en cualquiera de las dos tablas.
    Para impedir un producto cartesiano, se asigna un consecutivo
    por cada repetición de la clave y se emparejan por ocurrencia.

    Ejemplo:
        Historia tiene 2 filas para una clave.
        Prefactura tiene 3 filas para esa misma clave.

        Resultado:
        - 2 coincidencias;
        - 1 fila adicional de prefactura sin id_detalle.
    """
    historia = historia.copy()
    prefactura = prefactura.copy()

    claves_historia = ["id_atencion", "codigo_cups"]
    claves_prefactura = [
        "id_atencion",
        "codigo_cups_facturado",
    ]

    # Consecutivo dentro de cada clave para emparejar duplicados 1 a 1.
    historia["_orden_clave"] = historia.groupby(
        claves_historia,
        dropna=False,
        sort=False,
    ).cumcount()

    prefactura["_orden_clave"] = prefactura.groupby(
        claves_prefactura,
        dropna=False,
        sort=False,
    ).cumcount()

    conciliado = historia.merge(
        prefactura,
        how="outer",
        left_on=claves_historia + ["_orden_clave"],
        right_on=claves_prefactura + ["_orden_clave"],
        suffixes=("_historia", "_prefactura"),
        indicator=True,
        sort=False,
    )

    # Código CUPS único para análisis y trazabilidad.
    conciliado["codigo_cups_unificado"] = (
        conciliado["codigo_cups"]
        .astype("string")
        .fillna("")
        .str.strip()
    )

    codigo_prefactura = (
        conciliado["codigo_cups_facturado"]
        .astype("string")
        .fillna("")
        .str.strip()
    )

    conciliado.loc[
        conciliado["codigo_cups_unificado"].eq(""),
        "codigo_cups_unificado",
    ] = codigo_prefactura

    # Clasificación de la conciliación.
    conciliado["estado_conciliacion"] = (
        conciliado["_merge"]
        .map({
            "both": "COINCIDE",
            "left_only": "SOLO_HISTORIA_CLINICA",
            "right_only": "SOLO_PREFACTURA",
        })
        .astype("string")
    )

    conciliado["inconsistencia"] = (
        conciliado["estado_conciliacion"]
        .map({
            "COINCIDE": "NO",
            "SOLO_HISTORIA_CLINICA": "SI",
            "SOLO_PREFACTURA": "SI",
        })
        .astype("string")
    )

    conciliado["descripcion_inconsistencia"] = (
        conciliado["estado_conciliacion"]
        .map({
            "COINCIDE": "",
            "SOLO_HISTORIA_CLINICA":
                "Detalle clínico sin prefactura relacionada",
            "SOLO_PREFACTURA":
                "Prefactura sin detalle de historia clínica relacionado",
        })
        .astype("string")
    )

    conciliado = conciliado.drop(
        columns=["_merge", "_orden_clave"]
    )

    return conciliado


# ============================================================
# ENRIQUECIMIENTO CON ATENCIONES Y PACIENTES
# ============================================================
def enriquecer_con_atenciones_y_pacientes(
    conciliado: pd.DataFrame,
    atenciones: pd.DataFrame,
    pacientes: pd.DataFrame,
) -> pd.DataFrame:
    """
    Agrega información de atenciones y pacientes a todas las filas,
    incluyendo las prefacturas que no tuvieron detalle clínico.

    Para determinar id_paciente:
    1. usa el id_paciente de atenciones;
    2. si no existe, usa el id_paciente informado en prefactura.
    """
    atenciones = atenciones.copy()
    pacientes = pacientes.copy()

    # Renombrar columnas que pueden entrar en conflicto.
    renombrar_atenciones = {
        columna: f"{columna}_atencion"
        for columna in atenciones.columns
        if columna not in ["id_atencion", "id_paciente"]
    }
    atenciones = atenciones.rename(
        columns=renombrar_atenciones
    )
    atenciones = atenciones.rename(
        columns={"id_paciente": "id_paciente_atencion"}
    )

    resultado = conciliado.merge(
        atenciones,
        how="left",
        on="id_atencion",
        validate="many_to_one",
    )

    # Después del merge, el id_paciente original de prefactura
    # permanece como id_paciente.
    if "id_paciente" in resultado.columns:
        resultado = resultado.rename(
            columns={"id_paciente": "id_paciente_prefactura"}
        )
    else:
        resultado["id_paciente_prefactura"] = ""

    resultado["id_paciente_unificado"] = limpiar_texto_serie(
        resultado["id_paciente_atencion"]
    )

    paciente_prefactura = limpiar_texto_serie(
        resultado["id_paciente_prefactura"]
    )

    resultado.loc[
        resultado["id_paciente_unificado"].eq(""),
        "id_paciente_unificado",
    ] = paciente_prefactura

    # Renombrar columnas de pacientes para identificar su procedencia.
    renombrar_pacientes = {
        columna: f"{columna}_paciente"
        for columna in pacientes.columns
        if columna != "id_paciente"
    }

    pacientes = pacientes.rename(
        columns=renombrar_pacientes
    ).rename(
        columns={"id_paciente": "id_paciente_unificado"}
    )

    resultado = resultado.merge(
        pacientes,
        how="left",
        on="id_paciente_unificado",
        validate="many_to_one",
    )

    return resultado


# ============================================================
# PROCESO ETL
# ============================================================
def ejecutar_etl() -> pd.DataFrame:
    RUTA_SALIDA.mkdir(parents=True, exist_ok=True)

    # --------------------------------------------------------
    # 1. EXTRACT
    # --------------------------------------------------------
    pacientes = cargar_csv(ARCHIVOS["pacientes"])
    atenciones = cargar_csv(ARCHIVOS["atenciones"])
    historia = cargar_csv(ARCHIVOS["historia"])
    prefactura = cargar_csv(ARCHIVOS["prefactura"])

    filas_originales = {
        "pacientes": len(pacientes),
        "atenciones": len(atenciones),
        "historia": len(historia),
        "prefactura": len(prefactura),
    }

    # --------------------------------------------------------
    # 2. TRANSFORM
    # --------------------------------------------------------
    pacientes = limpiar_dataframe(
        pacientes,
        COLUMNAS_NUMERICAS["pacientes"],
        COLUMNAS_FECHA["pacientes"],
    )
    atenciones = limpiar_dataframe(
        atenciones,
        COLUMNAS_NUMERICAS["atenciones"],
        COLUMNAS_FECHA["atenciones"],
    )
    historia = limpiar_dataframe(
        historia,
        COLUMNAS_NUMERICAS["historia"],
        COLUMNAS_FECHA["historia"],
    )
    prefactura = limpiar_dataframe(
        prefactura,
        COLUMNAS_NUMERICAS["prefactura"],
        COLUMNAS_FECHA["prefactura"],
    )

    validar_columnas(
        pacientes,
        ["id_paciente"],
        "01_pacientes.csv",
    )
    validar_columnas(
        atenciones,
        [
            "id_atencion",
            "id_paciente",
            "fecha_atencion",
        ],
        "02_atenciones.csv",
    )
    validar_columnas(
        historia,
        [
            "id_detalle",
            "id_atencion",
            "codigo_cups",
            "fecha_registro",
        ],
        "03_historia_clinica_detalle.csv",
    )
    validar_columnas(
        prefactura,
        [
            "id_prefactura",
            "id_atencion",
            "id_paciente",
            "codigo_cups_facturado",
            "fecha_facturacion",
        ],
        "04_prefactura.csv",
    )

    # Estas claves deben ser únicas para no multiplicar filas
    # durante el enriquecimiento.
    validar_clave_unica(
        pacientes,
        ["id_paciente"],
        "01_pacientes.csv",
    )
    validar_clave_unica(
        atenciones,
        ["id_atencion"],
        "02_atenciones.csv",
    )

    # No se eliminan duplicados de historia ni de prefactura.
    # Todas las filas se conservan.
    conciliado = conciliar_historia_prefactura(
        historia,
        prefactura,
    )

    datos_unificados = enriquecer_con_atenciones_y_pacientes(
        conciliado,
        atenciones,
        pacientes,
    )

    # --------------------------------------------------------
    # 3. VALIDACIONES DE CONSERVACIÓN
    # --------------------------------------------------------
    prefacturas_conservadas = int(
        datos_unificados["id_prefactura"]
        .astype("string")
        .fillna("")
        .str.strip()
        .ne("")
        .sum()
    )

    historias_conservadas = int(
        datos_unificados["id_detalle"]
        .astype("string")
        .fillna("")
        .str.strip()
        .ne("")
        .sum()
    )

    if prefacturas_conservadas != filas_originales["prefactura"]:
        raise ValueError(
            "Se perdieron filas de prefactura. "
            f"Originales: {filas_originales['prefactura']}; "
            f"conservadas: {prefacturas_conservadas}."
        )

    if historias_conservadas != filas_originales["historia"]:
        raise ValueError(
            "Se perdieron filas de historia clínica. "
            f"Originales: {filas_originales['historia']}; "
            f"conservadas: {historias_conservadas}."
        )

    # --------------------------------------------------------
    # 4. LIMPIEZA FINAL
    # --------------------------------------------------------
    columnas_numericas_finales = [
        columna
        for columna in (
            COLUMNAS_NUMERICAS["pacientes"]
            + COLUMNAS_NUMERICAS["atenciones"]
            + COLUMNAS_NUMERICAS["historia"]
            + COLUMNAS_NUMERICAS["prefactura"]
        )
        if columna in datos_unificados.columns
    ]

    # edad fue renombrada al enriquecer pacientes.
    if "edad_paciente" in datos_unificados.columns:
        columnas_numericas_finales.append("edad_paciente")

    datos_unificados = completar_nulos_finales(
        datos_unificados,
        list(set(columnas_numericas_finales)),
    )

    # Ordenar primero por atención y luego por código,
    # sin eliminar ni modificar registros.
    datos_unificados = datos_unificados.sort_values(
        by=[
            "id_atencion",
            "codigo_cups_unificado",
            "estado_conciliacion",
        ],
        kind="stable",
        na_position="last",
    ).reset_index(drop=True)

    # --------------------------------------------------------
    # 5. LOAD
    # --------------------------------------------------------
    datos_unificados.to_csv(
        ARCHIVO_SALIDA,
        index=False,
        encoding="utf-8-sig",
    )

    inconsistencias = datos_unificados[
        datos_unificados["inconsistencia"].eq("SI")
    ].copy()

    inconsistencias.to_csv(
        ARCHIVO_INCONSISTENCIAS,
        index=False,
        encoding="utf-8-sig",
    )

    resumen = (
        datos_unificados["estado_conciliacion"]
        .value_counts(dropna=False)
        .to_dict()
    )

    print("\nETL finalizado correctamente.")
    print(
        f"Filas originales de historia clínica: "
        f"{filas_originales['historia']:,}"
    )
    print(
        f"Filas originales de prefactura: "
        f"{filas_originales['prefactura']:,}"
    )
    print(
        f"Detalles de historia conservados: "
        f"{historias_conservadas:,}"
    )
    print(
        f"Prefacturas conservadas: "
        f"{prefacturas_conservadas:,}"
    )
    print(
        f"Total de filas del archivo unificado: "
        f"{len(datos_unificados):,}"
    )
    print(f"Resumen de conciliación: {resumen}")
    print(f"Archivo unificado: {ARCHIVO_SALIDA}")
    print(
        f"Archivo de inconsistencias: "
        f"{ARCHIVO_INCONSISTENCIAS}"
    )

    return datos_unificados


if __name__ == "__main__":
    ejecutar_etl()
