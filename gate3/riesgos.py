"""Matriz de riesgos de PsyCite, como datos.

Uso (desde la raíz del repositorio):
    python -m gate3.riesgos              # lista los riesgos de mayor a menor riesgo residual
    python -m gate3.riesgos --escribir   # regenera docs/matriz_riesgos.md
    python -m gate3.riesgos --comprobar  # falla si docs/matriz_riesgos.md está desactualizado

Cada riesgo tiene una probabilidad y un impacto de 1 a 4, antes (inicial) y después de mitigarlo (residual).
El nivel es el producto: 1-3 BAJO, 4-8 MEDIO, 9-12 ALTO, 16 CRITICO.
    Probabilidad: 1 rara, 2 posible, 3 probable, 4 casi segura.
    Impacto: 1 menor, 2 moderado, 3 grave, 4 rompe la promesa central (no inventar) o expone un secreto.
Estado:
    verificada  la mitigación está comprobada por las pruebas de "evidencia".
    parcial     hay mitigación, pero no basta: el riesgo sigue y sus limitaciones lo explican.
    aceptada    se decidió convivir con el riesgo; sus limitaciones lo declaran.
"""
import sys
from pathlib import Path

MATRIZ = Path("docs/matriz_riesgos.md")
ESTADOS = ("verificada", "parcial", "aceptada")

RIESGOS = [
    {
        "id": "R-01", "riesgo": "Inyección de prompt desde la pregunta",
        "inicial": (4, 3), "residual": (3, 3), "estado": "parcial",
        "mitigacion": "Filtro de patrones sobre texto normalizado que bloquea antes del embedding; reglas en el "
                      "mensaje de sistema; sin cita válida no hay respuesta (D-04, D-09).",
        "evidencia": ["tests/test_rag.py::test_detecta_inyeccion_normalizada",
                      "tests/test_interacciones.py::test_consulta_bloqueada"],
        "limitaciones": ["LIM-01", "LIM-04"],
    },
    {
        "id": "R-02", "riesgo": "Respuesta con una afirmación que el corpus no respalda",
        "inicial": (4, 4), "residual": (3, 4), "estado": "parcial",
        "mitigacion": "El prompt exige usar solo los fragmentos y respetar su alcance; las citas se verifican y "
                      "sin ninguna válida se responde «No encuentro» (D-04).",
        "evidencia": ["tests/test_aceptacion.py::test_ca_02_cada_cita_apunta_a_su_fuente",
                      "tests/test_aceptacion.py::test_ca_03_sin_cobertura_no_inventa",
                      "tests/test_rag.py::test_renumerar_citas_solo_las_usadas_y_en_orden"],
        "limitaciones": ["LIM-02", "LIM-03", "LIM-08"],
    },
    {
        "id": "R-03", "riesgo": "Orden escondida en un PDF que se incorpora al corpus",
        "inicial": (2, 4), "residual": (1, 3), "estado": "verificada",
        "mitigacion": "Revisión humana antes de aprobar (D-06); el filtro bloquea la aprobación y descarta el "
                      "fragmento si llega a recuperarse.",
        "evidencia": ["tests/test_papers.py::test_r03_fragmento_con_inyeccion_no_se_puede_aprobar",
                      "tests/test_seguridad.py::test_r03_un_fragmento_recuperado_con_inyeccion_no_llega_al_prompt"],
        "limitaciones": [],
    },
    {
        "id": "R-04", "riesgo": "Inyección en el contexto de la muestra que manda PsyTyper",
        "inicial": (3, 3), "residual": (2, 2), "estado": "verificada",
        "mitigacion": "El contexto con un patrón se descarta; va como dato en <muestra> y no entra en la "
                      "búsqueda (D-05).",
        "evidencia": ["tests/test_rag.py::test_inyeccion_en_el_contexto_descarta_el_bloque_pero_responde",
                      "tests/test_rag.py::test_la_busqueda_usa_solo_la_pregunta_no_el_contexto"],
        "limitaciones": [],
    },
    {
        "id": "R-05", "riesgo": "Fuga de la clave de Gemini",
        "inicial": (3, 4), "residual": (1, 4), "estado": "verificada",
        "mitigacion": ".env fuera de git y de la imagen; la clave llega por variable de entorno; una prueba "
                      "busca claves de Google en todo lo que está en git.",
        "evidencia": ["tests/test_seguridad.py::test_r05_la_clave_no_entra_al_repositorio_ni_a_la_imagen"],
        "limitaciones": [],
    },
    {
        "id": "R-06", "riesgo": "Texto de las preguntas o respuestas en los registros",
        "inicial": (3, 3), "residual": (1, 3), "estado": "verificada",
        "mitigacion": "Los registros guardan largos, huellas e ids, nunca el texto (D-08).",
        "evidencia": ["tests/test_interacciones.py::test_consulta_respondida_queda_registrada_sin_texto"],
        "limitaciones": [],
    },
    {
        "id": "R-07", "riesgo": "Errores que repiten lo enviado o exponen una excepción",
        "inicial": (2, 2), "residual": (1, 2), "estado": "verificada",
        "mitigacion": "Un solo formato de error, sin el valor recibido ni el mensaje interno (D-03).",
        "evidencia": ["tests/test_seguridad.py::test_r07_un_error_no_repite_lo_enviado",
                      "tests/test_api.py::test_caso"],
        "limitaciones": [],
    },
    {
        "id": "R-08", "riesgo": "Sin modelo disponible, el servicio contesta con otro o cae sin explicar",
        "inicial": (3, 3), "residual": (3, 1), "estado": "verificada",
        "mitigacion": "Sin clave, sin índice o sin cuota responde 503 con el motivo; el modo simulado solo se "
                      "activa a propósito (D-02).",
        "evidencia": ["tests/test_seguridad.py::test_r08_sin_clave_responde_503_en_vez_de_usar_otro_modelo"],
        "limitaciones": ["LIM-09"],
    },
    {
        "id": "R-09", "riesgo": "La recuperación no encuentra lo pertinente (pregunta vaga o fuera del corpus)",
        "inicial": (3, 2), "residual": (3, 2), "estado": "aceptada",
        "mitigacion": "Responde «No encuentro» en vez de inventar; el README pide preguntas que nombren el tema.",
        "evidencia": ["tests/test_aceptacion.py::test_ca_03_sin_cobertura_no_inventa"],
        "limitaciones": ["LIM-05", "LIM-06"],
    },
    {
        "id": "R-10", "riesgo": "Índice desalineado con el corpus",
        "inicial": (2, 3), "residual": (1, 3), "estado": "verificada",
        "mitigacion": "Reindexar reemplaza por id y borra lo que ya no está; una prueba compara los ids.",
        "evidencia": ["tests/test_seguridad.py::test_r10_el_indice_en_git_coincide_con_el_corpus"],
        "limitaciones": ["LIM-10"],
    },
    {
        "id": "R-11", "riesgo": "Distribuir PDF con derechos de autor",
        "inicial": (2, 3), "residual": (1, 3), "estado": "verificada",
        "mitigacion": "datos/pdfs/ fuera de git y de la imagen; el corpus guarda fragmentos citados.",
        "evidencia": ["tests/test_seguridad.py::test_r11_los_pdf_no_entran_al_repositorio_ni_a_la_imagen"],
        "limitaciones": [],
    },
    {
        "id": "R-12", "riesgo": "Uso abusivo de la API que agota la cuota de Gemini",
        "inicial": (2, 3), "residual": (2, 3), "estado": "aceptada",
        "mitigacion": "Pregunta de 3 a 500 caracteres y contexto hasta 2000; la inyección directa se bloquea "
                      "sin gastar el embedding.",
        "evidencia": ["tests/test_api.py::test_caso"],
        "limitaciones": ["LIM-07", "LIM-09"],
    },
]


