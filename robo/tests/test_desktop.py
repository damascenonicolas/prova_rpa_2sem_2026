from pathlib import Path
from config.settings import load_settings
from modules.desktop import collect_desktop_status


def test_collect_desktop_status_simulado(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("SAIDA_DIR", str(tmp_path / "saida"))
    monkeypatch.setenv("DADOS_DIR", str(tmp_path / "dados"))
    monkeypatch.setenv("MODO_PRODUCAO", "false")
    settings = load_settings()
    settings.saida_dir.mkdir(parents=True, exist_ok=True)

    rows = collect_desktop_status(settings=settings, modo_producao=False)
    assert any(r["etapa"] == "ambiente_sistema" and r["status"] == "OK" for r in rows)
    assert any(r["etapa"] == "acao_desktop" and r["status"] == "SIMULADO_OK" for r in rows)
