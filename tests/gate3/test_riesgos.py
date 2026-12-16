"""Coherencia de la matriz de riesgos con el proyecto: ids, niveles, evidencia y limitaciones que existen."""
import re
from pathlib import Path

from gate3 import riesgos

RAIZ = Path(__file__).resolve().parents[2]
LIMITACIONES = set(re.findall(r"^\| (LIM-\d{2}) ", (RAIZ / "docs/limitaciones.md").read_text(encoding="utf-8"),
                              re.M))
DECISIONES = set(re.findall(r"^## (D-\d{2}) ", (RAIZ / "docs/decisiones.md").read_text(encoding="utf-8"), re.M))


def test_ids_correlativos_y_campos_validos():
    assert [r["id"] for r in riesgos.RIESGOS] == [f"R-{n:02d}" for n in range(1, len(riesgos.RIESGOS) + 1)]
    for r in riesgos.RIESGOS:
        assert r["estado"] in riesgos.ESTADOS, r["id"]
        assert all(1 <= v <= 4 for v in (*r["inicial"], *r["residual"])), r["id"]
        assert riesgos.residual(r) <= riesgos.inicial(r), f"{r['id']}: la mitigación no puede subir el riesgo"


def test_cada_riesgo_tiene_evidencia_que_existe():
    for r in riesgos.RIESGOS:
        assert r["evidencia"], f"{r['id']} sin evidencia"
        for nodo in r["evidencia"]:
            archivo, prueba = nodo.split("::")
            texto = (RAIZ / archivo).read_text(encoding="utf-8")
            assert re.search(rf"^def {prueba}\(", texto, re.M), f"{r['id']}: no existe {nodo}"


def test_lo_que_no_esta_verificado_declara_sus_limitaciones():
    for r in riesgos.RIESGOS:
        assert set(r["limitaciones"]) <= LIMITACIONES, f"{r['id']} cita una limitación que no existe"
        if r["estado"] != "verificada":
            assert r["limitaciones"], f"{r['id']} está {r['estado']} y no dice por qué"


def test_cada_limitacion_esta_en_algun_riesgo():
    citadas = {l for r in riesgos.RIESGOS for l in r["limitaciones"]}
    assert LIMITACIONES == citadas


def test_las_decisiones_citadas_en_la_matriz_existen():
    citadas = {d for r in riesgos.RIESGOS for d in re.findall(r"D-\d{2}", r["mitigacion"])}
    assert citadas <= DECISIONES


def test_niveles():
    assert [riesgos.nivel(v) for v in (1, 3, 4, 8, 9, 12, 16)] == \
        ["BAJO", "BAJO", "MEDIO", "MEDIO", "ALTO", "ALTO", "CRITICO"]


def test_la_matriz_publicada_esta_al_dia():
    assert (RAIZ / riesgos.MATRIZ).read_text(encoding="utf-8") == riesgos.markdown(), \
        "ejecuta python -m gate3.riesgos --escribir"
