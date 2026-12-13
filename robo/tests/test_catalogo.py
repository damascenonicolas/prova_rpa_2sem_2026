from modules.catalogo import parse_catalogo_html


def test_parse_catalogo_table() -> None:
    html = """
    <table>
        <thead>
            <tr><th>Codigo</th><th>Nome</th><th>Preco</th></tr>
        </thead>
        <tbody>
            <tr><td>ITM-1</td><td>Licenca ERP</td><td>1200.00</td></tr>
            <tr><td>ITM-2</td><td>Consultoria</td><td>850.50</td></tr>
        </tbody>
    </table>
    """
    rows = parse_catalogo_html(html)
    assert len(rows) == 2
    assert rows[0]["codigo"] == "ITM-1"
    assert rows[1]["preco"] == "850.50"


def test_parse_catalogo_cards() -> None:
    html = """
    <div class="catalogo">
        <div class="card"><h3>Plano Base</h3><span>R$ 299,00</span></div>
    </div>
    """
    rows = parse_catalogo_html(html)
    assert len(rows) == 1
    assert rows[0]["titulo"] == "Plano Base"
    assert "299,00" in rows[0]["detalhes"]