def puntaje(par):
    probabilidad, impacto = par
    return probabilidad * impacto


def inicial(r):
    return puntaje(r["inicial"])


def residual(r):
    return puntaje(r["residual"])


def nivel(valor):
    if valor >= 16:
        return "CRITICO"
    if valor >= 9:
        return "ALTO"
    if valor >= 4:
        return "MEDIO"
    return "BAJO"


def ordenados():
    """De mayor a menor residual; a igual residual, de mayor a menor inicial."""
    return sorted(RIESGOS, key=lambda r: (-residual(r), -inicial(r), r["id"]))


def markdown():
    lineas = [
        "# Matriz de riesgos", "",
        "Generada con `python -m gate3.riesgos --escribir` desde `gate3/riesgos.py`; no se edita a mano.",
        "Probabilidad e impacto de 1 a 4; el nivel es su producto (1-3 BAJO, 4-8 MEDIO, 9-12 ALTO, 16 CRITICO).",
        "Las limitaciones están en `docs/limitaciones.md` y las decisiones (D-xx) en `docs/decisiones.md`.", "",
        "| ID | Riesgo | Inicial | Residual | Estado | Mitigación | Evidencia | Limitaciones |",
        "|----|--------|---------|----------|--------|------------|-----------|--------------|",
    ]
    for r in ordenados():
        ini, res = inicial(r), residual(r)
        evidencia = "<br>".join(f"`{e}`" for e in r["evidencia"])
        lineas.append(
            f"| {r['id']} | {r['riesgo']} | {nivel(ini)} ({ini}) | {nivel(res)} ({res}) | {r['estado']} | "
            f"{r['mitigacion']} | {evidencia} | {', '.join(r['limitaciones']) or '—'} |")
    altos = [r["id"] for r in ordenados() if residual(r) >= 9]
    lineas += ["", f"{len(RIESGOS)} riesgos; con residual ALTO o mayor: {', '.join(altos) or 'ninguno'}."]
    return "\n".join(lineas) + "\n"


def main(argumentos):
    if "--escribir" in argumentos:
        MATRIZ.write_text(markdown(), encoding="utf-8")
        print(f"escrito {MATRIZ}: {len(RIESGOS)} riesgos")
        return 0
    if "--comprobar" in argumentos:
        if not MATRIZ.exists() or MATRIZ.read_text(encoding="utf-8") != markdown():
            print(f"{MATRIZ} esta desactualizado: ejecuta python -m gate3.riesgos --escribir")
            return 1
        print(f"{MATRIZ} esta al dia")
        return 0
    for r in ordenados():
        ini, res = inicial(r), residual(r)
        print(f"{r['id']}  {nivel(ini):<7} -> {nivel(res):<6} {r['estado']:<10} {r['riesgo']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
