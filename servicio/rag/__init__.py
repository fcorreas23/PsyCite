"""RAG sobre el corpus de publicaciones de Pseudomonas syringae (datos/corpus/chunks.jsonl).

Adapta piezas del Gate 2 del curso (proyecto_core/src/Gate2) en vez de importarlas, porque allá el
prompt es sobre Git y log_rag.py escribe en proyecto_core/docs al importarse. Cada módulo indica de
qué archivo de Gate2 viene cada función.

    corpus.py     leer, agregar y auditar el corpus          (rag_indexer.verificar_integridad)
    seguridad.py  prompt, delimitación y filtro de inyección (prevencion_prompt_inyection.py)
    registro.py   logs JSON con trace_id y huellas          (log_rag.py)
    indice.py     embeddings, Chroma, indexación por lotes  (rag_indexer.indexar_corpus)
    consulta.py   recuperar, filtrar, generar y citar       (logging_rag.py, servicio_rag.py)
    simulado.py   embeddings y modelo sin API, para pruebas (servicio_rag.py --simulado)
"""
