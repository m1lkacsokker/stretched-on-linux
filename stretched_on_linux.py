#!/usr/bin/env python3
"""
Stretched on Linux - custom stretched resolutions for Fortnite on Linux.

- Detects Epic Games Launcher v2 (native & Flatpak) Proton runtimes and
  Fortnite's GameUserSettings.ini
- Detects the monitor's native resolution and refresh rate
- Edits GameUserSettings.ini (keeps CRLF line endings, makes a backup,
  optional read-only lock)
- Adds/removes a Gamescope stretch wrapper in GE-Proton (Fortnite only),
  with a proton.orig backup for one-click restore
- Optional NVIDIA DX12 Performance Mode (es31) Xid 109 fix and shader cache cleaner
"""

from __future__ import annotations

import json
import re
import shutil
import stat
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QFont, QFontDatabase, QIntValidator
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

APP_NAME = "Stretched on Linux"
APP_VERSION = "1.1.0"

MARKER_START = "# >>> STRETCHED-ON-LINUX-GAMESCOPE-START >>>"
MARKER_END = "# <<< STRETCHED-ON-LINUX-GAMESCOPE-END <<<"
# Markers written by earlier versions, cleaned up automatically.
LEGACY_MARKERS = [
    ("# >>> ALPHARES-LINUX-GAMESCOPE-START >>>", "# <<< ALPHARES-LINUX-GAMESCOPE-END <<<"),
]

GUS_BACKUP_NAME = "GameUserSettings.ini.stretched.bak"

FORTNITE_URI = (
    "com.epicgames.launcher://apps/"
    "fn:4fe75bbc5a674f4f9b356b5c90567da5:Fortnite?action=launch"
)

PRO_PRESETS: list[tuple[str, int, int, bool]] = [
    ("Martoz", 1720, 1080, False),
    ("Peterbot", 1750, 1080, True),
    ("Clix", 1680, 1050, True),
    ("Bugha", 1656, 1080, True),
    ("Mongraal", 1600, 1080, True),
    ("Letshe", 1440, 1080, True),
]

STYLESHEET = """
QWidget {
    color: #e2e8f0;
}

QMainWindow, QWidget#root {
    background-color: #0f131a;
}

QWidget#page {
    background-color: transparent;
}

QScrollArea {
    border: none;
    background-color: transparent;
}

QLabel#titleLabel {
    font-size: 20px;
    font-weight: 700;
    color: #f8fafc;
}

QLabel#subtitleLabel {
    color: #94a3b8;
}

QLabel#hintLabel {
    color: #94a3b8;
}

QLabel#summaryLabel {
    color: #7dd3fc;
}

QGroupBox {
    background-color: #151b25;
    border: 1px solid #243042;
    border-radius: 10px;
    margin-top: 12px;
    padding: 14px 14px 12px 14px;
    font-weight: 600;
}

QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 12px;
    padding: 0 6px;
    color: #cbd5e1;
}

QLabel#badgeOk, QLabel#badgeWarn, QLabel#badgeErr, QLabel#badgeInfo {
    border-radius: 8px;
    padding: 5px 10px;
    font-weight: 600;
}

QLabel#badgeOk   { background-color: #0f2922; color: #34d399; border: 1px solid #10b981; }
QLabel#badgeWarn { background-color: #2d210b; color: #fbbf24; border: 1px solid #d97706; }
QLabel#badgeErr  { background-color: #2d1219; color: #f87171; border: 1px solid #dc2626; }
QLabel#badgeInfo { background-color: #0f2136; color: #7dd3fc; border: 1px solid #0284c7; }

QLineEdit, QComboBox {
    background-color: #0b0f16;
    color: #f1f5f9;
    border: 1px solid #2b3a52;
    border-radius: 6px;
    padding: 5px 8px;
    min-height: 22px;
    selection-background-color: #0284c7;
}

QLineEdit:focus, QComboBox:focus {
    border: 1px solid #38bdf8;
}

QLineEdit:read-only {
    color: #94a3b8;
}

QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 24px;
    border-left: 1px solid #243042;
}

QComboBox QAbstractItemView {
    background-color: #151b25;
    color: #f1f5f9;
    border: 1px solid #2b3a52;
    selection-background-color: #1d4ed8;
}

QScrollBar:vertical {
    background: transparent;
    width: 8px;
    margin: 4px 2px 4px 2px;
}

QScrollBar::handle:vertical {
    background: #2b3a52;
    border-radius: 4px;
    min-height: 24px;
}

QScrollBar::handle:vertical:hover {
    background: #38bdf8;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: none;
    height: 0px;
}

QPushButton {
    background-color: #1b2433;
    color: #e2e8f0;
    border: 1px solid #2b3a52;
    border-radius: 6px;
    padding: 7px 14px;
    min-height: 20px;
}

QPushButton:hover {
    background-color: #243046;
    border-color: #38bdf8;
}

QPushButton:pressed {
    background-color: #162032;
}

QPushButton#primaryBtn {
    background-color: #0284c7;
    color: #ffffff;
    border: 1px solid #38bdf8;
    font-weight: 700;
    padding: 9px 18px;
}

QPushButton#primaryBtn:hover { background-color: #0369a1; }

QPushButton#launchBtn {
    background-color: #15803d;
    color: #ffffff;
    border: 1px solid #22c55e;
    font-weight: 700;
    padding: 9px 18px;
}

QPushButton#launchBtn:hover { background-color: #166534; }

QPushButton#dangerBtn {
    background-color: #2a1419;
    color: #fca5a5;
    border: 1px solid #991b1b;
    font-weight: 700;
    padding: 9px 18px;
}

QPushButton#dangerBtn:hover {
    background-color: #451a22;
    border-color: #ef4444;
    color: #ffffff;
}

QCheckBox {
    spacing: 8px;
}

QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border-radius: 4px;
    border: 1px solid #3b4a63;
    background-color: #0b0f16;
}

QCheckBox::indicator:checked {
    background-color: #0284c7;
    border-color: #38bdf8;
}

QTabWidget::pane {
    border: 1px solid #243042;
    border-radius: 8px;
    background-color: #121821;
    top: -1px;
}

QTabBar::tab {
    background-color: #0f131a;
    color: #94a3b8;
    border: 1px solid #243042;
    border-bottom: none;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    padding: 8px 18px;
    margin-right: 4px;
}

QTabBar::tab:selected {
    background-color: #121821;
    color: #7dd3fc;
}

QTextEdit#logBox {
    background-color: #0b0f16;
    color: #94a3b8;
    border: 1px solid #243042;
    border-radius: 6px;
    padding: 6px;
}
"""


