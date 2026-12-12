from __future__ import annotations

from config import APP_NAME


def notify_info(title: str, message: str) -> None:
    _notify(title, message)


def notify_success(title: str, message: str) -> None:
    _notify(f"✔ {title}", message)


def notify_error(title: str, message: str) -> None:
    _notify(f"✖ {title}", message)


def _notify(title: str, message: str) -> None:
    try:
        from plyer import notification

        # O balão do Windows corta textos longos: título até 64 e mensagem até 256 caracteres.
        notification.notify(title=title[:60], message=message[:250], app_name=APP_NAME, timeout=8)
    except Exception:
        # Notifications are convenient but should never break conversion.
        return
