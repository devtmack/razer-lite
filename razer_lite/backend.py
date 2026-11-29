"""Talks to your RGB devices through OpenRGB.

OpenRGB is a free, open-source program that already knows how to speak to
Razer keyboards, mice, mouse pads and headsets on Windows, macOS and Linux.
Razer Lite runs it quietly in the background as a "server" and sends it
simple commands like "make everything blue".
"""

from __future__ import annotations

import os
import platform
import shutil
import socket
import subprocess
import sys
import time
from dataclasses import dataclass, field

HOST = "127.0.0.1"
PORT = 6742

# The effects shown in the app, and the OpenRGB mode names that match each one.
# Different devices name their modes a little differently, so we try several.
EFFECTS: dict[str, list[str]] = {
    "Solid": ["static", "direct", "custom"],
    "Breathing": ["breathing", "breathing single", "breathing dual", "pulse"],
    "Rainbow": ["spectrum cycle", "spectrum", "color cycle", "colour cycle", "rainbow"],
    "Wave": ["wave", "rainbow wave", "wave left", "wave right"],
    "Off": ["off"],
}

# Effects that use the color you picked. Rainbow and Wave make their own colors.
USES_COLOR = {"Solid", "Breathing"}


@dataclass
class Result:
    device: str
    ok: bool
    note: str = ""
    effect_used: str = ""


@dataclass
class DeviceInfo:
    index: int
    name: str
    kind: str
    effects: list[str] = field(default_factory=list)


def scale(rgb: tuple[int, int, int], brightness: int) -> tuple[int, int, int]:
    """Dim a color. brightness is 0-100."""
    b = max(0, min(100, brightness)) / 100
    return tuple(int(round(c * b)) for c in rgb)  # type: ignore[return-value]


def find_mode(modes, effect: str):
    """Return the first device mode that matches an app effect, or None."""
    by_name = {m.name.lower(): m for m in modes}
    for wanted in EFFECTS.get(effect, []):
        if wanted in by_name:
            return by_name[wanted]
    # Looser match, e.g. "Breathing Random" for Breathing.
    first = EFFECTS.get(effect, [effect.lower()])[0]
    for m in modes:
        if first in m.name.lower():
            return m
    return None


def supported_effects(modes) -> list[str]:
    out = []
    for effect in EFFECTS:
        if effect in ("Solid", "Off") or find_mode(modes, effect) is not None:
            out.append(effect)
    return out


# ---------------------------------------------------------------- OpenRGB start

def _candidate_paths() -> list[str]:
    here = os.path.dirname(os.path.abspath(sys.argv[0] if getattr(sys, "frozen", False) else __file__))
    system = platform.system()
    paths = []
    if system == "Windows":
        for base in (here, os.path.dirname(here)):
            paths.append(os.path.join(base, "OpenRGB", "OpenRGB.exe"))
            paths.append(os.path.join(base, "OpenRGB Windows 64-bit", "OpenRGB.exe"))
        for env in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
            root = os.environ.get(env)
            if root:
                paths.append(os.path.join(root, "OpenRGB", "OpenRGB.exe"))
                paths.append(os.path.join(root, "Programs", "OpenRGB", "OpenRGB.exe"))
    elif system == "Darwin":
        paths += [
            "/Applications/OpenRGB.app/Contents/MacOS/OpenRGB",
            os.path.expanduser("~/Applications/OpenRGB.app/Contents/MacOS/OpenRGB"),
        ]
    which = shutil.which("openrgb") or shutil.which("OpenRGB")
    if which:
        paths.append(which)
    return paths


def find_openrgb() -> str | None:
    for p in _candidate_paths():
        if p and os.path.isfile(p):
            return p
    return None


def resource_dir() -> str:
    """Folder holding files shipped with the app (the repo root when run from source)."""
    if getattr(sys, "frozen", False):
        return getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def openrgb_config_dir() -> str:
    """Our own OpenRGB settings folder, separate from any OpenRGB you set up yourself.

    It only switches on OpenRGB's Razer detectors, so OpenRGB starts faster and
    doesn't go poking at your motherboard, RAM or graphics card.
    """
    from . import settings
    target = os.path.join(os.path.dirname(settings.path()), "openrgb")
    template = os.path.join(resource_dir(), "openrgb-config", "OpenRGB.json")
    dest = os.path.join(target, "OpenRGB.json")
    try:
        os.makedirs(target, exist_ok=True)
        if os.path.isfile(template) and (
            not os.path.isfile(dest) or os.path.getmtime(template) > os.path.getmtime(dest)
        ):
            shutil.copyfile(template, dest)
    except OSError:
        pass
    return target


def server_running(host: str = HOST, port: int = PORT) -> bool:
    try:
        with socket.create_connection((host, port), timeout=0.5):
            return True
    except OSError:
        return False


def openrgb_args(path: str, config_dir: str) -> list[str]:
    # No --gui: OpenRGB runs invisibly as a background helper, with no window or tray icon.
    # --server-host keeps it reachable only from this computer.
    return [path, "--server", "--server-host", HOST, "--noautoconnect", "--config", config_dir]


def start_openrgb(path: str) -> subprocess.Popen:
    kwargs = {}
    if platform.system() == "Windows":
        kwargs["creationflags"] = 0x08000000  # CREATE_NO_WINDOW
    return subprocess.Popen(
        openrgb_args(path, openrgb_config_dir()),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        **kwargs,
    )


# ---------------------------------------------------------------- the controller

class NotConnected(Exception):
    pass


