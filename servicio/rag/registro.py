"""Logs JSON de una línea con trace_id (adaptado de Gate2/log_rag.py).

Nunca se registra el texto de la pregunta, de los fragmentos ni de la respuesta: solo largos, huellas
e ids de fragmento. Por defecto escribe a la consola; con RAG_LOGS=<ruta> también a ese archivo.
"""
import contextvars
import hashlib
import json
import logging
import os
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

trace_id_var = contextvars.ContextVar("trace_id", default=None)


class JsonFormatter(logging.Formatter):
    def format(self, record):
        payload = {
            "ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S"),
            "level": record.levelname,
            "msg": record.getMessage(),
            "trace_id": trace_id_var.get(),
        }
        if hasattr(record, "extra_data"):
            payload.update(record.extra_data)
        return json.dumps(payload, ensure_ascii=False)


def generar_huella(texto: str) -> str:
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()[:12]


def _crear_logger() -> logging.Logger:
    log = logging.getLogger("rag_psyringae")
    log.setLevel(logging.INFO)
    consola = logging.StreamHandler(sys.stdout)
    consola.setFormatter(JsonFormatter())
    log.handlers = [consola]
    if ruta := os.getenv("RAG_LOGS"):
        Path(ruta).parent.mkdir(parents=True, exist_ok=True)
        archivo = RotatingFileHandler(ruta, maxBytes=1_000_000, backupCount=3, encoding="utf-8")
        archivo.setFormatter(JsonFormatter())
        log.addHandler(archivo)
    log.propagate = False
    return log


logger = _crear_logger()


def evento(nombre: str, nivel: int = logging.INFO, **datos) -> None:
    logger.log(nivel, nombre, extra={"extra_data": {"evento": nombre, **datos}})
