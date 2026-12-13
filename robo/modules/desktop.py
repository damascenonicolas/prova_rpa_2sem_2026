import csv
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from config.settings import Settings
from modules.logger import get_logger

try:
    import pyautogui
except ImportError:
    pyautogui = None

try:
    import pygetwindow as gw
except ImportError:
    gw = None


def _get_window_title(settings: Settings) -> str:
    configured = getattr(settings, "erp_desktop_title", None)
    if isinstance(configured, str) and configured.strip():
        return configured.strip()
    env_title = os.getenv("ERP_DESKTOP_TITLE", "").strip()
    if env_title:
        return env_title
    return "ERP Legado - Contas a Pagar"


def _format_cnpj(raw: str) -> str:
    digits = re.sub(r"\D", "", raw or "")
    if len(digits) == 14:
        return f"{digits[:2]}.{digits[2:5]}.{digits[5:8]}/{digits[8:12]}-{digits[12:]}"
    return (raw or "").strip()


def _format_valor(raw: str) -> str:
    cleaned = (raw or "").replace("R$", "").replace("r$", "").strip()
    cleaned = re.sub(r"\s+", "", cleaned)
    if not cleaned:
        return ""
    if "," in cleaned and "." in cleaned:
        if cleaned.rfind(",") > cleaned.rfind("."):
            cleaned = cleaned.replace(".", "").replace(",", ".")
        else:
            cleaned = cleaned.replace(",", "")
    elif "," in cleaned:
        cleaned = cleaned.replace(",", ".")
    try:
        amount = float(cleaned)
    except ValueError:
        return (raw or "").replace(".", ",").strip()
    return f"{amount:.2f}".replace(".", ",")


def _format_vencimento(raw: str) -> str:
    val = (raw or "").strip()
    if not val:
        return ""
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(val, fmt).strftime("%d/%m/%Y")
        except ValueError:
            continue
    return val


def _load_approved_records(lote_csv: Path) -> list[dict[str, str]]:
    if not lote_csv.exists():
        return []

    approved: list[dict[str, str]] = []
    with lote_csv.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            status = (row.get("status") or "").strip().upper()
            if status == "APROVADO":
                approved.append({
                    "id_pagamento": (row.get("id_pagamento") or "").strip(),
                    "cnpj": _format_cnpj(row.get("cnpj") or ""),
                    "valor": _format_valor(row.get("valor") or ""),
                    "vencimento": _format_vencimento(row.get("vencimento") or ""),
                })
    return approved


def _configure_pyautogui(pause: float = 0.25) -> bool:
    if pyautogui is None:
        return False
    pyautogui.FAILSAFE = True
    pyautogui.PAUSE = pause
    return True


def _find_and_activate_window(window_title: str) -> tuple[bool, str, Any]:
    if gw is None:
        return False, "pygetwindow nao instalado", None

    windows = gw.getWindowsWithTitle(window_title)
    if not windows:
        return False, f"janela '{window_title}' nao encontrada", None

    win = windows[0]
    try:
        if getattr(win, "isMinimized", False):
            win.restore()
    except Exception:
        pass

    try:
        win.activate()
    except Exception as exc:
        err_text = str(exc)
        if "0" not in err_text and "exito" not in err_text.lower() and "success" not in err_text.lower():
            return False, f"falha ao ativar janela '{window_title}': {exc}", win

    return True, f"janela '{win.title}' ativada", win


def _focus_id_field(win: Any) -> None:
    if pyautogui is None or win is None:
        return
    left = getattr(win, "left", 100)
    top = getattr(win, "top", 100)
    target_x = int(left) + 220
    target_y = int(top) + 75
    pyautogui.click(target_x, target_y)


def _capture_screenshot(target_path: Path) -> bool:
    if pyautogui is None:
        return False
    target_path.parent.mkdir(parents=True, exist_ok=True)
    img = pyautogui.screenshot()
    img.save(target_path)
    return True


def _type_approved_with_tab(records: list[dict[str, str]]) -> int:
    if pyautogui is None or not records:
        return 0

    count = 0
    for item in records:
        fields = [
            item.get("id_pagamento", ""),
            item.get("cnpj", ""),
            item.get("valor", ""),
            item.get("vencimento", ""),
        ]
        for idx, value in enumerate(fields):
            if value:
                pyautogui.write(value, interval=0.02)
            if idx < len(fields) - 1:
                pyautogui.press("tab")
        pyautogui.press("enter")
        count += 1
    return count


def collect_desktop_status(settings: Settings) -> list[dict[str, str]]:
    window_title = _get_window_title(settings)
    gui_ready = _configure_pyautogui(pause=0.25)
    approved_records = _load_approved_records(settings.saida_dir / "lote_resultado.csv")
    total_aprovados = len(approved_records)

    evidencias_dir = settings.saida_dir / "evidencias"
    antes_path = evidencias_dir / "antes.png"
    depois_path = evidencias_dir / "depois.png"

    rows: list[dict[str, str]] = []

    if not gui_ready or pyautogui is None:
        rows.append({
            "etapa": "tela_pyautogui",
            "status": "ERRO",
            "detalhe": "pyautogui nao instalado ou indisponivel",
        })
        rows.append({
            "etapa": "contagem_final",
            "status": "ERRO",
            "detalhe": f"total_aprovados={total_aprovados} | digitados=0",
        })
        return rows

    size = pyautogui.size()
    rows.append({
        "etapa": "tela_pyautogui",
        "status": "OK",
        "detalhe": f"resolucao={size.width}x{size.height} | failsafe=True | pause=0.25",
    })

    win_ok, win_msg, win = _find_and_activate_window(window_title)
    if not win_ok:
        rows.append({
            "etapa": "janela_alvo",
            "status": "ERRO",
            "detalhe": win_msg,
        })
        rows.append({
            "etapa": "contagem_final",
            "status": "ERRO",
            "detalhe": f"total_aprovados={total_aprovados} | digitados=0",
        })
        return rows

    rows.append({
        "etapa": "janela_alvo",
        "status": "OK",
        "detalhe": win_msg,
    })

    antes_ok = _capture_screenshot(antes_path)
    rows.append({
        "etapa": "captura_antes",
        "status": "OK" if antes_ok else "ERRO",
        "detalhe": str(antes_path),
    })

    _focus_id_field(win)
    digitados = _type_approved_with_tab(approved_records)
    rows.append({
        "etapa": "digitacao_aprovados",
        "status": "OK",
        "detalhe": f"aprovados_encontrados={total_aprovados} | processados={digitados}",
    })

    depois_ok = _capture_screenshot(depois_path)
    rows.append({
        "etapa": "captura_depois",
        "status": "OK" if depois_ok else "ERRO",
        "detalhe": str(depois_path),
    })

    rows.append({
        "etapa": "contagem_final",
        "status": "OK",
        "detalhe": f"total_aprovados={total_aprovados} | digitados={digitados}",
    })

    return rows


def process_desktop(settings: Settings) -> list[dict[str, Any]]:
    logger = get_logger("desktop", settings.saida_dir / "logs")
    logger.info("Iniciando rotina de automação desktop")

    rows = collect_desktop_status(settings=settings)
    for row in rows:
        logger.info(f"Desktop | {row['etapa']} | {row['status']} | {row['detalhe']}")

    settings.saida_dir.mkdir(parents=True, exist_ok=True)
    out_path: Path = settings.saida_dir / "desktop_resultado.csv"
    fieldnames = ["etapa", "status", "detalhe"]
    with out_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    logger.info(f"Arquivo de saída salvo em {out_path}")
    return rows