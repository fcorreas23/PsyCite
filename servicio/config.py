"""Rutas, modelos y variables de entorno: lo que antes estaba repartido entre varios módulos.

Los demás módulos leen estos valores como config.X en el momento de usarlos (no los copian al importar),
así las pruebas pueden redirigir una ruta con monkeypatch en un solo lugar.

Variables de .env:
    GEMINI_API_KEY      clave de Gemini (obligatoria salvo en modo simulado)
    RAG_SIMULADO=1      embeddings y modelo sin API, para pruebas y demos
    RAG_LOGS=ruta       además de la consola, escribe los logs JSON en ese archivo
    MODELO_GENERACION   modelo para redactar fragmentos y fichas (por defecto el de las consultas)
    CARPETA_PDF         dónde se guardan los PDF del corpus (por defecto datos/pdfs/)
    PUERTO              puerto del servicio (por defecto 8001; el 8000 lo usa PsyTyper)
    PSYCITE_LOGS        carpeta del registro de interacciones (por defecto logs/)
    REGISTRAR_INTERACCIONES=0   desactiva el registro de interacciones
"""
import os
from pathlib import Path

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parents[1]
load_dotenv(RAIZ / ".env")

DATOS = RAIZ / "datos"
RUTA_CORPUS = DATOS / "corpus" / "chunks.jsonl"     # el corpus: un fragmento por línea
ARCHIVO_FICHAS = DATOS / "fichas" / "fichas.json"   # las fichas por DOI que sirve la API
DIR_PENDIENTES = DATOS / "pendientes"               # papers preparados que esperan revisión (fuera de git)
CARPETA_PDF = Path(os.getenv("CARPETA_PDF") or DATOS / "pdfs").expanduser()
INDICE_REAL = DATOS / "indice"
INDICE_SIMULADO = DATOS / "indice_simulado"

MODELO_CHAT = "gemini-3.5-flash-lite"
MODELO_GENERACION = os.getenv("MODELO_GENERACION", MODELO_CHAT)
MODELO_EMBEDDINGS = "models/gemini-embedding-001"
COLECCION = "psyringae_v1"

# 8001 y no el 8000 de uvicorn, que ocupa PsyTyper en la misma máquina
PUERTO = int(os.getenv("PUERTO", "8001"))


# Registro de interacciones con la API (servicio/interacciones.py): logs/interacciones/AAAA-MM-DD.jsonl
DIR_LOGS = Path(os.getenv("PSYCITE_LOGS") or RAIZ / "logs").expanduser()


def registrar_interacciones() -> bool:
    return os.getenv("REGISTRAR_INTERACCIONES", "1").strip().lower() not in ("0", "false", "no")


def modo_simulado() -> bool:
    return os.getenv("RAG_SIMULADO", "").strip().lower() in ("1", "true", "si", "sí")


def hay_clave() -> bool:
    return bool(os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY"))
