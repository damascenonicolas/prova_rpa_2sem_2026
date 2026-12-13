from bs4 import BeautifulSoup
import csv
from pathlib import Path
from typing import Any
import requests

from config.settings import Settings
from modules.logger import get_logger


def parse_catalogo_html(html: str) -> list[dict[str, Any]]:
    soup = BeautifulSoup(html, "html.parser")
    items: list[dict[str, Any]] = []

    table = soup.find("table")
    if table:
        rows = table.find_all("tr")
        headers: list[str] = []
        for idx, tr in enumerate(rows):
            cells = [c.get_text(" ", strip=True) for c in tr.find_all(["th", "td"])]
            if not cells:
                continue
            if idx == 0 and tr.find_all("th"):
                headers = [h.lower() for h in cells]
                continue
            item = {
                headers[i] if i < len(headers) else f"col_{i}": val
                for i, val in enumerate(cells)
            }
            if item:
                items.append(item)
        if items:
            return items

    cards = soup.select("[data-item], .item, .produto, .card, article")
    for card in cards:
        text_parts = [line.strip() for line in card.get_text("\n", strip=True).splitlines() if line.strip()]
        if text_parts:
            items.append({
                "titulo": text_parts[0],
                "detalhes": " | ".join(text_parts[1:]),
            })

    return items


def fetch_cotacao(base_url: str, moeda: str = "USD", timeout: float = 10.0, max_retries: int = 3) -> dict[str, Any]:
    url = base_url.rstrip("/")
    params = {"moeda": moeda} if "moeda=" not in url else None
    last_exc: Exception | None = None

    for attempt in range(1, max_retries + 1):
        try:
            resp = requests.get(url, params=params, timeout=timeout)
            resp.raise_for_status()
            data = resp.json()
            return data if isinstance(data, dict) else {"raw": data}
        except Exception as exc:
            last_exc = exc

    raise RuntimeError(f"Falha ao consultar cotação em {url}: {last_exc}")


def process_catalogo(settings: Settings) -> list[dict[str, Any]]:
    logger = get_logger("catalogo", settings.saida_dir / "logs")
    items: list[dict[str, Any]] = []

    try:
        logger.info(f"Consultando catálogo em {settings.catalogo_url}")
        resp = requests.get(settings.catalogo_url, timeout=settings.timeout_segundos)
        resp.raise_for_status()
        items = parse_catalogo_html(resp.text)
        logger.info(f"Itens extraídos do catálogo: {len(items)}")
    except Exception as exc:
        logger.error(f"Erro ao acessar catálogo ({settings.catalogo_url}): {exc}")

    try:
        cotacao = fetch_cotacao(
            base_url=settings.cotacao_base_url,
            moeda="USD",
            timeout=settings.timeout_segundos,
            max_retries=settings.max_retries,
        )
        logger.info(f"Cotação obtida: {cotacao}")
    except Exception as exc:
        logger.warning(f"Cotação indisponível no momento: {exc}")

    settings.saida_dir.mkdir(parents=True, exist_ok=True)
    out_path: Path = settings.saida_dir / "catalogo.csv"
    fieldnames = sorted({k for row in items for k in row.keys()}) or ["titulo", "detalhes"]

    with out_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(items)

    logger.info(f"Arquivo de saída salvo em {out_path}")
    return items
