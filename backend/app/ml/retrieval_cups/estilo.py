"""Banco de plantillas de estilo desde texto clínico real en español.

Fase 1 del plan: descargar CodiESP-P y MedProcNER (licencia CC-BY-4.0) y
extraer un banco de frases reales de historias clínicas en español que
mencionan procedimientos. Estas frases se usan como **plantillas de
estilo** (few-shot) para el generador sintético de la Fase 2: obligan a que
el texto generado suene a registro clínico real, no a paráfrasis trivial de la
descripción oficial del catálogo.

**Importante**: los códigos SNOMED-CT (MedProcNER) e ICD-10-PCS (CodiESP-P)
**NO** se usan como labels CUPS. Solo se usa el texto clínico real como estilo.
No existe cross-map oficial SNOMED-CT/ICD-10-PCS → CUPS colombiano.

El banco se persiste en JSON para no reparsear en cada ejecución. La descarga
es perezosa y se salta si no hay red (el banco queda vacío con un warning
documentado, y la Fase 2 puede seguir sin plantillas).
"""

from __future__ import annotations

import csv
import json
import re
import urllib.request
import zipfile
from dataclasses import asdict, dataclass
from pathlib import Path

# Corpus clínicos en español (CC-BY-4.0). Solo se usa el texto como estilo.
# La estructura de cada corpus se conoce explícitamente (no heurística).
CORPUS = {
    "medprocner": {
        "url": "https://zenodo.org/api/records/8224056/files/medprocner_gs_train+test+gazz+multilingual+crossmap_230808.zip/content",
        "zip": "medprocner.zip",
        # Tras descomprimir, la raíz de extracción es <destino>/medprocner/.
        "raiz_relativa": "medprocner",
        "dir_txt_train": "medprocner_train/txt",
        "tsv_train": "medprocner_train/tsv/medprocner_tsv_train_subtask2.tsv",
        "dir_txt_test": "medprocner_test/txt",
        "tsv_test": "medprocner_test/tsv/medprocner_tsv_test_subtask2.tsv",
        "code_system": "SNOMED-CT",
        "cita": "Lima-López et al. MedProcNER @ BioASQ 2023 (CLEF).",
    },
    "codiesp": {
        "url": "https://zenodo.org/api/records/3837305/files/codiesp.zip/content",
        "zip": "codiesp.zip",
        # CodiESP se descomprime a <destino>/final_dataset_v4_to_publish/.
        "raiz_relativa": "final_dataset_v4_to_publish",
        "dir_txt_train": "train/text_files",
        "tsv_train": "train/trainX.tsv",
        "dir_txt_test": "test/text_files",
        "tsv_test": "test/testX.tsv",
        "code_system": "ICD-10-PCS",
        "cita": "Miranda-Escalada et al. CodiEsp @ CLEF eHealth 2020.",
    },
}

DIR_CORPUS_DEFAULT = (
    Path(__file__).resolve().parents[4] / "others" / "data" / "cups_retrieval" / "corpus"
)

_SENT_SPLIT = re.compile(r"(?<=[.!?])\s+")
_MIN_SENT_LEN = 8
_MAX_SENT_LEN = 400


@dataclass(frozen=True)
class PlantillaEstilo:
    """Una frase clínica real que menciona un procedimiento."""

    fuente: str  # "medprocner" | "codiesp"
    article_id: str
    sentence: str
    mention: str  # span textual del procedimiento
    code: str  # SNOMED-CT o ICD-10-PCS (NO es CUPS; solo para trazabilidad)
    code_system: str

    def to_dict(self) -> dict:
        return asdict(self)


