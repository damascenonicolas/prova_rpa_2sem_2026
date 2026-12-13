import csv
from email.message import EmailMessage
from pathlib import Path
import smtplib
from typing import Any

from config.settings import Settings
from modules.logger import get_logger


def build_resumo_email(settings: Settings) -> tuple[str, str]:
    assunto = f"[{settings.bot_name}] Resumo Execucao RPA - RA {settings.ra}"
    linhas: list[str] = [
        f"Robo: {settings.bot_name} (RA: {settings.ra})",
        f"Modo producao: {settings.modo_producao}",
        "",
        "Arquivos de saida encontrados:",
    ]

    arquivos_saida = [
        "lote_resultado.csv",
        "faturas.csv",
        "catalogo.csv",
        "erp_resultado.csv",
        "portal_resultado.csv",
    ]
    for nome in arquivos_saida:
        caminho = settings.saida_dir / nome
        if caminho.exists():
            with caminho.open("r", encoding="utf-8", newline="") as f:
                total_linhas = sum(1 for _ in csv.DictReader(f))
            linhas.append(f"- {nome}: {total_linhas} registro(s)")
        else:
            linhas.append(f"- {nome}: nao gerado")

    return assunto, "\n".join(linhas)


def send_email_message(
    assunto: str,
    corpo: str,
    remetente: str,
    destinatario: str,
    smtp_host: str,
    smtp_port: int,
    smtp_use_tls: bool = False,
    smtp_user: str = "",
    smtp_password: str = "",
    timeout: float = 10.0,
    modo_producao: bool = False,
) -> dict[str, str]:
    if not modo_producao:
        return {
            "destinatario": destinatario,
            "assunto": assunto,
            "status": "SIMULADO_OK",
            "detalhe": f"host={smtp_host}:{smtp_port} | modo_producao=False",
        }

    msg = EmailMessage()
    msg["Subject"] = assunto
    msg["From"] = remetente
    msg["To"] = destinatario
    msg.set_content(corpo)

    try:
        with smtplib.SMTP(smtp_host, smtp_port, timeout=timeout) as server:
            if smtp_use_tls:
                server.starttls()
            if smtp_user:
                server.login(smtp_user, smtp_password)
            server.send_message(msg)
        return {
            "destinatario": destinatario,
            "assunto": assunto,
            "status": "ENVIADO",
            "detalhe": f"SMTP {smtp_host}:{smtp_port}",
        }
    except Exception as exc:
        return {
            "destinatario": destinatario,
            "assunto": assunto,
            "status": "FALHA_ENVIO",
            "detalhe": str(exc),
        }


def process_email(settings: Settings) -> dict[str, Any]:
    logger = get_logger("email", settings.saida_dir / "logs")
    assunto, corpo = build_resumo_email(settings)
    logger.info(f"Preparando e-mail para {settings.email_destinatario}")

    outcome = send_email_message(
        assunto=assunto,
        corpo=corpo,
        remetente=settings.email_remetente,
        destinatario=settings.email_destinatario,
        smtp_host=settings.smtp_host,
        smtp_port=settings.smtp_port,
        smtp_use_tls=settings.smtp_use_tls,
        smtp_user=settings.smtp_user,
        smtp_password=settings.smtp_password,
        timeout=settings.timeout_segundos,
        modo_producao=settings.modo_producao,
    )
    logger.info(f"E-mail | Status {outcome['status']} | {outcome['detalhe']}")

    settings.saida_dir.mkdir(parents=True, exist_ok=True)
    out_path: Path = settings.saida_dir / "email_resultado.csv"
    fieldnames = ["destinatario", "assunto", "status", "detalhe"]
    with out_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerow(outcome)

    logger.info(f"Arquivo de saída salvo em {out_path}")
    return outcome
