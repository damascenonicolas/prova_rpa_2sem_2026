from modules.erp import send_record_to_erp


def test_send_record_simulado() -> None:
    rec = {
        "origem": "lote",
        "id": "PG-0101",
        "cnpj": "11.222.333/0001-81",
        "valor": "1500.00",
        "status": "APROVADO",
    }
    res = send_record_to_erp(
        record=rec,
        erp_api_url="http://localhost:8000/api/erp/lancamentos",
        modo_producao=False,
    )
    assert res["erp_status"] == "SIMULADO_OK"
    assert res["id"] == "PG-0101"
