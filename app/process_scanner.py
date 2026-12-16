import os
from pathlib import Path
from typing import Dict, List

import psutil

SYSTEM_IGNORE = {
    "system",
    "system idle process",
    "registry",
    "smss.exe",
    "csrss.exe",
    "wininit.exe",
    "services.exe",
    "lsass.exe",
    "svchost.exe",
    "fontdrvhost.exe",
    "dwm.exe",
    "conhost.exe",
    "sihost.exe",
    "ctfmon.exe",
    "taskhostw.exe",
    "runtimebroker.exe",
    "searchhost.exe",
    "startmenuexperiencehost.exe",
    "shellexperiencehost.exe",
    "textinputhost.exe",
    "sing-box.exe",
    "proxybridgepro.exe",
}

COMMON_APPS = [
    {"name": "chrome.exe", "label": "Google Chrome", "category": "Browser"},
    {"name": "msedge.exe", "label": "Microsoft Edge", "category": "Browser"},
    {"name": "firefox.exe", "label": "Mozilla Firefox", "category": "Browser"},
    {"name": "brave.exe", "label": "Brave Browser", "category": "Browser"},
    {"name": "Telegram.exe", "label": "Telegram Desktop", "category": "Messaging"},
    {"name": "Discord.exe", "label": "Discord", "category": "Messaging"},
    {"name": "WhatsApp.exe", "label": "WhatsApp", "category": "Messaging"},
    {"name": "IDMan.exe", "label": "Internet Download Manager (IDM)", "category": "Download"},
    {"name": "AnyDesk.exe", "label": "AnyDesk", "category": "Remote"},
    {"name": "RustDesk.exe", "label": "RustDesk", "category": "Remote"},
    {"name": "steam.exe", "label": "Steam", "category": "Gaming"},
    {"name": "EpicGamesLauncher.exe", "label": "Epic Games", "category": "Gaming"},
    {"name": "Code.exe", "label": "VS Code", "category": "Dev"},
    {"name": "terminal64.exe", "label": "MetaTrader 5", "category": "Finance"},
    {"name": "Spotify.exe", "label": "Spotify", "category": "Media"},
]


def scan_apps() -> List[Dict[str, object]]:
    found: Dict[str, Dict[str, object]] = {}

    # 1. Running user processes
    for proc in psutil.process_iter(["name", "exe"]):
        try:
            name = proc.info.get("name") or ""
            if not name or not name.lower().endswith(".exe"):
                continue
            low = name.lower()
            if low in SYSTEM_IGNORE:
                continue
            if low not in found:
                found[low] = {
                    "name": name,
                    "label": name.replace(".exe", ""),
                    "path": proc.info.get("exe") or "",
                    "running": True,
                }
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue

    # 2. Merge well-known apps for quick one-click selection
    for app in COMMON_APPS:
        low = app["name"].lower()
        if low in found:
            found[low]["label"] = app["label"]
        else:
            found[low] = {
                "name": app["name"],
                "label": app["label"],
                "path": "",
                "running": False,
            }

    # Sort: running apps first, then alphabetically
    return sorted(
        found.values(),
        key=lambda x: (not bool(x["running"]), str(x["label"]).lower()),
    )