@dataclass
class MonitorInfo:
    name: str
    width: int
    height: int
    refresh_hz: int
    source: str


@dataclass
class ProtonRuntime:
    name: str
    dir_path: Path
    proton_script: Path
    source_label: str

    @property
    def backup_script(self) -> Path:
        return self.dir_path / "proton.orig"

    @property
    def user_settings_path(self) -> Path:
        return self.dir_path / "user_settings.py"

    def has_wrapper(self) -> bool:
        try:
            text = self.proton_script.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            return False
        markers = [MARKER_START] + [s for s, _ in LEGACY_MARKERS]
        return any(m in text for m in markers) or "FORTNITE_GAMESCOPE_ACTIVE" in text

    def has_nvidia_fix(self) -> bool:
        try:
            text = self.user_settings_path.read_text(encoding="utf-8", errors="ignore")
            return "VK_NV_raw_access_chains" in text
        except OSError:
            return False


# ---------------------------------------------------------------------------
# Detection helpers
# ---------------------------------------------------------------------------

def _run(cmd: list[str]) -> Optional[str]:
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=3)
        return proc.stdout if proc.returncode == 0 else None
    except Exception:
        return None


def detect_monitor() -> MonitorInfo:
    """Detect the primary monitor's native resolution and refresh rate."""
    if shutil.which("kscreen-doctor"):
        out = _run(["kscreen-doctor", "-o"])
        if out:
            clean = re.sub(r"\x1b\[[0-9;]*m", "", out)
            m_out = re.search(r"Output:\s+\d+\s+(\S+)", clean)
            m_mode = re.search(r"(\d+)x(\d+)@(\d+(?:\.\d+)?)\*", clean)
            if m_mode:
                return MonitorInfo(
                    m_out.group(1) if m_out else "Primary",
                    int(m_mode.group(1)),
                    int(m_mode.group(2)),
                    max(30, round(float(m_mode.group(3)))),
                    "kscreen-doctor",
                )

    if shutil.which("hyprctl"):
        out = _run(["hyprctl", "monitors", "-j"])
        if out:
            try:
                monitors = json.loads(out)
                if monitors:
                    mon = next((m for m in monitors if m.get("focused")), monitors[0])
                    return MonitorInfo(
                        str(mon.get("name", "Primary")),
                        int(mon["width"]),
                        int(mon["height"]),
                        max(30, round(float(mon.get("refreshRate", 60)))),
                        "hyprctl",
                    )
            except Exception:
                pass

    if shutil.which("wlr-randr"):
        out = _run(["wlr-randr"])
        if out:
            m_mode = re.search(r"(\d+)x(\d+)\s+px,\s+(\d+(?:\.\d+)?)\s+Hz.*current", out)
            if m_mode:
                return MonitorInfo(
                    "Primary",
                    int(m_mode.group(1)),
                    int(m_mode.group(2)),
                    max(30, round(float(m_mode.group(3)))),
                    "wlr-randr",
                )

    if shutil.which("xrandr"):
        out = _run(["xrandr"])
        if out:
            m_mode = re.search(r"(\d+)x(\d+)\s+(\d+(?:\.\d+)?)\*", out)
            if m_mode:
                return MonitorInfo(
                    "Primary",
                    int(m_mode.group(1)),
                    int(m_mode.group(2)),
                    max(30, round(float(m_mode.group(3)))),
                    "xrandr",
                )

    screen = QApplication.primaryScreen()
    if screen is not None:
        geom = screen.geometry()
        dpr = screen.devicePixelRatio()
        return MonitorInfo(
            screen.name() or "Primary",
            int(round(geom.width() * dpr)),
            int(round(geom.height() * dpr)),
            max(30, round(screen.refreshRate() or 60)),
            "Qt",
        )

    return MonitorInfo("Primary", 1920, 1080, 60, "default")


def is_fortnite_running() -> bool:
    out = _run(["ps", "-eo", "args"])
    if not out:
        return False
    return any(
        "FortniteClient-Win64-Shipping.exe" in line or "FortniteBootstrapper.exe" in line
        for line in out.splitlines()
    )


def detect_gus_paths() -> list[Path]:
    home = Path.home()
    tail = (
        "compat/compatdata/Fortnite/pfx/drive_c/users/steamuser/AppData/Local/"
        "FortniteGame/Saved/Config/WindowsClient/GameUserSettings.ini"
    )
    candidates = [
        home / ".local/share/com.epicgames.eglv2" / tail,
        home / ".var/app/com.epicgames.launcher/data/com.epicgames.eglv2" / tail,
    ]
    return [p for p in candidates if p.is_file()]


def detect_proton_runtimes() -> list[ProtonRuntime]:
    home = Path.home()
    roots = [
        (home / ".local/share/com.epicgames.eglv2/compat/runtime", "Native"),
        (home / ".var/app/com.epicgames.launcher/data/com.epicgames.eglv2/compat/runtime", "Flatpak"),
    ]
    runtimes: list[ProtonRuntime] = []
    for root, label in roots:
        if not root.is_dir():
            continue
        for entry in sorted(root.iterdir(), key=lambda p: p.name, reverse=True):
            proton_bin = entry / "proton"
            if entry.is_dir() and proton_bin.is_file():
                runtimes.append(ProtonRuntime(entry.name, entry, proton_bin, label))
    return runtimes


