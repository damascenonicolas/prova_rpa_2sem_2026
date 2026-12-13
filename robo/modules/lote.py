import csv
from datetime import datetime
from pathlib import Path
import re
import openpyxl

from config.settings import Settings
from modules.logger import get_logger


def only_digits(value: str) -> str:
    return re.sub(r"\D", "", value)


def validate_cnpj(cnpj: str) -> bool:
    digits = only_digits(cnpj)
    if len(digits) != 14 or len(set(digits)) == 1:
        return False

    weights_first = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    weights_second = [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]

    first_sum = sum(int(d) * w for d, w in zip(digits[:12], weights_first))
    first_rem = first_sum % 11
    first_check = 0 if first_rem < 2 else 11 - first_rem

    second_sum = sum(int(d) * w for d, w in zip(digits[:13], weights_second))
    second_rem = second_sum % 11
    second_check = 0 if second_rem < 2 else 11 - second_rem

    return digits[-2:] == f"{first_check}{second_check}"


def format_cnpj(cnpj: str) -> str:
    d = only_digits(cnpj)
    return f"{d[:2]}.{d[2:5]}.{d[5:8]}/{d[8:12]}-{d[12:14]}"


def normalize_valor(raw_value: str) -> float | None:
    cleaned = raw_value.strip().replace("R$", "").replace(" ", "")
    if not cleaned:
        return None
    if "," in cleaned:
        cleaned = cleaned.replace(".", "").replace(",", ".")
    try:
        return float(cleaned)
    except ValueError:
        return None


def normalize_date(raw_date: str) -> str:
    cleaned = raw_date.strip()
    for fmt in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(cleaned, fmt).strftime("%d/%m/%Y")
        except ValueError:
            continue
    return cleaned


def load_fornecedores_categorias(xlsx_path: Path) -> dict[str, str]:
    categorias: dict[str, str] = {}
    if not xlsx_path.exists():
        return categorias

    workbook = openpyxl.load_workbook(xlsx_path, read_only=True, data_only=True)
    try:
        sheet = workbook.active
        rows = list(sheet.iter_rows(values_only=True))
        if not rows:
            return categorias

        headers = [str(col).strip().lower() if col is not None else "" for col in rows[0]]
        doc_idx = next((i for i, h in enumerate(headers) if h in {"documento", "cnpj", "cnpj_fornecedor"}), None)
        cat_idx = next((i for i, h in enumerate(headers) if h == "categoria"), None)
        if doc_idx is None or cat_idx is None:
            return categorias

        for row in rows[1:]:
            doc_val = row[doc_idx] if doc_idx < len(row) else None
            cat_val = row[cat_idx] if cat_idx < len(row) else None
            if doc_val is None or cat_val is None:
                continue
            digits = only_digits(str(doc_val))
            if len(digits) == 14:
                categorias[digits] = str(cat_val).strip()
    finally:
        workbook.close()

    return categorias


def evaluate_lote_rows(
    lote_name: str,
    rows: list[dict[str, str]],
    categorias_por_cnpj: dict[str, str],
    limite_alcada: float,
    limite_marketing: float,
) -> list[dict[str, str]]:
    results: list[dict[str, str]] = []
    aborted = False

    for row in rows:
        id_pagamento = (row.get("id_pagamento") or "").strip()
        raw_cnpj = (row.get("cnpj_fornecedor") or "").strip()
        raw_valor = (row.get("valor") or "").strip()
        raw_vencimento = (row.get("vencimento") or "").strip()

        if aborted:
            results.append({
                "lote": lote_name,
                "id_pagamento": id_pagamento,
                "cnpj": "",
                "valor": "",
                "vencimento": "",
                "status": "NAO_PROCESSADO",
            })
            continue

        valor = normalize_valor(raw_valor)
        if valor is None or valor <= 0:
            results.append({
                "lote": lote_name,
                "id_pagamento": id_pagamento,
                "cnpj": "",
                "valor": "",
                "vencimento": "",
                "status": "ERRO_CRITICO",
            })
            aborted = True
            continue

        vencimento = normalize_date(raw_vencimento)
        valor_str = f"{valor:.2f}"

        if not validate_cnpj(raw_cnpj):
            results.append({
                "lote": lote_name,
                "id_pagamento": id_pagamento,
                "cnpj": raw_cnpj,
                "valor": valor_str,
                "vencimento": vencimento,
                "status": "REJEITADO_CADASTRO",
            })
            continue

        cnpj_digits = only_digits(raw_cnpj)
        cnpj_masked = format_cnpj(cnpj_digits)

        if valor > limite_alcada:
            results.append({
                "lote": lote_name,
                "id_pagamento": id_pagamento,
                "cnpj": cnpj_masked,
                "valor": valor_str,
                "vencimento": vencimento,
                "status": "AUDITORIA",
            })
            continue

        categoria = categorias_por_cnpj.get(cnpj_digits, "")
        if categoria.lower() == "marketing" and valor > limite_marketing:
            results.append({
                "lote": lote_name,
                "id_pagamento": id_pagamento,
                "cnpj": cnpj_masked,
                "valor": valor_str,
                "vencimento": vencimento,
                "status": "AUDITORIA",
            })
            continue

        results.append({
            "lote": lote_name,
            "id_pagamento": id_pagamento,
            "cnpj": cnpj_masked,
            "valor": valor_str,
            "vencimento": vencimento,
            "status": "APROVADO",
        })

    return results


def process_lotes(settings: Settings) -> list[dict[str, str]]:
    logger = get_logger("lote", settings.saida_dir / "logs")
    categorias = load_fornecedores_categorias(settings.dados_dir / "fornecedores.xlsx")
    lotes_dir = settings.dados_dir / "lotes"
    lote_files = [lotes_dir / f"lote_0{i}.csv" for i in (1, 2, 3)]

    all_results: list[dict[str, str]] = []

    for lote_file in lote_files:
        lote_name = lote_file.stem
        try:
            with lote_file.open("r", encoding="utf-8", newline="") as file:
                reader = csv.DictReader(file, delimiter=";")
                rows = list(reader)
            lote_results = evaluate_lote_rows(
                lote_name=lote_name,
                rows=rows,
                categorias_por_cnpj=categorias,
                limite_alcada=settings.limite_alcada,
                limite_marketing=settings.limite_marketing,
            )
            for item in lote_results:
                status = item["status"]
                msg = f"Lote {lote_name} | ID {item['id_pagamento']} | Status {status}"
                if status in {"AUDITORIA", "REJEITADO_CADASTRO"}:
                    logger.warning(msg)
                else:
                    logger.info(msg)
            all_results.extend(lote_results)
        except OSError as exc:
            logger.error(f"Erro ao ler arquivo {lote_file}: {exc}")
        finally:
            logger.info(f"Fim da tentativa de processamento do lote {lote_name}")

    settings.saida_dir.mkdir(parents=True, exist_ok=True)
    output_path = settings.saida_dir / "lote_resultado.csv"
    fieldnames = ["lote", "id_pagamento", "cnpj", "valor", "vencimento", "status"]
    with output_path.open("w", encoding="utf-8", newline="") as out_file:
        writer = csv.DictWriter(out_file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(all_results)

    return all_results
