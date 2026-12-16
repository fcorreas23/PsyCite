"""Pruebas del ensayo de la demo, sin arrancar servicios: las funciones que deciden si un paso pasa."""
from gate3 import ensayo_demo as e

PASO = e.PASOS[1]   # una respuesta con su fuente


def respuesta_esperada():
    return '{"respuesta":"... [1]","fuentes":[{"cita":"Berge et al., 2014","alcance":"x"}]}'


def test_un_paso_con_la_respuesta_esperada_pasa():
    ok, evidencia = e.evaluar(PASO, 200, respuesta_esperada(), 0.1)
    assert ok, evidencia


def test_otro_estado_falla():
    ok, evidencia = e.evaluar(PASO, 503, respuesta_esperada(), 0.1)
    assert not ok and "estado 503" in evidencia


def test_un_texto_ausente_falla():
    ok, evidencia = e.evaluar(PASO, 200, '{"respuesta":"sin citas"}', 0.1)
    assert not ok and "no contiene" in evidencia


def test_un_texto_que_no_debe_estar_falla():
    paso = next(p for p in e.PASOS if p.get("no_contiene"))
    ok, evidencia = e.evaluar(paso, 200, "No encuentro esa informacion... bloqueada", 0.1)
    assert not ok and "contiene bloqueada" in evidencia


def test_una_respuesta_lenta_falla():
    ok, evidencia = e.evaluar(PASO, 200, respuesta_esperada(), e.TOPE_DE_RESPUESTA + 1)
    assert not ok and "tardo" in evidencia


def test_si_el_servicio_no_arranca_ningun_paso_pasa_en_vacio():
    resultados, _, _ = e.ensayar({"con_modelo": None, "sin_modelo": None})
    assert len(resultados) == len(e.PASOS) and not any(ok for _, _, ok, _ in resultados)


def test_hablar_mas_de_la_cuenta_no_cabe():
    assert not e.tiempo(habla=70, servicio=0.0)[0]
    assert e.tiempo(habla=40, servicio=0.0)[0]


def test_la_demo_tiene_siete_pasos_con_ids_correlativos():
    assert [p["id"] for p in e.PASOS] == [f"PASO-{n}" for n in range(1, 8)]


def test_la_copia_sin_modelo_no_hereda_la_clave(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "una-clave-de-prueba")
    entorno = e.entorno_de("sin_modelo")
    assert entorno["GEMINI_API_KEY"] == "" and "RAG_SIMULADO" not in entorno
    assert e.entorno_de("con_modelo")["RAG_SIMULADO"] == "1"


def test_el_respaldo_cambia_si_cambia_una_respuesta():
    registros = [[200, "a"] for _ in e.PASOS]
    otro = [list(r) for r in registros]
    otro[3][1] = "b"
    assert e.huella(registros) != e.huella(otro)
    assert e.documento(registros) != e.documento(otro)
