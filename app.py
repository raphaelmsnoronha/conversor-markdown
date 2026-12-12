from __future__ import annotations

import argparse
import subprocess
import sys
import threading
from pathlib import Path

from config import APP_NAME, load_config
from conversion import convert_file, convert_text, save_markdown  # noqa: F401  (convert_file é a API pública)
from explorer_selection import get_selected_files
from hotkey import register_hotkey, run_hotkey_listener, unhook_hotkeys, wait_for_hotkeys  # noqa: F401
from logger import setup_logger
from notifications import notify_error, notify_info, notify_success

_busy = threading.Lock()
_last_output: list[Path] = []


def reveal_in_folder(path: Path) -> None:
    """Abre a pasta no Explorer com o arquivo já selecionado."""
    subprocess.Popen(["explorer", f"/select,{path}"])


def convert_selected_file() -> None:
    """Atalho global e bandeja: converte o que estiver selecionado no Explorer."""
    logger = setup_logger()
    if not _busy.acquire(blocking=False):
        notify_info(APP_NAME, "Já há uma conversão em andamento. Aguarde o aviso de conclusão.")
        return
    try:
        selected = get_selected_files()
        if not selected:
            notify_error("Nada para converter", "Nenhum arquivo selecionado no Windows Explorer.")
            return
        _convert_with_notifications(selected)
    except Exception as exc:
        logger.exception("Falha na conversão por atalho")
        notify_error("Falha ao converter", str(exc))
    finally:
        _busy.release()


def _convert_with_notifications(paths: list[Path], mode: str = "auto") -> int:
    """Converte avisando o início, o sucesso e cada erro. Devolve o número de falhas."""
    logger = setup_logger()
    total = len(paths)
    first = Path(paths[0]).name
    notify_info(f"{APP_NAME}: convertendo…", first if total == 1 else f"{total} arquivos, começando por {first}")
    outputs: list[Path] = []
    errors: list[str] = []
    taken: set[Path] = set()  # saídas deste lote: não se sobrescrevem entre si
    for path in paths:
        try:
            outputs.append(convert_file(path, mode, taken=taken))
            print(f"Arquivo Markdown gerado: {outputs[-1]}")
        except Exception as exc:
            logger.exception("Falha ao converter %s", path)
            errors.append(f"{Path(path).name}: {exc}")
            print(f"Erro em {path.name}: {exc}", file=sys.stderr)
    if outputs:
        _last_output[:] = [outputs[-1]]
    if errors:
        done = f"{len(outputs)} de {total} convertido(s). " if total > 1 else ""
        notify_error("Falha ao converter", done + " | ".join(errors))
    elif total == 1:
        notify_success("Markdown gerado", str(outputs[0]))
    else:
        notify_success("Markdown gerado", f"{total} arquivos convertidos em {outputs[-1].parent}")
    return len(errors)


def _open_window() -> None:
    if getattr(sys, "frozen", False):
        subprocess.Popen([sys.executable, "--gui"])
    else:
        subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "--gui"])


def _show_last_output() -> None:
    if _last_output and _last_output[0].exists():
        reveal_in_folder(_last_output[0])
    else:
        notify_info(APP_NAME, "Nenhum Markdown foi gerado desde que o programa abriu.")


def run_background() -> None:
    config = load_config()
    logger = setup_logger()
    logger.info("Aplicativo iniciado em segundo plano. Hotkey=%s", config.hotkey)
    shortcut = config.hotkey.replace("+", " + ").title()
    notify_info(APP_NAME, f"Rodando em segundo plano. Selecione um arquivo no Explorer e aperte {shortcut}.")

    def on_hotkey() -> None:
        # Fora da thread do teclado, para um OCR demorado não travar o atalho.
        threading.Thread(target=convert_selected_file, daemon=True).start()

    register_hotkey(config.hotkey, on_hotkey)

    try:
        from tray import run_tray

        run_tray(on_hotkey, unhook_hotkeys, _open_window, _show_last_output, config.hotkey)
    except Exception as exc:
        logger.warning("Bandeja indisponível; mantendo apenas hotkey. error=%s", exc)
        wait_for_hotkeys()


def install_requirements() -> int:
    requirements = Path(__file__).with_name("requirements.txt")
    return subprocess.call([sys.executable, "-m", "pip", "install", "-r", str(requirements)])


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="NoronhaMarkdown",
        description=f"{APP_NAME}: converte Word, PDF, planilhas, e-mails, páginas e imagens em Markdown.",
    )
    parser.add_argument("file", nargs="*", help="Arquivo(s) para converter direto, sem abrir a janela.")
    parser.add_argument(
        "--mode",
        choices=["auto", "docx", "pdf", "pdf_ocr", "image", "html", "excel"],
        default="auto",
        help="Tipo de conversão a usar.",
    )
    parser.add_argument(
        "--gui",
        action="store_true",
        help="Abre a janela (os arquivos informados já entram na lista).",
    )
    parser.add_argument(
        "--background",
        action="store_true",
        help="Executa em segundo plano aguardando o atalho global.",
    )
    parser.add_argument(
        "--sem-aviso",
        action="store_true",
        help="Não mostra notificações do Windows ao converter pela linha de comando.",
    )
    parser.add_argument(
        "--install-deps",
        action="store_true",
        help="Instala as dependências listadas em requirements.txt.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    if args.install_deps:
        return install_requirements()

    logger = setup_logger()
    try:
        if args.background:
            run_background()
            return 0
        if args.gui or not args.file:
            from gui import run_gui

            run_gui(args.file)
            return 0
        if args.sem_aviso:
            failures = 0
            taken: set[Path] = set()
            for item in args.file:
                try:
                    print(f"Arquivo Markdown gerado: {convert_file(item, args.mode, taken=taken)}")
                except Exception as exc:
                    failures += 1
                    logger.exception("Falha ao converter %s", item)
                    print(f"Erro em {Path(item).name}: {exc}", file=sys.stderr)
            return 1 if failures else 0
        # Botão direito do Explorer e linha de comando: o EXE não tem console,
        # então o retorno é por notificação do Windows.
        return 1 if _convert_with_notifications([Path(item) for item in args.file], args.mode) else 0
    except KeyboardInterrupt:
        logger.info("Aplicativo encerrado pelo usuário.")
        return 0
    except Exception as exc:
        logger.exception("Falha na execução")
        notify_error(f"{APP_NAME}: erro", str(exc))
        if sys.stderr is not None:
            print(f"Erro: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
