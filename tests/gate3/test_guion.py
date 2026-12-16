"""Pruebas del medidor del guion: cada regla, a partir del guion real y de un fallo provocado."""
import re

from gate3 import medir_guion as m

TEXTO = m.GUION.read_text(encoding="utf-8")
DICE = int(re.search(r"(\d+)\s+pruebas", TEXTO).group(1))


def test_el_guion_del_proyecto_cumple_las_reglas_baratas():
    for regla in (m.secciones_y_tiempo, m.palabras_por_seccion, m.identificadores, m.riesgos_mayores,
                  m.tecnologias, m.diapositivas, m.pendientes_y_secretos):
        ok, evidencia = regla(TEXTO)
        assert ok, evidencia


def test_una_seccion_que_no_cabe_en_su_tiempo_falla():
    largo = TEXTO.replace("## 2. Arquitectura", "Otra frase de relleno. " * 12 + "\n\n## 2. Arquitectura")
    ok, evidencia = m.palabras_por_seccion(largo)
    assert not ok and "problema" in evidencia


def test_un_tiempo_que_no_suma_ocho_falla():
    ok, evidencia = m.secciones_y_tiempo(TEXTO.replace("## 2. Arquitectura (2 min)", "## 2. Arquitectura (3 min)"))
    assert not ok and "9" in evidencia


def test_un_identificador_que_no_existe_falla():
    ok, evidencia = m.identificadores(TEXTO.replace("(D-01)", "(D-99)"))
    assert not ok and "D-99 no existe" in evidencia


def test_callar_el_riesgo_mayor_falla():
    riesgos = m.cuerpo_de(TEXTO, "riesgos")
    ok, evidencia = m.riesgos_mayores(TEXTO.replace(riesgos, riesgos.replace("R-02", "R-05")))
    assert not ok and "R-02" in evidencia


def test_una_cifra_vieja_falla(monkeypatch):
    monkeypatch.setattr(m, "pruebas_que_pasan", lambda: DICE + 1)
    ok, evidencia = m.cifras(TEXTO)
    assert not ok and f"dice {DICE} pruebas y hay {DICE + 1}" in evidencia


def test_las_cifras_vigentes_pasan(monkeypatch):
    monkeypatch.setattr(m, "pruebas_que_pasan", lambda: DICE)
    ok, evidencia = m.cifras(TEXTO)
    assert ok, evidencia


def test_un_guion_sin_cifras_no_pasa_en_vacio():
    assert not m.cifras("Un guion sin numeros.")[0]


def test_una_tecnologia_que_no_esta_en_el_proyecto_falla():
    ok, evidencia = m.tecnologias(TEXTO + "\nLas sesiones viven en Redis.\n")
    assert not ok and "Redis" in evidencia


def test_mas_de_ocho_diapositivas_fallan():
    extra = "".join(f"| {n} | Cierre | Otra |\n" for n in range(7, 10))
    ok, evidencia = m.diapositivas(TEXTO.rstrip("\n") + "\n" + extra)
    assert not ok and "9 diapositivas" in evidencia


def test_una_marca_de_pendiente_falla_pero_la_palabra_todo_no():
    assert not m.pendientes_y_secretos(TEXTO + "\nTODO: escribir el cierre\n")[0]
    assert m.pendientes_y_secretos(TEXTO + "\nLo revisé todo.\n")[0]


def test_un_secreto_se_detecta_sin_mostrarlo():
    valor = "AIza" + "x" * 35
    ok, evidencia = m.pendientes_y_secretos(TEXTO + f"\nGEMINI_API_KEY={valor}\n")
    assert not ok and "clave de Google" in evidencia and valor not in evidencia


def test_un_paso_de_la_demo_que_no_coincide_falla():
    ok, evidencia = m.demo_coincide(TEXTO.replace("- PASO-4 Un error uniforme", "- PASO-4 Un error bonito"))
    assert not ok and "PASO-4" in evidencia


def test_un_paso_de_menos_falla():
    ok, evidencia = m.demo_coincide(TEXTO.replace("- PASO-7 Una falla honesta sin modelo\n", ""))
    assert not ok and "lista 6 pasos y la demo tiene 7" in evidencia


def test_una_demo_sin_pasos_no_pasa_en_vacio():
    demo = m.cuerpo_de(TEXTO, "demo")
    ok, evidencia = m.demo_coincide(TEXTO.replace(demo, "\nSe muestra el servicio.\n\n"))
    assert not ok and "no lista pasos" in evidencia
