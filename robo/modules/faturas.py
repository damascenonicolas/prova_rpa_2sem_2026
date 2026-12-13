import asyncio
from collections import Counter
from datetime import date, datetime
import json
import logging
from pathlib import Path
import re
import time
from typing import Any
from urllib.error import URLError
from urllib.request import urlopen

import openpyxl
import pdfplumber

from config.settings import Settings

try:
    from config.logger import get_logger  # type: ignore[attr-defined]

    logger = get_logger(__name__)
except ImportError:
    logger = logging.getLogger(__name__)

FATURAS_COLUMNS = [
    "arquivo",
    "numero",
    "documento",
    "razao_social",
    "categoria",
    "emissao",
    "vencimento",
    "moeda",
    "valor_original",
    "cotacao",
    "valor_brl",
    "email_contato",
]

PENDENCIAS_COLUMNS = [
    "arquivo",
    "motivo",
]

RESUMO_COLUMNS = [
    "razao_social",
    "qtd_faturas",
    "total_brl",
]

ANOMALIAS_COLUMNS = [
    "arquivo",
    "tipo",
    "detalhe",
]

COLUNAS_MOEDA_2CASAS = {
    "valor_original",
    "cotacao",
    "valor_brl",
    "total_brl",
}


def _somente_digitos(valor: str) -> str:
    return re.sub(r"\D", "", valor or "")


def _formatar_documento(digitos: str) -> str:
    limpo = _somente_digitos(digitos)
    if len(limpo) == 14:
        return f"{limpo[0:2]}.{limpo[2:5]}.{limpo[5:8]}/{limpo[8:12]}-{limpo[12:14]}"
    return limpo


def _mascarar_email(email: str | None) -> str:
    if not email or "@" not in email:
        return "***"
    usuario, dominio = email.split("@", 1)
    prefixo = usuario[:2] if len(usuario) >= 2 else usuario[:1]
    return f"{prefixo}***@{dominio}"


def _normalizar_data(texto_data: str | None) -> tuple[str | None, date | None]:
    if not texto_data:
        return None, None
    limpo = texto_data.strip()
    for formato in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            dt = datetime.strptime(limpo, formato).date()
            return dt.strftime("%d/%m/%Y"), dt
        except ValueError:
            continue
    return None, None


def _parse_valor_monetario(texto_valor: str | None) -> float | None:
    if not texto_valor:
        return None
    bruto = texto_valor.strip()
    bruto = re.sub(r"^(?:R\$|USD|EUR)\s*", "", bruto, flags=re.IGNORECASE).strip()
    if not bruto or not re.search(r"\d", bruto):
        return None

    if "," in bruto and "." in bruto:
        if bruto.rfind(",") > bruto.rfind("."):
            normalizado = bruto.replace(".", "").replace(",", ".")
        else:
            normalizado = bruto.replace(",", "")
    elif "," in bruto:
        partes = bruto.split(",")
        if len(partes[-1]) == 2 and len(partes) == 2:
            normalizado = bruto.replace(",", ".")
        else:
            normalizado = bruto.replace(",", "")
    else:
        normalizado = bruto

    try:
        return float(normalizado)
    except ValueError:
        return None


def _carregar_fornecedores(caminho_xlsx: Path) -> dict[str, dict[str, str]]:
    wb = openpyxl.load_workbook(caminho_xlsx, data_only=True)
    ws = wb["fornecedores"] if "fornecedores" in wb.sheetnames else wb.active

    linhas = list(ws.iter_rows(values_only=True))
    if not linhas:
        return {}

    cabecalho = [str(col).strip().lower() if col is not None else "" for col in linhas[0]]
    idx_doc = cabecalho.index("documento") if "documento" in cabecalho else 0
    idx_razao = cabecalho.index("razao_social") if "razao_social" in cabecalho else 1
    idx_cat = cabecalho.index("categoria") if "categoria" in cabecalho else 2
    idx_email = cabecalho.index("email") if "email" in cabecalho else 3
    idx_moeda = cabecalho.index("moeda") if "moeda" in cabecalho else 4

    cadastro: dict[str, dict[str, str]] = {}
    for linha in linhas[1:]:
        if not linha or linha[idx_doc] is None:
            continue
        doc_key = _somente_digitos(str(linha[idx_doc]))
        if not doc_key:
            continue
        cadastro[doc_key] = {
            "documento": _formatar_documento(doc_key),
            "razao_social": str(linha[idx_razao] or "").strip(),
            "categoria": str(linha[idx_cat] or "").strip(),
            "email": str(linha[idx_email] or "").strip(),
            "moeda": str(linha[idx_moeda] or "BRL").strip().upper(),
        }
    return cadastro


def _extrair_texto_pdf(caminho_pdf: Path) -> str:
    with pdfplumber.open(caminho_pdf) as pdf:
        partes = [pagina.extract_text() or "" for pagina in pdf.pages]
    return "\n".join(partes)


