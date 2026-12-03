"""Un único formato de error para todo el servicio: {"codigo", "mensaje", "campos"?}.

Nunca se devuelve al cliente el valor recibido ni el mensaje de una excepción interna: la pregunta
puede traer datos personales y una excepción puede traer rutas o claves.
"""
import logging

from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger("servicio")

CODIGOS = {404: "no_encontrado", 405: "metodo_no_permitido", 503: "servicio_no_disponible"}


def error(estado, codigo, mensaje, **extra):
    contenido = {"codigo": codigo, "mensaje": mensaje, **extra}
    return JSONResponse(status_code=estado, content=contenido)


async def entrada_invalida(request, exc):
    campos = []
    for e in exc.errors():
        # Se descartan las posiciones numéricas: un cuerpo que no es JSON se informa como "cuerpo"
        partes = [p for p in e["loc"][1:] if isinstance(p, str)]
        campos.append({"campo": ".".join(partes) or "cuerpo", "problema": e["msg"]})
    return error(422, "entrada_invalida", "La peticion no cumple el formato esperado.", campos=campos)


async def error_http(request, exc):
    codigo = CODIGOS.get(exc.status_code, f"http_{exc.status_code}")
    return error(exc.status_code, codigo, str(exc.detail))


async def error_interno(request, exc):
    # Al registro va el tipo de excepción, nunca su mensaje
    logger.error("error interno en %s %s: %s", request.method, request.url.path, type(exc).__name__)
    return error(500, "error_interno", "Ocurrio un error inesperado.")


def registrar(app):
    app.add_exception_handler(RequestValidationError, entrada_invalida)
    app.add_exception_handler(StarletteHTTPException, error_http)
    app.add_exception_handler(Exception, error_interno)
