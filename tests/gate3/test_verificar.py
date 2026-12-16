"""Pruebas del verificador del Gate 3: solo funciones puras, con resultados inventados.

No ejecutan ninguna fuente, que tardaría y dependería del entorno.
"""
from pathlib import Path

from gate3 import rubrica as r
from gate3 import verificar as g


def perfectos():
    return {nombre: (5, 5) for nombre in g.FUENTES}


def test_los_pesos_suman_cien():
    assert sum(c["peso"] for c in r.CRITERIOS) == 100


def test_toda_fuente_de_la_rubrica_tiene_un_comando_y_viceversa():
    en_rubrica = {f for c in r.CRITERIOS + r.NO_COMPENSABLES for f in c["fuentes"]}
    assert en_rubrica == set(g.FUENTES)


def test_cada_comando_apunta_a_algo_que_existe():
    for nombre, (orden, _) in g.FUENTES.items():
        rutas = [a.replace(".", "/") + ".py" if a.startswith("gate3.") else a
                 for a in orden[1:] if a.endswith(".py") or a.startswith(("tests/", "gate3."))]
        assert rutas or nombre == "pytest", nombre  # "pytest" corre todo, sin nombrar archivos
        for ruta in rutas:
            assert Path(ruta).exists(), f"{nombre}: {ruta}"


def test_las_fuentes_con_docker_van_al_final_y_stack_primero():
    nombres = list(g.FUENTES)
    con_docker = [n for n, (_, docker) in g.FUENTES.items() if docker]
    assert nombres[-len(con_docker):] == con_docker
    assert con_docker[0] == "stack"


def test_todo_perfecto_da_cien_y_siete():
    puntaje = sum(p for _, p, _ in g.puntuar(perfectos()))
    assert puntaje == 100
    assert g.nota(puntaje) == 7.0
    assert g.decidir(puntaje, [], [])[0] == "APRUEBA"


def test_la_nota_tiene_60_por_ciento_de_exigencia():
    assert g.nota(0) == 1.0
    assert g.nota(60) == 4.0
    assert g.nota(80) == 5.5


def test_una_fuente_a_medias_resta_solo_su_parte():
    resultados = perfectos()
    resultados["readme"] = (4, 8)
    por_id = {c["id"]: p for c, p, _ in g.puntuar(resultados)}
    assert por_id["C7"] == 5 * (0.5 + 1) / 2
    assert por_id["C1"] == 10


def test_un_criterio_sin_evidencia_vale_cero():
    resultados = {f: v for f, v in perfectos().items() if f not in ("readme", "transferencia")}
    por_id = {c["id"]: p for c, p, _ in g.puntuar(resultados)}
    assert por_id["C7"] == 0


def test_un_secreto_expuesto_no_se_compensa_con_el_resto():
    resultados = perfectos()
    resultados["secretos"] = (1, 2)
    fallan = g.no_compensables_que_fallan(resultados)
    assert [nc["id"] for nc, _ in fallan] == ["NC-4"]
    assert g.decidir(95.0, fallan, [])[0] == "NO APRUEBA"


def test_sin_evidencia_de_un_no_compensable_tambien_falla():
    resultados = perfectos()
    del resultados["secretos"]
    fallan = g.no_compensables_que_fallan(resultados)
    assert "sin evidencia" in fallan[0][1]
    # lo que solo confirma el evaluador no lo decide ningun programa
    assert "NC-3" not in [nc["id"] for nc, _ in fallan]
    assert [i for i, _ in g.confirma_el_evaluador()] == ["NC-3", "NC-4"]


def test_sin_docker_es_provisional_aunque_todo_lo_demas_cumpla():
    omitidas = [n for n, (_, docker) in g.FUENTES.items() if docker]
    resultados = {n: v for n, v in perfectos().items() if n not in omitidas}
    fallan = g.no_compensables_que_fallan(resultados)
    puntaje = sum(p for _, p, _ in g.puntuar(resultados))
    assert not fallan  # NC-1 usa las fuentes que si corrieron
    assert g.decidir(puntaje, fallan, omitidas)[0] == "PROVISIONAL"


def test_leer_cifras_de_cada_forma_de_salida():
    assert g.leer_cifras("106 passed, 1 warning in 9.1s", 0, es_pytest=True) == (106, 106)
    assert g.leer_cifras("1 failed, 105 passed in 9.1s", 1, es_pytest=True) == (105, 106)
    assert g.leer_cifras("\n8 de 9 comprobaciones cumplidas", 1) == (8, 9)
    # la cuenta dice que todo cumple, pero algo fallo despues
    assert g.leer_cifras("5 de 5 comprobaciones cumplidas", 1) == (5, 6)
    assert g.leer_cifras("al dia", 0) == (1, 1)
    assert g.leer_cifras("desactualizado", 1) == (0, 1)


def test_primera_causa_junta_la_linea_partida():
    salida = "PASA  A-1 bien\nFALLA GUION-5 cifras -> dice 106\n      pruebas y hay 120\nPASA  B\n"
    assert g.primera_causa(salida, 1) == "GUION-5 cifras -> dice 106 pruebas y hay 120"
    assert g.primera_causa("todo bien", 0) == ""


def test_el_informe_dice_lo_que_no_demuestra():
    resultados = perfectos()
    filas = g.puntuar(resultados)
    texto = g.informe("con Docker", resultados, filas, 100.0, [], ("APRUEBA", "ok"))
    assert "Resultado: APRUEBA" in texto
    assert "## Lo que este informe no demuestra" in texto
    assert texto.count("| NC-") == 4 + len(g.confirma_el_evaluador())