def detect_fortnite_binaries_dir() -> Optional[Path]:
    home = Path.home()
    jsonl_paths = [
        home / ".local/share/com.epicgames.eglv2/installations.jsonl",
        home / ".var/app/com.epicgames.launcher/data/com.epicgames.eglv2/installations.jsonl",
    ]
    for jp in jsonl_paths:
        if not jp.is_file():
            continue
        try:
            for line in reversed(jp.read_text(encoding="utf-8", errors="ignore").splitlines()):
                if '"Fortnite"' not in line:
                    continue
                data = json.loads(line)
                if data.get("artifactId") == "Fortnite" and data.get("dir"):
                    cand = Path(data["dir"]) / "FortniteGame/Binaries/Win64"
                    if cand.is_dir():
                        return cand
        except Exception:
            continue
    fallback = home / "Games/Fortnite/FortniteGame/Binaries/Win64"
    return fallback if fallback.is_dir() else None


# ---------------------------------------------------------------------------
# GameUserSettings.ini & Proton wrapper operations
# ---------------------------------------------------------------------------

def is_file_readonly(path: Path) -> bool:
    try:
        return not bool(path.stat().st_mode & stat.S_IWUSR)
    except OSError:
        return False


def set_file_readonly(path: Path, readonly: bool) -> None:
    if path.exists():
        path.chmod(0o444 if readonly else 0o644)


def read_gus_summary(path: Path) -> dict[str, str]:
    keys = {"ResolutionSizeX", "ResolutionSizeY", "FullscreenMode", "PreferredFeatureLevel"}
    out: dict[str, str] = {}
    try:
        for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                if k.strip() in keys:
                    out[k.strip()] = v.strip()
    except OSError:
        pass
    return out


def update_gus_resolution(
    gus_path: Path,
    width: int,
    height: int,
    fullscreen_mode: int,
    lock_readonly: bool,
) -> tuple[bool, str]:
    """Update resolution & window mode in GameUserSettings.ini, keeping CRLF."""
    if not gus_path.is_file():
        return False, f"GameUserSettings.ini not found: {gus_path}"

    if is_file_readonly(gus_path):
        set_file_readonly(gus_path, False)

    backup_path = gus_path.with_name(GUS_BACKUP_NAME)
    if not backup_path.exists():
        shutil.copy2(gus_path, backup_path)

    raw = gus_path.read_bytes()
    newline = "\r\n" if b"\r\n" in raw else "\n"
    text = raw.decode("utf-8", errors="ignore")

    replacements = {
        "ResolutionSizeX": str(width),
        "ResolutionSizeY": str(height),
        "LastUserConfirmedResolutionSizeX": str(width),
        "LastUserConfirmedResolutionSizeY": str(height),
        "DesiredScreenWidth": str(width),
        "DesiredScreenHeight": str(height),
        "LastUserConfirmedDesiredScreenWidth": str(width),
        "LastUserConfirmedDesiredScreenHeight": str(height),
        "FullscreenMode": str(fullscreen_mode),
        "LastConfirmedFullscreenMode": str(fullscreen_mode),
        "PreferredFullscreenMode": str(fullscreen_mode),
    }

    seen: set[str] = set()
    lines: list[str] = []
    for line in text.splitlines():
        if "=" in line and not line.lstrip().startswith(";"):
            key = line.split("=", 1)[0].strip()
            if key in replacements:
                lines.append(f"{key}={replacements[key]}")
                seen.add(key)
                continue
        lines.append(line)

    missing = [f"{k}={v}" for k, v in replacements.items() if k not in seen]
    if missing:
        header = "[/Script/FortniteGame.FortGameUserSettings]"
        if header in (l.strip() for l in lines):
            idx = next(i for i, l in enumerate(lines) if l.strip() == header)
            lines[idx + 1:idx + 1] = missing
        else:
            lines.append(header)
            lines.extend(missing)

    gus_path.write_bytes((newline.join(lines) + newline).encode("utf-8"))
    set_file_readonly(gus_path, lock_readonly)

    note = " (read-only)" if lock_readonly else ""
    return True, f"GameUserSettings.ini set to {width}x{height}, window mode {fullscreen_mode}{note}"


def build_gamescope_args(
    out_w: int,
    out_h: int,
    game_w: int,
    game_h: int,
    refresh_hz: int,
    scaler: str,
    upscale_filter: str,
    force_windows_fullscreen: bool,
    force_grab_cursor: bool,
    adaptive_sync: bool,
) -> list[str]:
    args = [
        "gamescope",
        "-W", str(out_w), "-H", str(out_h),
        "-w", str(game_w), "-h", str(game_h),
        "-r", str(refresh_hz),
        "-S", scaler,
    ]
    if upscale_filter and upscale_filter != "auto":
        args += ["-F", upscale_filter]
    args.append("-f")
    if force_windows_fullscreen:
        args.append("--force-windows-fullscreen")
    if force_grab_cursor:
        args.append("--force-grab-cursor")
    if adaptive_sync:
        args.append("--adaptive-sync")
    args.append("--")
    return args


def build_gamescope_hook(*args, **kwargs) -> str:
    """Python snippet inserted at the top of GE-Proton's __main__ block."""
    gs_args = build_gamescope_args(*args, **kwargs)
    args_formatted = ", ".join(f'"{a}"' for a in gs_args)
    return (
        f"    {MARKER_START}\n"
        f"    if (\n"
        f'        os.environ.get("FORTNITE_GAMESCOPE_ACTIVE") != "1"\n'
        f'        and os.environ.get("FORTNITE_DISABLE_GAMESCOPE") != "1"\n'
        f'        and any("Fortnite" in a for a in sys.argv)\n'
        f'        and shutil.which("gamescope") is not None\n'
        f"    ):\n"
        f'        os.environ["FORTNITE_GAMESCOPE_ACTIVE"] = "1"\n'
        f'        os.execvp("gamescope", [\n'
        f"            {args_formatted},\n"
        f"            sys.executable, *sys.argv,\n"
        f"        ])\n"
        f"    {MARKER_END}\n"
    )


