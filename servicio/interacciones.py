"""Registro de interacciones con la API: una línea JSON por petición, en logs/interacciones/AAAA-MM-DD.jsonl.

Registra POST /consultas y GET /publicaciones/{doi}/ficha. Cada línea dice quién preguntó (session_id, del
encabezado X-Session-Id), qué pasos se dieron (acciones: filtros, búsqueda, generación, verificación de
citas) y cómo terminó (resultado, estado HTTP, fragmentos citados, duración).

Igual que los logs de eventos (rag/registro.py), nunca guarda el texto de la pregunta, del contexto ni de
la respuesta: solo largos y huellas. Si el archivo no se puede escribir, la petición responde igual.

Variables de .env:
    PSYCITE_LOGS=ruta            carpeta de logs (por defecto logs/ en la raíz del proyecto)
    REGISTRAR_INTERACCIONES=0    desactiva el registro
"""
import contextvars
import json
import re
import threading
import time
from datetime import datetime, timezone

from servicio import config
from servicio.rag.registro import evento

RUTAS = ("/consultas", "/publicaciones/")
ENCABEZADO_SESION = "x-session-id"
SESION_ANONIMA = "anonima"
# El id de sesión llega de afuera: solo se acepta uno corto y sin caracteres raros, para que no meta texto libre
PATRON_SESION = re.compile(r"^[A-Za-z0-9_.\-]{1,64}$")

# Orden de los campos en cada línea; los que faltan no se escriben
CAMPOS = ("timestamp", "session_id", "trace_id", "metodo", "endpoint", "entrada_len", "entrada_hash",
          "contexto_len", "acciones", "resultado", "estado", "fuentes", "respuesta_len", "respuesta_hash",
          "duracion_ms", "simulado")

_actual: contextvars.ContextVar[dict | None] = contextvars.ContextVar("interaccion", default=None)
_candado = threading.Lock()


def sesion_de(valor: str | None) -> str:
    return valor if valor and PATRON_SESION.match(valor) else SESION_ANONIMA


def anotar(**datos) -> None:
    """Agrega campos a la interacción en curso. Fuera de una petición registrada no hace nada."""
    if (registro := _actual.get()) is not None:
        registro.update(datos)


def accion(herramienta: str, argumentos: dict | None = None, observacion: str = "") -> None:
    """Agrega un paso a las acciones de la interacción en curso."""
    if (registro := _actual.get()) is not None:
        registro["acciones"].append(
            {"herramienta": herramienta, "argumentos": argumentos or {}, "observacion": observacion})


def archivo_del_dia(timestamp: str):
    return config.DIR_LOGS / "interacciones" / f"{timestamp[:10]}.jsonl"


def escribir(registro: dict) -> None:
    if not config.registrar_interacciones():
        return
    linea = json.dumps({c: registro[c] for c in CAMPOS if c in registro}, ensure_ascii=False) + "\n"
    try:
        archivo = archivo_del_dia(registro["timestamp"])
        archivo.parent.mkdir(parents=True, exist_ok=True)
        with _candado, open(archivo, "a", encoding="utf-8") as f:
            f.write(linea)
    except OSError as error:
        evento("interaccion_no_registrada", tipo_error=type(error).__name__)


async def middleware(request, call_next):
    """Abre el registro antes del endpoint y lo escribe con el estado HTTP al terminar (también en 422 y 500)."""
    if not request.url.path.startswith(RUTAS):
        return await call_next(request)
    registro = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "session_id": sesion_de(request.headers.get(ENCABEZADO_SESION)),
        "metodo": request.method,
        "endpoint": request.url.path,
        "acciones": [],
    }
    token = _actual.set(registro)
    inicio = time.perf_counter()
    estado = 500
    try:
        respuesta = await call_next(request)
        estado = respuesta.status_code
        return respuesta
    finally:
        _actual.reset(token)
        registro["estado"] = estado
        registro["duracion_ms"] = round((time.perf_counter() - inicio) * 1000, 1)
        registro.setdefault("resultado", {422: "entrada_invalida", 500: "error_interno"}.get(estado, f"http_{estado}"))
        escribir(registro)
