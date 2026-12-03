"""Incorporar un PDF al corpus: lo usa gestionar.py, nunca la API (la API solo lee).

    pdf.py         texto por página del PDF y texto para el modelo, sin bibliografía
    gemini.py      llamada a Gemini con salida estructurada y reintentos ante 429
    fuente.py      metadatos bibliográficos del paper y su registro "source"
    fragmentos.py  redacción de fragmentos y sus reglas de calidad (las del corpus)
    fichas.py      ficha RF-04: los 5 campos con su página, comprobados contra el PDF
    incorporar.py  el flujo: preparar -> revisar (persona) -> aprobar (corpus, índice y ficha)
"""