def _extrair_campos_fatura(texto: str) -> dict[str, Any]:
    match_numero = re.search(r"\b(NF-\d{4}-\d{4})\b", texto, flags=re.IGNORECASE)
    numero = match_numero.group(1).upper() if match_numero else None

    documento_bruto: str | None = None
    match_cnpj = re.search(r"\b\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}\b", texto)
    if match_cnpj:
        documento_bruto = match_cnpj.group(0)
    else:
        match_rotulo_doc = re.search(
            r"(?:CNPJ|Supplier\s*ID|Tax\s*ID)\s*:?\s*(\d{9}|\d{14})\b",
            texto,
            flags=re.IGNORECASE,
        )
        if match_rotulo_doc:
            documento_bruto = match_rotulo_doc.group(1)
        else:
            match_14 = re.search(r"\b\d{14}\b", texto)
            match_9 = re.search(r"\b\d{9}\b", texto)
            documento_bruto = match_14.group(0) if match_14 else (match_9.group(0) if match_9 else None)

    emissao_raw: str | None = None
    vencimento_raw: str | None = None

    match_emissao = re.search(
        r"(?:Emissao|Emissão|Issue\s*date|\bDate)\s*:?\s*(\d{2}/\d{2}/\d{4}|\d{4}-\d{2}-\d{2})",
        texto,
        flags=re.IGNORECASE,
    )
    if match_emissao:
        emissao_raw = match_emissao.group(1)

    match_venc = re.search(
        r"(?:Vencimento|Due\s*date|\bDue)\s*:?\s*(\d{2}/\d{2}/\d{4}|\d{4}-\d{2}-\d{2})",
        texto,
        flags=re.IGNORECASE,
    )
    if match_venc:
        vencimento_raw = match_venc.group(1)

    emissao_fmt, emissao_dt = _normalizar_data(emissao_raw)
    vencimento_fmt, vencimento_dt = _normalizar_data(vencimento_raw)

    valor_original: float | None = None
    moeda_texto: str | None = None

    match_total = re.search(
        r"(?:VALOR\s*TOTAL|\bTotal)\s*:?\s*((?:R\$|USD|EUR)?\s*[0-9][0-9.,]*)",
        texto,
        flags=re.IGNORECASE,
    )
    if match_total:
        trecho_total = match_total.group(1).strip()
        match_moeda = re.match(r"^(R\$|USD|EUR)\b", trecho_total, flags=re.IGNORECASE)
        if match_moeda:
            sigla = match_moeda.group(1).upper()
            moeda_texto = "BRL" if sigla == "R$" else sigla
        valor_original = _parse_valor_monetario(trecho_total)

    match_email = re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", texto)
    email_contato = match_email.group(0).strip() if match_email else None

    return {
        "numero": numero,
        "documento_raw": documento_bruto,
        "documento_key": _somente_digitos(documento_bruto or ""),
        "emissao": emissao_fmt,
        "emissao_dt": emissao_dt,
        "vencimento": vencimento_fmt,
        "vencimento_dt": vencimento_dt,
        "valor_original": valor_original,
        "moeda_texto": moeda_texto,
        "email_contato": email_contato,
    }


def _buscar_cotacao_sync(moeda: str, settings: Settings) -> float:
    moeda_upper = moeda.strip().upper()
    if moeda_upper == "BRL":
        return 1.0

    base_url = settings.cotacao_base_url.rstrip("/")
    url = f"{base_url}/{moeda_upper}-BRL"
    timeout = max(1.0, float(settings.timeout_segundos))
    tentativas = max(1, int(settings.max_retries))

    ultimo_erro: Exception | None = None
    for _ in range(tentativas):
        try:
            with urlopen(url, timeout=timeout) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            par = f"{moeda_upper}BRL"
            if isinstance(payload, dict) and par in payload and isinstance(payload[par], dict):
                return float(payload[par]["bid"])
            if isinstance(payload, dict) and "bid" in payload:
                return float(payload["bid"])
            if isinstance(payload, list) and payload and isinstance(payload[0], dict):
                return float(payload[0]["bid"])
            raise ValueError(f"Formato inesperado na resposta de cotacao para {moeda_upper}")
        except (URLError, TimeoutError, ValueError, KeyError, json.JSONDecodeError) as exc:
            ultimo_erro = exc

    raise RuntimeError(f"Falha ao obter cotacao {moeda_upper}-BRL: {ultimo_erro}")


