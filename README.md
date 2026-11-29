# Razer Lite

A tiny, no-account, no-bloat app for changing the lights on your Razer keyboard, mouse, mouse pad and headset.

One window. Tick the devices you want, click a color, click an effect. That's it.

![Effects: Solid, Breathing, Rainbow, Wave, Off](docs/screenshot.png)

- **Color:** 10 quick colors, or click the big square to pick any color.
- **Effects:** Solid, Breathing, Rainbow, Wave, Off.
- **Brightness and speed** sliders.
- **All devices or just one:** untick the ones you don't want to change.
- Changes apply instantly, and the app remembers your last colors for next time.

If a device can't do an effect (some headsets only do solid colors), Razer Lite uses a solid color on that device and tells you.

## How it works

Razer Lite doesn't need a Razer account or Synapse. Under the hood it uses a bundled copy of
**OpenRGB**, a free open-source program that already knows how to talk to Razer gear. It runs
invisibly only while Razer Lite is open and is set to look for Razer devices only, so it starts
fast and doesn't touch anything else in your PC. Close Razer Lite and nothing is left running;
your devices keep their colors.

## Install (Windows)

1. **Quit Razer Synapse** if it's running (right-click the Razer icon by the clock > Exit). It fights
   other apps for your devices. To stop it coming back: Settings > Apps > Startup, switch off
   **Razer Synapse** and **Razer Central**. You don't need to uninstall it.
2. Download **RazerLite-Setup.exe** from the **Releases** page of this repository and run it.
   It installs just for you, with no admin password. If Windows shows "Windows protected your PC",
   click **More info > Run anyway** (it shows that for any app that isn't from a big company).
3. Done. Press the **Windows key**, type **Razer Lite**, and hit Enter.

Tick **"Set my colors automatically when I log in"** in the app if you want your colors put back
every time you start your PC. It applies them and quits, so nothing stays running.

To uninstall: Settings > Apps > Installed apps > Razer Lite > Uninstall.

### Run from the code instead (Mac/Linux, or developers)

Install [Python 3.10+](https://www.python.org/downloads/) and [OpenRGB](https://openrgb.org/releases.html), then:

```
pip install -r requirements.txt
python run.py
```

## Troubleshooting

| What you see | What to do |
|---|---|
| "Razer Synapse is running…" | Quit Synapse (step 1), then click **Rescan**. |
| "Couldn't start the lighting helper" | Click **Retry**. If it keeps happening, reinstall Razer Lite. |
| A device is missing | Make sure Synapse is fully closed (step 1), unplug and replug the device, then click **Rescan**. |
| Wireless device missing | Plug in its USB dongle or cable. Some wireless devices only show up when connected by cable. |
| Colors reset after a restart | Tick **"Set my colors automatically when I log in"**. |

If a device still doesn't show up, OpenRGB may not support that exact model yet. Check its [supported devices list](https://openrgb.org/devices.html).

## For developers

```
pip install -r requirements.txt pytest
pytest
```

- `razer_lite/backend.py` maps the five simple effects onto whatever modes OpenRGB reports for each device.
- `razer_lite/app.py` is the window (plain Tkinter, no extra UI libraries).
- `razer_lite/settings.py` saves your choices to `settings.json` in your app-data folder.
- `razer_lite/restore.py` is the windowless "put my colors back" mode used at login.
- `openrgb-config/OpenRGB.json` switches on only OpenRGB's Razer detectors (generated from the OpenRGB 1.1 source).
- `installer/razer-lite.iss` is the Inno Setup script for the per-user Windows installer.

GitHub Actions builds `RazerLite-Setup.exe` on every push (download it from the run's **Artifacts**).
Push a tag like `v0.1.0` to publish it on the Releases page, together with the OpenRGB source code
(required by OpenRGB's GPL license, see `THIRD_PARTY_NOTICES.txt`).
