from razer_lite import system


def test_synapse_detection():
    assert system.synapse_running({"explorer.exe", "razer synapse 3.exe"})
    assert system.synapse_running({"razercentral.exe"})
    assert not system.synapse_running({"explorer.exe", "openrgb.exe"})


def test_launch_command_is_minimized():
    cmd = system.launch_command()
    assert cmd[-1] == "--minimized"
    assert cmd[-2].endswith("run.py")


def test_autostart_linux_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setattr(system.platform, "system", lambda: "Linux")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    assert not system.autostart_enabled()
    system.set_autostart(True)
    assert system.autostart_enabled()
    assert "--minimized" in (tmp_path / "autostart" / "razerlite.desktop").read_text()
    system.set_autostart(False)
    assert not system.autostart_enabled()