class Controller:
    """Small wrapper around openrgb-python's client.

    `client_factory` is only there so the tests can pass in a fake.
    """

    def __init__(self, client_factory=None):
        self._factory = client_factory
        self.client = None
        self.proc = None  # the OpenRGB helper, if we started it

    # -- connecting
    def connect(self, wait_seconds: float = 20.0, launch: bool = True) -> str:
        """Connect to OpenRGB, starting it if needed. Returns a status message."""
        if self._factory is not None:
            self.client = self._factory()
            return "Connected"
        from openrgb import OpenRGBClient  # imported here so tests don't need it

        started = False
        if not server_running() and launch:
            path = find_openrgb()
            if path is None:
                raise NotConnected(
                    "Razer Lite's helper (OpenRGB) is missing. Reinstall Razer Lite, then click Retry."
                )
            self.proc = start_openrgb(path)
            started = True
        deadline = time.time() + (wait_seconds if started else 2)
        last_err: Exception | None = None
        while time.time() < deadline or last_err is None:
            try:
                self.client = OpenRGBClient(HOST, PORT, name="Razer Lite")
                break
            except Exception as e:  # noqa: BLE001 - socket errors vary by OS
                last_err = e
                if time.time() >= deadline:
                    break
                time.sleep(1)
        if self.client is None:
            raise NotConnected("Couldn't start the lighting helper. Click Retry.")
        if started:
            # OpenRGB needs a moment to finish finding devices after it starts.
            self._wait_for_devices()
        return "Connected"

    def shutdown(self) -> None:
        """Disconnect, and stop OpenRGB if we were the ones who started it.

        Your lights keep their colors: Razer devices remember the last effect.
        """
        try:
            if self.client is not None:
                self.client.disconnect()
        except Exception:  # noqa: BLE001
            pass
        self.client = None
        if self.proc is not None and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=5)
            except Exception:  # noqa: BLE001
                self.proc.kill()
        self.proc = None

    def _wait_for_devices(self, seconds: float = 8.0):
        end = time.time() + seconds
        last = -1
        while time.time() < end:
            self.client.update()
            n = len(self.client.devices)
            if n and n == last:
                return
            last = n
            time.sleep(1)

    def _need(self):
        if self.client is None:
            raise NotConnected("Not connected to OpenRGB.")
        return self.client

    # -- devices
    def devices(self) -> list[DeviceInfo]:
        client = self._need()
        out = []
        for i, d in enumerate(client.devices):
            kind = getattr(d.type, "name", str(d.type)).replace("_", " ").title()
            out.append(DeviceInfo(i, d.name, kind, supported_effects(d.modes)))
        return out

    def rescan(self) -> list[DeviceInfo]:
        client = self._need()
        try:
            client.update()
        except Exception:  # noqa: BLE001
            pass
        return self.devices()

    # -- applying
    def apply(self, indices: list[int], effect: str, rgb: tuple[int, int, int],
              brightness: int = 100, speed: int = 50) -> list[Result]:
        client = self._need()
        results = []
        for i in indices:
            if i >= len(client.devices):
                continue
            d = client.devices[i]
            try:
                used, note = self._apply_one(d, effect, rgb, brightness, speed)
                results.append(Result(d.name, True, note, used))
            except Exception as e:  # noqa: BLE001
                results.append(Result(d.name, False, str(e) or e.__class__.__name__))
        return results

    def _apply_one(self, d, effect, rgb, brightness, speed) -> tuple[str, str]:
        """Apply one effect to one device. Returns (effect actually used, note)."""
        from openrgb.utils import ModeColors, ModeFlags, RGBColor

        if effect == "Off":
            mode = find_mode(d.modes, "Off")
            if mode is not None:
                d.set_mode(mode)
            else:
                d.set_custom_mode()
                d.set_color(RGBColor(0, 0, 0))
            return "Off", ""

        mode = find_mode(d.modes, effect)
        note = ""
        if mode is None:
            # Device can't do this effect; fall back to a solid color.
            note = f"{effect} isn't supported here, used Solid instead"
            effect = "Solid"
            mode = find_mode(d.modes, "Solid")

        has_hw_brightness = mode is not None and ModeFlags.HAS_BRIGHTNESS in mode.flags
        color = rgb if has_hw_brightness else scale(rgb, brightness)
        c = RGBColor(*color)

        if mode is None:
            d.set_custom_mode()
            d.set_color(c)
            return effect, note

        if has_hw_brightness and mode.brightness_min is not None:
            lo, hi = mode.brightness_min, mode.brightness_max
            mode.brightness = int(round(lo + (hi - lo) * brightness / 100))
        if ModeFlags.HAS_SPEED in mode.flags and mode.speed_min is not None:
            lo, hi = mode.speed_min, mode.speed_max
            mode.speed = int(round(lo + (hi - lo) * speed / 100))

        if effect in USES_COLOR and ModeFlags.HAS_MODE_SPECIFIC_COLOR in mode.flags:
            mode.color_mode = ModeColors.MODE_SPECIFIC
            n = max(mode.colors_min or 1, 1)
            mode.colors = [c] * n
            d.set_mode(mode)
        else:
            if effect in ("Rainbow", "Wave") and ModeFlags.HAS_MODE_SPECIFIC_COLOR in mode.flags \
                    and ModeFlags.HAS_RANDOM_COLOR in mode.flags:
                mode.color_mode = ModeColors.RANDOM
            d.set_mode(mode)
            if effect in USES_COLOR and mode.color_mode == ModeColors.PER_LED:
                d.set_color(c)
        return effect, note

    def save_to_device(self, indices: list[int]) -> None:
        """Ask devices that support it to remember the current lighting."""
        client = self._need()
        for i in indices:
            try:
                client.devices[i].save_mode()
            except Exception:  # noqa: BLE001 - not every device can save
                pass
