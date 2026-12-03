"""Embeddings, índice Chroma persistido e indexación por lotes (adaptado de Gate2/rag_indexer.py).

Igual que en Gate2:
  - ids fijos: el id de cada fragmento ("correa-01"...). Reindexar REEMPLAZA en vez de duplicar.
  - lotes de 90 con espera de 61 s y reintentos ante 429 (plan gratuito: 100 embeddings/minuto);
    con 82 fragmentos basta un lote.
  - auditoría del corpus antes de llamar a la API.
Distinto de Gate2: no hay splitter (el corpus ya viene en fragmentos atómicos) y los metadatos se
aplanan a texto porque Chroma no acepta listas ni None.
"""
import time
from pathlib import Path

from langchain_chroma import Chroma
from langchain_core.documents import Document

from servicio import config
from servicio.rag.corpus import a_metadatos, leer_corpus, verificar_integridad
from servicio.rag.registro import evento

TAMANO_LOTE = 90
ESPERA_ENTRE_LOTES = 61  # segundos
MAX_REINTENTOS = 4


def crear_embeddings(simulado: bool):
    if simulado:
        from servicio.rag.simulado import EmbeddingLexico
        return EmbeddingLexico()
    from langchain_google_genai import GoogleGenerativeAIEmbeddings
    return GoogleGenerativeAIEmbeddings(model=config.MODELO_EMBEDDINGS)


def cargar_vectorstore(simulado: bool, directorio: Path | None = None) -> Chroma:
    directorio = directorio or (config.INDICE_SIMULADO if simulado else config.INDICE_REAL)
    return Chroma(
        collection_name=config.COLECCION,
        persist_directory=str(directorio),
        embedding_function=crear_embeddings(simulado),
        collection_metadata={"hnsw:space": "cosine"},
    )


def a_documentos(fragmentos: list[dict]) -> tuple[list[Document], list[str]]:
    documentos = [Document(page_content=f["text"], metadata=a_metadatos(f)) for f in fragmentos]
    return documentos, [f["id"] for f in fragmentos]


def _agregar_por_lotes(vector_store: Chroma, documentos: list[Document], ids: list[str], simulado: bool) -> None:
    espera = 0 if simulado else ESPERA_ENTRE_LOTES
    for inicio in range(0, len(documentos), TAMANO_LOTE):
        if inicio > 0 and espera:
            print(f"Esperando {espera}s por el límite de la API...")
            time.sleep(espera)
        fin = inicio + TAMANO_LOTE
        for intento in range(1, MAX_REINTENTOS + 1):
            try:
                vector_store.add_documents(documents=documentos[inicio:fin], ids=ids[inicio:fin])
                break
            except Exception as error:
                mensaje = str(error)
                if "per day" in mensaje:
                    raise RuntimeError(
                        "Se agotó la cuota DIARIA de embeddings del plan gratuito. "
                        "Vuelve a intentarlo mañana o usa otra API key."
                    ) from error
                if "RESOURCE_EXHAUSTED" not in mensaje or intento == MAX_REINTENTOS:
                    raise
                print(f"Cuota agotada (429). Reintento {intento}/{MAX_REINTENTOS - 1} en {ESPERA_ENTRE_LOTES}s...")
                time.sleep(ESPERA_ENTRE_LOTES)
        print(f"Indexados {min(fin, len(documentos))}/{len(documentos)} fragmentos")


def indexar(simulado: bool, directorio: Path | None = None) -> Chroma:
    """Audita el corpus y lo agrega al índice por lotes. Devuelve el vector store."""
    fragmentos = leer_corpus()
    verificar_integridad(fragmentos)
    documentos, ids = a_documentos(fragmentos)
    vector_store = cargar_vectorstore(simulado, directorio)
    inicio_total = time.perf_counter()
    _agregar_por_lotes(vector_store, documentos, ids, simulado)

    # Fragmentos que ya no están en el corpus (se borraron o renombraron a mano)
    sobrantes = sorted(set(vector_store.get(include=[])["ids"]) - set(ids))
    if sobrantes:
        vector_store.delete(ids=sobrantes)
        print(f"Eliminados {len(sobrantes)} fragmentos que ya no están en el corpus: {sobrantes}")

    evento("indice_actualizado", n_fragmentos=vector_store._collection.count(), simulado=simulado,
           indexacion_ms=round((time.perf_counter() - inicio_total) * 1000, 1))
    return vector_store


def agregar_fragmentos(vector_store: Chroma, fragmentos: list[dict], simulado: bool) -> None:
    """Indexa solo estos fragmentos (los de un paper nuevo), sin tocar el resto del índice."""
    documentos, ids = a_documentos(fragmentos)
    inicio = time.perf_counter()
    _agregar_por_lotes(vector_store, documentos, ids, simulado)
    evento("fragmentos_agregados", n_agregados=len(ids), ids=ids, simulado=simulado,
           indexacion_ms=round((time.perf_counter() - inicio) * 1000, 1))
