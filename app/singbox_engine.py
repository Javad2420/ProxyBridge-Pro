import os
import sys
import json
import time
import ctypes
import socket
import threading
import subprocess
from collections import deque
from pathlib import Path
import requests
from app.tunnel_plugins import TunnelPluginManager, PLUGIN_PROCESS_NAMES, PROVIDER_LABELS

try:
    import psutil
    HAS_PSUTIL = True
except Exception:
    HAS_PSUTIL = False

if os.name == "nt":
    try:
        import winreg
    except Exception:
        winreg = None
else:
    winreg = None

APP_NAME = "ProxyNet"
APP_VERSION = "1.3.0"

PERSIAN_COUNTRIES = {
    "DE": "آلمان", "NL": "هلند", "US": "ایالات متحده آمریکا", "GB": "انگلستان",
    "UK": "انگلستان", "FR": "فرانسه", "FI": "فنلاند", "SE": "سوئد", "CH": "سوئیس",
    "AT": "اتریش", "TR": "ترکیه", "AE": "امارات متحده عربی", "CA": "کانادا",
    "SG": "سنگاپور", "JP": "ژاپن", "KR": "کره جنوبی", "AU": "استرالیا",
    "IT": "ایتالیا", "ES": "اسپانیا", "PL": "لهستان", "RO": "رومانی",
    "BG": "بلغارستان", "CZ": "جمهوری چک", "IE": "ایرلند", "NO": "نروژ",
    "DK": "دانمارک", "BE": "بلژیک", "LU": "لوکزامبورگ", "RU": "روسیه",
    "UA": "اوکراین", "KZ": "قزاقستان", "AM": "ارمنستان", "GE": "گرجستان",
    "AZ": "آذربایجان", "IN": "هند", "HK": "هنگ‌کنگ", "TW": "تایوان",
    "MY": "مالزی", "BR": "برزیل", "MX": "مکزیک", "ZA": "آفریقای جنوبی",
    "IR": "ایران", "IQ": "عراق", "BH": "بحرین", "QA": "قطر",
    "SA": "عربستان سعودی", "OM": "عمان", "KW": "کویت", "GR": "یونان",
    "PT": "پرتغال", "HU": "مجارستان", "MD": "مولداوی", "LV": "لتونی",
    "LT": "لیتوانی", "EE": "استونی"
}

ANTI_LOOP_PROCESSES = [
    "ProxyNet.exe",
    "ProxyBridgePro.exe",
    "sing-box.exe",
    "v2ray.exe",
    "xray.exe",
    "clash.exe",
    "nekoray.exe",
    "nekobox.exe"
] + PLUGIN_PROCESS_NAMES

CONFLICTING_VPNS = {
    "windscribe.exe": "Windscribe",
    "windscribeservice.exe": "Windscribe",
    "openvpn.exe": "OpenVPN",
    "wireguard.exe": "WireGuard",
    "warp-svc.exe": "Cloudflare WARP",
    "nordvpn-service.exe": "NordVPN",
    "expressvpnd.exe": "ExpressVPN",
    "protonvpnservice.exe": "ProtonVPN",
    "v2rayn.exe": "v2rayN",
    "hiddify.exe": "Hiddify",
    "nekobox.exe": "NekoBox",
    "clash-verge.exe": "Clash Verge",
}

DEFAULT_CONFIG = {
    "proxy_type": "http",
    "proxy_host": "192.168.1.102",
    "proxy_port": 8080,
    "proxy_user": "",
    "proxy_pass": "",
    "tun_mode": True,
    "bypass_iran": True,
    "ad_block": True,
    "dns_leak_protection": True,
    "kill_switch": False,
    "auto_reconnect": True,
    "traffic_watchdog": True,
    "active_provider": "custom",
    "warp_scan": True,
    "warp_endpoint": "",
    "warp_key": "",
    "masque_mode": "usque",
    "masque_external_port": 40000,
    "masque_extra_args": "",
    "tor_mode": "bundled",
    "tor_protocol": "snowflake",
    "tor_bridges": "",
    "tor_external_port": 9150,
    "psiphon_country": "",
    "psiphon_local_type": "socks",
    "psiphon_local_port": 1080,
    "auto_connect_on_launch": False,
    "start_with_windows": False,
    "minimize_to_tray": True,
    "bypass_apps": [
        "chrome.exe",
        "IDMan.exe"
    ]
}


def get_base_dir() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent.parent


def get_data_dir() -> Path:
    appdata = os.environ.get("APPDATA")
    p = (Path(appdata) / APP_NAME) if appdata else (Path.home() / f".{APP_NAME.lower()}")
    p.mkdir(parents=True, exist_ok=True)
    return p


def is_admin() -> bool:
    if os.name != "nt":
        return True
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def find_free_local_port(preferred: int = 10808) -> int:
    for port in [preferred] + list(range(10809, 10899)):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def format_speed(bps: float) -> str:
    if bps < 1024:
        return f"{int(bps)} B/s"
    if bps < 1024 * 1024:
        return f"{bps / 1024:.1f} KB/s"
    return f"{bps / (1024 * 1024):.2f} MB/s"


def _send_windows_ctrl_c(pid: int) -> bool:
    """ارسال سیگنال خروج تمیز CTRL_C_EVENT به sing-box روی ویندوز تا Wintun بدون خطا بسته شود."""
    if os.name != "nt" or not pid:
        return False
    try:
        kernel32 = ctypes.windll.kernel32
        kernel32.FreeConsole()
        if not kernel32.AttachConsole(int(pid)):
            return False
        try:
            kernel32.SetConsoleCtrlHandler(None, True)
            ok = bool(kernel32.GenerateConsoleCtrlEvent(0, 0))
            time.sleep(0.15)
            return ok
        finally:
            kernel32.FreeConsole()
            kernel32.SetConsoleCtrlHandler(None, False)
    except Exception:
        return False


