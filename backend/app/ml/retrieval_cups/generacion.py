"""Pipeline de generación sintética anclada a CUPS con dificultad.

Fase 2 (parte generativa) del plan. Para cada CUPS del catálogo se generan K
redacciones clínicas realistas con tres niveles de dificultad reproducibles:

- **easy**: mención casi literal de la descripción oficial, en contexto mínimo.
- **medium**: descripción + contexto clínico (motivo, ámbito, hallazgo).
- **hard**: procedimiento implícito o ambiguo (abreviado, referido por
  complicación, sin nombrar el procedimiento explícitamente).

**Generador-agnostic**: interfaz ``Generador`` con dos implementaciones:

- ``GeneradorDeterminista``: combina descripción oficial + plantillas de
  estilo reales (Fase 1) + ruido controlado por dificultad. No requiere LLM
  ni API; reproducible; valor por defecto.
- ``GeneradorLLM``: esqueleto que lanza si no hay cliente configurado, para
  que el usuario conecte su proveedor cuando quiera texto más rico.

**Counterfactual hard negatives (CausalNeg)**: variantes de texto que violan
quirúrgicamente una dimensión (lateralidad, severidad, técnica, ámbito)
mapeando a un CUPS vecino real. Viven aquí porque producen texto.

Salida: registros bi-encoder y contrastivos a JSONL (la Fase 3 hace el split).
"""

from __future__ import annotations

import json
import random
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Protocol

from app.ml.retrieval_cups.catalogo import CatalogoCups, CodigoCups, documento_retrieval
from app.ml.retrieval_cups.estilo import PlantillaEstilo
from app.ml.retrieval_cups.negatives import seleccionar_negativos

DIFICULTADES = ("easy", "medium", "hard")

_ABBREV_COMUNES = {
    "tomografía computarizada": "TAC",
    "tomografia computarizada": "TAC",
    "resonancia magnética": "RMN",
    "resonancia magnetica": "RMN",
    "rayos x": "Rx",
    "radiografía": "Rx",
    "ecografía": "Ecografía",
    "electrocardiograma": "ECG",
}

_CONTEXTO_MEDIO = [
    "Paciente {sx} de {edad} años, {motivo}.",
    "Se solicita {proc} en el contexto de {motivo}.",
    "Se programa {proc} por {motivo}.",
    "Indicado {proc} ante sospecha de {motivo}.",
]
_MOTIVOS = [
    "dolor abdominal", "fiebre persistente", "control posquirúrgico",
    "seguimiento oncológico", "estudio de masa", "trauma reciente",
    "alteración analítica", "disnea progresiva", "cefalea refractaria",
]
_AMBITOS = ["urgencias", "consulta externa", "hospitalización", "quirófano", "UCI"]

_PATRON_LATERALIDAD = re.compile(
    r"\b(derecho|derecha|izquierdo|izquierda|bilateral)\b", re.IGNORECASE
)


@dataclass
class EjemploRetrieval:
    """Registro bi-encoder: una query clínica anclada a un CUPS."""

    id: str
    query: str
    codigo_cups: str
    grupo_cups: str
    descripcion_oficial: str
    metadatos: dict
    dificultad: str
    fuente: str
    cups_visto_en_train: bool | None = None

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class EjemploContrastivo:
    """Registro contrastivo: query + positivo + hard/soft negatives."""

    id: str
    query: str
    positivo: str
    hard_negatives: list[str]
    soft_negatives: list[str]
    dificultad: str

    def to_dict(self) -> dict:
        return asdict(self)


class Generador(Protocol):
    """Interfaz de generación de texto clínico anclado a un CUPS."""

    def generar(
        self,
        codigo: CodigoCups,
        dificultad: str,
        plantillas: list[PlantillaEstilo],
        rng: random.Random,
    ) -> str: ...


