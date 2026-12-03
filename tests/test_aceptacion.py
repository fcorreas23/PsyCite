"""Criterios de aceptación de la ficha de diseño (docs/ficha_diseno_funcional.md, sección 4).

En modo simulado por defecto; con PRUEBAS_REALES=1 usan el índice real y Gemini (ver conftest.py).
"""
import re

import pytest
from fastapi.testclient import TestClient

from servicio.main import app
from servicio.papers.fichas import CAMPOS, cargar_fichas

cliente = TestClient(app)

PREGUNTA = "¿Qué hospederos se describen para Pseudomonas syringae pv. syringae?"
SIN_COBERTURA = "¿Qué variedad de manzano es más resistente a Erwinia amylovora?"
DOI_INDEXADO = "10.3390/plants15040552"   # Correa et al., 2026
MODELOS = ("Consulta", "Fuente", "Respuesta", "CampoFicha", "FichaPublicacion")


@pytest.fixture(scope="module")
def respuesta():
    r = cliente.post("/consultas", json={"pregunta": PREGUNTA})
    assert r.status_code == 200
    return r.json()


def test_doc_rutas_documentadas():
    assert cliente.get("/docs").status_code == 200
    rutas = set(cliente.get("/openapi.json").json()["paths"])
    assert rutas == {"/salud", "/consultas", "/publicaciones/{doi}/ficha"}


def test_doc_todos_los_campos_tienen_descripcion():
    esquemas = cliente.get("/openapi.json").json()["components"]["schemas"]
    sin = [f"{m}.{c}" for m in MODELOS for c, d in esquemas[m]["properties"].items() if "description" not in d]
    assert sin == []


def test_ca_01_respuesta_con_fuentes(respuesta):
    assert set(respuesta) == {"respuesta", "fuentes"}
    assert respuesta["respuesta"].strip() and len(respuesta["fuentes"]) >= 1


def test_ca_02_cada_cita_apunta_a_su_fuente(respuesta):
    citas = sorted({int(n) for n in re.findall(r"\[(\d+)\]", respuesta["respuesta"])})
    fuentes = respuesta["fuentes"]
    assert citas == list(range(1, len(fuentes) + 1))
    assert all(f["titulo"] and f["cita"] and f["fragmento_id"] for f in fuentes)


def test_ca_03_sin_cobertura_no_inventa():
    datos = cliente.post("/consultas", json={"pregunta": SIN_COBERTURA}).json()
    assert "no encuentro" in datos["respuesta"].lower() and datos["fuentes"] == []


def test_ca_06_ficha_con_paginas_del_pdf():
    r = cliente.get(f"/publicaciones/{DOI_INDEXADO}/ficha")
    assert r.status_code == 200
    total = cargar_fichas()[DOI_INDEXADO]["paginas_pdf"]
    assert all(1 <= r.json()[c]["pagina"] <= total for c in CAMPOS)


def test_ca_07_doi_no_indexado():
    r = cliente.get("/publicaciones/10.0000/no-indexado/ficha")
    assert r.status_code == 404 and r.json()["mensaje"] == "publicacion no indexada"
