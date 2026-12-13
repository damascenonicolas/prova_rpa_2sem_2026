from modules.email import send_email_message


def test_send_email_simulado() -> None:
    res = send_email_message(
        assunto="Teste ContaFacil",
        corpo="Resumo de teste",
        remetente="robo@contafacil.local",
        destinatario="gestor@contafacil.local",
        smtp_host="localhost",
        smtp_port=1025,
        modo_producao=False,
    )
    assert res["status"] == "SIMULADO_OK"
    assert res["destinatario"] == "gestor@contafacil.local"