def descargar_corpus(
    nombre: str,
    *,
    destino: Path = DIR_CORPUS_DEFAULT,
    forzar: bool = False,
) -> Path:
    """Descarga y descomprime un corpus clínico si no está ya presente.

    Devuelve la ruta al directorio raíz útil (``raiz_relativa``). Lanza
    ``RuntimeError`` si la descarga falla y el corpus no existe localmente.
    """
    meta = CORPUS[nombre]
    destino.mkdir(parents=True, exist_ok=True)
    ruta_zip = destino / meta["zip"]
    raiz_util = destino / meta["raiz_relativa"]
    # Consideramos el corpus presente si su raíz útil tiene .txt en algún subárbol.
    if raiz_util.exists() and any(raiz_util.rglob("*.txt")) and not forzar:
        return raiz_util
    if not ruta_zip.exists() or forzar:
        print(f"Descargando {nombre} desde {meta['url']}...")
        urllib.request.urlretrieve(meta["url"], ruta_zip)
    print(f"Descomprimiendo {ruta_zip}...")
    with zipfile.ZipFile(ruta_zip) as z:
        z.extractall(destino)
    if not raiz_util.exists():
        raise RuntimeError(
            f"Tras descomprimir {ruta_zip} no se encontró la raíz útil {raiz_util}"
        )
    return raiz_util


def _leer_textos(directorio_txt: Path) -> dict[str, str]:
    """Mapea articleID → texto plano (.txt)."""
    textos: dict[str, str] = {}
    for ruta in directorio_txt.rglob("*.txt"):
        try:
            textos[ruta.stem] = ruta.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
    return textos


def _es_cabecera(fila: list[str]) -> bool:
    """Detecta si una fila TSV es cabecera (no datos)."""
    if not fila:
        return True
    return fila[0].lower() in {"filename", "articleid", "article_id"}


def _parse_medprocner_tsv(tsv: Path) -> list[dict[str, str]]:
    """MedProcNER subtask2: filename, label, start_span, end_span, text, code, ..."""
    filas: list[dict[str, str]] = []
    with tsv.open(encoding="utf-8", errors="ignore", newline="") as f:
        reader = csv.reader(f, delimiter="\t")
        for fila in reader:
            if len(fila) < 6 or _es_cabecera(fila):
                continue
            filas.append({
                "article_id": fila[0],
                "start": fila[2],
                "end": fila[3],
                "text_ref": fila[4],
                "code": fila[5],
            })
    return filas


def _parse_codiesp_x_tsv(tsv: Path) -> list[dict[str, str]]:
    """CodiEsp-X: articleID, label, ICD10-code, text-reference, reference-position."""
    filas: list[dict[str, str]] = []
    with tsv.open(encoding="utf-8", errors="ignore", newline="") as f:
        reader = csv.reader(f, delimiter="\t")
        for fila in reader:
            if len(fila) < 5 or _es_cabecera(fila):
                continue
            filas.append({
                "article_id": fila[0],
                "code": fila[2],
                "text_ref": fila[3],
                "position": fila[4],
            })
    return filas


def _frase_alrededor(texto: str, start: int, end: int) -> str | None:
    """Extrae la frase que contiene el span [start, end) del texto."""
    if start < 0 or end > len(texto) or start >= end:
        return None
    a = texto.rfind("\n", 0, start)
    a = 0 if a == -1 else a + 1
    b = texto.find("\n", end)
    b = len(texto) if b == -1 else b
    bloque = texto[a:b]
    rel_start = start - a
    for frag in _SENT_SPLIT.split(bloque):
        frag_start = bloque.find(frag)
        if frag_start != -1 and frag_start <= rel_start < frag_start + len(frag):
            frag = frag.strip()
            if _MIN_SENT_LEN <= len(frag) <= _MAX_SENT_LEN:
                return frag
    frag = bloque.strip()
    return frag if _MIN_SENT_LEN <= len(frag) <= _MAX_SENT_LEN else None


