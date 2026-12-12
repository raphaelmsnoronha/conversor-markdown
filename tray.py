from __future__ import annotations

from collections.abc import Callable

from PIL import Image, ImageDraw

from config import APP_NAME, resource_path


def run_tray(
    convert_callback: Callable[[], None],
    exit_callback: Callable[[], None],
    open_window_callback: Callable[[], None] | None = None,
    open_last_callback: Callable[[], None] | None = None,
    hotkey: str = "",
) -> None:
    import pystray

    def on_convert(icon: pystray.Icon, item: pystray.MenuItem) -> None:
        convert_callback()

    def on_exit(icon: pystray.Icon, item: pystray.MenuItem) -> None:
        exit_callback()
        icon.stop()

    items = []
    if open_window_callback is not None:
        items.append(pystray.MenuItem("Abrir janela", lambda icon, item: open_window_callback(), default=True))
    label = "Converter seleção do Explorer"
    if hotkey:
        label += f"  ({hotkey.replace('+', ' + ').title()})"
    items.append(pystray.MenuItem(label, on_convert))
    if open_last_callback is not None:
        items.append(pystray.MenuItem("Mostrar o último Markdown na pasta", lambda icon, item: open_last_callback()))
    items.append(pystray.Menu.SEPARATOR)
    items.append(pystray.MenuItem("Sair", on_exit))

    icon = pystray.Icon("md_noronha", _load_icon(), APP_NAME, menu=pystray.Menu(*items))
    icon.run()


def _load_icon() -> Image.Image:
    icon_path = resource_path("resources", "icon.ico")
    if icon_path.exists():
        return Image.open(icon_path)

    image = Image.new("RGBA", (64, 64), "#1f2937")
    draw = ImageDraw.Draw(image)
    draw.rectangle((10, 10, 54, 54), outline="#ffffff", width=3)
    draw.text((18, 22), "MD", fill="#ffffff")
    return image