class GeneradorDeterminista:
    """Genera texto clínico sin LLM: descripción + estilo + ruido por dificultad.

    Reproducible (dada la semilla del ``rng``). No pretende igualar a un LLM,
    pero produce texto clínico plausible anclado al CUPS y diferenciado por
    dificultad, suficiente para validar la plomería del pipeline y para un
    baseline cero-shot. La limitación queda documentada en la auditoría.
    """

    def __init__(self) -> None:
        self.nombre = "determinista"

    def generar(
        self,
        codigo: CodigoCups,
        dificultad: str,
        plantillas: list[PlantillaEstilo],
        rng: random.Random,
    ) -> str:
        desc = codigo.descripcion.strip()
        if dificultad == "easy":
            return self._easy(desc, rng)
        if dificultad == "medium":
            return self._medium(desc, plantillas, rng)
        return self._hard(desc, plantillas, rng)

    def _plantilla_estilo(self, plantillas, rng) -> str | None:
        return rng.choice(plantillas).sentence if plantillas else None

    def _easy(self, desc: str, rng) -> str:
        prefijos = ["Se realiza", "Se solicita", "Pendiente de", "Programado para"]
        return f"{rng.choice(prefijos)} {desc.lower()}."

    def _medium(self, desc: str, plantillas, rng) -> str:
        sx = rng.choice(["varón", "mujer"])
        edad = rng.randint(18, 85)
        motivo = rng.choice(_MOTIVOS)
        plantilla = rng.choice(_CONTEXTO_MEDIO).format(
            sx=sx, edad=edad, motivo=motivo, proc=desc.lower()
        )
        estilo = self._plantilla_estilo(plantillas, rng)
        return f"{plantilla} {estilo}" if estilo else plantilla

    def _hard(self, desc: str, plantillas, rng) -> str:
        proc = desc.lower()
        for k, v in _ABBREV_COMUNES.items():
            if k in proc:
                proc = proc.replace(k, v)
                ambito = rng.choice(_AMBITOS)
                return f"En {ambito}: {proc}, indicado por evolución desfavorable."
        # Sin abreviatura: describir por ámbito + motivo sin nombrar el procedimiento.
        ambito = rng.choice(_AMBITOS)
        motivo = rng.choice(_MOTIVOS)
        sx = rng.choice(["varón", "mujer"])
        edad = rng.randint(18, 85)
        estilo = self._plantilla_estilo(plantillas, rng) or ""
        return (
            f"Paciente {sx} de {edad} años en {ambito} por {motivo}. "
            f"Se indica procedimiento según protocolo. {estilo}".strip()
        )


class GeneradorLLM:
    """Esqueleto de generador con LLM real (anclado a la jerarquía CUPS).

    Lanza ``NotImplementedError`` si se usa sin configurar un cliente. El
    usuario conecta su proveedor (OpenAI/Anthropic/local) aquí cuando quiera
    texto más rico que el determinista. El resto del pipeline es agnóstico.
    """

    def __init__(self, cliente=None) -> None:
        self.cliente = cliente
        self.nombre = "llm"

    def generar(self, codigo, dificultad, plantillas, rng) -> str:
        if self.cliente is None:
            raise NotImplementedError(
                "GeneradorLLM requiere un cliente configurado. Usa "
                "GeneradorDeterminista (por defecto) o proporciona un cliente."
            )
        raise NotImplementedError("Conecta un cliente LLM para usar GeneradorLLM.")


def generar_contrfactuales(
    codigo: CodigoCups,
    vecinos: list[CodigoCups],
    *,
    generador: Generador,
    plantillas: list[PlantillaEstilo],
    rng: random.Random,
    n: int = 1,
) -> list[EjemploRetrieval]:
    """Genera ejemplos counterfactual (CausalNeg) mapeando a un CUPS vecino.

    Toma un vecino estructural real y genera texto que *debería* recuperar a
    ese vecino (no al ancla). Son hard negatives de texto, no de código.
    """
    out: list[EjemploRetrieval] = []
    for vecino in vecinos[:n]:
        texto = generador.generar(vecino, "medium", plantillas, rng)
        out.append(
            EjemploRetrieval(
                id=f"cf-{vecino.codigo}-{rng.randint(0, 10**9)}",
                query=texto,
                codigo_cups=vecino.codigo,
                grupo_cups=vecino.grupo,
                descripcion_oficial=vecino.descripcion,
                metadatos={"tipo": "counterfactual", "ancla_original": codigo.codigo},
                dificultad="hard",
                fuente=getattr(generador, "nombre", "generador"),
            )
        )
    return out