def strip_existing_hook(text: str) -> str:
    """Remove any gamescope block written by this tool, older versions, or manual setup."""
    for start, end in [(MARKER_START, MARKER_END)] + LEGACY_MARKERS:
        text = re.sub(
            rf"[ \t]*{re.escape(start)}.*?{re.escape(end)}\r?\n?\n?",
            "",
            text,
            flags=re.DOTALL,
        )
    text = re.sub(
        r'    if \(\n        os\.environ\.get\("FORTNITE_GAMESCOPE_ACTIVE"\) != "1".*?'
        r'sys\.executable, \*sys\.argv,\n        \]\)\n\n?',
        "",
        text,
        flags=re.DOTALL,
    )
    return text


def apply_gamescope_to_runtime(runtime: ProtonRuntime, hook_snippet: str) -> tuple[bool, str]:
    script = runtime.proton_script
    if not script.is_file():
        return False, f"Proton script missing: {script}"

    if not runtime.backup_script.exists():
        shutil.copy2(script, runtime.backup_script)

    cleaned = strip_existing_hook(script.read_text(encoding="utf-8"))
    anchor = 'if __name__ == "__main__":\n'
    if anchor not in cleaned:
        return False, f"Could not find __main__ in {script}"

    new_text = cleaned.replace(anchor, anchor + hook_snippet + "\n", 1)
    try:
        compile(new_text, str(script), "exec")
    except SyntaxError as exc:
        return False, f"Syntax check failed for {runtime.name}: {exc}"

    mode = script.stat().st_mode
    script.write_text(new_text, encoding="utf-8")
    script.chmod(mode | stat.S_IXUSR)
    return True, f"Gamescope wrapper added to {runtime.name} ({runtime.source_label})"


def remove_gamescope_from_runtime(runtime: ProtonRuntime) -> tuple[bool, str]:
    script = runtime.proton_script
    if runtime.backup_script.is_file():
        shutil.copy2(runtime.backup_script, script)
        script.chmod(script.stat().st_mode | stat.S_IXUSR)
        return True, f"{runtime.name} restored from proton.orig"

    if not script.is_file():
        return False, f"Proton script missing: {script}"

    text = script.read_text(encoding="utf-8")
    cleaned = strip_existing_hook(text)
    if cleaned != text:
        script.write_text(cleaned, encoding="utf-8")
        return True, f"Gamescope wrapper removed from {runtime.name}"
    return True, f"{runtime.name} was already clean"


def set_nvidia_vkd3d_fix(runtime: ProtonRuntime, enable: bool) -> tuple[bool, str]:
    """Toggle VKD3D_DISABLE_EXTENSIONS=VK_NV_raw_access_chains in user_settings.py."""
    us_path = runtime.user_settings_path
    existing: dict[str, str] = {}
    if us_path.is_file():
        try:
            ns: dict = {}
            exec(us_path.read_text(encoding="utf-8"), {}, ns)
            if isinstance(ns.get("user_settings"), dict):
                existing = {str(k): str(v) for k, v in ns["user_settings"].items()}
        except Exception:
            pass

    key, ext = "VKD3D_DISABLE_EXTENSIONS", "VK_NV_raw_access_chains"
    cur = [x.strip() for x in existing.get(key, "").split(",") if x.strip()]
    if enable and ext not in cur:
        cur.append(ext)
    if not enable:
        cur = [x for x in cur if x != ext]
    if cur:
        existing[key] = ",".join(cur)
    else:
        existing.pop(key, None)

    if existing:
        body = "\n".join(f"    {k!r}: {v!r}," for k, v in existing.items())
        us_path.write_text(f"user_settings = {{\n{body}\n}}\n", encoding="utf-8")
    elif us_path.exists():
        us_path.unlink()

    state = "enabled" if enable else "disabled"
    return True, f"NVIDIA fix {state} for {runtime.name}"


def clear_shader_caches() -> list[str]:
    messages: list[str] = []
    glcache = Path.home() / ".cache/nvidia/GLCache"
    if glcache.is_dir():
        removed = 0
        for child in glcache.iterdir():
            try:
                shutil.rmtree(child) if child.is_dir() else child.unlink()
                removed += 1
            except OSError:
                pass
        messages.append(f"Cleared {removed} entries from ~/.cache/nvidia/GLCache")

    win64 = detect_fortnite_binaries_dir()
    if win64:
        for fname in ("vkd3d-proton.cache", "vkd3d-proton.cache.write"):
            target = win64 / fname
            if target.exists():
                try:
                    target.unlink()
                    messages.append(f"Removed {fname}")
                except OSError as exc:
                    messages.append(f"Could not remove {fname}: {exc}")

    return messages or ["No shader cache files found."]


# ---------------------------------------------------------------------------
# UI helpers
# ---------------------------------------------------------------------------

def make_number_edit(value: int, lo: int, hi: int, width: int = 90) -> QLineEdit:
    edit = QLineEdit(str(value))
    edit.setValidator(QIntValidator(lo, hi))
    edit.setFixedWidth(width)
    edit.setAlignment(Qt.AlignmentFlag.AlignCenter)
    return edit


def make_form_label(text: str) -> QLabel:
    label = QLabel(text)
    label.setAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)
    label.setMinimumWidth(150)
    return label


def make_page() -> tuple[QScrollArea, QVBoxLayout]:
    page = QWidget()
    page.setObjectName("page")
    layout = QVBoxLayout(page)
    layout.setContentsMargins(16, 10, 16, 16)
    layout.setSpacing(14)

    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    scroll.setWidget(page)
    scroll.viewport().setAutoFillBackground(False)
    return scroll, layout


# ---------------------------------------------------------------------------
# Main window
# ---------------------------------------------------------------------------

class StretchedWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.resize(840, 935)
        self.setMinimumSize(760, 680)

        self.monitor = detect_monitor()
        self.runtimes: list[ProtonRuntime] = []

        self._build_ui()
        self.refresh_environment()

        self.poll_timer = QTimer(self)
        self.poll_timer.setInterval(3000)
        self.poll_timer.timeout.connect(self._update_running_badge)
        self.poll_timer.start()

    # ---- layout -----------------------------------------------------------

    def _build_ui(self) -> None:
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)

        outer = QVBoxLayout(root)
        outer.setContentsMargins(20, 18, 20, 18)
        outer.setSpacing(14)

        # Header
        header = QHBoxLayout()
        header.setSpacing(12)
        title_col = QVBoxLayout()
        title_col.setSpacing(4)
        title = QLabel(APP_NAME)
        title.setObjectName("titleLabel")
        subtitle = QLabel("Custom stretched resolutions for Fortnite on Linux")
        subtitle.setObjectName("subtitleLabel")
        title_col.addWidget(title)
        title_col.addWidget(subtitle)
        header.addLayout(title_col, 1)

        rescan_btn = QPushButton("Rescan")
        rescan_btn.setToolTip("Detect monitor, Proton and GameUserSettings.ini again")
        rescan_btn.clicked.connect(self.refresh_environment)
        header.addWidget(rescan_btn, 0, Qt.AlignmentFlag.AlignVCenter)
        outer.addLayout(header)

        # Status badges, evenly spaced
        badges = QGridLayout()
        badges.setHorizontalSpacing(8)
        self.badge_monitor = QLabel()
        self.badge_gamescope = QLabel()
        self.badge_proton = QLabel()
        self.badge_running = QLabel()
        for i, badge in enumerate(
            (self.badge_monitor, self.badge_gamescope, self.badge_proton, self.badge_running)
        ):
            badge.setObjectName("badgeInfo")
            badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
            badge.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            badges.addWidget(badge, 0, i)
            badges.setColumnStretch(i, 1)
        outer.addLayout(badges)

        self.tabs = QTabWidget()
        outer.addWidget(self.tabs, 1)
        self.tabs.addTab(self._build_resolution_tab(), "Resolution")
        self.tabs.addTab(self._build_advanced_tab(), "Advanced")

        # Log box
        self.log_box = QTextEdit()
        self.log_box.setObjectName("logBox")
        self.log_box.setReadOnly(True)
        self.log_box.setFixedHeight(78)
        outer.addWidget(self.log_box)

        # Action buttons
        buttons = QHBoxLayout()
        buttons.setSpacing(10)
        self.btn_apply = QPushButton("Apply")
        self.btn_apply.setObjectName("primaryBtn")
        self.btn_apply.clicked.connect(self._on_apply)
        self.btn_reset = QPushButton("Reset to Native")
        self.btn_reset.setObjectName("dangerBtn")
        self.btn_reset.clicked.connect(self._on_reset)
        self.btn_launch = QPushButton("Launch Fortnite")
        self.btn_launch.setObjectName("launchBtn")
        self.btn_launch.clicked.connect(self._on_launch)
        buttons.addWidget(self.btn_apply, 2)
        buttons.addWidget(self.btn_reset, 1)
        buttons.addWidget(self.btn_launch, 1)
        outer.addLayout(buttons)

    def _build_resolution_tab(self) -> QWidget:
        scroll, layout = make_page()

        # Pro Player Presets
        presets_box = QGroupBox("Pro Player Presets")
        presets_grid = QGridLayout(presets_box)
        presets_grid.setHorizontalSpacing(10)
        presets_grid.setVerticalSpacing(10)
        for idx, (player, pw, ph, is_previous) in enumerate(PRO_PRESETS):
            name_tag = f"{player} (previous)" if is_previous else player
            btn = QPushButton(f"{name_tag}\n{pw} × {ph}")
            btn.setToolTip(f"Apply {name_tag}'s {pw}×{ph} stretched preset")
            btn.clicked.connect(lambda _c=False, w=pw, h=ph: self._apply_preset(w, h))
            presets_grid.addWidget(btn, idx // 3, idx % 3)
        self.native_btn = QPushButton("Native")
        self.native_btn.clicked.connect(lambda: self._apply_preset(self.monitor.width, self.monitor.height))
        presets_grid.addWidget(self.native_btn, 2, 0, 1, 3)
        for col in range(3):
            presets_grid.setColumnStretch(col, 1)
        layout.addWidget(presets_box)

        # Resolution inputs
        res_box = QGroupBox("Resolution")
        grid = QGridLayout(res_box)
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(10)

        self.edit_game_w = make_number_edit(1720, 640, 7680, width=84)
        self.edit_game_h = make_number_edit(1080, 480, 4320, width=84)
        self.edit_out_w = make_number_edit(self.monitor.width, 640, 7680, width=84)
        self.edit_out_h = make_number_edit(self.monitor.height, 480, 4320, width=84)
        self.edit_refresh = make_number_edit(self.monitor.refresh_hz, 30, 600, width=84)

        def times_label() -> QLabel:
            lbl = QLabel("×")
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl.setFixedWidth(14)
            return lbl

        self.combo_fs = QComboBox()
        self.combo_fs.addItem("Fullscreen", 0)
        self.combo_fs.addItem("Windowed Fullscreen", 1)
        self.combo_fs.addItem("Windowed", 2)

        self.combo_scaler = QComboBox()
        for sc in ("stretch", "fit", "fill", "integer", "auto"):
            self.combo_scaler.addItem(sc)

        self.combo_filter = QComboBox()
        for flt in ("auto", "linear", "nearest", "fsr", "nis", "pixel"):
            self.combo_filter.addItem(flt)

        # Left column: numeric inputs | Right column: dropdown settings
        left_lbl_w = 132
        right_lbl_w = 118

        def lbl(text: str, w: int) -> QLabel:
            l = QLabel(text)
            l.setMinimumWidth(w)
            l.setAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)
            return l

        grid.addWidget(lbl("Game resolution", left_lbl_w), 0, 0)
        grid.addWidget(self.edit_game_w, 0, 1)
        grid.addWidget(times_label(), 0, 2)
        grid.addWidget(self.edit_game_h, 0, 3)

        grid.addWidget(lbl("Monitor resolution", left_lbl_w), 1, 0)
        grid.addWidget(self.edit_out_w, 1, 1)
        grid.addWidget(times_label(), 1, 2)
        grid.addWidget(self.edit_out_h, 1, 3)

        hz_label = QLabel("Hz")
        hz_label.setObjectName("hintLabel")
        grid.addWidget(lbl("Refresh rate", left_lbl_w), 2, 0)
        grid.addWidget(self.edit_refresh, 2, 1)
        grid.addWidget(hz_label, 2, 2, 1, 2)

        grid.setColumnMinimumWidth(4, 24)

        grid.addWidget(lbl("Window mode", right_lbl_w), 0, 5)
        grid.addWidget(self.combo_fs, 0, 6)

        grid.addWidget(lbl("Gamescope scaler", right_lbl_w), 1, 5)
        grid.addWidget(self.combo_scaler, 1, 6)

        grid.addWidget(lbl("Upscale filter", right_lbl_w), 2, 5)
        grid.addWidget(self.combo_filter, 2, 6)

        self.summary_label = QLabel()
        self.summary_label.setObjectName("summaryLabel")
        self.summary_label.setWordWrap(True)
        grid.addWidget(self.summary_label, 3, 0, 1, 7)

        grid.setColumnStretch(6, 1)
        layout.addWidget(res_box)

        # Options (clean 2-column grid)
        opts_box = QGroupBox("Options")
        opts = QGridLayout(opts_box)
        opts.setHorizontalSpacing(20)
        opts.setVerticalSpacing(10)
        self.chk_gamescope = QCheckBox("Use Gamescope to stretch (needed on Wayland)")
        self.chk_gamescope.setChecked(True)
        self.chk_force_win_fs = QCheckBox("Force game window to fill Gamescope")
        self.chk_force_win_fs.setChecked(True)
        self.chk_grab_cursor = QCheckBox("Lock mouse to game window")
        self.chk_vrr = QCheckBox("Enable VRR / adaptive sync")
        self.chk_readonly = QCheckBox("Make GameUserSettings.ini read-only")
        self.chk_patch_all = QCheckBox("Apply to all detected Proton versions")
        self.chk_patch_all.setChecked(True)

        opts.addWidget(self.chk_gamescope, 0, 0)
        opts.addWidget(self.chk_readonly, 0, 1)
        opts.addWidget(self.chk_force_win_fs, 1, 0)
        opts.addWidget(self.chk_patch_all, 1, 1)
        opts.addWidget(self.chk_grab_cursor, 2, 0)
        opts.addWidget(self.chk_vrr, 2, 1)
        opts.setColumnStretch(0, 1)
        opts.setColumnStretch(1, 1)
        layout.addWidget(opts_box)
        layout.addStretch()

        for edit in (self.edit_game_w, self.edit_game_h, self.edit_out_w, self.edit_out_h, self.edit_refresh):
            edit.textChanged.connect(self._update_summary)
        for combo in (self.combo_scaler, self.combo_filter):
            combo.currentTextChanged.connect(self._update_summary)
        for chk in (self.chk_gamescope, self.chk_force_win_fs, self.chk_grab_cursor, self.chk_vrr):
            chk.toggled.connect(self._update_summary)

        return scroll

    def _build_advanced_tab(self) -> QWidget:
        scroll, layout = make_page()

        files_box = QGroupBox("Game files")
        files = QGridLayout(files_box)
        files.setHorizontalSpacing(10)
        files.setVerticalSpacing(12)
        self.edit_gus = QLineEdit()
        self.edit_gus.setPlaceholderText("Path to GameUserSettings.ini")
        browse_btn = QPushButton("Browse…")
        browse_btn.clicked.connect(self._browse_gus)
        self.combo_proton = QComboBox()
        files.addWidget(make_form_label("GameUserSettings.ini"), 0, 0)
        files.addWidget(self.edit_gus, 0, 1)
        files.addWidget(browse_btn, 0, 2)
        files.addWidget(make_form_label("Proton version"), 1, 0)
        files.addWidget(self.combo_proton, 1, 1, 1, 2)
        files.setColumnStretch(1, 1)
        layout.addWidget(files_box)

        nv_box = QGroupBox("NVIDIA Performance Mode fix")
        nv = QVBoxLayout(nv_box)
        nv.setSpacing(10)
        nv_desc = QLabel(
            "Prevents freezes/crashes (Xid 109) in DirectX 12 Performance Mode on NVIDIA "
            "by disabling VK_NV_raw_access_chains in Proton's user_settings.py."
        )
        nv_desc.setObjectName("hintLabel")
        nv_desc.setWordWrap(True)
        nv.addWidget(nv_desc)
        self.chk_nv_fix = QCheckBox("Disable VK_NV_raw_access_chains")
        nv.addWidget(self.chk_nv_fix)
        nv_buttons = QHBoxLayout()
        nv_buttons.setSpacing(10)
        save_nv_btn = QPushButton("Save NVIDIA Fix")
        save_nv_btn.clicked.connect(self._on_apply_nvidia_fix)
        clear_cache_btn = QPushButton("Clear Shader Caches")
        clear_cache_btn.clicked.connect(self._on_clear_caches)
        nv_buttons.addWidget(save_nv_btn)
        nv_buttons.addWidget(clear_cache_btn)
        nv_buttons.addStretch()
        nv.addLayout(nv_buttons)
        layout.addWidget(nv_box)

        cmd_box = QGroupBox("Gamescope command")
        cmd = QVBoxLayout(cmd_box)
        self.cmd_preview = QLineEdit()
        self.cmd_preview.setReadOnly(True)
        cmd.addWidget(self.cmd_preview)
        layout.addWidget(cmd_box)

        layout.addStretch()
        return scroll

    # ---- state ------------------------------------------------------------

    def log(self, message: str) -> None:
        self.log_box.append(message)

    @staticmethod
    def _int(edit: QLineEdit, fallback: int) -> int:
        try:
            return int(edit.text())
        except ValueError:
            return fallback

    def _set_badge(self, badge: QLabel, text: str, kind: str) -> None:
        badge.setText(text)
        badge.setObjectName(kind)
        badge.style().unpolish(badge)
        badge.style().polish(badge)

    def refresh_environment(self) -> None:
        self.monitor = detect_monitor()
        m = self.monitor
        self._set_badge(self.badge_monitor, f"{m.width}×{m.height} @ {m.refresh_hz} Hz", "badgeInfo")
        self.native_btn.setText(f"Native ({m.width} × {m.height})")
        self.edit_out_w.setText(str(m.width))
        self.edit_out_h.setText(str(m.height))
        self.edit_refresh.setText(str(m.refresh_hz))

        if shutil.which("gamescope"):
            self._set_badge(self.badge_gamescope, "Gamescope ready", "badgeOk")
        else:
            self._set_badge(self.badge_gamescope, "Gamescope missing", "badgeErr")

        gus_list = detect_gus_paths()
        if gus_list:
            gus = gus_list[0]
            self.edit_gus.setText(str(gus))
            summary = read_gus_summary(gus)
            if summary.get("ResolutionSizeX", "").isdigit():
                self.edit_game_w.setText(summary["ResolutionSizeX"])
            if summary.get("ResolutionSizeY", "").isdigit():
                self.edit_game_h.setText(summary["ResolutionSizeY"])
            if summary.get("FullscreenMode", "").isdigit():
                idx = self.combo_fs.findData(int(summary["FullscreenMode"]))
                if idx >= 0:
                    self.combo_fs.setCurrentIndex(idx)
            self.chk_readonly.setChecked(is_file_readonly(gus))
            self.log(f"Found GameUserSettings.ini: {gus}")
        else:
            self.log("GameUserSettings.ini not found - set it in the Advanced tab.")

        self.runtimes = detect_proton_runtimes()
        self.combo_proton.clear()
        if self.runtimes:
            for r in self.runtimes:
                tag = "  (Gamescope on)" if r.has_wrapper() else ""
                self.combo_proton.addItem(f"{r.name} - {r.source_label}{tag}", r)
            wrapped = any(r.has_wrapper() for r in self.runtimes)
            self._set_badge(
                self.badge_proton,
                f"{self.runtimes[0].name}",
                "badgeOk" if wrapped else "badgeInfo",
            )
            self.chk_nv_fix.setChecked(any(r.has_nvidia_fix() for r in self.runtimes))
            self.log("Found Proton: " + ", ".join(r.name for r in self.runtimes))
        else:
            self._set_badge(self.badge_proton, "Proton not found", "badgeWarn")
            self.log("No Epic Games Launcher Proton versions found.")

        self._update_running_badge()
        self._update_summary()

    def _update_running_badge(self) -> None:
        if is_fortnite_running():
            self._set_badge(self.badge_running, "Fortnite running", "badgeWarn")
        else:
            self._set_badge(self.badge_running, "Fortnite closed", "badgeOk")

    def _apply_preset(self, width: int, height: int) -> None:
        self.edit_game_w.setText(str(width))
        self.edit_game_h.setText(str(height))
        native = width == self.monitor.width and height == self.monitor.height
        self.chk_gamescope.setChecked(not native)
        if not native:
            self.combo_scaler.setCurrentText("stretch")

    def _current_args(self) -> list[str]:
        return build_gamescope_args(
            out_w=self._int(self.edit_out_w, self.monitor.width),
            out_h=self._int(self.edit_out_h, self.monitor.height),
            game_w=self._int(self.edit_game_w, 1920),
            game_h=self._int(self.edit_game_h, 1080),
            refresh_hz=self._int(self.edit_refresh, self.monitor.refresh_hz),
            scaler=self.combo_scaler.currentText(),
            upscale_filter=self.combo_filter.currentText(),
            force_windows_fullscreen=self.chk_force_win_fs.isChecked(),
            force_grab_cursor=self.chk_grab_cursor.isChecked(),
            adaptive_sync=self.chk_vrr.isChecked(),
        )

    def _update_summary(self) -> None:
        gw = self._int(self.edit_game_w, 0)
        gh = self._int(self.edit_game_h, 0)
        ow = self._int(self.edit_out_w, 0)
        oh = self._int(self.edit_out_h, 0)

        if min(gw, gh, ow, oh) <= 0:
            self.summary_label.setText("Enter a valid resolution.")
        elif not self.chk_gamescope.isChecked():
            self.summary_label.setText(f"{gw} × {gh} without Gamescope (no stretching).")
        else:
            ratio = (ow / oh) / (gw / gh)
            if self.combo_scaler.currentText() != "stretch":
                stretch = "aspect ratio kept"
            elif abs(ratio - 1) < 0.01:
                stretch = "no stretch (same aspect ratio)"
            elif ratio > 1:
                stretch = f"{(ratio - 1) * 100:.1f}% wider"
            else:
                stretch = f"{(1 - ratio) * 100:.1f}% taller"
            saved = (1 - (gw * gh) / (ow * oh)) * 100
            pixels = f", {saved:.0f}% fewer pixels than native" if saved > 0.5 else ""
            self.summary_label.setText(f"{gw} × {gh} shown on {ow} × {oh}: {stretch}{pixels}.")

        if self.chk_gamescope.isChecked():
            self.cmd_preview.setText(" ".join(self._current_args()) + " <proton>")
        else:
            self.cmd_preview.setText("Gamescope disabled")

    def _browse_gus(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Select GameUserSettings.ini", str(Path.home()), "INI Files (*.ini);;All Files (*)"
        )
        if path:
            self.edit_gus.setText(path)

    def _target_runtimes(self) -> list[ProtonRuntime]:
        if self.chk_patch_all.isChecked():
            return list(self.runtimes)
        cur = self.combo_proton.currentData()
        return [cur] if isinstance(cur, ProtonRuntime) else []

    def _read_inputs(self) -> Optional[tuple[int, int, int, int, int]]:
        fields = [
            ("Game width", self.edit_game_w, 640, 7680),
            ("Game height", self.edit_game_h, 480, 4320),
            ("Monitor width", self.edit_out_w, 640, 7680),
            ("Monitor height", self.edit_out_h, 480, 4320),
            ("Refresh rate", self.edit_refresh, 30, 600),
        ]
        values = []
        for name, edit, lo, hi in fields:
            try:
                val = int(edit.text())
            except ValueError:
                val = -1
            if not lo <= val <= hi:
                QMessageBox.warning(self, "Invalid value", f"{name} must be between {lo} and {hi}.")
                edit.setFocus()
                return None
            values.append(val)
        return tuple(values)  # type: ignore[return-value]

    # ---- actions ----------------------------------------------------------

    def _on_apply(self) -> None:
        inputs = self._read_inputs()
        if inputs is None:
            return
        gw, gh, ow, oh, hz = inputs

        if is_fortnite_running():
            res = QMessageBox.warning(
                self,
                "Fortnite is running",
                "Fortnite will overwrite GameUserSettings.ini when it closes.\n\n"
                "Close Fortnite first, or click Ignore to apply anyway.",
                QMessageBox.StandardButton.Cancel | QMessageBox.StandardButton.Ignore,
                QMessageBox.StandardButton.Cancel,
            )
            if res != QMessageBox.StandardButton.Ignore:
                return

        gus_text = self.edit_gus.text().strip()
        if not gus_text:
            QMessageBox.critical(self, "Missing file", "Select GameUserSettings.ini in the Advanced tab.")
            return

        ok, msg = update_gus_resolution(
            Path(gus_text), gw, gh, int(self.combo_fs.currentData()), self.chk_readonly.isChecked()
        )
        self.log(msg)
        if not ok:
            QMessageBox.critical(self, "Error", msg)
            return

        targets = self._target_runtimes()
        if self.chk_gamescope.isChecked():
            if not shutil.which("gamescope"):
                QMessageBox.warning(
                    self,
                    "Gamescope not installed",
                    "GameUserSettings.ini was updated, but gamescope is needed to stretch on Wayland.",
                )
            elif not targets:
                self.log("No Proton versions found to add Gamescope to.")
            else:
                hook = build_gamescope_hook(
                    out_w=ow, out_h=oh, game_w=gw, game_h=gh, refresh_hz=hz,
                    scaler=self.combo_scaler.currentText(),
                    upscale_filter=self.combo_filter.currentText(),
                    force_windows_fullscreen=self.chk_force_win_fs.isChecked(),
                    force_grab_cursor=self.chk_grab_cursor.isChecked(),
                    adaptive_sync=self.chk_vrr.isChecked(),
                )
                for rt in targets:
                    self.log(apply_gamescope_to_runtime(rt, hook)[1])
        else:
            for rt in targets:
                self.log(remove_gamescope_from_runtime(rt)[1])

        self.refresh_environment()
        self.edit_game_w.setText(str(gw))
        self.edit_game_h.setText(str(gh))
        self.edit_refresh.setText(str(hz))
        mode = "stretched with Gamescope" if self.chk_gamescope.isChecked() else "without Gamescope"
        QMessageBox.information(self, "Applied", f"{gw} × {gh} applied ({mode}).\nLaunch Fortnite to try it.")

    def _on_reset(self) -> None:
        if is_fortnite_running():
            QMessageBox.warning(self, "Fortnite is running", "Close Fortnite before resetting.")
            return

        gus_text = self.edit_gus.text().strip()
        if gus_text:
            ok, msg = update_gus_resolution(
                Path(gus_text), self.monitor.width, self.monitor.height, 0, False
            )
            self.log(msg)
        for rt in self.runtimes:
            self.log(remove_gamescope_from_runtime(rt)[1])

        self.chk_gamescope.setChecked(False)
        self.chk_readonly.setChecked(False)
        self.refresh_environment()
        QMessageBox.information(
            self,
            "Reset complete",
            f"Back to native {self.monitor.width} × {self.monitor.height} with Gamescope removed.",
        )

    def _on_apply_nvidia_fix(self) -> None:
        targets = self._target_runtimes()
        if not targets:
            QMessageBox.warning(self, "No Proton found", "No Proton versions detected.")
            return
        for rt in targets:
            self.log(set_nvidia_vkd3d_fix(rt, self.chk_nv_fix.isChecked())[1])
        QMessageBox.information(self, "Saved", "NVIDIA fix saved.")

    def _on_clear_caches(self) -> None:
        for line in clear_shader_caches():
            self.log(line)
        QMessageBox.information(self, "Done", "Shader caches cleared.")

    def _on_launch(self) -> None:
        try:
            subprocess.Popen(
                ["xdg-open", FORTNITE_URI],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            self.log("Launching Fortnite through Epic Games Launcher…")
        except Exception as exc:
            QMessageBox.critical(self, "Launch failed", str(exc))


def pick_ui_font() -> QFont:
    families = set(QFontDatabase.families())
    for name in ("Noto Sans", "Cantarell", "DejaVu Sans"):
        if name in families:
            font = QFont(name, 10)
            break
    else:
        font = QApplication.font()
        font.setPointSize(10)
    font.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    font.setStyleStrategy(QFont.StyleStrategy.PreferAntialias)
    return font


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setFont(pick_ui_font())
    app.setStyleSheet(STYLESHEET)

    window = StretchedWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
