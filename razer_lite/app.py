"""The Razer Lite window. One screen: pick devices, pick a color, pick an effect."""

from __future__ import annotations

import queue
import threading
import tkinter as tk
from tkinter import colorchooser

from . import settings, system
from .backend import EFFECTS, USES_COLOR, Controller, NotConnected

BG = "#111214"
CARD = "#1b1d21"
LINE = "#2a2d33"
TEXT = "#eceef1"
MUTED = "#8b9099"
ACCENT = "#44d62c"  # a familiar green

PRESETS = [
    "#ff0000", "#ff6a00", "#ffd000", "#44d62c", "#00ffd0",
    "#0090ff", "#2b3cff", "#9b30ff", "#ff2fd0", "#ffffff",
]

KIND_ICON = {
    "Keyboard": "⌨", "Mouse": "🖱", "Mousemat": "▭", "Headset": "🎧",
    "Headset Stand": "🎧", "Speaker": "🔊", "Gamepad": "🎮",
}


class Worker(threading.Thread):
    """Runs device commands one at a time, off the UI thread, so the window never freezes."""

    def __init__(self):
        super().__init__(daemon=True)
        self.jobs: queue.Queue = queue.Queue()

    def run(self):
        while True:
            fn, done = self.jobs.get()
            try:
                out, err = fn(), None
            except Exception as e:  # noqa: BLE001
                out, err = None, e
            if done:
                done(out, err)

    def submit(self, fn, done=None):
        self.jobs.put((fn, done))


class Pill(tk.Label):
    """A clickable label. Looks the same on Windows and macOS (tk.Button doesn't)."""

    def __init__(self, master, text, command, **kw):
        super().__init__(master, text=text, bg=CARD, fg=TEXT, padx=14, pady=7,
                         font=("Segoe UI", 10), cursor="hand2", **kw)
        self.command = command
        self.selected = False
        self.bind("<Button-1>", lambda e: self.command())
        self.bind("<Enter>", lambda e: self._paint(hover=True))
        self.bind("<Leave>", lambda e: self._paint())

    def set_selected(self, value: bool):
        self.selected = value
        self._paint()

    def _paint(self, hover=False):
        if self.selected:
            self.config(bg=ACCENT, fg="#0b0b0b")
        else:
            self.config(bg=LINE if hover else CARD, fg=TEXT)


