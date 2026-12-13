import csv
from pathlib import Path
from typing import Any
import requests

from config.settings import Settings
from modules.logger import get_logger


def _load_records_to_send(settings: Settings) -> list[dict[str, str]]:
    lote_csv = settings.saida_dir / "lote_resultado.csv"
    faturas_csv = settings.saida_dir / "faturas.csv"
    records: list[dict[str, str]] = []

    if lote_csv.exists():
        with lote_csv.open("r", encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                status = (row.get("status") or "").strip().upper()
                if status in {"APROVADO", "AUDITORIA"}:
                    identificador = (
                        row.get("id_pagamento")
                        or row.get("id")
                        or row.get("lote")
                        or ""
                    ).strip()
                    records.append({
                        "origem": "lote",
                        "id": identificador,
                        "cnpj": (row.get("cnpj") or "").strip(),
                        "valor": (row.get("valor") or "").strip(),
                        "status": status,
                    })

    if faturas_csv.exists():
        with faturas_csv.open("r", encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                status = (row.get("status") or "").strip().upper()
                if status == "VALIDA":
                    records.append({
                        "origem": "fatura",
                        "id": (row.get("arquivo") or "").strip(),
                        "cnpj": (row.get("cnpj") or "").strip(),
                        "valor": (row.get("valor") or "").strip(),
                        "status": status,
                    })

    return records


def send_record_to_erp(
    record: dict[str, str],
    erp_api_url: str,
    erp_token: str = "",
    timeout: float = 10.0,
    max_retries: int = 3,
    modo_producao: bool = False,
) -> dict[str, str]:
    headers: dict[str, str] = {"Content-Type": "application/json"}
    if erp_token:
        headers["Authorization"] = f"Bearer {erp_token}"

    if not modo_producao:
        return {
            **record,
            "erp_status": "SIMULADO_OK",
            "detalhe": "modo_producao=False",
        }

    last_exc: Exception | None = None
    for _ in range(1, max_retries + 1):
        try:
            resp = requests.post(
                erp_api_url,
                json=record,
                headers=headers,
                timeout=timeout,
            )
            resp.raise_for_status()
            return {
                **record,
                "erp_status": "ENVIADO",
                "detalhe": f"HTTP {resp.status_code}",
            }
        except Exception as exc:
            last_exc = exc

    return {
        **record,
        "erp_status": "FALHA_ENVIO",
        "detalhe": str(last_exc) if last_exc else "erro desconhecido",
    }


def process_erp(settings: Settings) -> list[dict[str, Any]]:
    logger = get_logger("erp", settings.saida_dir / "logs")
    records = _load_records_to_send(settings)
    logger.info(f"Registros elegíveis para ERP: {len(records)}")

    results: list[dict[str, Any]] = []
    for rec in records:
        outcome = send_record_to_erp(
            record=rec,
            erp_api_url=settings.erp_api_url,
            erp_token=settings.erp_token,
            timeout=settings.timeout_segundos,
            max_retries=settings.max_retries,
            modo_producao=settings.modo_producao,
        )
        results.append(outcome)
        logger.info(
            f"ERP | Origem {outcome['origem']} | ID {outcome['id']} | Status {outcome['erp_status']}"
        )

    settings.saida_dir.mkdir(parents=True, exist_ok=True)
    out_path: Path = settings.saida_dir / "erp_resultado.csv"
    fieldnames = ["origem", "id", "cnpj", "valor", "status", "erp_status", "detalhe"]
    with out_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(results)

    logger.info(f"Arquivo de saída salvo em {out_path}")
    return results
