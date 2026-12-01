"""Tests using fake devices shaped like the ones OpenRGB reports for Razer gear."""
from types import SimpleNamespace

import pytest
from openrgb.utils import DeviceType, ModeColors, ModeData, ModeFlags, RGBColor

from razer_lite import settings
from razer_lite.backend import Controller, find_mode, scale, supported_effects

F = ModeFlags


def mode(i, name, flags=F(0), color_mode=ModeColors.NONE, colors=0, speed=False, bright=False):
    return ModeData(
        id=i, name=name, value=i, flags=flags | (F.HAS_SPEED if speed else F(0))
        | (F.HAS_BRIGHTNESS if bright else F(0)),
        speed_min=0 if speed else None, speed_max=100 if speed else None,
        brightness_min=0 if bright else None, brightness_max=255 if bright else None,
        colors_min=colors or None, colors_max=colors or None,
        speed=50 if speed else None, brightness=255 if bright else None,
        direction=None, color_mode=color_mode,
        colors=[RGBColor(0, 0, 0)] * colors if colors else None,
    )


def razer_modes():
    return [
        mode(0, "Direct", F.HAS_PER_LED_COLOR, ModeColors.PER_LED),
        mode(1, "Off"),
        mode(2, "Static", F.HAS_MODE_SPECIFIC_COLOR, ModeColors.MODE_SPECIFIC, 1),
        mode(3, "Breathing", F.HAS_MODE_SPECIFIC_COLOR | F.HAS_RANDOM_COLOR, ModeColors.MODE_SPECIFIC, 1),
        mode(4, "Spectrum Cycle"),
        mode(5, "Wave", F.HAS_DIRECTION_LR),
    ]


class FakeDevice:
    def __init__(self, name, kind, modes):
        self.name, self.type, self.modes = name, kind, modes
        self.active_mode = 0
        self.color = None
        self.calls = []

    def set_mode(self, m):
        self.active_mode = m.id
        self.calls.append(("mode", m.name, m.color_mode, list(m.colors or [])))

    def set_color(self, c):
        self.color = c
        self.calls.append(("color", c))

    def set_custom_mode(self):
        self.active_mode = 0
        self.calls.append(("custom",))

    def save_mode(self):
        self.calls.append(("save",))


def make_ctl(devs):
    client = SimpleNamespace(devices=devs, update=lambda: None)
    ctl = Controller(client_factory=lambda: client)
    ctl.connect()
    return ctl


def test_scale():
    assert scale((200, 100, 0), 50) == (100, 50, 0)
    assert scale((255, 255, 255), 0) == (0, 0, 0)
    assert scale((10, 10, 10), 150) == (10, 10, 10)


def test_find_mode_and_supported():
    modes = razer_modes()
    assert find_mode(modes, "Solid").name == "Static"
    assert find_mode(modes, "Rainbow").name == "Spectrum Cycle"
    assert supported_effects(modes) == ["Solid", "Breathing", "Rainbow", "Wave", "Off"]
    assert supported_effects([mode(0, "Direct", F.HAS_PER_LED_COLOR, ModeColors.PER_LED)]) == ["Solid", "Off"]


def test_devices_listing():
    ctl = make_ctl([FakeDevice("Razer BlackWidow", DeviceType.KEYBOARD, razer_modes())])
    [d] = ctl.devices()
    assert d.kind == "Keyboard" and d.index == 0


def test_solid_uses_static_mode_color():
    kb = FakeDevice("kb", DeviceType.KEYBOARD, razer_modes())
    [r] = make_ctl([kb]).apply([0], "Solid", (255, 0, 0), 100)
    assert r.ok and r.note == "" and r.effect_used == "Solid"
    assert kb.calls == [("mode", "Static", ModeColors.MODE_SPECIFIC, [RGBColor(255, 0, 0)])]


def test_brightness_scales_color_when_no_hw_brightness():
    kb = FakeDevice("kb", DeviceType.KEYBOARD, razer_modes())
    make_ctl([kb]).apply([0], "Solid", (200, 100, 0), 50)
    assert kb.calls[0][3] == [RGBColor(100, 50, 0)]


