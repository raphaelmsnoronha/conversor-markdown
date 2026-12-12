from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PIL import Image, ImageDraw


def run_tray(convert_callback: Callable[[], None], exit_callback: Callable[[], None]) -> None:
    import pystray

    def on_convert(icon: pystray.Icon, item: pystray.MenuItem) -> None:
        convert_callback()

    def on_exit(icon: pystray.Icon, item: pystray.MenuItem) -> None:
        exit_callback()
        icon.stop()

    icon = pystray.Icon(
        "markdown_converter",
        _load_icon(),
        "Conversor Markdown",
        menu=pystray.Menu(
            pystray.MenuItem("Converter seleção", on_convert),
            pystray.MenuItem("Sair", on_exit),
        ),
    )
    icon.run()


def _load_icon() -> Image.Image:
    icon_path = Path(__file__).with_name("resources") / "icon.ico"
    if icon_path.exists():
        return Image.open(icon_path)

    image = Image.new("RGBA", (64, 64), "#1f2937")
    draw = ImageDraw.Draw(image)
    draw.rectangle((10, 10, 54, 54), outline="#ffffff", width=3)
    draw.text((18, 22), "M", fill="#ffffff")
    return image
