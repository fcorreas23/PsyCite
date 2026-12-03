import pytest
from fastapi.testclient import TestClient

from tests.casos import CASOS, ejecutar_caso, verificar_cobertura
from servicio.main import app

cliente = TestClient(app, raise_server_exceptions=False)


@pytest.mark.parametrize("caso", CASOS, ids=[c["id"] for c in CASOS])
def test_caso(caso):
    ok, estado, cuerpo = ejecutar_caso(cliente, caso)
    assert ok, (
        f"{caso['id']}: esperado {caso['estado']} con "
        f"{caso['contiene']!r}, obtenido {estado}: {cuerpo[:80]}"
    )


def test_la_tabla_cubre_los_estados_obligatorios():
    assert verificar_cobertura(CASOS) == []