def test_hw_brightness_used_when_available():
    modes = [mode(0, "Static", F.HAS_MODE_SPECIFIC_COLOR, ModeColors.MODE_SPECIFIC, 1, bright=True)]
    d = FakeDevice("pad", DeviceType.MOUSEMAT, modes)
    make_ctl([d]).apply([0], "Solid", (200, 100, 0), 50)
    assert modes[0].brightness == 128
    assert d.calls[0][3] == [RGBColor(200, 100, 0)]


def test_unsupported_effect_falls_back_to_solid():
    modes = [mode(0, "Direct", F.HAS_PER_LED_COLOR, ModeColors.PER_LED)]
    hs = FakeDevice("headset", DeviceType.HEADSET, modes)
    [r] = make_ctl([hs]).apply([0], "Wave", (0, 0, 255))
    assert r.ok and "Solid" in r.note and r.effect_used == "Solid"
    assert hs.calls[-1] == ("color", RGBColor(0, 0, 255))


def test_rainbow_and_off():
    m = FakeDevice("mouse", DeviceType.MOUSE, razer_modes())
    ctl = make_ctl([m])
    ctl.apply([0], "Rainbow", (1, 2, 3))
    assert m.calls[-1][1] == "Spectrum Cycle"
    ctl.apply([0], "Off", (1, 2, 3))
    assert m.calls[-1][1] == "Off"


def test_off_without_off_mode_sets_black():
    d = FakeDevice("x", DeviceType.MOUSE, [mode(0, "Direct", F.HAS_PER_LED_COLOR, ModeColors.PER_LED)])
    make_ctl([d]).apply([0], "Off", (9, 9, 9))
    assert d.calls == [("custom",), ("color", RGBColor(0, 0, 0))]


def test_one_bad_device_does_not_stop_others():
    class Broken(FakeDevice):
        def set_mode(self, m):
            raise RuntimeError("unplugged")
    good = FakeDevice("good", DeviceType.MOUSE, razer_modes())
    bad = Broken("bad", DeviceType.KEYBOARD, razer_modes())
    res = make_ctl([bad, good]).apply([0, 1], "Solid", (0, 255, 0))
    assert [r.ok for r in res] == [False, True]
    assert "unplugged" in res[0].note


def test_not_connected():
    from razer_lite.backend import NotConnected
    with pytest.raises(NotConnected):
        Controller().devices()


def test_settings_roundtrip(tmp_path):
    f = tmp_path / "s.json"
    data = settings.load(str(f))
    assert data["effect"] == "Solid"
    data["color"] = "#123456"
    settings.save(data, str(f))
    assert settings.load(str(f))["color"] == "#123456"
    f.write_text("not json")
    assert settings.load(str(f))["color"] == settings.DEFAULTS["color"]
    assert settings.hex_to_rgb("#0f8") == (0, 255, 136)
    assert settings.rgb_to_hex((0, 255, 136)) == "#00ff88"


def test_openrgb_args_are_private_and_headless():
    from razer_lite.backend import openrgb_args
    args = openrgb_args("OpenRGB.exe", "/cfg")
    assert "--gui" not in args and "--startminimized" not in args
    assert args[args.index("--server-host") + 1] == "127.0.0.1"
    assert args[args.index("--config") + 1] == "/cfg"


def test_bundled_openrgb_config_only_enables_razer():
    import json, os
    from razer_lite.backend import resource_dir
    cfg = json.load(open(os.path.join(resource_dir(), "openrgb-config", "OpenRGB.json")))
    det = cfg["Detectors"]["detectors"]
    on = [n for n, v in det.items() if v]
    assert len(det) > 1000 and on
    assert all("razer" in n.lower() for n in on)


def test_restore_applies_saved_settings(tmp_path, monkeypatch):
    from razer_lite import restore as app_mod
    monkeypatch.setattr(settings, "path", lambda: str(tmp_path / "s.json"))
    cfg = settings.load()
    cfg.update(color="#ff0000", effect="Solid", brightness=100, selected=["kb"])
    settings.save(cfg)
    kb = FakeDevice("kb", DeviceType.KEYBOARD, razer_modes())
    mouse = FakeDevice("mouse", DeviceType.MOUSE, razer_modes())
    client = SimpleNamespace(devices=[kb, mouse], update=lambda: None, disconnect=lambda: None)
    assert app_mod.restore(Controller(client_factory=lambda: client)) == 0
    assert kb.calls[-1][3] == [RGBColor(255, 0, 0)]
    assert mouse.calls == []
