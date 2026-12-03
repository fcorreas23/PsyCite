"""Incorporar un paper al corpus en tres pasos, con una persona en el medio (RF-05):

  1. preparar(pdf): lee el PDF y, con Gemini, propone metadatos, fragmentos y ficha. Deja todo en
     datos/pendientes/<clave>/ con un revision.md. No toca el corpus ni el índice.
  2. Una persona revisa y corrige metadatos.json, fragmentos.json y ficha.json. revisar(carpeta)
     vuelve a validar y reescribe revision.md, sin API.
  3. aprobar(carpeta): valida otra vez y, si todo cumple, indexa los fragmentos nuevos, los agrega a
     chunks.jsonl, guarda la ficha en fichas.json, mueve el PDF a CARPETA_PDF y borra la carpeta pendiente.
     Si algo falla antes de indexar, no se escribe nada.
"""
import json
import shutil
from dataclasses import dataclass, field
from pathlib import Path

from pydantic import TypeAdapter, ValidationError

from servicio import config
from servicio.papers.fichas import CAMPOS, armar_ficha, extraer_ficha, ficha_md, guardar_fichas
from servicio.papers.fragmentos import (Fragmento, a_registro, asignar_ids, generar_fragmentos,
                                        validar_fragmentos)
from servicio.papers.fuente import Metadatos, armar_fuente, extraer_metadatos
from servicio.papers.pdf import paginas_pdf
from servicio.rag import indice
from servicio.rag.corpus import agregar_al_corpus, doi_en_corpus, leer_corpus
from servicio.rag.registro import evento

METADATOS, FRAGMENTOS, FICHA, REVISION = "metadatos.json", "fragmentos.json", "ficha.json", "revision.md"


@dataclass
class Revision:
    """Resultado de validar una carpeta pendiente. bloqueantes impiden aprobar; avisos no."""
    bloqueantes: list[str] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    fuente: dict | None = None
    fragmentos: list[dict] = field(default_factory=list)
    problemas_fragmentos: dict[str, list[str]] = field(default_factory=dict)
    ficha: dict | None = None
    paginas: list[str] = field(default_factory=list)

    @property
    def aprobable(self) -> bool:
        return not self.bloqueantes and not self.problemas_fragmentos


# ---------------------------------------------------------------------------
# 1. Preparar
# ---------------------------------------------------------------------------
def preparar(pdf: Path, ruta_metadatos: Path | None = None, simulado: bool = False) -> Path:
    """Propone metadatos, fragmentos y ficha para el PDF. Devuelve la carpeta pendiente."""
    paginas = paginas_pdf(pdf.read_bytes())
    meta = (json.loads(ruta_metadatos.read_text(encoding="utf-8")) if ruta_metadatos
            else extraer_metadatos(paginas, simulado))
    fuente = armar_fuente(_completar(meta), pdf.name)
    fragmentos = generar_fragmentos(fuente, paginas, simulado)
    campos = extraer_ficha(fuente, paginas, simulado)

    carpeta = config.DIR_PENDIENTES / (fuente["key"] if "completar" not in fuente["key"] else pdf.stem)
    carpeta.mkdir(parents=True, exist_ok=True)
    if pdf.resolve() != (carpeta / pdf.name).resolve():
        shutil.copy2(pdf, carpeta / pdf.name)
    _escribir_json(carpeta / METADATOS, meta)
    _escribir_json(carpeta / FRAGMENTOS, {"fragmentos": fragmentos})
    _escribir_json(carpeta / FICHA, {"modelo": "simulado" if simulado else config.MODELO_GENERACION, **campos})
    evento("paper_preparado", carpeta=carpeta.name, n_fragmentos=len(fragmentos), paginas=len(paginas))
    return carpeta


def _completar(meta: dict) -> dict:
    """Valores de relleno para armar la fuente aunque los metadatos aún estén incompletos."""
    return {"authors": "COMPLETAR A", "year": 2000, "cite": "COMPLETAR", "title": "COMPLETAR",
            **{k: v for k, v in meta.items() if v not in (None, "")}}


