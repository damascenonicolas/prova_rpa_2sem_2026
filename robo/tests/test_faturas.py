from datetime import date
import pytest

from modules.faturas import (
    _formatar_documento,
    _mascarar_email,
    _normalizar_data,
    _parse_valor_monetario,
    _somente_digitos,
)


@pytest.mark.parametrize(
    "entrada, esperado",
    [
        ("12.345.678/0001-99", "12345678000199"),
        ("123456789", "123456789"),
        ("", ""),
        (None, ""),
    ],
)
def test_somente_digitos(entrada, esperado):
    assert _somente_digitos(entrada) == esperado


@pytest.mark.parametrize(
    "raw_doc, esperado",
    [
        ("11222333000181", "11.222.333/0001-81"),
        ("11.222.333/0001-81", "11.222.333/0001-81"),
        ("512345678", "512345678"),
    ],
)
def test_formatar_documento(raw_doc, esperado):
    assert _formatar_documento(raw_doc) == esperado


@pytest.mark.parametrize(
    "email, esperado",
    [
        ("financeiro@fornecedor.com.br", "fi***@fornecedor.com.br"),
        ("a@empresa.com", "a***@empresa.com"),
        ("invalido", "***"),
        (None, "***"),
    ],
)
def test_mascarar_email(email, esperado):
    assert _mascarar_email(email) == esperado


@pytest.mark.parametrize(
    "entrada, esperado",
    [
        ("1,200.00", 1200.0),
        ("USD 1,200.00", 1200.0),
        ("1.500,00", 1500.0),
        ("R$ 1.500,00", 1500.0),
        ("2380.75", 2380.75),
        ("EUR 850.50", 850.5),
        ("", None),
        (None, None),
        ("abc", None),
    ],
)
def test_parse_valor_monetario(entrada, esperado):
    assert _parse_valor_monetario(entrada) == esperado


@pytest.mark.parametrize(
    "texto, fmt_esperado, dt_esperado",
    [
        ("15/03/2026", "15/03/2026", date(2026, 3, 15)),
        ("2026-03-15", "15/03/2026", date(2026, 3, 15)),
        ("31/02/2026", None, None),
        ("data-invalida", None, None),
        (None, None, None),
    ],
)
def test_normalizar_data(texto, fmt_esperado, dt_esperado):
    fmt, dt = _normalizar_data(texto)
    assert fmt == fmt_esperado
    assert dt == dt_esperado