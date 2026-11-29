"""Small helpers that touch the operating system: start-at-login and spotting Synapse."""

from __future__ import annotations

import os
import platform
import subprocess
import sys

APP_NAME = "RazerLite"

# Process names Razer's own software runs under. If these are running they grab
# the devices and undo whatever we set.
SYNAPSE_PROCESSES = {
    "razer synapse.exe", "razer synapse 3.exe", "razer synapse service.exe",
    "razer synapse service process.exe", "razercentral.exe", "razer central.exe",
    "razer synapse", "razercentral",
}


def launch_command() -> list[str]:
    """The command that starts this app, minimized, the way a login item should."""
    if getattr(sys, "frozen", False):  # the packaged .exe / .app
        return [sys.executable, "--minimized"]
    run_py = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "run.py")
    exe = sys.executable
    if platform.system() == "Windows" and exe.lower().endswith("python.exe"):
        pyw = exe[:-len("python.exe")] + "pythonw.exe"
        if os.path.isfile(pyw):
            exe = pyw  # no console window
    return [exe, run_py, "--minimized"]


def _quote(parts: list[str]) -> str:
    return " ".join(f'"{p}"' if " " in p else p for p in parts)


# ---------------------------------------------------------------- start at login

def _mac_plist() -> str:
    return os.path.expanduser(f"~/Library/LaunchAgents/com.{APP_NAME.lower()}.plist")


def _linux_desktop() -> str:
    base = os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config"))
    return os.path.join(base, "autostart", f"{APP_NAME.lower()}.desktop")


def autostart_enabled() -> bool:
    system = platform.system()
    if system == "Windows":
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r"Software\Microsoft\Windows\CurrentVersion\Run") as k:
                winreg.QueryValueEx(k, APP_NAME)
            return True
        except OSError:
            return False
    if system == "Darwin":
        return os.path.isfile(_mac_plist())
    return os.path.isfile(_linux_desktop())


def set_autostart(enabled: bool) -> None:
    system = platform.system()
    cmd = launch_command()
    if system == "Windows":
        import winreg
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER,
                              r"Software\Microsoft\Windows\CurrentVersion\Run") as k:
            if enabled:
                winreg.SetValueEx(k, APP_NAME, 0, winreg.REG_SZ, _quote(cmd))
            else:
                try:
                    winreg.DeleteValue(k, APP_NAME)
                except OSError:
                    pass
        return
    path = _mac_plist() if system == "Darwin" else _linux_desktop()
    if not enabled:
        try:
            os.remove(path)
        except OSError:
            pass
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if system == "Darwin":
        args = "".join(f"<string>{a}</string>" for a in cmd)
        body = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" '
            '"http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n'
            f'<plist version="1.0"><dict><key>Label</key><string>com.{APP_NAME.lower()}</string>'
            f'<key>ProgramArguments</key><array>{args}</array>'
            '<key>RunAtLoad</key><true/></dict></plist>\n'
        )
    else:
        body = f"[Desktop Entry]\nType=Application\nName=Razer Lite\nExec={_quote(cmd)}\n"
    with open(path, "w", encoding="utf-8") as f:
        f.write(body)


# ---------------------------------------------------------------- Synapse check

def _process_names() -> set[str]:
    system = platform.system()
    try:
        if system == "Windows":
            out = subprocess.run(["tasklist", "/fo", "csv", "/nh"], capture_output=True,
                                 text=True, timeout=5, creationflags=0x08000000).stdout
            return {line.split('","')[0].strip('"').lower() for line in out.splitlines() if line}
        out = subprocess.run(["ps", "-axo", "comm="], capture_output=True, text=True, timeout=5).stdout
        return {os.path.basename(line.strip()).lower() for line in out.splitlines() if line.strip()}
    except (OSError, subprocess.SubprocessError):
        return set()


def synapse_running(names: set[str] | None = None) -> bool:
    names = _process_names() if names is None else names
    return any(n in SYNAPSE_PROCESSES for n in names)
