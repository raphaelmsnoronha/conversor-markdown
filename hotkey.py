from __future__ import annotations

from collections.abc import Callable


def _keyboard_module():
    try:
        import keyboard
    except ImportError as exc:
        raise RuntimeError(
            "A biblioteca 'keyboard' não está instalada. Execute: python app.py --install-deps"
        ) from exc
    return keyboard


def register_hotkey(hotkey: str, callback: Callable[[], None]) -> None:
    keyboard = _keyboard_module()
    keyboard.add_hotkey(hotkey, callback)


def wait_for_hotkeys() -> None:
    keyboard = _keyboard_module()
    keyboard.wait()


def unhook_hotkeys() -> None:
    keyboard = _keyboard_module()
    keyboard.unhook_all_hotkeys()


def run_hotkey_listener(hotkey: str, callback: Callable[[], None]) -> None:
    register_hotkey(hotkey, callback)
    wait_for_hotkeys()
