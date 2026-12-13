import csv
from pathlib import Path
from typing import Any
import requests

from config.settings import Settings
from modules.logger import get_logger


def authenticate_portal(
    session: requests.Session,
    portal_url: str,
    username: str,
    password: str,
    timeout: float = 10.0,
    max_retries: int = 3,
    modo_producao: bool = False,
) -> dict[str, str]:
    if not modo_producao:
        return {
            "etapa": "login",
            "status": "SIMULADO_OK",
            "detalhe": f"usuario={username or 'padrao'} | modo_producao=False",
        }

    last_exc: Exception | None = None
    payload = {"usuario": username, "username": username, "senha": password, "password": password}

    for _ in range(1, max_retries + 1):
        try:
            resp = session.post(portal_url, data=payload, timeout=timeout)
            resp.raise_for_status()
            return {
                "etapa": "login",
                "status": "AUTENTICADO",
                "detalhe": f"HTTP {resp.status_code}",
            }
        except Exception as exc:
            last_exc = exc

    return {
        "etapa": "login",
        "status": "FALHA_LOGIN",
        "detalhe": str(last_exc) if last_exc else "erro desconhecido",
    }


def process_portal(settings: Settings) -> list[dict[str, Any]]:
    logger = get_logger("portal", settings.saida_dir / "logs")
    logger.info(f"Iniciando integração com portal: {settings.portal_url}")

    results: list[dict[str, Any]] = []
    with requests.Session() as session:
        auth_res = authenticate_portal(
            session=session,
            portal_url=settings.portal_url,
            username=settings.portal_user,
            password=settings.portal_password,
            timeout=settings.timeout_segundos,
            max_retries=settings.max_retries,
            modo_producao=settings.modo_producao,
        )
        results.append(auth_res)
        logger.info(f"Portal | Etapa {auth_res['etapa']} | Status {auth_res['status']} | {auth_res['detalhe']}")

        if settings.modo_producao and auth_res["status"] == "AUTENTICADO":
            try:
                resp = session.get(settings.portal_url, timeout=settings.timeout_segundos)
                resp.raise_for_status()
                results.append({
                    "etapa": "consulta_portal",
                    "status": "OK",
                    "detalhe": f"bytes={len(resp.content)}",
                })
                logger.info(f"Portal | Consulta concluída | bytes={len(resp.content)}")
            except Exception as exc:
                results.append({
                    "etapa": "consulta_portal",
                    "status": "ERRO",
                    "detalhe": str(exc),
                })
                logger.error(f"Portal | Erro na consulta: {exc}")

    settings.saida_dir.mkdir(parents=True, exist_ok=True)
    out_path: Path = settings.saida_dir / "portal_resultado.csv"
    fieldnames = ["etapa", "status", "detalhe"]
    with out_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(results)

    logger.info(f"Arquivo de saída salvo em {out_path}")
    return results
