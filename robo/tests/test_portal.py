import requests
from modules.portal import authenticate_portal


def test_authenticate_portal_simulado() -> None:
    with requests.Session() as session:
        res = authenticate_portal(
            session=session,
            portal_url="http://localhost:8000/portal/login.html",
            username="operador",
            password="123",
            modo_producao=False,
        )
    assert res["etapa"] == "login"
    assert res["status"] == "SIMULADO_OK"