async def _buscar_cotacoes_paralelas(moedas: set[str], settings: Settings) -> dict[str, float]:
    estrangeiras = sorted(m.strip().upper() for m in moedas if m and m.strip().upper() != "BRL")
    cotacoes: dict[str, float] = {"BRL": 1.0}
    if not estrangeiras:
        return cotacoes

    inicio = time.perf_counter()
    loop = asyncio.get_running_loop()

    async def _consultar(moeda: str) -> tuple[str, float | None]:
        try:
            valor = await loop.run_in_executor(None, _buscar_cotacao_sync, moeda, settings)
            return moeda, valor
        except Exception as exc:
            logger.warning("Cotacao indisponivel para %s: %s", moeda, exc)
            return moeda, None

    resultados = await asyncio.gather(*(_consultar(m) for m in estrangeiras))
    for moeda, bid in resultados:
        if bid is not None:
            cotacoes[moeda] = bid

    duracao = time.perf_counter() - inicio
    logger.info("Cotacoes %s consultadas em %.2fs.", estrangeiras, duracao)
    return cotacoes


def _obter_cotacoes(moedas: set[str], settings: Settings) -> dict[str, float]:
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(_buscar_cotacoes_paralelas(moedas, settings))

    cotacoes: dict[str, float] = {"BRL": 1.0}
    for moeda in sorted(m.strip().upper() for m in moedas if m and m.strip().upper() != "BRL"):
        try:
            cotacoes[moeda] = _buscar_cotacao_sync(moeda, settings)
        except Exception as exc:
            logger.warning("Cotacao indisponivel para %s: %s", moeda, exc)
    return cotacoes


def _escrever_planilha_relatorio(
    caminho_saida: Path,
    faturas_rows: list[dict[str, Any]],
    pendencias_rows: list[dict[str, Any]],
    resumo_rows: list[dict[str, Any]],
    anomalias_rows: list[dict[str, Any]],
) -> None:
    caminho_saida.parent.mkdir(parents=True, exist_ok=True)
    wb = openpyxl.Workbook()
    ws_faturas = wb.active
    ws_faturas.title = "faturas"

    abas = [
        ("faturas", FATURAS_COLUMNS, faturas_rows, ws_faturas),
        ("pendencias", PENDENCIAS_COLUMNS, pendencias_rows, None),
        ("resumo_fornecedor", RESUMO_COLUMNS, resumo_rows, None),
        ("anomalias", ANOMALIAS_COLUMNS, anomalias_rows, None),
    ]

    for titulo, colunas, dados, ws_existente in abas:
        ws = ws_existente or wb.create_sheet(title=titulo)
        ws.append(colunas)
        for row_idx, item in enumerate(dados, start=2):
            for col_idx, col_nome in enumerate(colunas, start=1):
                valor = item.get(col_nome)
                celula = ws.cell(row=row_idx, column=col_idx, value=valor)
                if col_nome in COLUNAS_MOEDA_2CASAS and isinstance(valor, (int, float)):
                    celula.number_format = "#,##0.00"

    wb.save(caminho_saida)


