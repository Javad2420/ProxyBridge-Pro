import os

try:
    import psutil
    HAS_PSUTIL = True
except Exception:
    HAS_PSUTIL = False

IGNORED_PROCESSES = {
    "system", "system idle process", "registry", "smss.exe", "csrss.exe",
    "wininit.exe", "services.exe", "lsass.exe", "svchost.exe", "fontdrvhost.exe",
    "winlogon.exe", "dwm.exe", "conhost.exe", "runtimebroker.exe", "sihost.exe",
    "taskhostw.exe", "ctfmon.exe", "explorer.exe", "searchhost.exe",
    "proxynet.exe", "proxybridgepro.exe", "sing-box.exe"
}

FALLBACK_PROCESSES = [
    "chrome.exe", "msedge.exe", "firefox.exe", "Telegram.exe",
    "IDMan.exe", "terminal64.exe", "Discord.exe", "Code.exe"
]


def list_running_processes() -> list[str]:
    if not HAS_PSUTIL:
        return list(FALLBACK_PROCESSES)

    found = set()
    try:
        for proc in psutil.process_iter(["name"]):
            name = (proc.info.get("name") or "").strip()
            if not name:
                continue
            low = name.lower()
            if os.name == "nt" and not low.endswith(".exe"):
                continue
            if low in IGNORED_PROCESSES:
                continue
            found.add(name)
    except Exception:
        return list(FALLBACK_PROCESSES)

    return sorted(found, key=lambda s: s.lower()) or list(FALLBACK_PROCESSES)
