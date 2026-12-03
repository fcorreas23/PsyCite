"""Lectura, escritura y auditoría del corpus (datos/corpus/chunks.jsonl). Solo usa la biblioteca estándar.

El corpus ya viene en fragmentos atómicos (50 a 230 palabras, cada uno con su cita dentro del texto),
así que NO se pasa por un splitter: cada línea es un fragmento y su "id" es el id en Chroma.
chunks.jsonl es la única fuente del corpus: los papers nuevos se agregan al final (agregar_al_corpus).
"""
import json

from servicio import config

CAMPOS_OBLIGATORIOS = ("id", "text", "claim_type", "evidence_type", "source")
# El DOI no es obligatorio: la tabla de genomas y Scortichini et al. (2003) no tienen
CAMPOS_FUENTE = ("cite", "title")


def leer_corpus() -> list[dict]:
    if not config.RUTA_CORPUS.exists():
        return []
    with open(config.RUTA_CORPUS, encoding="utf-8") as f:
        return [json.loads(linea) for linea in f if linea.strip()]


def agregar_al_corpus(registros: list[dict]) -> None:
    config.RUTA_CORPUS.parent.mkdir(parents=True, exist_ok=True)
    with open(config.RUTA_CORPUS, "a", encoding="utf-8") as f:
        for r in registros:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def doi_en_corpus(doi: str | None) -> bool:
    return bool(doi) and any((f["source"].get("doi") or "").lower() == doi.lower() for f in leer_corpus())


def verificar_integridad(fragmentos: list[dict]) -> None:
    """Audita el corpus antes de gastar embeddings (adaptado de Gate2/rag_indexer.verificar_integridad).
    Ids o textos vacíos, ids repetidos y fuentes sin cita o título -> error. Textos repetidos -> aviso."""
    if not fragmentos:
        raise ValueError("El corpus está vacío.")
    incompletos = [
        f.get("id", f"linea_{i}") for i, f in enumerate(fragmentos, start=1)
        if any(not f.get(c) for c in CAMPOS_OBLIGATORIOS) or not str(f.get("text", "")).strip()
    ]
    if incompletos:
        raise ValueError(f"Fragmentos con campos obligatorios vacíos: {incompletos}")

    ids = [f["id"] for f in fragmentos]
    repetidos = sorted({i for i in ids if ids.count(i) > 1})
    if repetidos:
        raise ValueError(f"Ids repetidos (Chroma sobrescribiría uno con otro): {repetidos}")

    sin_fuente = [f["id"] for f in fragmentos if any(not f["source"].get(c) for c in CAMPOS_FUENTE)]
    if sin_fuente:
        raise ValueError(f"Fragmentos sin cita o título en 'source': {sin_fuente}")

    textos = [f["text"] for f in fragmentos]
    if len(textos) != len(set(textos)):
        print(f"Advertencia: {len(textos) - len(set(textos))} fragmento(s) con texto duplicado.")


def a_metadatos(fragmento: dict) -> dict:
    """Metadatos planos para Chroma: solo str/int, sin None ni listas.
    'limits' viaja siempre (vacío si no hay) porque llega al prompt junto con el texto."""
    fuente = fragmento["source"]
    return {
        "fragmento_id": fragmento["id"],
        "claim_type": fragmento["claim_type"],
        "evidence_type": fragmento["evidence_type"],
        "topics": "; ".join(fragmento.get("topics") or []),
        "phylogroups": "; ".join(fragmento.get("phylogroups") or []),
        "hosts": "; ".join(fragmento.get("hosts") or []),
        "limits": fragmento.get("limits") or "",
        "cita": fuente["cite"],
        "titulo": fuente["title"],
        "doi": fuente.get("doi") or "",
        "revista": fuente.get("journal") or "",
        "tipo_fuente": fuente.get("type") or "",
        "locator": fuente.get("locator") or "",
        "anio": int(fuente.get("year") or 0),
        "corpus": fragmento.get("corpus", ""),
    }
