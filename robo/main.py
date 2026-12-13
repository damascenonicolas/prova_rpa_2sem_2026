import shutil
import sys
from pathlib import Path
from config.settings import load_settings, print_settings
from modules.catalogo import process_catalogo
from modules.desktop import process_desktop
from modules.email import process_email
from modules.erp import process_erp
from modules.faturas import process_faturas
from modules.lote import process_lotes
from modules.portal import process_portal


PIPELINE_ORDER = [
    ("lote", process_lotes),
    ("catalogo", process_catalogo),
    ("faturas", process_faturas),
    ("erp", process_erp),
    ("portal", process_portal),
    ("email", process_email),
]


def clear_state_dir(estado_dir: Path) -> None:
    if not estado_dir.exists():
        print(f"Diretório de estado não existe: {estado_dir}")
        return

    removed = 0
    for item in estado_dir.iterdir():
        if item.is_dir():
            shutil.rmtree(item)
        else:
            item.unlink()
        removed += 1

    print(f"Estado limpo em {estado_dir} ({removed} item(ns) removido(s)).")


def run_command(command: str, args: list[str] | None = None) -> int:
    args = args or []
    settings = load_settings()

    try:
        if "--limpar-estado" in args:
            clear_state_dir(settings.estado_dir)

        if command == "config":
            print_settings(settings)
            return 0

        if command == "lote":
            process_lotes(settings)
            return 0

        if command == "desktop":
            process_desktop(settings)
            return 0

        if command == "catalogo":
            process_catalogo(settings)
            return 0

        if command == "faturas":
            process_faturas(settings)
            return 0

        if command == "erp":
            process_erp(settings)
            return 0

        if command == "portal":
            process_portal(settings)
            return 0

        if command == "email":
            process_email(settings)
            return 0

        if command == "tudo":
            for step_name, step_fn in PIPELINE_ORDER:
                print(f"\n--- Executando etapa: {step_name} ---")
                step_fn(settings)
            return 0

        print(f"Comando '{command}' ainda não implementado.")
        return 1
    except Exception as exc:
        print(f"Erro ao executar comando '{command}': {exc}")
        return 1


def interactive_menu() -> int:
    options = [
        ("1", "config"),
        ("2", "lote"),
        ("3", "desktop"),
        ("4", "catalogo"),
        ("5", "faturas"),
        ("6", "erp"),
        ("7", "portal"),
        ("8", "email"),
        ("9", "tudo"),
    ]
    while True:
        print("\n=== ContaFacil RPA ===")
        for key, cmd in options:
            print(f"{key} - {cmd}")
        print("0 - Sair")
        raw_choice = input("Escolha uma opção: ").strip()
        parts = raw_choice.split()
        if not parts:
            print("Opção inválida.")
            continue

        choice = parts[0].lower()
        extra_args = parts[1:]

        if choice == "0":
            return 0

        matched = next((cmd for key, cmd in options if key == choice or cmd == choice), None)
        if not matched:
            print("Opção inválida.")
            continue

        code = run_command(matched, extra_args)
        if code != 0:
            print(f"Comando '{matched}' finalizou com código {code}.")


def main() -> int:
    if len(sys.argv) == 1:
        return interactive_menu()
    return run_command(sys.argv[1].strip().lower(), sys.argv[2:])


if __name__ == "__main__":
    sys.exit(main())