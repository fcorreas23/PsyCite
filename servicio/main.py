"""La API: responde preguntas sobre las publicaciones del corpus y entrega la ficha de cada una.

Solo lee. Los papers nuevos se incorporan con `python gestionar.py agregar`, no por la API.
El RAG se importa dentro de /consultas para que /salud y /ficha funcionen aunque falte el índice.
"""
from typing import Annotated

from fastapi import FastAPI, HTTPException, Path

from servicio import interacciones
from servicio.errores import registrar
from servicio.esquemas import Consulta, ErrorRespuesta, FichaPublicacion, Respuesta
from servicio.papers.fichas import CAMPOS, cargar_fichas

app = FastAPI(
    title="PsyCite — literatura del complejo Pseudomonas syringae",
    version="0.5.0",
    description="Responde preguntas sobre las publicaciones del complejo Pseudomonas syringae con RAG sobre "
                "un corpus de fragmentos citados (datos/corpus/chunks.jsonl), y entrega la ficha estructurada "
                "de cada publicación (datos/fichas/fichas.json).",
)
registrar(app)
app.middleware("http")(interacciones.middleware)

ERROR_404 = {404: {"model": ErrorRespuesta, "description": "La publicacion no esta indexada."}}
ERROR_422 = {422: {"model": ErrorRespuesta, "description": "Entrada invalida."}}
ERROR_503 = {503: {"model": ErrorRespuesta, "description": "Indice, clave o modelo no disponibles."}}

# Un DOI siempre empieza con "10.", un registrante de 4 a 9 dígitos, "/" y un sufijo sin espacios
PATRON_DOI = r"^10\.\d{4,9}/\S+$"


@app.get("/salud", tags=["sistema"], summary="Comprobar el servicio")
def salud():
    return {"estado": "ok"}


@app.post(
    "/consultas",
    response_model=Respuesta,
    tags=["consultas"],
    summary="Consultar las publicaciones",
    responses={**ERROR_422, **ERROR_503},
)
def consultar(consulta: Consulta):
    """Devuelve la respuesta con citas [n] y, para cada cita, la publicación, el fragmento y su alcance
    (RF-01, RF-02). El campo "contexto" es opcional: enfoca la respuesta en una muestra ya analizada."""
    from servicio.rag.consulta import ServicioNoDisponible, responder
    try:
        texto, fuentes = responder(consulta.pregunta, consulta.contexto)
    except ServicioNoDisponible as error:
        interacciones.anotar(resultado="no_disponible")
        raise HTTPException(503, f"servicio de consultas no disponible: {error}")
    return Respuesta(respuesta=texto, fuentes=fuentes)


@app.get(
    "/publicaciones/{doi:path}/ficha",
    response_model=FichaPublicacion,
    tags=["publicaciones"],
    summary="Ficha estructurada de una publicación",
    responses={**ERROR_404, **ERROR_422},
)
def ficha_publicacion(
    doi: Annotated[str, Path(pattern=PATRON_DOI, description="DOI de la publicación.",
                             examples=["10.3390/plants15040552"])],
):
    """Devuelve organismo, hospedero, método, genes o partidores y resultado, cada uno con su página (RF-04)."""
    registro = cargar_fichas().get(doi.lower())
    interacciones.anotar(entrada_len=len(doi))
    interacciones.accion("buscar_ficha", {"doi": doi.lower()},
                         "no indexada" if registro is None else "encontrada")
    if registro is None:
        interacciones.anotar(resultado="no_encontrada")
        raise HTTPException(404, "publicacion no indexada")
    interacciones.anotar(resultado="encontrada")
    campos = {c: {"valor": registro[c]["valor"], "pagina": registro[c]["pagina"]} for c in CAMPOS}
    return FichaPublicacion(doi=doi, titulo=registro["titulo"], **campos)