def processar_faturas(settings: Settings) -> Path:
    pasta_faturas = settings.dados_dir / "faturas"
    if not pasta_faturas.exists():
        pasta_faturas = settings.dados_dir

    fornecedores = _carregar_fornecedores(settings.dados_dir / "fornecedores.xlsx")
    arquivos_pdf = sorted(pasta_faturas.glob("*.pdf"), key=lambda p: p.name.lower())

    pendencias: list[dict[str, str]] = []
    candidatas: list[dict[str, Any]] = []
    moedas_necessarias: set[str] = set()

    for pdf_path in arquivos_pdf:
        nome_arquivo = pdf_path.name
        try:
            texto = _extrair_texto_pdf(pdf_path)
        except Exception:
            motivo = "ARQUIVO_ILEGIVEL"
            pendencias.append({"arquivo": nome_arquivo, "motivo": motivo})
            logger.warning("Pendencia em %s: %s", nome_arquivo, motivo)
            continue

        if not texto.strip():
            motivo = "ARQUIVO_ILEGIVEL"
            pendencias.append({"arquivo": nome_arquivo, "motivo": motivo})
            logger.warning("Pendencia em %s: %s", nome_arquivo, motivo)
            continue

        campos = _extrair_campos_fatura(texto)

        campos_obrigatorios = [
            ("numero", campos["numero"]),
            ("documento", campos["documento_key"]),
            ("emissao", campos["emissao"]),
            ("vencimento", campos["vencimento"]),
            ("valor_original", campos["valor_original"]),
            ("email_contato", campos["email_contato"]),
        ]
        ausente = next((nome for nome, val in campos_obrigatorios if val is None or val == ""), None)
        if ausente is not None:
            motivo = f"CAMPO_AUSENTE:{ausente}"
            pendencias.append({"arquivo": nome_arquivo, "motivo": motivo})
            logger.warning("Pendencia em %s: %s", nome_arquivo, motivo)
            continue

        fornecedor = fornecedores.get(campos["documento_key"])
        if not fornecedor:
            motivo = "FORNECEDOR_NAO_CADASTRADO"
            pendencias.append({"arquivo": nome_arquivo, "motivo": motivo})
            logger.warning("Pendencia em %s: %s", nome_arquivo, motivo)
            continue

        moeda = (campos["moeda_texto"] or fornecedor["moeda"] or "BRL").upper()
        moedas_necessarias.add(moeda)
        candidatas.append(
            {
                "arquivo": nome_arquivo,
                "numero": campos["numero"],
                "documento": fornecedor["documento"] or _formatar_documento(campos["documento_key"]),
                "razao_social": fornecedor["razao_social"],
                "categoria": fornecedor["categoria"],
                "emissao": campos["emissao"],
                "vencimento": campos["vencimento"],
                "emissao_dt": campos["emissao_dt"],
                "vencimento_dt": campos["vencimento_dt"],
                "moeda": moeda,
                "valor_original": round(float(campos["valor_original"]), 2),
                "email_contato": campos["email_contato"],
            }
        )

    cotacoes = _obter_cotacoes(moedas_necessarias, settings)
    extraidas: list[dict[str, Any]] = []

    for item in candidatas:
        moeda = item["moeda"]
        cotacao = cotacoes.get(moeda)
        if cotacao is None:
            motivo = f"FALHA_COTACAO:{moeda}"
            pendencias.append({"arquivo": item["arquivo"], "motivo": motivo})
            logger.warning("Pendencia em %s: %s", item["arquivo"], motivo)
            continue

        valor_original = item["valor_original"]
        valor_brl = round(valor_original * cotacao, 2)
        registro = {
            **item,
            "cotacao": cotacao,
            "valor_brl": valor_brl,
        }
        extraidas.append(registro)
        logger.info(
            "Fatura processada | arquivo=%s numero=%s fornecedor=%s moeda=%s valor_brl=%.2f email=%s",
            registro["arquivo"],
            registro["numero"],
            registro["razao_social"],
            registro["moeda"],
            registro["valor_brl"],
            _mascarar_email(registro["email_contato"]),
        )

    contagem_numeros = Counter(item["numero"] for item in extraidas)
    anomalias: list[dict[str, str]] = []
    agrupado_fornecedor: dict[str, dict[str, Any]] = {}

    for item in extraidas:
        if contagem_numeros[item["numero"]] > 1:
            anomalias.append(
                {
                    "arquivo": item["arquivo"],
                    "tipo": "NUMERO_DUPLICADO",
                    "detalhe": f"Numero {item['numero']} aparece em {contagem_numeros[item['numero']]} PDFs.",
                }
            )

        if item["vencimento_dt"] and item["emissao_dt"] and item["vencimento_dt"] < item["emissao_dt"]:
            anomalias.append(
                {
                    "arquivo": item["arquivo"],
                    "tipo": "VENCIMENTO_ANTES_EMISSAO",
                    "detalhe": f"Vencimento ({item['vencimento']}) anterior a emissao ({item['emissao']}).",
                }
            )

        if float(item["valor_brl"]) > float(settings.limite_alcada):
            anomalias.append(
                {
                    "arquivo": item["arquivo"],
                    "tipo": "VALOR_ACIMA_ALCADA",
                    "detalhe": f"Valor em BRL ({item['valor_brl']:.2f}) acima do limite ({float(settings.limite_alcada):.2f}).",
                }
            )

        razao = item["razao_social"]
        if razao not in agrupado_fornecedor:
            agrupado_fornecedor[razao] = {
                "razao_social": razao,
                "qtd_faturas": 0,
                "total_brl": 0.0,
            }
        agrupado_fornecedor[razao]["qtd_faturas"] += 1
        agrupado_fornecedor[razao]["total_brl"] = round(
            agrupado_fornecedor[razao]["total_brl"] + float(item["valor_brl"]), 2
        )

    faturas_ordenadas = sorted(extraidas, key=lambda r: (str(r["numero"]), str(r["arquivo"])))
    pendencias_ordenadas = sorted(pendencias, key=lambda r: str(r["arquivo"]))
    resumo_ordenado = sorted(
        agrupado_fornecedor.values(),
        key=lambda r: (-float(r["total_brl"]), str(r["razao_social"])),
    )
    anomalias_ordenadas = sorted(anomalias, key=lambda r: (str(r["arquivo"]), str(r["tipo"])))

    caminho_saida = settings.saida_dir / "relatorio_faturas.xlsx"
    _escrever_planilha_relatorio(
        caminho_saida=caminho_saida,
        faturas_rows=faturas_ordenadas,
        pendencias_rows=pendencias_ordenadas,
        resumo_rows=resumo_ordenado,
        anomalias_rows=anomalias_ordenadas,
    )
    return caminho_saida


process_faturas = processar_faturas