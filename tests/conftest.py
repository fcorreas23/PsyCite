"""Las pruebas corren en modo simulado (embeddings y modelo sin API, índice en datos/indice_simulado/).

Para correr los criterios de aceptación contra el índice real y Gemini:
    PRUEBAS_REALES=1 python -m pytest tests/test_aceptacion.py
"""
import os

if os.getenv("PRUEBAS_REALES") != "1":
    os.environ["RAG_SIMULADO"] = "1"
