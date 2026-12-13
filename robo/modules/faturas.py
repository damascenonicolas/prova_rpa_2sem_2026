import csv
import json
from pathlib import Path
import re
from typing import Any

from config.settings import Settings
from modules.logger import get_logger
from modules.lote import format_cnpj, normalize_date, normalize_valor, only_digits, validate_cnpj

try:
    import pdfplumber
except ImportError:
    pdfplumber = None


CNPJ_REGEX = re.compile(r"\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}|\d{14}")
DATA_REGEX = re.compile(r"\b\d{2}/\d{2}/\d{4}\b|\b\d{4}-\d{2}-\d{2}\b")
VALOR_REGEX = re.compile(r"(?:R\$\s*)?\d{1,3}(?:\.\d{3})*,\d{2}|\d+\.\d{2}")


def extract_fatura_from_text(text: str, source_name: str) -> dict[str, str]:
    cnpj_match = CNPJ_REGEX.search(text)
    raw_cnpj = cnpj_match.group(0) if cnpj_match else ""
    cnpj_valid = validate_cnpj(raw_cnpj)
    cnpj_formatted = format_cnpj(raw_cnpj) if cnpj_valid else only_digits(raw_cnpj)

    data_match = DATA_REGEX.search(text)
    vencimento = normalize_date(data_match.group(0)) if data_match else ""

    valor_matches = VALOR_REGEX.findall(text)
    valor_float = None
    for candidate in reversed(valor_matches):
        parsed = normalize_valor(candidate)
        if parsed is not None and parsed > 0:
            valor_float = parsed
            break

    valor_str = f"{valor_float:.2f}" if valor_float is not None else ""
    status = "VALIDA" if (cnpj_valid and valor_float is not None) else "REVISAO"

    return {
        "arquivo": source_name,
        "cnpj": cnpj_formatted,
        "valor": valor_str,
        "vencimento": vencimento,
        "status": status,
    }


def extract_text_from_file(file_path: Path) -> str:
    suffix = file_path.suffix.lower()
    if suffix == ".pdf" and pdfplumber is not None:
        pages_text: list[str] = []
        with pdfplumber.open(file_path) as pdf:
            for page in pdf.pages:
                content = page.extract_text()
                if content:
                    pages_text.append(content)
        return "\n".join(pages_text)

    if suffix == ".json":
        data = json.loads(file_path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return " ".join(str(v) for v in data.values() if v is not None)
        return str(data)

    return file_path.read_text(encoding="utf-8", errors="ignore")


def process_faturas(settings: Settings) -> list[dict[str, Any]]:
    logger = get_logger("faturas", settings.saida_dir / "logs")
    faturas_dir = settings.dados_dir / "faturas"
    search_dir = faturas_dir if faturas_dir.exists() else settings.dados_dir

    results: list[dict[str, Any]] = []
    if not search_dir.exists():
        logger.warning(f"Diretório de faturas não encontrado: {search_dir}")
    else:
        candidates = sorted(
            p for p in search_dir.iterdir()
            if p.is_file() and p.suffix.lower() in {".pdf", ".txt", ".csv", ".json"}
        )
        logger.info(f"Arquivos candidatos a fatura encontrados em {search_dir}: {len(candidates)}")
        for file_path in candidates:
            try:
                raw_text = extract_text_from_file(file_path)
                item = extract_fatura_from_text(raw_text, file_path.name)
                results.append(item)
                logger.info(f"Fatura {file_path.name} | Status {item['status']} | Valor {item['valor']}")
            except Exception as exc:
                logger.error(f"Erro ao processar fatura {file_path.name}: {exc}")
                results.append({
                    "arquivo": file_path.name,
                    "cnpj": "",
                    "valor": "",
                    "vencimento": "",
                    "status": "ERRO",
                })

    settings.saida_dir.mkdir(parents=True, exist_ok=True)
    out_path = settings.saida_dir / "faturas.csv"
    fieldnames = ["arquivo", "cnpj", "valor", "vencimento", "status"]
    with out_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(results)

    logger.info(f"Arquivo de saída salvo em {out_path}")
    return results