def generar_para_cups(
    catalogo: CatalogoCups,
    codigo: CodigoCups,
    *,
    generador: Generador,
    plantillas: list[PlantillaEstilo],
    rng: random.Random,
    k_por_dificultad: dict[str, int] | None = None,
    n_hard: int = 2,
    n_soft: int = 2,
    n_contrfactuales: int = 1,
) -> tuple[list[EjemploRetrieval], list[EjemploContrastivo]]:
    """Genera ejemplos bi-encoder + contrastivos para un CUPS.

    ``k_por_dificultad`` controla cuántas redacciones por nivel (default
    easy=1, medium=2, hard=1 → 4 ejemplos por CUPS).
    """
    k_por_dificultad = k_por_dificultad or {"easy": 1, "medium": 2, "hard": 1}
    ejemplos: list[EjemploRetrieval] = []
    metadatos = {
        "habilitado": codigo.habilitado,
        "quirurgico": codigo.quirurgico,
        "ambito": codigo.ambito,
        "sexo": codigo.sexo,
    }
    for dif, k in k_por_dificultad.items():
        for _ in range(k):
            texto = generador.generar(codigo, dif, plantillas, rng)
            ejemplos.append(
                EjemploRetrieval(
                    id=f"{codigo.codigo}-{dif}-{rng.randint(0, 10**9)}",
                    query=texto,
                    codigo_cups=codigo.codigo,
                    grupo_cups=codigo.grupo,
                    descripcion_oficial=codigo.descripcion,
                    metadatos=metadatos,
                    dificultad=dif,
                    fuente=getattr(generador, "nombre", "generador"),
                )
            )
    neg = seleccionar_negativos(
        catalogo, codigo.codigo,
        n_hard_grupo=n_hard, n_hard_subgrupo=n_hard, n_soft=n_soft, rng=rng,
    )
    vecinos_objs = [
        catalogo.obtener(c) for c in (neg.hard_subgrupo + neg.hard_grupo)
        if catalogo.obtener(c)
    ]
    cf = generar_contrfactuales(
        codigo, vecinos_objs, generador=generador, plantillas=plantillas,
        rng=rng, n=n_contrfactuales,
    )
    ejemplos.extend(cf)
    contrastivos: list[EjemploContrastivo] = []
    for e in ejemplos:
        if e.metadatos.get("tipo") == "counterfactual":
            continue
        contrastivos.append(
            EjemploContrastivo(
                id=f"ctr-{e.id}",
                query=e.query,
                positivo=e.codigo_cups,
                hard_negatives=neg.hard_grupo + neg.hard_subgrupo,
                soft_negatives=neg.soft,
                dificultad=e.dificultad,
            )
        )
    return ejemplos, contrastivos


def generar_dataset(
    catalogo: CatalogoCups,
    *,
    generador: Generador | None = None,
    plantillas: list[PlantillaEstilo] | None = None,
    semilla: int = 42,
    k_por_dificultad: dict[str, int] | None = None,
    n_hard: int = 2,
    n_soft: int = 2,
    n_contrfactuales: int = 1,
    limite_codigos: int | None = None,
) -> tuple[list[EjemploRetrieval], list[EjemploContrastivo]]:
    """Genera el dataset completo sobre el catálogo (o un subconjunto).

    Determinista dada ``semilla``. ``limite_codigos`` recorta el catálogo
    (útil para tests y para iterar rápido antes del run completo).
    """
    generador = generador or GeneradorDeterminista()
    plantillas = plantillas or []
    rng = random.Random(semilla)
    codigos = catalogo.codigos
    if limite_codigos:
        codigos = codigos[:limite_codigos]
    ejemplos: list[EjemploRetrieval] = []
    contrastivos: list[EjemploContrastivo] = []
    for codigo in codigos:
        e, c = generar_para_cups(
            catalogo, codigo,
            generador=generador, plantillas=plantillas, rng=rng,
            k_por_dificultad=k_por_dificultad,
            n_hard=n_hard, n_soft=n_soft, n_contrfactuales=n_contrfactuales,
        )
        ejemplos.extend(e)
        contrastivos.extend(c)
    return ejemplos, contrastivos


def generar_sanity(catalogo: CatalogoCups) -> list[EjemploRetrieval]:
    """Sanity check: descripción oficial → su código (pares oficiales).

    Verifica la plomería del retrieval (que el documento embebido recupere su
    propio código), NO la generalización lingüística.
    """
    out: list[EjemploRetrieval] = []
    for c in catalogo.codigos:
        out.append(
            EjemploRetrieval(
                id=f"sanity-{c.codigo}",
                query=c.descripcion,
                codigo_cups=c.codigo,
                grupo_cups=c.grupo,
                descripcion_oficial=c.descripcion,
                metadatos={"tipo": "sanity"},
                dificultad="sanity",
                fuente="sanity",
            )
        )
    return out


def guardar_jsonl(ejemplos: list, ruta: Path) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with ruta.open("w", encoding="utf-8") as f:
        for e in ejemplos:
            f.write(json.dumps(e.to_dict(), ensure_ascii=False) + "\n")


def cargar_jsonl_retrieval(ruta: Path) -> list[EjemploRetrieval]:
    if not ruta.exists():
        return []
    out: list[EjemploRetrieval] = []
    with ruta.open(encoding="utf-8") as f:
        for linea in f:
            linea = linea.strip()
            if not linea:
                continue
            d = json.loads(linea)
            out.append(EjemploRetrieval(**d))
    return out


def cargar_jsonl_contrastivo(ruta: Path) -> list[EjemploContrastivo]:
    if not ruta.exists():
        return []
    out: list[EjemploContrastivo] = []
    with ruta.open(encoding="utf-8") as f:
        for linea in f:
            linea = linea.strip()
            if not linea:
                continue
            d = json.loads(linea)
            out.append(EjemploContrastivo(**d))
    return out


