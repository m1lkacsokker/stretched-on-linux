# Stretched on Linux

A lightweight, native Linux GUI for setting **custom stretched resolutions in Fortnite** (Epic Games Launcher v2 + Proton + Gamescope).

![Stretched on Linux](assets/screenshot.png)

## Why?

On Linux (especially Wayland), editing Fortnite's `GameUserSettings.ini` alone isn't enough for custom stretched resolutions like `1720×1080` or `1440×1080`—XWayland doesn't expose custom modes and Proton preserves aspect ratio by default.

**Stretched on Linux** handles both steps automatically:
1. Updates Fortnite's `GameUserSettings.ini` (preserving CRLF line endings, creating a backup, with an optional read-only lock).
2. Adds a clean, reversible **Gamescope** stretched wrapper to your Epic Games Launcher v2 Proton runtime(s) (`-S stretch -f --force-windows-fullscreen`) — only affecting **Fortnite**, leaving Epic Games Launcher and other games untouched.

## Features

- **Auto-Detection**:
  - Primary monitor resolution & refresh rate (`kscreen-doctor`, `hyprctl`, `wlr-randr`, `xrandr`, Qt fallback)
  - Fortnite `GameUserSettings.ini` (native & Flatpak Epic Games Launcher v2 prefixes)
  - Installed `GE-Proton` runtimes (optionally applies to all detected runtimes)
  - Live check whether Fortnite is currently running
- **Pro Player Presets & Direct Typing**: One-click pro presets (**Martoz** `1720×1080`, **Peterbot (previous)** `1750×1080`, **Clix (previous)** `1680×1050`, **Bugha (previous)** `1656×1080`, **Mongraal (previous)** `1600×1080`, **Letshe (previous)** `1440×1080`, plus `Native`) alongside plain typed fields for custom resolution and refresh rate
- **Gamescope Controls**: Scaler (`stretch`, `fit`, `fill`, `integer`, `auto`), upscale filter (`linear`, `fsr`, `nis`, `nearest`, `pixel`), force fullscreen window, cursor grab, and VRR (`--adaptive-sync`)
- **Safe Backup & One-Click Reset**: Saves `proton.orig` and `GameUserSettings.ini.stretched.bak`; click **Reset to Native** to restore everything cleanly
- **NVIDIA Performance Mode Fix (Advanced tab)**: Toggle `VKD3D_DISABLE_EXTENSIONS=VK_NV_raw_access_chains` in Proton's `user_settings.py` (fixes `Xid 109` freezes in DX12 Performance Mode) and clear NVIDIA / vkd3d shader caches

## Requirements

- Linux (Wayland or X11)
- Python 3.10+
- `PyQt6`
- `gamescope` (required for Wayland stretched scaling)

### Install Dependencies

**Arch / CachyOS / EndeavourOS:**
```bash
sudo pacman -S python-pyqt6 gamescope
```

**Fedora:**
```bash
sudo dnf install python3-pyqt6 gamescope
```

**Ubuntu / Debian:**
```bash
sudo apt install python3-pyqt6 gamescope
```

*(Or via pip for PyQt6: `pip install -r requirements.txt`)*

## Usage

```bash
chmod +x stretched_on_linux.py
python3 stretched_on_linux.py
```

1. Close Fortnite.
2. Pick a preset or type your desired resolution and refresh rate.
3. Click **Apply**, then **Launch Fortnite**.
4. Click **Reset to Native** at any time to undo all changes.

> **Tip:** You can temporarily bypass Gamescope without removing it by setting `FORTNITE_DISABLE_GAMESCOPE=1`.

## License

MIT — see [LICENSE](LICENSE).

---

*Note: This project was created with the assistance of AI.*