def _procesar_corpus(
    nombre: str, raiz: Path
) -> list[PlantillaEstilo]:
    meta = CORPUS[nombre]
    code_system = meta["code_system"]
    banco: list[PlantillaEstilo] = []

    def _procesar_split(tsv_path: Path, dir_txt: Path) -> None:
        if not tsv_path.exists() or not dir_txt.exists():
            return
        textos = _leer_textos(dir_txt)
        if not textos:
            return
        if nombre == "medprocner":
            filas = _parse_medprocner_tsv(tsv_path)
            for a in filas:
                try:
                    start, end = int(a["start"]), int(a["end"])
                except ValueError:
                    continue
                aid = a["article_id"]
                # MedProcNER TSV usa "S0004-..." pero los .txt pueden ser
                # "es-S0004-..." o "S0004-..."; probamos ambas formas.
                texto = textos.get(aid) or textos.get(f"es-{aid}")
                if not texto:
                    continue
                frase = _frase_alrededor(texto, start, end)
                if not frase:
                    continue
                banco.append(PlantillaEstilo(
                    fuente=nombre, article_id=aid, sentence=frase,
                    mention=(a["text_ref"] or texto[start:end]).strip(),
                    code=a["code"], code_system=code_system,
                ))
        else:  # codiesp
            filas = _parse_codiesp_x_tsv(tsv_path)
            for a in filas:
                try:
                    pos = a["position"].split(" ")
                    start, end = int(pos[0]), int(pos[1])
                except (ValueError, IndexError):
                    continue
                aid = a["article_id"]
                texto = textos.get(aid) or textos.get(f"es-{aid}")
                if not texto:
                    continue
                frase = _frase_alrededor(texto, start, end)
                if not frase:
                    continue
                banco.append(PlantillaEstilo(
                    fuente=nombre, article_id=aid, sentence=frase,
                    mention=(a["text_ref"] or texto[start:end]).strip(),
                    code=a["code"], code_system=code_system,
                ))

    _procesar_split(raiz / meta["tsv_train"], raiz / meta["dir_txt_train"])
    _procesar_split(raiz / meta["tsv_test"], raiz / meta["dir_txt_test"])
    return banco


def construir_banco_estilo(
    *,
    directorio_corpus: Path = DIR_CORPUS_DEFAULT,
) -> list[PlantillaEstilo]:
    """Construye el banco desde los corpus ya descomprimidos en disco."""
    banco: list[PlantillaEstilo] = []
    for nombre, meta in CORPUS.items():
        raiz = directorio_corpus / meta["raiz_relativa"]
        if not raiz.exists():
            continue
        banco.extend(_procesar_corpus(nombre, raiz))
    return banco


def guardar_banco(banco: list[PlantillaEstilo], ruta: Path) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(
        json.dumps(
            {
                "n_plantillas": len(banco),
                "licencia": "CC-BY-4.0 (CodiESP, MedProcNER)",
                "nota": "Texto clínico real en español usado solo como estilo; "
                "los códigos SNOMED-CT/ICD-10-PCS NO son labels CUPS.",
                "plantillas": [p.to_dict() for p in banco],
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


def cargar_banco(ruta: Path) -> list[PlantillaEstilo]:
    if not ruta.exists():
        return []
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    return [PlantillaEstilo(**p) for p in datos.get("plantillas", [])]


def construir_o_cargar(
    *,
    directorio_corpus: Path = DIR_CORPUS_DEFAULT,
    ruta_banco: Path | None = None,
    descargar: bool = True,
) -> list[PlantillaEstilo]:
    """Construye (o carga cacheado) el banco de plantillas de estilo."""
    ruta_banco = ruta_banco or (directorio_corpus / "banco_estilo.json")
    if ruta_banco.exists():
        return cargar_banco(ruta_banco)
    # Descarga (opcional) de los corpus que no estén presentes.
    if descargar:
        for nombre in CORPUS:
            raiz = directorio_corpus / CORPUS[nombre]["raiz_relativa"]
            if not raiz.exists():
                try:
                    descargar_corpus(nombre, destino=directorio_corpus)
                except Exception as exc:  # noqa: BLE001
                    print(f"[estilo] No se pudo descargar {nombre}: {exc}")
    banco = construir_banco_estilo(directorio_corpus=directorio_corpus)
    if banco:
        guardar_banco(banco, ruta_banco)
    else:
        print(
            "[estilo] Banco vacío: no hay corpus local y la descarga falló o "
            "se deshabilitó. La Fase 2 puede seguir sin plantillas (estilo genérico)."
        )
    return banco
