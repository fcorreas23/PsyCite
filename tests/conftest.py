"""Las pruebas corren en modo simulado (embeddings y modelo sin API, índice en datos/indice_simulado/).

Para correr los criterios de aceptación contra el índice real y Gemini:
    PRUEBAS_REALES=1 python -m pytest tests/test_aceptacion.py
"""
import os
import tempfile

# El registro de interacciones de las pruebas va a una carpeta temporal, no a logs/ del proyecto
os.environ.setdefault("PSYCITE_LOGS", tempfile.mkdtemp(prefix="psycite-logs-"))

if os.getenv("PRUEBAS_REALES") != "1":
    os.environ["RAG_SIMULADO"] = "1"
