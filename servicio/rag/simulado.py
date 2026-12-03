"""Modo simulado (RAG_SIMULADO=1): embeddings y modelo sin API ni costo, para pytest y demos.

Sigue la idea de Gate2/servicio_rag.py --simulado, pero con piezas que sí dependen del texto:
  - EmbeddingLexico: bolsa de palabras con hashing. A diferencia de DeterministicFakeEmbedding, dos
    textos que comparten términos (syringae, Prunus, syrB...) quedan cerca, así la recuperación
    simulada tiene sentido y las pruebas son estables.
  - modelo_extractivo: lee el prompt, y si algún fragmento comparte al menos 2 términos con la pregunta
    devuelve su primera oración con la cita [n]; si no, responde SIN_INFORMACION.
Nunca mezcles el índice simulado con el real: las dimensiones y el espacio vectorial son distintos.
"""
import hashlib
import math
import re

from langchain_core.embeddings import Embeddings
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda

from servicio.rag.seguridad import SIN_INFORMACION, normalizar

DIMENSION = 512
MIN_TERMINOS_COMUNES = 2
VACIAS = {
    "para", "como", "cual", "cuales", "donde", "sobre", "entre", "desde", "esta", "este", "estos",
    "that", "with", "from", "this", "were", "which", "their", "than", "into", "also", "have",
    "describen", "describe", "dice", "segun", "existe", "existen", "tiene", "tienen", "puede",
}


def terminos(texto: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]+", normalizar(texto)) if len(t) >= 4 and t not in VACIAS}


class EmbeddingLexico(Embeddings):
    def _vector(self, texto: str) -> list[float]:
        v = [0.0] * DIMENSION
        for t in terminos(texto):
            v[int(hashlib.md5(t.encode()).hexdigest(), 16) % DIMENSION] += 1.0
        norma = math.sqrt(sum(x * x for x in v)) or 1.0
        return [x / norma for x in v]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vector(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vector(text)


def _responder(mensajes) -> AIMessage:
    humano = mensajes[-1].content
    pregunta = humano.rsplit("Pregunta:", 1)[1]
    # La última "<contexto>": la primera aparece en la instrucción de la plantilla
    contexto = humano.rsplit("<contexto>", 1)[1].split("</contexto>", 1)[0]
    bloques = re.findall(r"^\[(\d+)\] \([^)]*\) (.+?)(?=\n\n\[\d+\] |\Z)", contexto.strip(), flags=re.M | re.S)
    de_pregunta = terminos(pregunta)
    partes = []
    for n, texto in bloques:
        if len(de_pregunta & terminos(texto)) >= MIN_TERMINOS_COMUNES:
            primera = re.split(r"(?<!\bal)(?<=\.)\s+(?=[A-Z])", texto.split("\nAlcance:")[0].strip(), maxsplit=1)[0]
            alcance = re.search(r"\nAlcance: (.+)", texto)
            partes.append(f"[SIMULADO] {primera} [{n}]" + (f" Alcance: {alcance.group(1)} [{n}]" if alcance else ""))
    contenido = " ".join(partes[:2]) or SIN_INFORMACION
    n_entrada = sum(len(m.content) for m in mensajes) // 4
    return AIMessage(content=contenido, usage_metadata={
        "input_tokens": n_entrada, "output_tokens": len(contenido) // 4,
        "total_tokens": n_entrada + len(contenido) // 4,
    })


modelo_extractivo = RunnableLambda(_responder, name="modelo_extractivo_simulado")
