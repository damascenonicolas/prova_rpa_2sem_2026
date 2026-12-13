from dataclasses import dataclass
import os
from pathlib import Path


SECRET_FIELDS = {"portal_password", "erp_token", "smtp_password"}


def _parse_bool(value: str | None, default: bool) -> bool:
    if value is None:
        return default
    normalized = value.strip().lower()
    if normalized in {"1", "true", "sim", "yes", "on"}:
        return True
    if normalized in {"0", "false", "nao", "não", "no", "off"}:
        return False
    return default


def _load_dotenv_if_exists(dotenv_path: Path) -> None:
    if not dotenv_path.exists():
        return
    with dotenv_path.open("r", encoding="utf-8") as file:
        for raw_line in file:
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            os.environ.setdefault(key, val)


@dataclass(frozen=True)
class Settings:
    bot_name: str
    ra: str
    max_retries: int
    timeout_segundos: float
    modo_producao: bool
    limite_alcada: float
    limite_marketing: float
    portal_url: str
    portal_user: str
    portal_password: str
    catalogo_url: str
    cotacao_base_url: str
    erp_api_url: str
    erp_token: str
    smtp_host: str
    smtp_port: int
    smtp_use_tls: bool
    smtp_user: str
    smtp_password: str
    email_remetente: str
    email_destinatario: str
    robo_dir: Path
    dados_dir: Path
    saida_dir: Path
    estado_dir: Path


def load_settings(base_dir: Path | None = None) -> Settings:
    robo_dir = base_dir or Path(__file__).resolve().parent.parent
    repo_root = robo_dir.parent
    _load_dotenv_if_exists(robo_dir / ".env")

    return Settings(
        bot_name=os.getenv("BOT_NAME", "ContaFacilBot").strip(),
        ra=os.getenv("RA", "6326314").strip(),
        max_retries=int(os.getenv("MAX_RETRIES", "3")),
        timeout_segundos=float(os.getenv("TIMEOUT_SEGUNDOS", "10.0")),
        modo_producao=_parse_bool(os.getenv("MODO_PRODUCAO"), False),
        limite_alcada=float(os.getenv("LIMITE_ALCADA", "10000.00")),
        limite_marketing=float(os.getenv("LIMITE_MARKETING", "5000.00")),
        portal_url=os.getenv("PORTAL_URL", "http://localhost:8000/portal/login.html").strip(),
        portal_user=os.getenv("PORTAL_USER", "").strip(),
        portal_password=os.getenv("PORTAL_PASSWORD", ""),
        catalogo_url=os.getenv("CATALOGO_URL", "http://localhost:8000/catalogo/").strip(),
        cotacao_base_url=os.getenv("COTACAO_BASE_URL", "http://localhost:8000/api/cotacao").strip(),
        erp_api_url=os.getenv("ERP_API_URL", "http://localhost:8000/api/erp/lancamentos").strip(),
        erp_token=os.getenv("ERP_TOKEN", ""),
        smtp_host=os.getenv("SMTP_HOST", "localhost").strip(),
        smtp_port=int(os.getenv("SMTP_PORT", "1025")),
        smtp_use_tls=_parse_bool(os.getenv("SMTP_USE_TLS"), False),
        smtp_user=os.getenv("SMTP_USER", "").strip(),
        smtp_password=os.getenv("SMTP_PASSWORD", ""),
        email_remetente=os.getenv("EMAIL_REMETENTE", "robo@contafacil.local").strip(),
        email_destinatario=os.getenv("EMAIL_DESTINATARIO", "gestor@contafacil.local").strip(),
        robo_dir=robo_dir,
        dados_dir=repo_root / "dados",
        saida_dir=robo_dir / "saida",
        estado_dir=robo_dir / "estado",
    )


def print_settings(settings: Settings) -> None:
    for field_name, value in settings.__dict__.items():
        display_value = "****" if field_name in SECRET_FIELDS and value else value
        print(f"{field_name}: {display_value!r} ({type(value).__name__})")
