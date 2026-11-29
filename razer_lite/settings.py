"""Remembers your last colors so they come back next time you open the app."""

from __future__ import annotations

import json
import os
import platform

DEFAULTS = {
    "color": "#00ff66",
    "effect": "Solid",
    "brightness": 100,
    "speed": 50,
    "selected": [],          # device names; empty means "all devices"
    "apply_on_start": True,
    "per_device": {},        # device name -> {"color", "effect"} last applied
}


def path() -> str:
    if platform.system() == "Windows":
        base = os.environ.get("APPDATA", os.path.expanduser("~"))
    elif platform.system() == "Darwin":
        base = os.path.expanduser("~/Library/Application Support")
    else:
        base = os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config"))
    return os.path.join(base, "RazerLite", "settings.json")


def load(file: str | None = None) -> dict:
    file = file or path()
    data = dict(DEFAULTS)
    try:
        with open(file, encoding="utf-8") as f:
            saved = json.load(f)
        if isinstance(saved, dict):
            data.update({k: v for k, v in saved.items() if k in DEFAULTS})
    except (OSError, ValueError):
        pass
    return data


def save(data: dict, file: str | None = None) -> None:
    file = file or path()
    try:
        os.makedirs(os.path.dirname(file), exist_ok=True)
        tmp = file + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        os.replace(tmp, file)
    except OSError:
        pass


def hex_to_rgb(value: str) -> tuple[int, int, int]:
    v = value.lstrip("#")
    if len(v) == 3:
        v = "".join(c * 2 for c in v)
    return int(v[0:2], 16), int(v[2:4], 16), int(v[4:6], 16)


def rgb_to_hex(rgb) -> str:
    return "#{:02x}{:02x}{:02x}".format(*rgb)
