"""Runs only when an OpenRGB server is listening on 127.0.0.1:6742.

Tip: OpenRGB's "DebugDevices" setting creates fake devices, so this can run
without any real hardware plugged in.
"""
import pytest
from openrgb import OpenRGBClient

from razer_lite.backend import Controller, server_running

pytestmark = pytest.mark.skipif(not server_running(), reason="no OpenRGB server running")


def test_apply_against_real_server():
    ctl = Controller()
    ctl.connect(launch=False)
    devs = ctl.devices()
    assert devs, "OpenRGB is running but reports no devices"
    idx = [d.index for d in devs]
    for effect, rgb in [("Solid", (0, 255, 0)), ("Breathing", (255, 0, 0)), ("Off", (0, 0, 0))]:
        results = ctl.apply(idx, effect, rgb, 100)
        assert all(r.ok for r in results), results
    ctl.apply(idx, "Solid", (10, 20, 30), 100)
    check = OpenRGBClient("127.0.0.1", 6742, name="Razer Lite test")
    try:
        for d in check.devices:
            if d.leds and d.modes[d.active_mode].color_mode.name == "PER_LED":
                assert d.colors[0].red == 10 and d.colors[0].blue == 30
    finally:
        check.disconnect()