class ProxyNetEngine:
    def __init__(self, on_state_change=None):
        self.base_dir = get_base_dir()
        self.data_dir = get_data_dir()
        self.config_path = self.data_dir / "settings.json"
        self.runtime_cfg_path = self.data_dir / "singbox_runtime.json"
        self.core_log_path = self.data_dir / "singbox.log"
        self.singbox_bin = self.base_dir / "assets" / "core" / "sing-box.exe"
        self.wintun_dll = self.base_dir / "assets" / "core" / "wintun.dll"
        self.rules_dir = self.base_dir / "assets" / "rules"

        self.on_state_change = on_state_change
        self._lock = threading.RLock()
        self._process = None
        self._log_file_handle = None
        self._active_mixed_port = 10808
        self._active_mode = "TUN"
        self._sys_proxy_applied = False
        self._prev_sys_proxy = None

        self._status = "disconnected"
        self._status_message = "آماده اتصال"
        self._last_diagnosis = ""
        self._log_tail = deque(maxlen=80)
        self._reconnect_attempt = 0
        self._connected_at = 0.0
        self._consecutive_upstream_failures = 0
        self._consecutive_traffic_failures = 0
        self._last_traffic_probe_ts = 0.0
        self._reconnecting_reason = ""
        self._manual_disconnect = True
        self._stop_threads = threading.Event()
        self._cancel_reconnect = threading.Event()

        self.speed_info = {"down_bps": 0, "up_bps": 0, "down_text": "0 B/s", "up_text": "0 B/s"}
        self._last_net_sample = None

        self.geo_info = {
            "ip": "---", "country_code": "", "country_name_fa": "نامشخص",
            "country_name_en": "", "city": "", "ping_ms": 0, "detecting": False
        }

        self._active_upstream = None
        self.plugins = TunnelPluginManager(self.base_dir, self.data_dir, log_callback=self._append_log)
        self.settings = self._load_settings()
        self._monitor_thread = threading.Thread(target=self._connection_watchdog_loop, daemon=True)
        self._monitor_thread.start()

    def _append_log(self, line: str):
        entry = f"[{time.strftime('%H:%M:%S')}] {line}"
        with self._lock:
            self._log_tail.append(entry)

    def get_diagnostic_logs(self) -> str:
        disk_tail = ""
        if self.core_log_path.exists():
            try:
                lines = self.core_log_path.read_text(encoding="utf-8", errors="ignore").splitlines()
                disk_tail = "\n".join(lines[-50:])
            except Exception:
                pass
        with self._lock:
            mem_tail = "\n".join(self._log_tail)
        parts = []
        if mem_tail:
            parts.append("=== گزارش داخلی ProxyNet ===\n" + mem_tail)
        if disk_tail:
            parts.append("=== گزارش هسته sing-box ===\n" + disk_tail)
        ptail = self.plugins.get_logs(max_lines=45)
        if ptail:
            parts.append("=== گزارش سرویس داخلی (Plugin) ===\n" + ptail)
        return "\n\n".join(parts) if parts else "هنوز گزارشی ثبت نشده است."

    def _load_settings(self) -> dict:
        cfg = dict(DEFAULT_CONFIG)
        if self.config_path.exists():
            try:
                saved = json.loads(self.config_path.read_text(encoding="utf-8"))
                if isinstance(saved, dict):
                    cfg.update(saved)
            except Exception:
                pass
        cfg["start_with_windows"] = self.is_windows_startup_enabled()
        return cfg

    def save_settings(self, new_settings: dict) -> dict:
        with self._lock:
            old_startup = self.settings.get("start_with_windows", False)
            old_ks = self.settings.get("kill_switch", False)
            self.settings.update(new_settings)
            for pk, dv in (("proxy_port", 8080), ("masque_external_port", 40000), ("tor_external_port", 9150), ("psiphon_local_port", 1080)):
                try:
                    self.settings[pk] = int(self.settings.get(pk, dv))
                except Exception:
                    self.settings[pk] = dv

            if "start_with_windows" in new_settings and new_settings["start_with_windows"] != old_startup:
                ok, _ = self.set_windows_startup(bool(new_settings["start_with_windows"]))
                if not ok:
                    self.settings["start_with_windows"] = self.is_windows_startup_enabled()

            if "kill_switch" in new_settings and new_settings["kill_switch"] != old_ks:
                if self._status in ("connected", "reconnecting"):
                    self._apply_kill_switch(bool(new_settings["kill_switch"]))
                elif not new_settings["kill_switch"]:
                    self._apply_kill_switch(False)

            try:
                self.config_path.write_text(json.dumps(self.settings, ensure_ascii=False, indent=2), encoding="utf-8")
            except Exception:
                pass
        self._notify()
        return dict(self.settings)

    def _notify(self):
        if callable(self.on_state_change):
            try:
                self.on_state_change(self.get_full_state())
            except Exception:
                pass

    def get_full_state(self) -> dict:
        with self._lock:
            return {
                "app_name": APP_NAME,
                "version": APP_VERSION,
                "status": self._status,
                "status_message": self._status_message,
                "last_diagnosis": self._last_diagnosis,
                "active_mode": self._active_mode,
                "active_provider": self.settings.get("active_provider", "custom"),
                "active_provider_label": PROVIDER_LABELS.get(self.settings.get("active_provider", "custom"), "پروکسی دستی"),
                "plugins": self.plugins.get_status(),
                "is_admin": is_admin(),
                "reconnect_attempt": self._reconnect_attempt,
                "settings": dict(self.settings),
                "geo": dict(self.geo_info),
                "speed": dict(self.speed_info)
            }

    # ---------------- اجرای خودکار با ویندوز (Task Scheduler) ----------------
    def _get_executable_command(self) -> str:
        if getattr(sys, "frozen", False):
            return f'"{sys.executable}" --minimized'
        main_script = str(Path(__file__).resolve().parent / "main.py")
        return f'"{sys.executable}" "{main_script}" --minimized'

    def is_windows_startup_enabled(self) -> bool:
        if os.name != "nt":
            return bool(getattr(self, "settings", {}).get("start_with_windows", False))
        try:
            res = subprocess.run(
                ["schtasks", "/Query", "/TN", "ProxyNet_AutoStart"],
                capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW
            )
            return res.returncode == 0
        except Exception:
            return False

    def set_windows_startup(self, enable: bool):
        if os.name != "nt":
            return True, "OK"
        task_name = "ProxyNet_AutoStart"
        try:
            if enable:
                res = subprocess.run(
                    ["schtasks", "/Create", "/TN", task_name, "/TR", self._get_executable_command(),
                     "/SC", "ONLOGON", "/RL", "HIGHEST", "/F"],
                    capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW
                )
                return (res.returncode == 0), (res.stderr or res.stdout or "OK")
            subprocess.run(
                ["schtasks", "/Delete", "/TN", task_name, "/F"],
                capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW
            )
            return True, "OK"
        except Exception as e:
            return False, str(e)

    # ---------------- فایروال ویندوز (رفع باگ پروفایل Public) ----------------
    def _ensure_firewall_allow_rule(self):
        if os.name != "nt" or not is_admin() or not self.singbox_bin.exists():
            return
        sb = str(self.singbox_bin.resolve())
        rule_name = "ProxyNet sing-box Inbound"
        legacy_rule = f"sing-tun ({sb})"
        try:
            for r in (legacy_rule, rule_name):
                subprocess.run(
                    [os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "netsh.exe"),
                     "advfirewall", "firewall", "delete", "rule", f"name={r}"],
                    capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW, timeout=5
                )
            res = subprocess.run(
                [os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "netsh.exe"),
                 "advfirewall", "firewall", "add", "rule",
                 f"name={rule_name}", "dir=in", "action=allow",
                 f"program={sb}", "protocol=any", "profile=any", "enable=yes"],
                capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW, timeout=5
            )
            if res.returncode == 0:
                self._append_log("قانون فایروال ویندوز (profile=any) برای sing-box.exe با موفقیت تنظیم شد.")
            else:
                self._append_log(f"هشدار تنظیم فایروال: {(res.stderr or res.stdout or '').strip()[:120]}")
        except Exception as e:
            self._append_log(f"خطا در تنظیم فایروال: {e}")

    def _has_firewall_allow_rule(self) -> bool:
        if os.name != "nt":
            return True
        try:
            res = subprocess.run(
                ["netsh", "advfirewall", "firewall", "show", "rule", "name=ProxyNet sing-box Inbound"],
                capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW, timeout=5
            )
            if res.returncode != 0:
                return False
            out = (res.stdout or "").lower()
            return ("public" in out) or ("domain,private,public" in out)
        except Exception:
            return False

    def detect_conflicting_vpns(self) -> list[str]:
        if not HAS_PSUTIL:
            return []
        found = set()
        try:
            for proc in psutil.process_iter(["name"]):
                nm = (proc.info.get("name") or "").lower()
                if nm in CONFLICTING_VPNS:
                    found.add(CONFLICTING_VPNS[nm])
        except Exception:
            pass
        return sorted(found)

    # ---------------- Kill Switch و System Proxy Fallback ----------------
    def _apply_kill_switch(self, enable: bool):
        if os.name != "nt":
            return
        rules = [
            "ProxyNet_KillSwitch_BlockAll",
            "ProxyNet_KillSwitch_AllowProxy",
            "ProxyNet_KillSwitch_AllowCore",
            "ProxyNet_KillSwitch_AllowLoopback",
        ] + [f"ProxyNet_KillSwitch_AllowPlugin_{i}" for i in range(6)]
        try:
            for r in rules:
                subprocess.run(
                    ["netsh", "advfirewall", "firewall", "delete", "rule", f"name={r}"],
                    capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW
                )
            if enable:
                host = self.settings.get("proxy_host", "192.168.1.102")
                port = int(self.settings.get("proxy_port", 8080))
                subprocess.run(
                    ["netsh", "advfirewall", "firewall", "add", "rule",
                     f"name={rules[1]}", "dir=out", "action=allow", "protocol=TCP",
                     f"remoteip={host}", f"remoteport={port}"],
                    capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW
                )
                if self.singbox_bin.exists():
                    subprocess.run(
                        ["netsh", "advfirewall", "firewall", "add", "rule",
                         f"name={rules[2]}", "dir=out", "action=allow", f"program={self.singbox_bin}"],
                        capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW
                    )
                subprocess.run(
                    ["netsh", "advfirewall", "firewall", "add", "rule",
                     f"name={rules[3]}", "dir=out", "action=allow", "remoteip=127.0.0.1", "profile=any"],
                    capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW
                )
                for idx, pexe in enumerate(self.plugins.get_allowed_executables()[:6]):
                    subprocess.run(
                        ["netsh", "advfirewall", "firewall", "add", "rule",
                         f"name=ProxyNet_KillSwitch_AllowPlugin_{idx}", "dir=out", "action=allow",
                         f"program={pexe}", "profile=any"],
                        capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW
                    )
                subprocess.run(
                    ["netsh", "advfirewall", "firewall", "add", "rule",
                     f"name={rules[0]}", "dir=out", "action=block", "remoteip=any", "profile=any"],
                    capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW
                )
        except Exception:
            pass

    def _set_windows_system_proxy(self, enable: bool, port: int = 10808):
        if os.name != "nt" or winreg is None:
            return
        subkey = r"Software\Microsoft\Windows\CurrentVersion\Internet Settings"
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, subkey, 0, winreg.KEY_READ | winreg.KEY_WRITE) as key:
                if enable:
                    if not self._sys_proxy_applied:
                        try:
                            old_en, _ = winreg.QueryValueEx(key, "ProxyEnable")
                        except Exception:
                            old_en = 0
                        try:
                            old_srv, _ = winreg.QueryValueEx(key, "ProxyServer")
                        except Exception:
                            old_srv = ""
                        self._prev_sys_proxy = (old_en, old_srv)
                    winreg.SetValueEx(key, "ProxyEnable", 0, winreg.REG_DWORD, 1)
                    winreg.SetValueEx(key, "ProxyServer", 0, winreg.REG_SZ, f"127.0.0.1:{port}")
                    winreg.SetValueEx(key, "ProxyOverride", 0, winreg.REG_SZ, "localhost;127.*;10.*;192.168.*;*.ir;<local>")
                    self._sys_proxy_applied = True
                elif self._sys_proxy_applied:
                    old_en, old_srv = self._prev_sys_proxy or (0, "")
                    winreg.SetValueEx(key, "ProxyEnable", 0, winreg.REG_DWORD, int(old_en))
                    winreg.SetValueEx(key, "ProxyServer", 0, winreg.REG_SZ, str(old_srv))
                    self._sys_proxy_applied = False
            try:
                internet_set_option = ctypes.windll.Wininet.InternetSetOptionW
                internet_set_option(0, 39, 0, 0)
                internet_set_option(0, 37, 0, 0)
            except Exception:
                pass
        except Exception:
            pass

    # ---------------- پاکسازی و عیب‌یابی هوشمند ----------------
    def _cleanup_orphan_singbox(self):
        if os.name != "nt" or not HAS_PSUTIL:
            return
        my_bin = str(self.singbox_bin).lower()
        found_any = False
        for proc in psutil.process_iter(["pid", "name", "exe"]):
            try:
                name = (proc.info.get("name") or "").lower()
                exe = (proc.info.get("exe") or "").lower()
                if name == "sing-box.exe" and (not exe or my_bin in exe or "proxynet" in exe):
                    found_any = True
                    _send_windows_ctrl_c(proc.info["pid"])
                    try:
                        proc.wait(timeout=3)
                    except Exception:
                        proc.terminate()
                        try:
                            proc.wait(timeout=2)
                        except Exception:
                            proc.kill()
            except Exception:
                continue
        if found_any:
            time.sleep(0.7)

    def _read_recent_core_error(self) -> str:
        if not self.core_log_path.exists():
            return ""
        try:
            lines = [ln.strip() for ln in self.core_log_path.read_text(encoding="utf-8", errors="ignore").splitlines() if ln.strip()]
            for ln in reversed(lines[-30:]):
                low = ln.lower()
                if "fatal" in low or "error" in low or "failed" in low:
                    return ln
            return lines[-1] if lines else ""
        except Exception:
            return ""

    def _diagnose_error_fa(self, raw_error: str) -> str:
        low = (raw_error or "").lower()
        if not self.singbox_bin.exists():
            return "فایل هسته sing-box.exe پیدا نشد (احتمالاً Windows Defender آن را قرنطینه کرده است؛ پوشه برنامه را در استثنای آنتی‌ویروس قرار دهید)."
        if "access is denied" in low or "permission" in low or "privilege" in low or not is_admin():
            return "دسترسی ادمین ویندوز (UAC) تایید نشده است؛ برای حالت TUN برنامه را با Run as Administrator اجرا کنید."
        if "take too much time" in low or "open tun" in low or "wintun" in low or "configure tun" in low or "create tun" in low or "cannot create a file" in low:
            return "تداخل در کارت شبکه مجازی WinTUN (احتمالاً VPN دیگری باز است یا درایور قبلی آزاد نشده بود). برنامه خودکار روی حالت پایدار بعدی تلاش می‌کند."
        if "address already in use" in low or "only one usage" in low or "bind:" in low:
            return "تداخل پورت محلی با برنامه دیگر (برنامه به‌صورت خودکار پورت آزاد دیگری انتخاب می‌کند)."
        if "rule-set" in low or "rule_set" in low or "unsupported" in low or "decode" in low:
            return "ناسازگاری در فایل‌های لیست ایران/تبلیغات (برنامه خودکار بدون لیست خراب اجرا می‌شود)."
        if "timeout" in low or "refused" in low or "unreachable" in low:
            return "پروکسی مبدأ پاسخ نداد؛ مطمئن شوید روی دستگاه پروکسی گزینه Allow LAN فعال است."
        if raw_error:
            return f"علت فنی هسته: {raw_error[:180]}"
        return "هسته sing-box بدون پیام متوقف شد (بررسی آنتی‌ویروس یا دسترسی ادمین پیشنهاد می‌شود)."

    def run_self_diagnostics(self) -> dict:
        checks = [
            ("فایل هسته sing-box.exe", self.singbox_bin.exists(), "موجود است" if self.singbox_bin.exists() else "حذف یا قرنطینه شده"),
            ("درایور WinTUN (wintun.dll)", self.wintun_dll.exists(), "موجود است" if self.wintun_dll.exists() else "حذف یا قرنطینه شده"),
        ]
        adm = is_admin()
        checks.append(("دسترسی ادمین ویندوز (UAC)", adm, "فعال" if adm else "غیرفعال (حالت جایگزین System Proxy استفاده می‌شود)"))

        if adm and self.singbox_bin.exists() and not self._has_firewall_allow_rule():
            self._ensure_firewall_allow_rule()
        fw_ok = self._has_firewall_allow_rule()
        checks.append(("قانون فایروال ویندوز (Public/Private)", fw_ok, "مجاز در همه پروفایل‌ها" if fw_ok else "نیاز به اجرای با دسترسی ادمین"))

        vpns = self.detect_conflicting_vpns()
        checks.append(("تداخل VPN فعال دیگر", len(vpns) == 0, "موردی یافت نشد" if not vpns else f"هشدار: {', '.join(vpns)} در حال اجراست (حتماً خاموش کنید)"))

        pst = self.plugins.get_status()
        installed = []
        if pst["warp_plus_ready"]:
            installed.append("WARP-Plus (WARP/Gool/Psiphon)")
        if pst["usque_ready"]:
            installed.append("Usque (MASQUE)")
        if pst["tor_ready"]:
            installed.append("Tor")
        checks.append(("هسته‌های داخلی نصب‌شده", len(installed) > 0, ", ".join(installed) if installed else "هنوز نصب نشده (از تب سرویس‌های داخلی بررسی کنید)"))
        ok_up, ms = self.check_upstream_reachable(timeout=3.0)
        host = self.settings.get("proxy_host", "192.168.1.102")
        port = self.settings.get("proxy_port", 8080)
        checks.append((f"دسترسی به پروکسی ({host}:{port})", ok_up, f"پاسخ‌گو ({ms} ms)" if ok_up else "پاسخ نمی‌دهد (Allow LAN یا آی‌پی را چک کنید)"))

        if self._status == "disconnected":
            self._cleanup_orphan_singbox()
        port_free = find_free_local_port(10808)
        checks.append(("پورت محلی آزاد", True, f"پورت {port_free} آماده است"))

        summary_lines = [f"{'✔' if ok else '✖'} {name}: {detail}" for name, ok, detail in checks]
        return {
            "ok": all(ok for _, ok, _ in checks[:2]) and ok_up,
            "summary": "\n".join(summary_lines),
            "logs": self.get_diagnostic_logs()
        }

    # ---------------- ساخت کانفیگ مقاوم sing-box v1.10.7 ----------------
    def build_singbox_config(self, use_tun=True, tun_stack="gvisor", mixed_port=10808, use_rule_sets=True, tun_name="ProxyNetTUN", upstream_override=None, block_udp=None) -> dict:
        if isinstance(upstream_override, dict):
            ptype = str(upstream_override.get("type", "socks")).lower()
            host = str(upstream_override.get("host", "127.0.0.1")).strip()
            port = int(upstream_override.get("port", 10820))
            user = str(upstream_override.get("user", "")).strip()
            pwd = str(upstream_override.get("password", "")).strip()
        else:
            ptype = self.settings.get("proxy_type", "http").lower()
            host = self.settings.get("proxy_host", "192.168.1.102").strip()
            port = int(self.settings.get("proxy_port", 8080))
            user = self.settings.get("proxy_user", "").strip()
            pwd = self.settings.get("proxy_pass", "").strip()

        outbound_proxy = {
            "type": "socks" if ptype in ("socks", "socks5") else "http",
            "tag": "proxy",
            "server": host,
            "server_port": port
        }
        if user:
            outbound_proxy["username"] = user
            outbound_proxy["password"] = pwd

        inbounds = [
            {
                "type": "mixed",
                "tag": "mixed-in",
                "listen": "127.0.0.1",
                "listen_port": int(mixed_port),
                "sniff": True
            }
        ]
        if use_tun and self.settings.get("tun_mode", True):
            inbounds.insert(0, {
                "type": "tun",
                "tag": "tun-in",
                "interface_name": tun_name,
                "address": ["172.19.0.1/30"],
                "mtu": 1400,
                "auto_route": True,
                "strict_route": False,
                "stack": tun_stack,
                "sniff": True
            })

        rules = [
            {"protocol": "dns", "outbound": "dns-out"},
            {"ip_is_private": True, "outbound": "direct"}
        ]
        should_block_udp = (outbound_proxy["type"] == "http") if block_udp is None else bool(block_udp)
        if should_block_udp:
            rules.append({"network": "udp", "outbound": "block"})

        bypass_list = list(set(ANTI_LOOP_PROCESSES + list(self.settings.get("bypass_apps", []))))
        rules.append({"process_name": bypass_list, "outbound": "direct"})

        rule_sets = []
        ads_srs = self.rules_dir / "geosite-ads.srs"
        geoip_ir_srs = self.rules_dir / "geoip-ir.srs"
        geosite_ir_srs = self.rules_dir / "geosite-ir.srs"

        if use_rule_sets and self.settings.get("ad_block", True) and ads_srs.exists():
            rule_sets.append({"tag": "geosite-ads", "type": "local", "format": "binary", "path": str(ads_srs)})
            rules.append({"rule_set": "geosite-ads", "outbound": "block"})

        if self.settings.get("bypass_iran", True):
            rules.append({"domain_suffix": [".ir"], "outbound": "direct"})
            if use_rule_sets and geosite_ir_srs.exists():
                rule_sets.append({"tag": "geosite-ir", "type": "local", "format": "binary", "path": str(geosite_ir_srs)})
                rules.append({"rule_set": "geosite-ir", "outbound": "direct"})
            if use_rule_sets and geoip_ir_srs.exists():
                rule_sets.append({"tag": "geoip-ir", "type": "local", "format": "binary", "path": str(geoip_ir_srs)})
                rules.append({"rule_set": "geoip-ir", "outbound": "direct"})

        route_cfg = {"auto_detect_interface": True, "final": "proxy", "rules": rules}
        if rule_sets:
            route_cfg["rule_set"] = rule_sets

        dns_cfg = {
            "servers": [
                {"tag": "proxy-dns", "address": "https://1.1.1.1/dns-query", "detour": "proxy"},
                {"tag": "local-dns", "address": "223.5.5.5", "detour": "direct"}
            ],
            "rules": [
                {"outbound": "any", "server": "local-dns"},
                {"domain_suffix": [".ir"], "server": "local-dns"}
            ],
            "final": "proxy-dns",
            "strategy": "ipv4_only"
        }

        return {
            "log": {"level": "info", "timestamp": True},
            "dns": dns_cfg,
            "inbounds": inbounds,
            "outbounds": [
                outbound_proxy,
                {"type": "direct", "tag": "direct"},
                {"type": "block", "tag": "block"},
                {"type": "dns", "tag": "dns-out"}
            ],
            "route": route_cfg
        }

    def _validate_config_with_core(self, cfg_path: Path):
        creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        try:
            res = subprocess.run(
                [str(self.singbox_bin), "check", "-c", str(cfg_path)],
                cwd=str(self.singbox_bin.parent),
                capture_output=True, text=True, timeout=6, creationflags=creationflags
            )
            return (res.returncode == 0), (res.stderr or res.stdout or "").strip()
        except Exception as e:
            return False, str(e)

    # ---------------- تشخیص سریع کشور، پرچم و IP ----------------
    def check_upstream_reachable(self, timeout=3.0, host=None, port=None):
        if host is None or port is None:
            up = self._active_upstream if (self._status in ("connected", "connecting") and self._active_upstream) else None
            if up:
                host = up["host"]
                port = up["port"]
            else:
                host = self.settings.get("proxy_host", "192.168.1.102").strip()
                port = int(self.settings.get("proxy_port", 8080))
        port = int(port)
        t0 = time.perf_counter()
        try:
            with socket.create_connection((host, port), timeout=timeout):
                return True, max(1, int((time.perf_counter() - t0) * 1000))
        except Exception:
            return False, 0

    def check_end_to_end_traffic(self, timeout=4.5):
        """بررسی واقعی عبور ترافیک از داخل پروکسی (برای تشخیص زمانی که پورت باز است اما اینترنت قطع شده)."""
        with self._lock:
            port = self._active_mixed_port
        proxies = {
            "http": f"socks5h://127.0.0.1:{port}",
            "https": f"socks5h://127.0.0.1:{port}",
        }
        probes = [
            "http://cp.cloudflare.com/generate_204",
            "http://connectivitycheck.gstatic.com/generate_204",
            "http://www.msftconnecttest.com/connecttest.txt",
        ]
        for url in probes:
            if self._manual_disconnect or self._stop_threads.is_set():
                return True, 0
            try:
                t0 = time.perf_counter()
                r = requests.get(url, proxies=proxies, timeout=timeout, allow_redirects=False)
                ms = max(1, int((time.perf_counter() - t0) * 1000))
                if r.status_code in (200, 204):
                    return True, ms
            except Exception:
                continue
        return False, 0

    def detect_exit_geoip(self) -> dict:
        with self._lock:
            self.geo_info["detecting"] = True
            port = self._active_mixed_port
        self._notify()

        proxies = {"http": f"socks5h://127.0.0.1:{port}", "https": f"socks5h://127.0.0.1:{port}"}
        endpoints = [
            ("http://ip-api.com/json/?fields=status,country,countryCode,city,query", "ip-api"),
            ("https://ipwho.is/", "ipwho"),
            ("https://ipapi.co/json/", "ipapi")
        ]

        detected = None
        for url, kind in endpoints:
            try:
                t0 = time.perf_counter()
                geo_timeout = 9.5 if self.settings.get("active_provider") == "tor" else 5.5
                r = requests.get(url, proxies=proxies, timeout=geo_timeout)
                ms = max(1, int((time.perf_counter() - t0) * 1000))
                if r.status_code == 200:
                    data = r.json()
                    if kind == "ip-api" and data.get("status") == "success":
                        cc = str(data.get("countryCode", "")).upper()
                        detected = {
                            "ip": data.get("query", "---"), "country_code": cc,
                            "country_name_fa": PERSIAN_COUNTRIES.get(cc, data.get("country", "نامشخص")),
                            "country_name_en": data.get("country", ""), "city": data.get("city", ""),
                            "ping_ms": ms, "detecting": False
                        }
                        break
                    elif kind == "ipwho" and data.get("success"):
                        cc = str(data.get("country_code", "")).upper()
                        detected = {
                            "ip": data.get("ip", "---"), "country_code": cc,
                            "country_name_fa": PERSIAN_COUNTRIES.get(cc, data.get("country", "نامشخص")),
                            "country_name_en": data.get("country", ""), "city": data.get("city", ""),
                            "ping_ms": ms, "detecting": False
                        }
                        break
                    elif kind == "ipapi" and data.get("ip"):
                        cc = str(data.get("country_code", "")).upper()
                        detected = {
                            "ip": data.get("ip", "---"), "country_code": cc,
                            "country_name_fa": PERSIAN_COUNTRIES.get(cc, data.get("country_name", "نامشخص")),
                            "country_name_en": data.get("country_name", ""), "city": data.get("city", ""),
                            "ping_ms": ms, "detecting": False
                        }
                        break
            except Exception:
                continue

        with self._lock:
            if detected:
                self.geo_info = detected
            else:
                self.geo_info["detecting"] = False
        self._notify()
        return dict(self.geo_info)

    # ---------------- خروج تمیز، انتظار واقعی آماده شدن TUN و Fallback ----------------
    def _terminate_core_process(self):
        proc = self._process
        if proc is not None:
            if proc.poll() is None:
                if os.name == "nt":
                    _send_windows_ctrl_c(proc.pid)
                else:
                    try:
                        proc.terminate()
                    except Exception:
                        pass
                try:
                    proc.wait(timeout=4.0)
                except Exception:
                    try:
                        proc.terminate()
                        proc.wait(timeout=2.0)
                    except Exception:
                        try:
                            proc.kill()
                        except Exception:
                            pass
            self._process = None
        if self._log_file_handle is not None:
            try:
                self._log_file_handle.close()
            except Exception:
                pass
            self._log_file_handle = None

    def _spawn_singbox(self, cfg: dict, use_tun: bool = True, tun_name: str = "ProxyNetTUN"):
        self.runtime_cfg_path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        ok_cfg, cfg_err = self._validate_config_with_core(self.runtime_cfg_path)
        if not ok_cfg:
            self._append_log(f"Config check failed: {cfg_err}")
            return False, cfg_err

        self._terminate_core_process()
        try:
            self._log_file_handle = open(self.core_log_path, "w", encoding="utf-8", errors="ignore")
        except Exception:
            self._log_file_handle = subprocess.DEVNULL

        popen_kwargs = {
            "cwd": str(self.singbox_bin.parent),
            "stdout": self._log_file_handle,
            "stderr": subprocess.STDOUT,
        }
        if os.name == "nt":
            # کنسول مخفی برای امکان ارسال CTRL_C_EVENT جهت بستن تمیز Wintun بدون نمایش پنجره سیاه
            si = subprocess.STARTUPINFO()
            si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            si.wShowWindow = subprocess.SW_HIDE
            popen_kwargs["startupinfo"] = si
            popen_kwargs["creationflags"] = subprocess.CREATE_NEW_CONSOLE

        self._process = subprocess.Popen(
            [str(self.singbox_bin), "run", "-c", str(self.runtime_cfg_path)],
            **popen_kwargs
        )

        # انتظار واقعی تا ۱۲ ثانیه برای بالا آمدن کامل هسته و کارت شبکه TUN
        tun_started = not use_tun
        core_started = False
        slow_warned = False
        deadline = time.monotonic() + 12.0

        while time.monotonic() < deadline:
            if self._manual_disconnect or self._cancel_reconnect.is_set():
                self._terminate_core_process()
                return False, "cancelled"
            if self._process.poll() is not None:
                self._terminate_core_process()
                err = self._read_recent_core_error()
                self._append_log(f"sing-box exited early: {err}")
                return False, err

            if self.core_log_path.exists():
                try:
                    content = self.core_log_path.read_text(encoding="utf-8", errors="ignore")
                    low = content.lower()
                    if (not slow_warned) and ("take too much time" in low):
                        slow_warned = True
                        self._append_log("هشدار: باز شدن کارت شبکه Wintun کمی کند است؛ در حال انتظار...")
                    if use_tun and (("started at " in low) or (tun_name.lower() in low and "inbound/tun" in low)):
                        tun_started = True
                    if "sing-box started" in low:
                        core_started = True
                    if core_started and tun_started:
                        return True, ""
                except Exception:
                    pass
            time.sleep(0.25)

        err = self._read_recent_core_error() or "open tun interface take too much time (timeout 12s)"
        self._append_log(f"sing-box readiness timeout: {err}")
        self._terminate_core_process()
        return False, err

    def _start_core_once(self):
        provider = str(self.settings.get("active_provider", "custom") or "custom").strip().lower()
        provider_label = PROVIDER_LABELS.get(provider, "پروکسی دستی")

        if not self.singbox_bin.exists():
            diag = self._diagnose_error_fa("")
            self._append_log(diag)
            return False, "فایل هسته sing-box.exe یافت نشد", diag

        self.plugins.stop()
        upstream_override = None
        ping_ms = 0
        block_udp = None

        if provider == "custom":
            host = self.settings.get("proxy_host", "192.168.1.102").strip()
            port = int(self.settings.get("proxy_port", 8080))
            reachable, ping_ms = self.check_upstream_reachable(timeout=3.5, host=host, port=port)
            if not reachable:
                msg = f"سرور پروکسی ({host}:{port}) در دسترس نیست"
                self._append_log(msg)
                return False, msg, self._diagnose_error_fa("refused")
            self._active_upstream = {
                "type": self.settings.get("proxy_type", "http").lower(),
                "host": host, "port": port, "provider": "custom"
            }
        else:
            with self._lock:
                self._status_message = f"در حال راه‌اندازی {provider_label}..."
            self._notify()
            ok_p, ptype, phost, pport, pmsg = self.plugins.start(
                provider, dict(self.settings), find_free_local_port, cancel_event=self._cancel_reconnect
            )
            if not ok_p:
                self._append_log(pmsg)
                return False, f"خطا در {provider_label}", pmsg
            upstream_override = {"type": ptype, "host": phost, "port": pport}
            self._active_upstream = {"type": ptype, "host": phost, "port": pport, "provider": provider}
            block_udp = provider in ("tor", "psiphon_cfon", "psiphon_local") or (ptype == "http")
            if self.settings.get("kill_switch", False):
                self._apply_kill_switch(True)

        vpns = self.detect_conflicting_vpns()
        vpn_warn = ""
        if vpns:
            vpn_warn = f"توجه: {', '.join(vpns)} روی سیستم فعال است و ممکن است با مسیر TUN تداخل ایجاد کند."
            self._append_log(vpn_warn)

        self._cleanup_orphan_singbox()
        self._ensure_firewall_allow_rule()

        mixed_port = find_free_local_port(10808)
        self._active_mixed_port = mixed_port
        want_tun = bool(self.settings.get("tun_mode", True)) and is_admin() and self.wintun_dll.exists()

        strategies = []
        if want_tun:
            strategies.append(("TUN (gvisor)", True, "gvisor", True, "ProxyNetTUN"))
            strategies.append(("TUN (mixed)", True, "mixed", True, "ProxyNetTUN2"))
            strategies.append(("TUN (حالت ایمن)", True, "gvisor", False, "ProxyNetTUN3"))
        strategies.append(("System Proxy (جایگزین خودکار)", False, "gvisor", True, "ProxyNetTUN"))
        strategies.append(("System Proxy (حالت ایمن)", False, "gvisor", False, "ProxyNetTUN"))

        last_raw_err = ""
        for label, use_tun, stack, use_rs, tun_name in strategies:
            if self._manual_disconnect or self._cancel_reconnect.is_set():
                self.plugins.stop()
                return False, "لغو شد", ""
            self._append_log(f"تلاش راه‌اندازی هسته ({provider_label}) با حالت: {label} (پورت {mixed_port})")
            cfg = self.build_singbox_config(
                use_tun=use_tun, tun_stack=stack, mixed_port=mixed_port,
                use_rule_sets=use_rs, tun_name=tun_name,
                upstream_override=upstream_override, block_udp=block_udp
            )
            ok, raw_err = self._spawn_singbox(cfg, use_tun=use_tun, tun_name=tun_name)
            if ok:
                with self._lock:
                    self._active_mode = label
                    self.geo_info["ping_ms"] = ping_ms
                    self._last_diagnosis = vpn_warn if (use_tun and vpn_warn) else ""
                if not use_tun:
                    self._set_windows_system_proxy(True, port=mixed_port)
                else:
                    self._set_windows_system_proxy(False)
                self._append_log(f"هسته با موفقیت در حالت {provider_label} / {label} آماده و پایدار شد.")
                return True, f"متصل — {provider_label} ({label})", ""
            last_raw_err = raw_err
            time.sleep(0.7)

        self.plugins.stop()
        diag = self._diagnose_error_fa(last_raw_err)
        if vpn_warn:
            diag = f"{diag} | {vpn_warn}"
        return False, "خطا در اجرای هسته sing-box", diag

    def connect_provider(self, provider: str, extra_settings: dict | None = None) -> dict:
        updates = dict(extra_settings or {})
        updates["active_provider"] = str(provider or "custom").strip().lower()
        self.save_settings(updates)
        if self._status in ("connected", "connecting", "reconnecting"):
            self.disconnect()
        return self.connect()

    def connect(self) -> dict:
        with self._lock:
            self._manual_disconnect = False
            self._cancel_reconnect.clear()
            self._reconnect_attempt = 0
            self._status = "connecting"
            self._status_message = "در حال تنظیم فایروال و انتظار برای آماده شدن TUN..."
            self._last_diagnosis = ""
            if self.settings.get("kill_switch", False):
                self._apply_kill_switch(True)
        self._notify()

        ok, msg, diag = self._start_core_once()
        if ok:
            with self._lock:
                self._status = "connected"
                self._status_message = msg
                self._reconnect_attempt = 0
                self._connected_at = time.monotonic()
                self._consecutive_upstream_failures = 0
                self._consecutive_traffic_failures = 0
                self._last_traffic_probe_ts = self._connected_at
                self._reconnecting_reason = ""
            self._notify()
            threading.Thread(target=self.detect_exit_geoip, daemon=True).start()
        else:
            if self.settings.get("auto_reconnect", True) and not self._manual_disconnect:
                with self._lock:
                    self._status = "reconnecting"
                    self._reconnect_attempt = 1
                    self._last_diagnosis = diag
                    self._status_message = f"{msg} — تلاش مجدد نامحدود (تلاش ۱)..."
                self._notify()
            else:
                with self._lock:
                    self._status = "error"
                    self._last_diagnosis = diag
                    self._status_message = msg
                    if not self.settings.get("kill_switch", False):
                        self._apply_kill_switch(False)
                self._notify()
        return self.get_full_state()

    def disconnect(self) -> dict:
        with self._lock:
            self._manual_disconnect = True
            self._cancel_reconnect.set()
            self._reconnect_attempt = 0
            self._terminate_core_process()
            self.plugins.stop()
            self._active_upstream = None
            self._set_windows_system_proxy(False)
            self._apply_kill_switch(False)
            self._status = "disconnected"
            self._status_message = "اتصال قطع شد"
            self._last_diagnosis = ""
            self._connected_at = 0.0
            self._consecutive_upstream_failures = 0
            self._consecutive_traffic_failures = 0
            self._reconnecting_reason = ""
            self.speed_info = {"down_bps": 0, "up_bps": 0, "down_text": "0 B/s", "up_text": "0 B/s"}
            self._last_net_sample = None
            self.geo_info = {
                "ip": "---", "country_code": "", "country_name_fa": "نامشخص",
                "country_name_en": "", "city": "", "ping_ms": 0, "detecting": False
            }
        self._notify()
        return self.get_full_state()

    def _sample_speed(self):
        if not HAS_PSUTIL:
            return
        try:
            counters = psutil.net_io_counters(pernic=True)
            chosen = None
            for k, v in counters.items():
                if "proxynet" in k.lower():
                    chosen = v
                    break
            if chosen is None:
                chosen = psutil.net_io_counters()
            now = time.monotonic()
            if self._last_net_sample is not None:
                prev_t, prev_recv, prev_sent = self._last_net_sample
                dt = max(0.5, now - prev_t)
                down = max(0.0, (chosen.bytes_recv - prev_recv) / dt)
                up = max(0.0, (chosen.bytes_sent - prev_sent) / dt)
                with self._lock:
                    self.speed_info = {
                        "down_bps": int(down), "up_bps": int(up),
                        "down_text": format_speed(down), "up_text": format_speed(up)
                    }
            self._last_net_sample = (now, chosen.bytes_recv, chosen.bytes_sent)
        except Exception:
            pass

    def _connection_watchdog_loop(self):
        backoff_steps = [3, 5, 5, 8, 10, 12, 15]
        tick = 0
        while not self._stop_threads.is_set():
            time.sleep(2.0)
            tick += 1
            if self._manual_disconnect:
                continue

            with self._lock:
                cur_status = self._status
                auto_rec = bool(self.settings.get("auto_reconnect", True))
                traffic_wd = bool(self.settings.get("traffic_watchdog", True))
                connected_at = self._connected_at
                detecting_geo = bool(self.geo_info.get("detecting", False))

            if cur_status == "connected":
                self._sample_speed()
                core_alive = (self._process is not None and self._process.poll() is None)
                plugin_alive = self.plugins.is_alive()

                if not plugin_alive:
                    p_err = self.plugins.get_status().get("last_error") or "هسته سرویس داخلی متوقف شد"
                    self._append_log(f"Watchdog: سرویس داخلی متوقف شد: {p_err}")
                    self._trigger_drop_or_reconnect(auto_rec, "plugin", p_err, "سرویس داخلی متوقف شد")
                    continue

                if not core_alive:
                    raw_err = self._read_recent_core_error()
                    diag = self._diagnose_error_fa(raw_err)
                    self._append_log(f"Watchdog: هسته متوقف شد: {raw_err}")
                    self._trigger_drop_or_reconnect(auto_rec, "core", diag, "هسته پروکسی متوقف شد")
                    continue

                # بررسی دسترسی TCP به پروکسی مبدأ (هر ۴ ثانیه، نیاز به ۲ خطای پیاپی برای جلوگیری از حساسیت کاذب)
                if tick % 2 == 0:
                    upstream_ok, ping_ms = self.check_upstream_reachable(timeout=3.0)
                    if upstream_ok:
                        with self._lock:
                            self._consecutive_upstream_failures = 0
                            if ping_ms:
                                self.geo_info["ping_ms"] = ping_ms
                    else:
                        with self._lock:
                            self._consecutive_upstream_failures += 1
                            fails = self._consecutive_upstream_failures
                        self._append_log(f"Watchdog: پروکسی مبدأ پاسخ نداد ({fails}/2)")
                        if fails >= 2:
                            diag = self._diagnose_error_fa("upstream_unreachable")
                            self._trigger_drop_or_reconnect(auto_rec, "upstream", diag, "اتصال به پروکسی مبدأ قطع شد")
                            continue

                # بررسی واقعی عبور ترافیک (هر ۱۸ ثانیه در حالت عادی، و هر ۴ ثانیه پس از اولین خطا؛ ۳ خطای پیاپی = قطع ترافیک)
                now = time.monotonic()
                is_tor = (self.settings.get("active_provider") == "tor")
                grace = 28.0 if is_tor else 14.0
                if traffic_wd and (not detecting_geo) and (now - connected_at >= grace):
                    with self._lock:
                        t_fails = self._consecutive_traffic_failures
                        last_probe = self._last_traffic_probe_ts
                    interval = (6.0 if t_fails > 0 else 28.0) if is_tor else (4.0 if t_fails > 0 else 18.0)
                    if (now - last_probe) >= interval:
                        with self._lock:
                            self._last_traffic_probe_ts = now
                        t_ok, t_ms = self.check_end_to_end_traffic(timeout=8.5 if is_tor else 4.5)
                        if self._manual_disconnect or self._stop_threads.is_set():
                            continue
                        if t_ok:
                            with self._lock:
                                if self._consecutive_traffic_failures > 0:
                                    self._append_log("Watchdog: عبور ترافیک دوباره برقرار شد.")
                                self._consecutive_traffic_failures = 0
                                if t_ms:
                                    self.geo_info["ping_ms"] = t_ms
                        else:
                            with self._lock:
                                self._consecutive_traffic_failures += 1
                                t_fails = self._consecutive_traffic_failures
                            self._append_log(f"Watchdog: ترافیک از پروکسی عبور نکرد ({t_fails}/3)")
                            if t_fails >= 3:
                                diag = "اتصال به پروکسی برقرار بود اما ترافیک اینترنت عبور نمی‌کرد (احتمالاً اینترنت دستگاه مبدأ قطع شده است)."
                                self._trigger_drop_or_reconnect(auto_rec, "traffic", diag, "ترافیک پروکسی قطع شد")
                                continue

                self._notify()

            elif cur_status == "reconnecting":
                if self._manual_disconnect or self._cancel_reconnect.is_set():
                    continue
                if not auto_rec:
                    with self._lock:
                        self._status = "disconnected"
                        self._status_message = "تلاش مجدد خودکار غیرفعال شد"
                    self._notify()
                    continue

                with self._lock:
                    attempt = max(1, self._reconnect_attempt)
                    self._status_message = f"تلاش نامحدود برای اتصال مجدد (تلاش {attempt})..."
                self._notify()

                ok, msg, diag = self._start_core_once()
                if self._manual_disconnect or self._cancel_reconnect.is_set():
                    self._terminate_core_process()
                    continue

                if ok:
                    with self._lock:
                        self._status = "connected"
                        self._status_message = f"اتصال مجدد برقرار شد (تلاش {attempt})"
                        self._reconnect_attempt = 0
                        self._connected_at = time.monotonic()
                        self._consecutive_upstream_failures = 0
                        self._consecutive_traffic_failures = 0
                        self._last_traffic_probe_ts = self._connected_at
                        self._reconnecting_reason = ""
                    self._notify()
                    threading.Thread(target=self.detect_exit_geoip, daemon=True).start()
                else:
                    delay = backoff_steps[min(attempt - 1, len(backoff_steps) - 1)]
                    with self._lock:
                        self._reconnect_attempt = attempt + 1
                        self._last_diagnosis = diag
                        self._status_message = f"ناموفق — تلاش {attempt + 1} (نامحدود) تا {delay} ثانیه دیگر..."
                    self._notify()
                    self._cancel_reconnect.wait(timeout=delay)

    def _trigger_drop_or_reconnect(self, auto_rec: bool, reason: str, diag: str, short_msg: str):
        self._terminate_core_process()
        self.plugins.stop()
        self._active_upstream = None
        self._set_windows_system_proxy(False)
        with self._lock:
            self._consecutive_upstream_failures = 0
            self._consecutive_traffic_failures = 0
            self._reconnecting_reason = reason
            if not auto_rec:
                self._status = "error"
                self._last_diagnosis = diag
                self._status_message = short_msg
            else:
                self._status = "reconnecting"
                self._reconnect_attempt = 1
                self._last_diagnosis = diag
                self._status_message = f"{short_msg}! شروع تلاش مجدد نامحدود (تلاش ۱)..."
        self._notify()

    def shutdown(self):
        self._stop_threads.set()
        self.disconnect()
