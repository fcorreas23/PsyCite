"""Matriz de pruebas de PsyCite: cada criterio de la ficha de diseño con la evidencia que lo respalda.

Uso (desde la raíz del repositorio):
    python -m gate3.matriz_pruebas              # resumen por estado
    python -m gate3.matriz_pruebas --escribir   # regenera docs/matriz_pruebas.md
    python -m gate3.matriz_pruebas --comprobar  # falla si docs/matriz_pruebas.md está desactualizado

Estados:
    automatizada   una prueba de pytest (o un caso de tests/casos.py) lo comprueba en cada ejecución.
    parcial        la prueba comprueba una parte; la nota dice cuál falta y qué limitación lo declara.
    manual         se comprobó a mano; la nota dice cuándo y cómo.
    sin evidencia  no se comprobó; la limitación lo declara.
Las pruebas corren en modo simulado; con PRUEBAS_REALES=1 los criterios de tests/test_aceptacion.py usan
el índice real y Gemini.
"""
import re
import sys
from collections import Counter
from pathlib import Path

from tests.casos import CASOS

MATRIZ = Path("docs/matriz_pruebas.md")
ESTADOS = ("automatizada", "parcial", "manual", "sin evidencia")

CRITERIOS = [
    {"id": "CA-01", "cubre": "RF-01", "estado": "automatizada",
     "que": "POST /consultas responde 200 con «respuesta» no vacía y al menos una fuente.",
     "evidencia": ["tests/test_aceptacion.py::test_ca_01_respuesta_con_fuentes", "V-01"], "nota": ""},
    {"id": "CA-02", "cubre": "RF-02", "estado": "parcial",
     "que": "Cada cita [n] apunta a la fuente n, con título y DOI.",
     "evidencia": ["tests/test_aceptacion.py::test_ca_02_cada_cita_apunta_a_su_fuente", "V-01", "V-06"],
     "nota": "La fuente no trae la página del PDF (LIM-03)."},
    {"id": "CA-03", "cubre": "RF-02", "estado": "automatizada",
     "que": "Una pregunta que el corpus no cubre responde «no encuentro» y sin fuentes.",
     "evidencia": ["tests/test_aceptacion.py::test_ca_03_sin_cobertura_no_inventa", "V-02"], "nota": ""},
    {"id": "CA-04", "cubre": "RF-03", "estado": "sin evidencia",
     "que": "Indexar la carpeta inicial deja fragmentos de exactamente 15 DOI.",
     "evidencia": [],
     "nota": "El corpus se construyó por aprobación de papers (D-06), no indexando una carpeta (LIM-08)."},
    {"id": "CA-05", "cubre": "RF-03", "estado": "sin evidencia",
     "que": "Reindexar tras agregar un PDF procesa solo el nuevo.",
     "evidencia": [], "nota": "Reindexar reemplaza por id, pero no hay prueba del conteo (LIM-08)."},
    {"id": "CA-06", "cubre": "RF-04", "estado": "automatizada",
     "que": "La ficha de un DOI indexado trae los 5 campos, cada uno con su página del PDF.",
     "evidencia": ["tests/test_aceptacion.py::test_ca_06_ficha_con_paginas_del_pdf", "V-03"], "nota": ""},
    {"id": "CA-07", "cubre": "RF-04", "estado": "automatizada",
     "que": "La ficha de un DOI no indexado responde 404 sin llamar al modelo.",
     "evidencia": ["tests/test_aceptacion.py::test_ca_07_doi_no_indexado", "I-08"],
     "nota": "El texto va en el campo «mensaje» del formato único de errores (D-03)."},
    {"id": "CA-08", "cubre": "RNF-01", "estado": "sin evidencia",
     "que": "9 de 10 preguntas de prueba responden en menos de 8 s.",
     "evidencia": [], "nota": "No existe docs/preguntas_prueba.json (LIM-08)."},
    {"id": "CA-09", "cubre": "RNF-02", "estado": "sin evidencia",
     "que": "8 de 10 preguntas de prueba citan el DOI y la página esperados.",
     "evidencia": [], "nota": "No existe docs/preguntas_prueba.json y las fuentes no traen página (LIM-08, LIM-03)."},
    {"id": "CA-10", "cubre": "RNF-03", "estado": "manual",
     "que": "Alguien que sigue el README levanta el contenedor y obtiene la respuesta de CA-01.",
     "evidencia": [],
     "nota": "14-12-2026: clon nuevo, docker build y una consulta real a Gemini con respuesta 200 y citas."},
    {"id": "CA-11", "cubre": "RNF-04", "estado": "parcial",
     "que": "Los registros no contienen el texto de las preguntas, fragmentos ni respuestas.",
     "evidencia": ["tests/test_interacciones.py::test_consulta_respondida_queda_registrada_sin_texto"],
     "nota": "Se comprueba con una consulta en el registro de interacciones, no con las 10 preguntas de prueba."},
    {"id": "CA-12", "cubre": "RF-04", "estado": "sin evidencia",
     "que": "4 de 5 campos de la ficha coinciden con una ficha de referencia llenada a mano.",
     "evidencia": [], "nota": "No existe docs/ficha_referencia.json (LIM-08)."},
    {"id": "RF-05", "cubre": "RF-05", "estado": "automatizada",
     "que": "Un paper nuevo no entra al corpus sin que una persona lo apruebe.",
     "evidencia": ["tests/test_papers.py::test_agregar_revisar_aprobar_y_consultar",
                   "tests/test_papers.py::test_metadatos_por_completar_impiden_aprobar",
                   "tests/test_papers.py::test_r03_fragmento_con_inyeccion_no_se_puede_aprobar"],
     "nota": "Deseable. Se construyó con gestionar.py y una carpeta de pendientes (D-06)."},
    {"id": "RF-06", "cubre": "RF-06", "estado": "automatizada",
     "que": "Un resultado de identificación enfoca la consulta en esa muestra.",
     "evidencia": ["tests/test_rag.py::test_contexto_llega_al_prompt_como_bloque_de_muestra", "V-08", "V-09"],
     "nota": "Deseable. Se construyó como el campo «contexto» (D-05): enfoca la respuesta, no devuelve "
             "una lista aparte de publicaciones."},
]


