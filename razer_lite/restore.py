"""Headless "put my colors back" mode, used at login. No window, nothing left running."""

from __future__ import annotations

from . import settings
from .backend import Controller


def restore(controller: Controller | None = None) -> int:
    """Put your saved colors back without opening a window, then quit.

    This is what runs when you log in, so nothing stays running in the background.
    """
    cfg = settings.load()
    ctl = controller or Controller()
    try:
        ctl.connect()
        devs = ctl.devices()
        chosen = set(cfg["selected"])
        idx = [d.index for d in devs if not chosen or d.name in chosen]
        ctl.apply(idx, cfg["effect"], settings.hex_to_rgb(cfg["color"]),
                  int(cfg["brightness"]), int(cfg["speed"]))
        return 0
    except Exception:  # noqa: BLE001 - nobody is watching; just don't crash loudly
        return 1
    finally:
        ctl.shutdown()
