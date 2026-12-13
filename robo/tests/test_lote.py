from modules.lote import (
    evaluate_lote_rows,
    normalize_date,
    normalize_valor,
    validate_cnpj,
)


def test_validate_cnpj() -> None:
    assert validate_cnpj("11.222.333/0001-81") is True
    assert validate_cnpj("11222333000181") is True
    assert validate_cnpj("11.222.333/0001-82") is False
    assert validate_cnpj("00000000000000") is False
    assert validate_cnpj("12345") is False


def test_normalize_valor() -> None:
    assert normalize_valor("1.250,00") == 1250.00
    assert normalize_valor("R$ 12.500,00") == 12500.00
    assert normalize_valor("830.40") == 830.40
    assert normalize_valor("450,9") == 450.90
    assert normalize_valor("") is None
    assert normalize_valor("abc") is None


def test_normalize_date() -> None:
    assert normalize_date("2026-12-25") == "25/12/2026"
    assert normalize_date(" 05/06/2026 ") == "05/06/2026"


def test_evaluate_lote_rules_and_break() -> None:
    categorias = {"11222333000181": "Marketing"}
    rows = [
        {"id_pagamento": "1", "cnpj_fornecedor": "11222333000181", "valor": "4000,00", "vencimento": "2026-10-10"},
        {"id_pagamento": "2", "cnpj_fornecedor": "11222333000181", "valor": "6000,00", "vencimento": "10/10/2026"},
        {"id_pagamento": "3", "cnpj_fornecedor": "11222333000181", "valor": "12000,00", "vencimento": "10/10/2026"},
        {"id_pagamento": "4", "cnpj_fornecedor": "123", "valor": "100,00", "vencimento": "10/10/2026"},
        {"id_pagamento": "5", "cnpj_fornecedor": "11222333000181", "valor": "-50,00", "vencimento": "10/10/2026"},
        {"id_pagamento": "6", "cnpj_fornecedor": "11222333000181", "valor": "100,00", "vencimento": "10/10/2026"},
    ]

    result = evaluate_lote_rows(
        lote_name="lote_01",
        rows=rows,
        categorias_por_cnpj=categorias,
        limite_alcada=10000.00,
        limite_marketing=5000.00,
    )

    assert [r["status"] for r in result] == [
        "APROVADO",
        "AUDITORIA",
        "AUDITORIA",
        "REJEITADO_CADASTRO",
        "ERRO_CRITICO",
        "NAO_PROCESSADO",
    ]
    assert result[0]["cnpj"] == "11.222.333/0001-81"
    assert result[3]["cnpj"] == "123"
    assert result[4]["valor"] == ""
    assert result[5]["valor"] == ""