class App:
    def __init__(self, root: tk.Tk, controller: Controller | None = None):
        self.root = root
        self.ctl = controller or Controller()
        self.cfg = settings.load()
        self.worker = Worker()
        self.worker.start()
        self.devices = []
        self.device_vars: dict[str, tk.BooleanVar] = {}
        self.device_dots: dict[str, tk.Label] = {}
        self._pending = None
        self._first_connect = True

        root.title("Razer Lite")
        root.configure(bg=BG)
        root.minsize(480, 680)
        self._build()
        self.connect()

    # ------------------------------------------------------------ layout
    def _section(self, title):
        tk.Label(self.body, text=title.upper(), bg=BG, fg=MUTED,
                 font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(16, 6))
        frame = tk.Frame(self.body, bg=BG)
        frame.pack(fill="x")
        return frame

    def _build(self):
        head = tk.Frame(self.root, bg=BG)
        head.pack(fill="x", padx=20, pady=(18, 0))
        tk.Label(head, text="Razer Lite", bg=BG, fg=TEXT,
                 font=("Segoe UI", 18, "bold")).pack(side="left")
        self.retry = Pill(head, "Retry", self.connect)
        self.rescan_btn = Pill(head, "Rescan", self.rescan)
        self.status = tk.Label(self.root, text="Connecting…", bg=BG, fg=MUTED,
                               font=("Segoe UI", 10), anchor="w", justify="left",
                               wraplength=420)
        self.status.pack(fill="x", padx=20, pady=(4, 0))

        self.body = tk.Frame(self.root, bg=BG)
        self.body.pack(fill="both", expand=True, padx=20)

        # Devices
        self.dev_frame = self._section("Devices")
        self.all_var = tk.BooleanVar(value=not self.cfg["selected"])

        # Color
        color_row = self._section("Color")
        self.swatch = tk.Label(color_row, bg=self.cfg["color"], width=6, height=3,
                               cursor="hand2", relief="flat")
        self.swatch.pack(side="left")
        self.swatch.bind("<Button-1>", lambda e: self.pick_color())
        right = tk.Frame(color_row, bg=BG)
        right.pack(side="left", padx=(12, 0))
        grid = tk.Frame(right, bg=BG)
        grid.pack(anchor="w")
        for i, hexv in enumerate(PRESETS):
            sw = tk.Label(grid, bg=hexv, width=3, height=1, cursor="hand2")
            sw.grid(row=i // 5, column=i % 5, padx=3, pady=3)
            sw.bind("<Button-1>", lambda e, h=hexv: self.set_color(h))
        tk.Label(right, text="Click the big square for any color", bg=BG, fg=MUTED,
                 font=("Segoe UI", 9)).pack(anchor="w", pady=(2, 0))

        # Effect
        eff_row = self._section("Effect")
        self.effect_pills: dict[str, Pill] = {}
        for name in EFFECTS:
            p = Pill(eff_row, name, lambda n=name: self.set_effect(n))
            p.pack(side="left", padx=(0, 6))
            self.effect_pills[name] = p

        # Sliders
        sl = self._section("Brightness")
        self.bright = self._slider(sl, self.cfg["brightness"])
        self.speed_label_frame = self._section("Speed")
        self.speed = self._slider(self.speed_label_frame, self.cfg["speed"])

        # Footer
        foot = tk.Frame(self.root, bg=BG)
        foot.pack(fill="x", side="bottom", padx=20, pady=14)
        self.login_var = tk.BooleanVar(value=self._safe(system.autostart_enabled, False))
        tk.Checkbutton(foot, text="Set my colors automatically when I log in",
                       variable=self.login_var, command=self._toggle_login,
                       bg=BG, fg=MUTED, selectcolor=CARD, activebackground=BG,
                       activeforeground=TEXT, font=("Segoe UI", 9),
                       highlightthickness=0, bd=0).pack(anchor="w")
        self.result = tk.Label(foot, text="", bg=BG, fg=MUTED, font=("Segoe UI", 9),
                               anchor="w", justify="left", wraplength=420)
        self.result.pack(fill="x", pady=(6, 0))

        self._refresh_effect_ui()

    def _slider(self, parent, value):
        s = tk.Scale(parent, from_=0, to=100, orient="horizontal", showvalue=False,
                     bg="#5a5f68", fg=TEXT, troughcolor=CARD, highlightthickness=0, width=12, sliderlength=22,
                     activebackground=ACCENT, bd=0, sliderrelief="flat", length=400,
                     command=lambda _v: self.schedule_apply())
        s.set(value)
        s.pack(fill="x")
        return s

    def _render_devices(self):
        for w in self.dev_frame.winfo_children():
            w.destroy()
        self.device_vars.clear()
        self.device_dots.clear()
        if not self.devices:
            tk.Label(self.dev_frame, text="No devices found yet.", bg=BG, fg=MUTED,
                     font=("Segoe UI", 10)).pack(anchor="w")
            return
        self._check(self.dev_frame, "All devices", self.all_var, self._toggle_all, bold=True)
        chosen = set(self.cfg["selected"])
        for d in self.devices:
            row = tk.Frame(self.dev_frame, bg=BG)
            row.pack(fill="x")
            var = tk.BooleanVar(value=(not chosen) or d.name in chosen)
            self.device_vars[d.name] = var
            icon = KIND_ICON.get(d.kind, "●")
            self._check(row, f"{icon}  {d.name}", var, self._toggle_one, side="left")
            last = self.cfg["per_device"].get(d.name, {})
            dot = tk.Label(row, text="●", bg=BG, fg=last.get("color", LINE),
                           font=("Segoe UI", 12))
            dot.pack(side="right")
            tk.Label(row, text=last.get("effect", ""), bg=BG, fg=MUTED,
                     font=("Segoe UI", 9)).pack(side="right", padx=(0, 6))
            self.device_dots[d.name] = dot

    def _check(self, parent, text, var, cmd, bold=False, side=None):
        cb = tk.Checkbutton(parent, text=text, variable=var, command=cmd, bg=BG, fg=TEXT,
                            selectcolor=CARD, activebackground=BG, activeforeground=TEXT,
                            font=("Segoe UI", 10, "bold" if bold else "normal"),
                            highlightthickness=0, bd=0, anchor="w")
        if side:
            cb.pack(side=side)
        else:
            cb.pack(anchor="w")
        return cb

    @staticmethod
    def _safe(fn, default):
        try:
            return fn()
        except Exception:  # noqa: BLE001
            return default

    def _toggle_login(self):
        want = bool(self.login_var.get())
        try:
            system.set_autostart(want)
            self.result.config(text="Razer Lite will start when you log in." if want
                               else "Razer Lite won't start at login.", fg=MUTED)
        except Exception as e:  # noqa: BLE001
            self.login_var.set(not want)
            self.result.config(text=f"Couldn't change that setting: {e}", fg="#ff6b6b")

    # ------------------------------------------------------------ state
    def selected_names(self) -> list[str]:
        return [n for n, v in self.device_vars.items() if v.get()]

    def _toggle_all(self):
        on = self.all_var.get()
        for v in self.device_vars.values():
            v.set(on)
        self._save()

    def _toggle_one(self):
        self.all_var.set(all(v.get() for v in self.device_vars.values()))
        self._save()

    def pick_color(self):
        _, hexv = colorchooser.askcolor(color=self.cfg["color"], title="Pick a color")
        if hexv:
            self.set_color(hexv)

    def set_color(self, hexv):
        self.cfg["color"] = hexv
        self.swatch.config(bg=hexv)
        if self.cfg["effect"] not in USES_COLOR:
            self.cfg["effect"] = "Solid"
            self._refresh_effect_ui()
        self.schedule_apply()

    def set_effect(self, name):
        self.cfg["effect"] = name
        self._refresh_effect_ui()
        self.schedule_apply()

    def _refresh_effect_ui(self):
        for n, p in self.effect_pills.items():
            p.set_selected(n == self.cfg["effect"])

    def _save(self):
        names = self.selected_names()
        self.cfg["selected"] = [] if len(names) == len(self.device_vars) else names
        self.cfg["brightness"] = int(self.bright.get())
        self.cfg["speed"] = int(self.speed.get())
        settings.save(self.cfg)

    # ------------------------------------------------------------ actions
    def _ui(self, fn):
        """Run fn on the UI thread."""
        self.root.after(0, fn)

    def _set_status(self, text, ok=True):
        self.status.config(text=text, fg=MUTED if ok else "#ff6b6b")
        if ok:
            self.retry.pack_forget()
            self.rescan_btn.pack(side="right")
        else:
            self.rescan_btn.pack_forget()
            self.retry.pack(side="right")

    def connect(self):
        self._set_status("Connecting to your devices… (this can take a few seconds)")
        self.retry.pack_forget()

        def job():
            self.synapse = self._safe(system.synapse_running, False)
            self.ctl.connect()
            return self.ctl.devices()

        def done(devs, err):
            def ui():
                if err is not None:
                    msg = str(err) if isinstance(err, NotConnected) else f"Couldn't connect: {err}"
                    self._set_status(msg, ok=False)
                    return
                self._got_devices(devs)
                if self._first_connect and self.cfg["apply_on_start"] and devs:
                    self.apply_now()
                self._first_connect = False
            self._ui(ui)

        self.worker.submit(job, done)

    def rescan(self):
        self._set_status("Looking for devices…")
        def job():
            self.synapse = self._safe(system.synapse_running, False)
            return self.ctl.rescan()

        self.worker.submit(job, lambda devs, err: self._ui(
            lambda: self._set_status(f"Rescan failed: {err}", ok=False) if err else self._got_devices(devs)))

    def _got_devices(self, devs):
        self.devices = devs
        n = len(devs)
        if n == 0:
            self._set_status("Connected, but no devices showed up. Make sure Razer Synapse "
                             "is fully closed, then click Rescan.")
        else:
            self._set_status(f"{n} device{'s' if n != 1 else ''} ready. Changes apply instantly.")
        if getattr(self, "synapse", False):
            self._set_status("Razer Synapse is running and may undo your colors. Quit it "
                             "from the Razer icon near the clock, then click Rescan.", ok=False)
            self.retry.pack_forget()
            self.rescan_btn.pack(side="right")
        self._render_devices()

    def schedule_apply(self):
        if self._pending:
            self.root.after_cancel(self._pending)
        self._pending = self.root.after(200, self.apply_now)

    def apply_now(self):
        self._pending = None
        self._save()
        names = self.selected_names()
        if not names:
            self.result.config(text="Tick at least one device above.")
            return
        idx = [d.index for d in self.devices if d.name in names]
        effect = self.cfg["effect"]
        color = self.cfg["color"]
        rgb = settings.hex_to_rgb(color)
        bright, speed = int(self.bright.get()), int(self.speed.get())

        def job():
            return self.ctl.apply(idx, effect, rgb, bright, speed)

        def done(results, err):
            def ui():
                if err is not None:
                    self.result.config(text=f"Something went wrong: {err}", fg="#ff6b6b")
                    if isinstance(err, NotConnected):
                        self._set_status(str(err), ok=False)
                    return
                notes, failed = [], []
                for r in results:
                    if r.ok:
                        used = r.effect_used or effect
                        self.cfg["per_device"][r.device] = {
                            "color": color if used in USES_COLOR else ACCENT if used != "Off" else LINE,
                            "effect": used,
                        }
                        if r.note:
                            notes.append(f"{r.device}: {r.note}")
                    else:
                        failed.append(f"{r.device}: {r.note}")
                settings.save(self.cfg)
                self._render_devices()
                lines = failed + notes
                if failed:
                    self.result.config(text="Didn't work on " + "; ".join(lines), fg="#ff6b6b")
                elif notes:
                    self.result.config(text="; ".join(notes), fg=MUTED)
                else:
                    self.result.config(text=f"Applied {effect} to {len(results)} device(s).", fg=MUTED)
            self._ui(ui)

        self.worker.submit(job, done)


def main(argv=None):
    import sys
    argv = sys.argv[1:] if argv is None else argv
    if "--restore" in argv:
        from .restore import restore
        sys.exit(restore())
    root = tk.Tk()
    _set_icon(root)
    app = App(root)

    def on_close():
        root.withdraw()
        # Let any change that's still being sent finish, then stop the helper.
        app.worker.submit(app.ctl.shutdown, lambda *_: root.after(0, root.destroy))

    root.protocol("WM_DELETE_WINDOW", on_close)
    root.mainloop()


def _set_icon(root):
    import os
    from .backend import resource_dir
    ico = os.path.join(resource_dir(), "assets", "razer-lite.ico")
    png = os.path.join(resource_dir(), "assets", "razer-lite.png")
    try:
        if os.name == "nt" and os.path.isfile(ico):
            root.iconbitmap(default=ico)
        elif os.path.isfile(png):
            root.iconphoto(True, tk.PhotoImage(file=png))
    except tk.TclError:
        pass


if __name__ == "__main__":
    main()
