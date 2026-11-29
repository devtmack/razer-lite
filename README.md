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

Razer Lite doesn't talk to Razer's servers or need a login. It uses **OpenRGB**, a free open-source program that already knows how to control Razer gear on Windows, Mac and Linux. Razer Lite starts OpenRGB quietly in the background and gives you a much simpler window on top of it.

## Setup (one time, about 5 minutes)

### 1. Quit Razer Synapse

Synapse and Razer Lite will fight over your devices. Right-click the Razer icon near your clock (Windows) or in the menu bar (Mac) and choose **Exit / Quit**. To stop it coming back, turn it off in startup apps:

- **Windows:** Settings > Apps > Startup, switch off **Razer Synapse** and **Razer Central**.
- **Mac:** System Settings > General > Login Items, remove the Razer items.

You don't have to uninstall Synapse.

### 2. Install OpenRGB

Download it from **[openrgb.org](https://openrgb.org/releases.html)**.

- **Windows:** download the Windows 64-bit zip, open it, and drag the `OpenRGB` folder into `C:\Program Files\`. (So the program ends up at `C:\Program Files\OpenRGB\OpenRGB.exe`.)
- **Mac:** download the macOS version and drag **OpenRGB** into your **Applications** folder. Open it once by right-clicking it and choosing **Open**. If macOS asks for **Input Monitoring** permission, allow it.

Open OpenRGB once by itself and check your devices show up on the left. If they do, close it.

### 3. Get Razer Lite

Go to the **Releases** page of this repository (right side of the GitHub page) and download:

- **Windows:** `RazerLite-Windows.zip`. Unzip it anywhere and double-click **Razer Lite.exe**. If Windows shows "Windows protected your PC", click **More info > Run anyway** (it's only shown because the app isn't from a big company).
- **Mac:** `RazerLite-Mac.zip`. Unzip it, drag **Razer Lite** into Applications, then right-click it and choose **Open** the first time.

That's it. Open Razer Lite whenever you want to change colors.

### Run from the code instead (optional)

If you'd rather not download the app, install [Python 3.10+](https://www.python.org/downloads/) and run this in a terminal from this folder:

```
pip install -r requirements.txt
python run.py
```

## Troubleshooting

| What you see | What to do |
|---|---|
| "OpenRGB isn't installed yet" | Do step 2, then click **Retry**. |
| "Couldn't reach OpenRGB" | Open OpenRGB, go to the **SDK Server** tab, click **Start Server**, then click **Retry** in Razer Lite. |
| A device is missing | Make sure Synapse is fully closed (step 1), unplug and replug the device, then click **Rescan**. |
| Wireless device missing | Plug in its USB dongle or cable. Some wireless devices only show up when connected by cable. |
| Colors reset after a restart | Leave **"Put these colors back when the app opens"** ticked, and open Razer Lite after you log in. |

If a device still doesn't show up in OpenRGB itself, OpenRGB doesn't support that exact model yet. Check its [supported devices list](https://openrgb.org/devices.html).

## For developers

```
pip install -r requirements.txt pytest
pytest
```

- `razer_lite/backend.py` maps the five simple effects onto whatever modes OpenRGB reports for each device.
- `razer_lite/app.py` is the window (plain Tkinter, no extra UI libraries).
- `razer_lite/settings.py` saves your choices to `settings.json` in your app-data folder.

GitHub Actions builds the Windows and Mac apps on every push. Push a tag like `v0.1.0` to publish them on the Releases page.
