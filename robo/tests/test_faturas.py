from modules.faturas import extract_fatura_from_text


def test_extract_fatura_valida() -> None:
    texto = """
    Fatura de Servicos - ContaFacil BPO
    CNPJ: 11.222.333/0001-81
    Vencimento: 2026-12-20
    Total a pagar: R$ 2.450,75
    """
    item = extract_fatura_from_text(texto, "fatura_01.txt")
    assert item["cnpj"] == "11.222.333/0001-81"
    assert item["vencimento"] == "20/12/2026"
    assert item["valor"] == "2450.75"
    assert item["status"] == "VALIDA"


def test_extract_fatura_revisao() -> None:
    texto = "Documento sem CNPJ valido e sem valor claro."
    item = extract_fatura_from_text(texto, "fatura_02.txt")
    assert item["status"] == "REVISAO"