def pruebas_por_archivo():
    """{archivo: número de funciones de prueba}; las parametrizadas cuentan una vez."""
    return {str(r): len(re.findall(r"^def test_", r.read_text(encoding="utf-8"), re.M))
            for r in sorted(Path("tests").rglob("test_*.py"))}


def _evidencia(e):
    return f"caso {e}" if re.fullmatch(r"[VI]-\d{2}", e) else f"`{e}`"


def markdown():
    lineas = [
        "# Matriz de pruebas", "",
        "Generada con `python -m gate3.matriz_pruebas --escribir`; no se edita a mano. Relaciona cada criterio de",
        "`docs/ficha_diseno_funcional.md` con lo que lo comprueba. Los casos V- e I- son los de `tests/casos.py`,",
        "que corren en `tests/test_api.py` y contra el servicio en marcha con `python gestionar.py probar`.", "",
        "## Criterios de la ficha", "",
        "| Criterio | Cubre | Qué se comprueba | Estado | Evidencia | Nota |",
        "|----------|-------|------------------|--------|-----------|------|",
    ]
    for c in CRITERIOS:
        evidencia = "<br>".join(_evidencia(e) for e in c["evidencia"]) or "—"
        lineas.append(f"| {c['id']} | {c['cubre']} | {c['que']} | {c['estado']} | {evidencia} | "
                      f"{c['nota'] or '—'} |")
    cuenta = Counter(c["estado"] for c in CRITERIOS)
    lineas += ["", "Resumen: " + ", ".join(f"{cuenta[e]} {e}" for e in ESTADOS) + ".", "",
               "## Casos del servicio", "",
               "| Caso | Descripción | Petición | Estado esperado |",
               "|------|-------------|----------|-----------------|"]
    for caso in CASOS:
        lineas.append(f"| {caso['id']} | {caso['descripcion']} | `{caso['metodo']} {caso['ruta']}` | "
                      f"{caso['estado']} |")
    lineas += ["", "## Pruebas automáticas por archivo", "",
               "| Archivo | Funciones de prueba |", "|---------|---------------------|"]
    lineas += [f"| `{a}` | {n} |" for a, n in pruebas_por_archivo().items()]
    lineas += ["", "Los riesgos de la matriz (`gate3/riesgos.py`) citan sus propias pruebas como "
               "evidencia; las limitaciones fijadas están en `tests/test_limitaciones.py`."]
    return "\n".join(lineas) + "\n"


def main(argumentos):
    if "--escribir" in argumentos:
        MATRIZ.write_text(markdown(), encoding="utf-8")
        print(f"escrito {MATRIZ}: {len(CRITERIOS)} criterios, {len(CASOS)} casos")
        return 0
    if "--comprobar" in argumentos:
        if not MATRIZ.exists() or MATRIZ.read_text(encoding="utf-8") != markdown():
            print(f"{MATRIZ} esta desactualizado: ejecuta python -m gate3.matriz_pruebas --escribir")
            return 1
        print(f"{MATRIZ} esta al dia")
        return 0
    for c in CRITERIOS:
        print(f"{c['id']:<6} {c['estado']:<14} {c['que']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