def _escribir_json(ruta: Path, datos) -> None:
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# 2. Revisar
# ---------------------------------------------------------------------------
def revisar(carpeta: Path) -> Revision:
    """Valida la carpeta pendiente con las mismas reglas que aprobar() y escribe revision.md."""
    r = Revision()
    pdfs = sorted(carpeta.glob("*.pdf"))
    if len(pdfs) != 1:
        r.bloqueantes.append(f"la carpeta debe tener exactamente un PDF y tiene {len(pdfs)}")
        return _escribir_revision(carpeta, r)
    r.paginas = paginas_pdf(pdfs[0].read_bytes())

    try:
        meta = Metadatos.model_validate(_leer_json(carpeta / METADATOS)).model_dump()
    except (ValidationError, ValueError) as error:
        r.bloqueantes += _errores(METADATOS, error)
        return _escribir_revision(carpeta, r)
    if "COMPLETAR" in json.dumps(meta):
        r.bloqueantes.append(f"{METADATOS}: hay campos con COMPLETAR")
    if doi_en_corpus(meta.get("doi")):
        r.bloqueantes.append(f"el DOI {meta['doi']} ya está en el corpus")
    if not meta.get("doi"):
        r.avisos.append("sin DOI: los fragmentos se pueden consultar, pero la publicación no tendrá ficha")
    r.fuente = armar_fuente(meta, pdfs[0].name)

    try:
        crudos = _leer_json(carpeta / FRAGMENTOS)
        crudos = crudos.get("fragmentos", []) if isinstance(crudos, dict) else crudos
        validos = TypeAdapter(list[Fragmento]).validate_python(crudos)
    except (ValidationError, ValueError) as error:
        r.bloqueantes += _errores(FRAGMENTOS, error)
        return _escribir_revision(carpeta, r)
    if not validos:
        r.bloqueantes.append(f"{FRAGMENTOS}: no hay fragmentos")
    r.fragmentos = asignar_ids([f.model_dump() for f in validos], r.fuente["key"])
    r.problemas_fragmentos = validar_fragmentos(r.fragmentos, r.fuente, leer_corpus())

    if meta.get("doi"):
        try:
            campos = _leer_json(carpeta / FICHA)
            faltan = [c for c in CAMPOS if not isinstance(campos.get(c), dict)]
            if faltan:
                raise ValueError(f"faltan los campos {faltan}")
            r.ficha = armar_ficha(r.fuente, r.paginas, campos, campos.get("modelo", "desconocido"))
            r.avisos += [f"ficha: {p}" for p in r.ficha["revisar"]]
        except (ValueError, KeyError, TypeError) as error:
            r.bloqueantes.append(f"{FICHA}: {error}")
    return _escribir_revision(carpeta, r)


def _leer_json(ruta: Path):
    if not ruta.exists():
        raise ValueError(f"no existe {ruta.name}")
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ValueError(f"{ruta.name} no es un JSON válido (línea {error.lineno})") from error


def _errores(archivo: str, error: Exception) -> list[str]:
    if isinstance(error, ValidationError):
        return [f"{archivo}: `{'.'.join(map(str, e['loc']))}` {e['msg']}" for e in error.errors()]
    return [f"{archivo}: {error}"]


def _escribir_revision(carpeta: Path, r: Revision) -> Revision:
    estado = "lista para aprobar" if r.aprobable else "con problemas por corregir"
    lineas = [f"# Revisión de {carpeta.name}: {estado}", ""]
    if r.fuente:
        lineas += [f"Fuente: {r.fuente['reference']}", ""]
    lineas += [f"- **{p}**" for p in r.bloqueantes] + [f"- {p}" for p in r.avisos]
    if r.fragmentos:
        lineas += ["", f"## Fragmentos: {len(r.fragmentos)}, {len(r.problemas_fragmentos)} con problemas", "",
                   "Revisa en cada uno que la cifra lleve su denominador y su ámbito, y que `limits` diga lo "
                   "que el fragmento NO permite afirmar.", ""]
        for f in r.fragmentos:
            problemas = r.problemas_fragmentos.get(f["id"], [])
            lineas += [f"### {f['id']} ({'PROBLEMAS' if problemas else 'ok'})", "",
                       f"**{f['claim_type']} / {f['evidence_type']}** · {len(f['text'].split())} palabras · "
                       f"PG: {', '.join(f['phylogroups']) or '—'} · hosts: {', '.join(f['hosts']) or '—'}", "",
                       f["text"], "", f"**Limits:** {f['limits'] or '— (sin advertencia)'}", ""]
            lineas += [f"- **{p}**" for p in problemas] + ([""] if problemas else [])
    if r.ficha:
        lineas += ["## Ficha", ""] + ficha_md(r.fuente["doi"], r.ficha)
    (carpeta / REVISION).write_text("\n".join(lineas) + "\n", encoding="utf-8")
    return r


# ---------------------------------------------------------------------------
# 3. Aprobar
# ---------------------------------------------------------------------------
class NoAprobable(Exception):
    pass


def aprobar(carpeta: Path, simulado: bool = False) -> dict:
    """Incorpora el paper: índice, corpus, ficha y PDF. Lanza NoAprobable si la revisión no pasa."""
    r = revisar(carpeta)
    if not r.aprobable:
        raise NoAprobable(f"hay problemas por corregir; ver {carpeta / REVISION}")
    if not simulado and not config.hay_clave():
        raise NoAprobable("falta GEMINI_API_KEY en .env para indexar los fragmentos")

    registros = [a_registro(f, r.fuente) for f in r.fragmentos]
    vector_store = indice.cargar_vectorstore(simulado)
    if vector_store._collection.count() == 0 and not simulado:
        raise NoAprobable("el índice está vacío: corre primero `python gestionar.py indexar`")
    indice.agregar_fragmentos(vector_store, registros, simulado)   # si falla, no se escribió nada
    agregar_al_corpus(registros)
    if r.ficha:
        guardar_fichas({r.fuente["doi"]: r.ficha})

    config.CARPETA_PDF.mkdir(parents=True, exist_ok=True)
    destino = config.CARPETA_PDF / r.fuente["file"]
    if not destino.exists():
        shutil.copy2(carpeta / r.fuente["file"], destino)
    shutil.rmtree(carpeta)
    evento("paper_aprobado", clave=r.fuente["key"], n_fragmentos=len(registros), con_ficha=bool(r.ficha))
    return {"clave": r.fuente["key"], "fragmentos": len(registros), "ficha": bool(r.ficha), "pdf": destino}
