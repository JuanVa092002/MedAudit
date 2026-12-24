"""Capa de conocimiento clínico CIE-10 ↔ CUPS (Capa 2, reglas determinísticas).

Detecta si un ``diagnostico`` (CIE-10) está clínicamente relacionado con un
``procedimiento`` (CUPS) facturado, sin depender de modelos DL.

Fundamentación:
- La CUPS (Clasificación Única de Procedimientos en Salud, Res. 3804/2016 y
  actualizaciones) organiza los procedimientos en **grupos** de dos dígitos que
  identifican el sistema u órgano anatómico (capítulos 01-14) o la unidad de
  producción (capítulos 15-24: imagenología 87/88, consulta 89, laboratorio 90,
  etc.).
- La CIE-10 organiza los diagnósticos en **capítulos** identificados por la
  primera letra del código (I = circulatorio, J = respiratorio, K = digestivo...).

Un diagnóstico justifica clínicamente un procedimiento cuando el capítulo CIE-10
es compatible con el grupo CUPS del procedimiento (o, a falta de códigos, cuando
los textos comparten región/sistema anatómico).

El resultado del matcher es determinístico y auditable: cada decisión reporta la
evidencia (códigos y/o textos) que la motiva.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# ---------------------------------------------------------------------------
# Capítulos CIE-10 (letra → descripción)
# ---------------------------------------------------------------------------
CIE10_CAPITULOS: dict[str, str] = {
    "A": "Ciertas enfermedades infecciosas y parasitarias",
    "B": "Ciertas enfermedades infecciosas y parasitarias",
    "C": "Tumores [neoplasias]",
    "D": "Enfermedades de la sangre y de los órganos hematopoyéticos",
    "E": "Enfermedades endocrinas, nutricionales y metabólicas",
    "F": "Trastornos mentales y del comportamiento",
    "G": "Enfermedades del sistema nervioso",
    "H": "Enfermedades del ojo y de los oídos",
    "I": "Enfermedades del sistema circulatorio",
    "J": "Enfermedades del sistema respiratorio",
    "K": "Enfermedades del sistema digestivo",
    "L": "Enfermedades de la piel y del tejido subcutáneo",
    "M": "Enfermedades del sistema osteomuscular y del tejido conjuntivo",
    "N": "Enfermedades del sistema genitourinario",
    "O": "Embarazo, parto y puerperio",
    "P": "Ciertas afecciones originadas en el período perinatal",
    "Q": "Malformaciones congénitas, deformidades y anomalías cromosómicas",
    "R": "Síntomas, signos y hallazgos anormales, no clasificados en otra parte",
    "S": "Traumatismos [lesiones] en regiones específicas",
    "T": "Traumatismos [lesiones] en regiones múltiples",
    "Z": "Factores que influyen en el estado de salud",
}

# Capítulos "vagos": no permiten afirmar relación ni descartarla.
CAPITULOS_VAGOS: frozenset[str] = frozenset({"R", "Z", "U"})

# ---------------------------------------------------------------------------
# Grupos CUPS quirúrgicos/especializados → capítulos CIE-10 compatibles.
# Los grupos 01-14 son quirúrgicos por sistema; 39 (cardiovascular) y
# 73 (obstetricia) y 99 (salud mental) provienen de la familia clásica CUPS.
# ---------------------------------------------------------------------------
CUPS_GRUPO_CAPITULOS: dict[str, frozenset[str]] = {
    "01": frozenset({"G", "C", "S", "Q", "R"}),   # sistema nervioso
    "02": frozenset({"E", "C", "Q", "D"}),        # sistema endocrino
    "03": frozenset({"H", "C", "S", "Q"}),        # sistema visual
    "04": frozenset({"H", "C", "Q"}),             # sistema auditivo
    "05": frozenset({"J", "K", "C", "R", "Q", "A"}),  # nariz, boca y faringe
    "06": frozenset({"J", "C", "R", "A"}),        # sistema respiratorio
    "07": frozenset({"I", "R", "C", "Q"}),        # sistema circulatorio
    "08": frozenset({"D", "C", "A", "I", "R", "Q"}),  # hematológico y linfático
    "09": frozenset({"K", "C", "R", "A"}),        # sistema digestivo
    "10": frozenset({"N", "C", "R", "A"}),        # sistema urinario
    "11": frozenset({"N", "C", "R", "Q"}),        # sistema reproductor masculino
    "12": frozenset({"N", "O", "C", "R", "Q"}),   # sistema reproductor femenino
    "13": frozenset({"M", "S", "C", "R", "Q"}),   # sistema osteomuscular
    "14": frozenset({"L", "C", "R", "S"}),        # sistema tegumentario
    "39": frozenset({"I", "R", "C"}),             # cardiovascular (quirúrgico/intervencionista)
    "73": frozenset({"O", "Z", "P"}),             # obstetricia (atención del parto)
    "99": frozenset({"F", "R"}),                  # salud mental / psiquiatría
}

# Grupos CUPS genéricos: procedimientos que se justifican por casi cualquier
# diagnóstico (consultas 89, laboratorio 90/91, imagenología 87/88/93...) o
# por textos; el grupo por sí solo NO discrimina.
CUPS_GRUPOS_GENERICOS: frozenset[str] = frozenset(
    {
        "00",
        "15",
        "16",
        "17",
        "18",
        "19",
        "20",
        "21",
        "22",
        "23",
        "24",
        "25",
        "26",
        "27",
        "28",
        "87",
        "88",
        "89",
        "90",
        "91",
        "92",
        "93",
        "94",
        "95",
        "96",
        "97",
        "98",
    }
)

# ---------------------------------------------------------------------------
# Códigos CUPS específicos conocidos → capítulos CIE-10 compatibles.
# Permiten precisión por procedimiento sin depender del grupo genérico.
# None = procedimiento genérico (no discrimina).
# ---------------------------------------------------------------------------
CUPS_ESPECIFICOS: dict[str, frozenset[str] | None] = {
    "391201": frozenset({"I", "R"}),            # angioplastia coronaria
    "871111": frozenset({"J", "I", "R", "C", "A", "S"}),  # radiografía de tórax
    "881332": frozenset({"O", "Z", "P"}),       # ecografía obstétrica
    "881201": frozenset({"K", "N", "R", "C"}),  # ecografía abdominal total
    "739001": frozenset({"O", "Z", "P"}),       # atención del parto
    "930601": frozenset({"J", "I", "R", "C", "A", "S"}),  # TAC de tórax
    "990601": frozenset({"F", "R"}),            # interconsulta psiquiatría
    "903841": frozenset({"E", "R"}),            # glicemia basal
    "903875": frozenset({"N", "R", "A"}),       # parcial de orina
    "902210": None,                             # hemograma (genérico)
    "890201": None,                             # consulta de primera vez
    "890301": None,                             # consulta de control por especialista
    "890415": None,                             # control prenatal (consulta)
}

# ---------------------------------------------------------------------------
# Reglas de texto diagnóstico → capítulos CIE-10.
# Se aplican solo cuando no hay código CIE-10 (fallback textual).
# Ordenadas de lo más específico a lo más general.
# ---------------------------------------------------------------------------
TEXTO_DIAGNOSTICO_CAPITULOS: list[tuple[tuple[str, ...], frozenset[str]]] = [
    (
        (
            "infarto", "miocardio", "cardiaco", "cardiaca", "coronari", "angina",
            "arritmi", "isquemia", "hipertens", "valvul", "circulatori",
            "palpitacion", "insuficiencia cardiaca", "endocardit", "pericardit",
        ),
        frozenset({"I", "R"}),
    ),
    (
        (
            "neumonia", "bronconeumonia", "bronquitis", "asma", "epoc",
            "tuberculosis", "pleuritis", "broncoespasmo", "respiratori", "pulmon",
            "laringit", "epiglotit", "infeccion respiratoria", "tos", "gripe", "influenza",
            "amigdal", "faringi", "faringit", "rinofaring", "rinit", "laringofaring",
        ),
        frozenset({"J"}),
    ),
    (
        (
            "diabetes", "glicemia", "hiperglucemia", "hipoglucemia", "glucosa",
            "tiroides", "tiroideo", "hipertiroid", "hipotiroid", "obesidad",
            "dislipidemia", "colesterol", "triglicerido", "endocrin", "metabolic",
            "acido urico",
        ),
        frozenset({"E"}),
    ),
    (
        (
            "insuficiencia renal", "rinon", "renal", "hemodialisis", "dialisis",
            "nefritis", "cistitis", "prostata", "vejiga", "urinari", "uretrit",
            "genitourinari", "infeccion urinaria", "pielonefritis", "litiasis renal",
            "urolitiasis", "hiperplasia benigna de prostata",
        ),
        frozenset({"N"}),
    ),
    (
        (
            "apendicitis", "gastritis", "colon", "colitis", "hernia", "caries",
            "dental", "diente", "ulcera", "hepatitis", "colelitiasis", "vesicula",
            "pancreatitis", "digestiv", "gastroenteritis", "diarrea", "estomago",
            "abdomen", "abdominal", "intestinal", "esofag", "rectal", "peritonitis",
            "diverticulit", "hemorragia digestiva", "reflujo",
            "enfermedad inflamatoria intestinal",
        ),
        frozenset({"K", "R"}),
    ),
    (
        (
            "catarata", "miopia", "retina", "cristalino", "ocular", "ojo", "glaucoma",
            "conjuntivitis", "otitis", "oido", "sordera", "auditivo", "vitreo",
            "quiste chalazion", "blefaritis", "desprendimiento de retina", "uveitis",
        ),
        frozenset({"H"}),
    ),
    (
        (
            "lumbago", "lumbalgia", "dolor lumbar", "ciatica", "fractura", "hueso",
            "osea", "osteo", "artritis", "osteoporosis", "escoliosis", "rodilla",
            "cadera", "hombro", "columna", "vertebral", "esguince", "luxacion",
            "musculo", "espalda", "bursitis", "tendinitis", "hernia discal",
            "dorsalgia", "cervicalgia", "gota",
        ),
        frozenset({"M", "S"}),
    ),
    (
        (
            "parto", "embarazo", "gestacion", "puerperio", "cesarea", "prenatal",
            "obstetric", "trabajo de parto", "periodo fetal",
        ),
        frozenset({"O", "Z"}),
    ),
    (
        (
            "ansiedad", "depresion", "trastorno mental", "psiquiatrico",
            "esquizofrenia", "bipolar", "psicosis", "panico", "estres postraumatico",
            "trastorno de la personalidad", "insomnio", "fobia", "anorexia", "bulimia",
        ),
        frozenset({"F"}),
    ),
    (
        (
            "dermatitis", "eccema", "psoriasis", "urticaria", "piel", "prurito",
            "alopecia", "quemadura", "ulcera cutanea", "celulitis", "onicomicosis",
            "verruga", "acne", "liquen", "esclerodermia", "herida superficial",
        ),
        frozenset({"L", "R"}),
    ),
    (
        (
            "tumor", "cancer", "neoplasia", "carcinoma", "linfoma", "melanoma",
            "adenoma", "metastasis", "maligno", "tumoral", "sarcoma", "blastoma",
            "leucemia",
        ),
        frozenset({"C"}),
    ),
    (
        (
            "sepsis", "infeccion", "infeccioso", "absceso", "dengue", "malaria",
            "fiebre tifoidea", "viral", "bacteriana", "hongos", "micotico",
            "amigdalitis estreptococica", "celulitis infecciosa", "septicemia",
        ),
        frozenset({"A"}),
    ),
    (
        (
            "epilepsia", "parkinson", "migrana", "cerebro", "cerebral", "neurologico",
            "esclerosis multiple", "paralisis", "accidente cerebrovascular", "cabeza",
            "craneo", "meningitis", "neuropatia", "demencia", "alzheimer", "cefalea",
        ),
        frozenset({"G", "R"}),
    ),
    (
        (
            "fiebre", "dolor", "malestar", "sintoma", "sindrome", "vomito", "nausea",
            "mareo", "vertigo", "hematuria", "disnea", "debilidad general",
        ),
        frozenset({"R"}),
    ),
]

# ---------------------------------------------------------------------------
# Reglas de texto de procedimiento → capítulos CIE-10 compatibles.
# ---------------------------------------------------------------------------
TEXTO_PROCEDIMIENTO_CAPITULOS: list[tuple[tuple[str, ...], frozenset[str]]] = [
    (
        (
            "angioplastia", "coronariografia", "cateterismo cardiaco", "marcapasos",
            "bypass", "cardiovascular", "endovascular", "procedimiento cardiaco",
            "cardio", "desfibrilador", "revascularizacion", "stent coronario",
            "puente aortocoronario", "valvula cardiaca", "cardiologia",
        ),
        frozenset({"I", "R"}),
    ),
    (
        (
            "radiografia de torax", "radiografia de torax", "rx de torax",
            "tac de torax", "tomografia de torax", "tomografia computarizada de torax",
            "broncoscopia", "toracoscopia", "toracotomia", "ventilacion mecanica",
            "oxigeno terapia", "toracentesis", "biopsia pulmonar", "espirometria",
            "nebulizacion", "fisioterapia respiratoria", "pleural",
        ),
        frozenset({"J", "I", "R", "C", "A", "S"}),
    ),
    (
        ("ecografia obstetrica", "ultrasonido obstetrico", "control prenatal", "monitoreo fetal"),
        frozenset({"O", "Z", "P"}),
    ),
    (
        ("atencion del parto", "parto", "cesarea", "cesariana", "obstetricia", "episiotomia", "partograma"),
        frozenset({"O", "Z", "P"}),
    ),
    (
        (
            "ecografia abdominal", "ultrasonido abdominal", "eco abdominal",
            "tomografia de abdomen", "tac de abdomen",
        ),
        frozenset({"K", "N", "R", "C"}),
    ),
    (
        ("ecocardiograma", "ecocardiografia", "ecografia cardiaca", "doppler cardiaco"),
        frozenset({"I", "R"}),
    ),
    (
        (
            "ecografia renal", "ultrasonido renal", "ecografia de vias urinarias",
            "urografia", "cistoscopia", "uretroscopia", "nefrectomia", "litotricia renal",
            "biopsia renal", "hemodialisis", "dialisis", "fistula arteriovenosa",
        ),
        frozenset({"N", "R", "C"}),
    ),
    (
        (
            "facoemulsificacion", "facofragmentacion", "cirugia de catarata",
            "lente intraocular", "vitrectomia", "fotocoagulacion retinal",
            "fondo de ojo", "cirugia de retina", "cirugia ocular", "queratoplastia",
            "trabeculectomia",
        ),
        frozenset({"H", "C"}),
    ),
    (
        (
            "apendicectomia", "colectomia", "gastrectomia", "colecistectomia",
            "herniorrafia", "cirugia abdominal", "colonoscopia", "gastroscopia",
            "endoscopia digestiva", "resecion intestinal", "hemorroidectomia",
            "laparoscopia abdominal", "colostomia", "ileostomia",
        ),
        frozenset({"K", "R", "C"}),
    ),
    (
        (
            "artroplastia", "reduccion cerrada", "reduccion abierta",
            "fijacion de fractura", "fijacion interna", "fijacion externa",
            "reduccion de fractura", "ortopedia", "protesis de cadera",
            "protesis de rodilla", "laminectomia", "artroscopia", "osteosintesis",
            "traccion osea", "yeso", "reparacion de fractura", "prótesis",
        ),
        frozenset({"M", "S", "R", "C"}),
    ),
    (
        (
            "interconsulta psiquiatria", "psiquiatria", "psicologia", "salud mental",
            "terapia cognitivo conductual", "terapia electroconvulsiva", "neuropsicologia",
        ),
        frozenset({"F", "R"}),
    ),
    (
        (
            "biopsia de prostata", "prostatectomia", "cirugia prostática", "resonancia de prostata",
        ),
        frozenset({"N", "C"}),
    ),
    (
        (
            "amigdalectomia", "adenoidectomia", "tonsilectomia", "cirugia de garganta",
            "laringoscopia", "septoplastia", "cirugia nasal", "endoscopia de senos paranasales",
        ),
        frozenset({"J", "K", "C", "R"}),
    ),
    (
        (
            "limpieza dental", "endodoncia", "exodoncia", "profilaxis dental",
            "odontologia", "extraccion dental", "tratamiento de conducto",
        ),
        frozenset({"K", "C"}),
    ),
    (
        (
            "glicemia", "glucosa en sangre", "hemoglobina glicosilada",
            "prueba de tolerancia a la glucosa", "perfil lipidico", "perfil lipídico",
            "colesterol", "trigliceridos",
        ),
        frozenset({"E", "I", "R"}),
    ),
    (
        ("parcial de orina", "uroanalisis", "examen de orina", "cultivo de orina", "urocultivo"),
        frozenset({"N", "R"}),
    ),
    (
        ("funcion tiroidea", "hormona tiroidea", "tsh", "t3", "t4", "paratiroides"),
        frozenset({"E", "C"}),
    ),
    (
        ("cultivo", "antibiograma", "bacteriologico", "microbiologia", "hemocultivo", "coprologico"),
        frozenset({"A", "R"}),
    ),
    (
        (
            "hemograma", "laboratorio", "analisis de sangre", "pruebas de laboratorio",
            "examen de laboratorio", "quimica sanguinea", "reactante de fase aguda",
            "proteina c reactiva", "biometria hematica",
        ),
        None,  # genérico: compatible con la mayoría de diagnósticos
    ),
]

# Procedimientos que acompañan a casi cualquier diagnóstico.
PROCEDIMIENTOS_GENERICOS: tuple[str, ...] = (
    "consulta de", "electrocardiograma", "hemograma",
    "parcial de orina", "uroanalisis", "glicemia", "glucemia",
)

# Sinónimos de uso corriente que el cross-encoder no reconoce.
EQUIVALENCIAS_CLINICAS: dict[str, tuple[str, ...]] = {
    "902210": ("hemograma completo", "cuadro hematico"),  # hemograma IV
    "903841": ("glicemia", "glucemia"),  # glucosa en suero
}


def es_equivalencia_clinica(
    texto: str | None, cups: str | None, propias: dict | None = None
) -> bool:
    """``propias``: sinónimos que usa una clínica, además de los comunes."""
    nombre = normalizar(texto)
    comunes = EQUIVALENCIAS_CLINICAS.get(cups or "", ())
    de_la_clinica = (normalizar(s) for s in (propias or {}).get(cups or "", ()))
    return any(sinonimo and sinonimo in nombre for sinonimo in (*comunes, *de_la_clinica))


# ---------------------------------------------------------------------------
# Compatibilidad con el sexo registrado del paciente
# ---------------------------------------------------------------------------
_SOLO_MUJER = re.compile(
    r"\b(parto|cesarea|prenatal|obstetric\w*|histerectomia|ovario\w*|ooforectomia"
    r"|utero|uterin\w*|cervicovaginal|colposcopia|episiotomia|legrado)\b"
)
_SOLO_HOMBRE = re.compile(
    r"\b(prostat\w*|testicul\w*|orquiectomia|orquidopexia|vasectomia|peneana|pene)\b"
)
# CIE-10: embarazo (O, Z33-Z37, Z39; Z38 es el recién nacido) y aparato genital.
_CIE10_SOLO_MUJER = re.compile(r"^(O\d|Z3[3-79]|N[7-8]\d|N9[0-8]|C5[1-8])")
_CIE10_SOLO_HOMBRE = re.compile(r"^(N4\d|N5[0-1]|C6[0-3])")


def incompatibilidad_por_sexo(
    sexo: str | None,
    procedimientos: list[str | None],
    *,
    cie10: str | None = None,
) -> str | None:
    """Motivo por el que el cobro no puede corresponder a este paciente, o None."""
    s = (sexo or "").strip().upper()
    if s in ("M", "H", "MASCULINO", "HOMBRE"):
        paciente, patron, patron_dx, exclusivo = "masculino", _SOLO_MUJER, _CIE10_SOLO_MUJER, "mujeres"
    elif s in ("F", "FEMENINO", "MUJER"):
        paciente, patron, patron_dx, exclusivo = "femenino", _SOLO_HOMBRE, _CIE10_SOLO_HOMBRE, "hombres"
    else:
        return None

    for nombre in procedimientos:
        if nombre and patron.search(normalizar(nombre)):
            return f"'{nombre}' es exclusivo de {exclusivo} y el paciente es {paciente}."
    codigo = (cie10 or "").strip().upper()
    if patron_dx.match(codigo):
        return f"El diagnóstico CIE-10 {codigo} es exclusivo de {exclusivo} y el paciente es {paciente}."
    return None


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------
_ACENTOS = str.maketrans(
    "áéíóúüñÁÉÍÓÚÜÑàèìòùâêîôûç",
    "aeiouunAEIOUUNaeiouaeiouc",
)


def normalizar(texto: str | None) -> str:
    """Minúsculas y sin acentos (para igualar términos)."""
    return (texto or "").lower().translate(_ACENTOS).strip()


def capitulo_cie10(codigo: str | None) -> str | None:
    """Capítulo CIE-10 (primera letra) a partir de un código, si es válido."""
    if not codigo:
        return None
    codigo = codigo.strip().upper()
    if not re.match(r"^[A-Z]\d", codigo):
        return None
    letra = codigo[:1]
    return letra if letra in CIE10_CAPITULOS else None


def grupo_cups(codigo: str | None) -> str | None:
    """Grupo CUPS (dos primeros dígitos) a partir de un código."""
    if not codigo:
        return None
    digitos = re.sub(r"\D", "", codigo)
    return digitos[:2] if len(digitos) >= 2 else None


def _coincide(texto: str, terminos: tuple[str, ...]) -> bool:
    return any(t in texto for t in terminos)


def capítulos_de_texto(texto: str, reglas: list[tuple[tuple[str, ...], frozenset[str]]]) -> frozenset[str]:
    """Capítulos CIE-10 que un texto sugiere según las reglas dadas.

    None en el conjunto de reglas = capítulo "genérico" (no discrimina).
    """
    texto = normalizar(texto)
    resultado: set[str] = set()
    generico = False
    for terminos, capítulos in reglas:
        if capítulos is None:
            if _coincide(texto, terminos):
                generico = True
        elif _coincide(texto, terminos):
            resultado.update(capítulos)
    if generico and not resultado:
        return frozenset()
    return frozenset(resultado)


def capítulos_procedimiento(procedimiento: str, cups: str | None = None) -> frozenset[str] | None:
    """Capítulos CIE-10 compatibles con un procedimiento (código CUPS y/o texto).

    None = sin evidencia para decidir (no discriminar).
    """
    nombre = normalizar(procedimiento)
    if _coincide(nombre, PROCEDIMIENTOS_GENERICOS):
        return None

    # El texto del procedimiento manda: el código de la IPS puede no ser CUPS real
    # y decidir por él marcaba "facoemulsificación" como ajena a "catarata".
    texto = capítulos_de_texto(procedimiento, TEXTO_PROCEDIMIENTO_CAPITULOS)
    if texto:
        return texto

    codigo = re.sub(r"\D", "", (cups or ""))
    if codigo and codigo in CUPS_ESPECIFICOS:
        return CUPS_ESPECIFICOS[codigo]
    grupo = grupo_cups(cups)
    if grupo and grupo in CUPS_GRUPO_CAPITULOS:
        return CUPS_GRUPO_CAPITULOS[grupo]
    return None


def capítulos_diagnostico(diagnostico: str, cie10: str | None = None) -> frozenset[str] | None:
    """Capítulos CIE-10 sugeridos por el diagnóstico (código y/o texto)."""
    capitulo = capitulo_cie10(cie10)
    if capitulo:
        return frozenset({capitulo})
    texto = capítulos_de_texto(diagnostico, TEXTO_DIAGNOSTICO_CAPITULOS)
    return texto if texto else None


@dataclass
class ResultadoRelacion:
    """Resultado de la capa de conocimiento clínico."""

    estado: str  # RELACIONADO | NO_RELACIONADO | SIN_EVIDENCIA
    capitulo_cie10: str | None
    capitulos_proc: frozenset[str] | None
    grupo_cups: str | None
    fuente: str  # regla_cie10_cups | regla_texto


def evaluar_relacion(
    diagnostico: str,
    procedimiento: str,
    *,
    cie10: str | None = None,
    cups: str | None = None,
) -> ResultadoRelacion:
    """Evalúa si el diagnóstico justifica clínicamente el procedimiento.

    Estrategia:
    1. Código CIE-10 + grupo CUPS específico → decisión de capítulo (estricta).
    2. Sin códigos discriminatorios → coincidencia de capítulos por texto.
    3. Capítulos vagos o ausentes → SIN_EVIDENCIA (no se emite alerta).
    """
    cap_diag = capítulos_diagnostico(diagnostico, cie10)
    caps_proc = capítulos_procedimiento(procedimiento, cups)
    grupo = grupo_cups(cups)

    if cap_diag is None or caps_proc is None:
        return ResultadoRelacion("SIN_EVIDENCIA", None, caps_proc, grupo, "sin_evidencia")

    cap_diag_concretos = cap_diag - CAPITULOS_VAGOS
    caps_proc_concretos = caps_proc - CAPITULOS_VAGOS
    if not cap_diag_concretos or not caps_proc_concretos:
        return ResultadoRelacion("SIN_EVIDENCIA", None, caps_proc, grupo, "sin_evidencia")

    codigo = re.sub(r"\D", "", (cups or ""))
    uso_codigo = (
        capitulo_cie10(cie10) is not None
        or (grupo is not None and grupo in CUPS_GRUPO_CAPITULOS)
        or codigo in CUPS_ESPECIFICOS
    )
    fuente = "regla_cie10_cups" if uso_codigo else "regla_texto"
    if cap_diag_concretos & caps_proc_concretos:
        return ResultadoRelacion("RELACIONADO", next(iter(cap_diag)), caps_proc, grupo, fuente)
    return ResultadoRelacion("NO_RELACIONADO", next(iter(cap_diag)), caps_proc, grupo, fuente)
