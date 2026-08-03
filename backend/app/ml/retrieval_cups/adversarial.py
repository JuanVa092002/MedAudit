"""Conjunto adversarial sintético para el clasificador pairwise (Fase P4d).

Pares **hand-crafted** (no vistos en entrenamiento) donde la descripción
clínica contiene **ruido y contexto** que no aparece literalmente en la
descripción oficial del CUPS. Esto comprueba que el modelo aprende la
relación semántica procedimiento↔descripción oficial, no sólo solapamiento
léxico.

Convención ``CODIGO_NO_COINCIDE``:
- ``0`` = coinciden (el texto clínico describe el mismo procedimiento que el
  CUPS facturado).
- ``1`` = no coinciden (el texto clínico describe un procedimiento distinto).

Cada familia de procedimientos tiene al menos un par coincidente (0) y un par
no coincidente (1) con **el mismo texto clínico**, para forzar al modelo a
decidir por semántica, no por el texto en sí.

Los códigos son reales del catálogo CUPS 2026 (verificados). Las
descripciones oficiales se resuelven en tiempo de ejecución desde el
catálogo, así el set se mantiene sincronizado con la fuente de verdad.
"""

from __future__ import annotations

from app.ml.retrieval_cups.catalogo import CatalogoCups
from app.ml.retrieval_cups.pairwise import EjemploPairwise

# (texto_clinico, codigo_cups, label, familia)
# label: CODIGO_NO_COINCIDE (0=coincide, 1=no coinciden)
_PARES_ADVERSARIALES: list[tuple[str, str, int, str]] = [
    # --- Radiografía de tórax vs reja costal ---
    ("Paciente con dolor torácico y tos, se solicita radiografía de tórax.",
     "871121", 0, "radiografia_torax"),
    ("Paciente con dolor torácico y tos, se solicita radiografía de tórax.",
     "871111", 1, "radiografia_torax"),
    ("Trauma cerrado de tórax en choque, se indica radiografía de reja costal.",
     "871111", 0, "radiografia_reja_costal"),
    ("Trauma cerrado de tórax en choque, se indica radiografía de reja costal.",
     "871121", 1, "radiografia_reja_costal"),
    # --- Consulta primera vez vs control/seguimiento ---
    ("Paciente nuevo en el servicio, se realiza consulta de primera vez por medicina general.",
     "890201", 0, "consulta_primera_vs_control"),
    ("Paciente nuevo en el servicio, se realiza consulta de primera vez por medicina general.",
     "890301", 1, "consulta_primera_vs_control"),
    ("En seguimiento por hipertensión, se practica consulta de control por medicina general.",
     "890301", 0, "consulta_primera_vs_control"),
    ("En seguimiento por hipertensión, se practica consulta de control por medicina general.",
     "890201", 1, "consulta_primera_vs_control"),
    # --- Angiografía espinal vs arteriografía periférica ---
    ("Paciente con claudicación, se ordena angiografía espinal.",
     "875101", 0, "angiografia_espinal_vs_periferica"),
    ("Paciente con claudicación, se ordena angiografía espinal.",
     "878101", 1, "angiografia_espinal_vs_periferica"),
    ("Sospecha de isquemia de miembro superior, se solicita arteriografía periférica de extremidad superior.",
     "878101", 0, "angiografia_espinal_vs_periferica"),
    ("Sospecha de isquemia de miembro superior, se solicita arteriografía periférica de extremidad superior.",
     "875101", 1, "angiografia_espinal_vs_periferica"),
    # --- RM cerebro vs Doppler transcraneal ---
    ("Paciente con cefalea y déficit neurológico, se indica resonancia nuclear magnética de cerebro.",
     "883101", 0, "rm_cerebro_vs_doppler"),
    ("Paciente con cefalea y déficit neurológico, se indica resonancia nuclear magnética de cerebro.",
     "882101", 1, "rm_cerebro_vs_doppler"),
    ("Paciente con sospecha de estenosis vascular intracraneal, se practica Doppler transcraneal.",
     "882101", 0, "rm_cerebro_vs_doppler"),
    ("Paciente con sospecha de estenosis vascular intracraneal, se practica Doppler transcraneal.",
     "883101", 1, "rm_cerebro_vs_doppler"),
    # --- Visita domiciliaria vs consulta primera vez ---
    ("Paciente encamado, se realiza atención domiciliaria por medicina general.",
     "890101", 0, "visita_domiciliaria_vs_consulta"),
    ("Paciente encamado, se realiza atención domiciliaria por medicina general.",
     "890201", 1, "visita_domiciliaria_vs_consulta"),
    ("Paciente acude al consultorio, se realiza consulta de primera vez por medicina general.",
     "890201", 0, "visita_domiciliaria_vs_consulta"),
    ("Paciente acude al consultorio, se realiza consulta de primera vez por medicina general.",
     "890101", 1, "visita_domiciliaria_vs_consulta"),
    # --- Cisternografía vs angiografía espinal (mismo dominio neuro-vascular) ---
    ("Paciente con fístula de LCR sospechada, se solicita cisternografía.",
     "874201", 0, "cisternografia_vs_angio_espinal"),
    ("Paciente con fístula de LCR sospechada, se solicita cisternografía.",
     "875101", 1, "cisternografia_vs_angio_espinal"),
    # --- Tránsito intestinal vs aortograma abdominal (mismo dominio vascular-abdominal) ---
    ("Paciente con dolor abdominal y sospecha de obstrucción, se indica radiografía de tránsito intestinal.",
     "872101", 0, "transito_vs_aortograma"),
    ("Paciente con dolor abdominal y sospecha de obstrucción, se indica radiografía de tránsito intestinal.",
     "872201", 1, "transito_vs_aortograma"),
    # --- Info irrelevante correcta (edad/síntoma) que NO cambia el procedimiento ---
    ("Paciente de 54 años con dolor torácico y tos, se solicita radiografía de tórax.",
     "871121", 0, "radiografia_torax_edad"),
    ("Paciente de 54 años con dolor torácico y tos, se solicita radiografía de tórax.",
     "871111", 1, "radiografia_torax_edad"),
    # --- Ecografía obstétrica vs vías urinarias (vocabulario engañoso: ambas
    # "ultrasonografía ... transabdominal") ---
    ("Gestante de 28 semanas, se solicita ultrasonografía obstétrica transabdominal.",
     "881431", 0, "ecografia_obstetrica_vs_vias"),
    ("Gestante de 28 semanas, se solicita ultrasonografía obstétrica transabdominal.",
     "881332", 1, "ecografia_obstetrica_vs_vias"),
    ("Paciente con hematuria, se solicita ultrasonografía de vías urinarias.",
     "881332", 0, "ecografia_obstetrica_vs_vias"),
    ("Paciente con hematuria, se solicita ultrasonografía de vías urinarias.",
     "881431", 1, "ecografia_obstetrica_vs_vias"),
    # --- Apendicectomía vs colecistectomía (cirugías abdominales distintas,
    # vocabulario compartido: "resección/extirpación abdominal") ---
    ("Dolor en fosa ilíaca derecha, se indica apendicectomía.",
     "471100", 0, "apendicectomia_vs_colecistectomia"),
    ("Dolor en fosa ilíaca derecha, se indica apendicectomía.",
     "512101", 1, "apendicectomia_vs_colecistectomia"),
    ("Colelitiasis sintomática, se programa colecistectomía por vía laparoscópica.",
     "512104", 0, "colecistectomia_abierta_vs_laparo"),
    ("Colelitiasis sintomática, se programa colecistectomía por vía laparoscópica.",
     "512101", 1, "colecistectomia_abierta_vs_laparo"),
]


