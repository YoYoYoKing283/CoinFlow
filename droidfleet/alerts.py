"""Send explicit application alerts to the CoinFlow console."""
from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass

from droidfleet import log

PREFIX = "DROIDFLEET_ALERT\t"
GUI_EVENTS = "DROIDFLEET_GUI_ALERT_EVENTS"


@dataclass(frozen=True)
class Alert:
    title: str
    message: str


def read(payload: str) -> Alert | None:
    try:
        data = json.loads(payload)
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None
    title, message = data.get("title"), data.get("message")
    if not isinstance(title, str) or not isinstance(message, str) or not title.strip() or not message.strip():
        return None
    return Alert(title.strip(), message.strip())


def emit(title: str, message: str) -> None:
    """Log a warning and request a console popup when launched by the GUI."""
    title, message = title.strip(), message.strip()
    if not title or not message:
        raise ValueError("告警需要标题和内容")
    gui_enabled = os.environ.get(GUI_EVENTS) == "1"
    log.message("alert", f"[告警] {title} | {message}", level="warn", to=None if gui_enabled else sys.stdout)
    if gui_enabled:
        print(PREFIX + json.dumps({"title": title, "message": message}, ensure_ascii=False), flush=True)
