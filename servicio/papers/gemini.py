"""Llamada a Gemini con salida estructurada (un modelo de pydantic) y reintentos ante 429."""
import time

from servicio import config
from servicio.rag.registro import evento, generar_huella

ESPERA_429 = 61   # segundos: el plan gratuito limita por minuto
MAX_REINTENTOS = 4


class CuotaDiariaAgotada(RuntimeError):
    pass


def invocar(esquema, sistema: str, humano: str):
    """Devuelve una instancia de `esquema`. Ante 429 espera y reintenta; si se agotó la cuota del día, avisa."""
    from langchain_google_genai import ChatGoogleGenerativeAI
    modelo = ChatGoogleGenerativeAI(model=config.MODELO_GENERACION).with_structured_output(esquema)
    for intento in range(1, MAX_REINTENTOS + 1):
        try:
            resultado = modelo.invoke([("system", sistema), ("human", humano)])
            evento("generacion", esquema=esquema.__name__, chars_entrada=len(humano),
                   entrada_hash=generar_huella(humano), modelo=config.MODELO_GENERACION)
            return resultado
        except Exception as error:
            mensaje = str(error)
            if "per day" in mensaje:
                raise CuotaDiariaAgotada("Se agotó la cuota DIARIA de Gemini; vuelve a intentarlo mañana.") from error
            if "RESOURCE_EXHAUSTED" not in mensaje or intento == MAX_REINTENTOS:
                raise
            print(f"  cuota agotada (429); reintento {intento}/{MAX_REINTENTOS - 1} en {ESPERA_429}s")
            time.sleep(ESPERA_429)