def construir_adversarial(catalogo: CatalogoCups) -> list[EjemploPairwise]:
    """Materializa el set adversarial en ``EjemploPairwise`` usando el
    catálogo para resolver las descripciones oficiales.

    Salta cualquier par cuyo ``codigo_cups`` no exista en el catálogo (y lo
    registra en el log).
    """
    import logging
    from app.ml.retrieval_cups.normalizacion import normalizar_descripcion_cups
    logger = logging.getLogger(__name__)
    out: list[EjemploPairwise] = []
    for i, (texto, cod, label, familia) in enumerate(_PARES_ADVERSARIALES):
        c = catalogo.obtener(cod)
        if c is None:
            logger.warning("adversarial: código %s no existe en catálogo, par saltado", cod)
            continue
        out.append(EjemploPairwise(
            id=f"adv-{i}-{familia}",
            texto_clinico=texto,
            descripcion_cups=c.descripcion,
            # codigo_positivo: el código que el texto describe (depende de label).
            codigo_positivo=cod if label == 0 else _codigo_descrito(texto, familia),
            codigo_cups=cod,
            label=label,
            dificultad="adversarial",
            tipo_neg="positivo" if label == 0 else "hard",
            descripcion_cups_normalizada=normalizar_descripcion_cups(c.descripcion),
        ))
    return out


# Mapa familia → código que el texto clínico realmente describe (para
# codigo_positivo cuando label=1, el par es no-coincidente: el texto describe
# OTRO procedimiento, no el del codigo_cups). Esto solo se usa para
# auditoría/trazabilidad del split; no afecta al entrenamiento.
_FAMILIA_CODIGO_DESCRITO: dict[str, str] = {
    "radiografia_torax": "871121",
    "radiografia_reja_costal": "871111",
    "radiografia_torax_edad": "871121",
    "consulta_primera_vs_control": "890201",  # fallback; varía por par
    "angiografia_espinal_vs_periferica": "875101",
    "rm_cerebro_vs_doppler": "883101",
    "visita_domiciliaria_vs_consulta": "890101",
    "cisternografia_vs_angio_espinal": "874201",
    "transito_vs_aortograma": "872101",
    "ecografia_obstetrica_vs_vias": "881431",
    "apendicectomia_vs_colecistectomia": "471100",
    "colecistectomia_abierta_vs_laparo": "512104",
}


def _codigo_descrito(texto: str, familia: str) -> str:
    """Best-effort: código que el texto clínico describe (para trazabilidad)."""
    return _FAMILIA_CODIGO_DESCRITO.get(familia, "DESCONOCIDO")
