from __future__ import annotations


def notify_success(title: str, message: str) -> None:
    _notify(title, message)


def notify_error(title: str, message: str) -> None:
    _notify(title, message)


def _notify(title: str, message: str) -> None:
    try:
        from plyer import notification

        notification.notify(title=title, message=message, app_name="Conversor Markdown")
    except Exception:
        # Notifications are convenient but should never break conversion.
        return
