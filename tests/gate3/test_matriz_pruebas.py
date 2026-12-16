"""Coherencia de la matriz de pruebas con la ficha de diseño, las pruebas y las limitaciones."""
import re
from pathlib import Path

from gate3 import matriz_pruebas as m
from tests.casos import CASOS

RAIZ = Path(__file__).resolve().parents[2]
FICHA = (RAIZ / "docs/ficha_diseno_funcional.md").read_text(encoding="utf-8")
LIMITACIONES = set(re.findall(r"^\| (LIM-\d{2}) ", (RAIZ / "docs/limitaciones.md").read_text(encoding="utf-8"),
                              re.M))


def test_cada_criterio_de_aceptacion_de_la_ficha_esta_en_la_matriz():
    en_ficha = sorted(set(re.findall(r"^- (CA-\d{2}) ", FICHA, re.M)))
    assert en_ficha and en_ficha == sorted(c["id"] for c in m.CRITERIOS if c["id"].startswith("CA-"))


def test_la_evidencia_existe():
    casos = {c["id"] for c in CASOS}
    for c in m.CRITERIOS:
        assert c["estado"] in m.ESTADOS, c["id"]
        for e in c["evidencia"]:
            if "::" in e:
                archivo, prueba = e.split("::")
                texto = (RAIZ / archivo).read_text(encoding="utf-8")
                assert re.search(rf"^def {prueba}\(", texto, re.M), f"{c['id']}: no existe {e}"
            else:
                assert e in casos, f"{c['id']}: no existe el caso {e}"


def test_lo_automatizado_tiene_evidencia_y_lo_demas_lo_explica():
    for c in m.CRITERIOS:
        if c["estado"] in ("automatizada", "parcial"):
            assert c["evidencia"], c["id"]
        if c["estado"] != "automatizada":
            assert c["nota"], f"{c['id']} está {c['estado']} y no dice por qué"
        if c["estado"] in ("parcial", "sin evidencia"):
            citadas = set(re.findall(r"LIM-\d{2}", c["nota"]))
            if c["id"] != "CA-11":   # CA-11 es parcial por alcance de la prueba, no por una limitación
                assert citadas and citadas <= LIMITACIONES, f"{c['id']}: cita una limitación que no existe"


def test_la_matriz_publicada_esta_al_dia():
    assert (RAIZ / m.MATRIZ).read_text(encoding="utf-8") == m.markdown(), \
        "ejecuta python -m gate3.matriz_pruebas --escribir"
