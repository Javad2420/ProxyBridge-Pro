import os
import re
import json
import time
import shlex
import socket
import threading
import subprocess
from pathlib import Path

try:
    import psutil
    HAS_PSUTIL = True
except Exception:
    HAS_PSUTIL = False

PLUGIN_PROCESS_NAMES = [
    "warp-plus.exe",
    "usque.exe",
    "warp-svc.exe",
    "tor.exe",
    "lyrebird.exe",
    "obfs4proxy.exe",
    "snowflake-client.exe",
    "conjure-client.exe",
    "psiphon3.exe",
    "psiphon-tunnel-core.exe",
]

PSIPHON_COUNTRIES = [
    ("", "خودکار (Auto)"),
    ("DE", "آلمان (DE)"),
    ("NL", "هلند (NL)"),
    ("US", "آمریکا (US)"),
    ("GB", "انگلستان (GB)"),
    ("FR", "فرانسه (FR)"),
    ("AT", "اتریش (AT)"),
    ("CH", "سوئیس (CH)"),
    ("SE", "سوئد (SE)"),
    ("FI", "فنلاند (FI)"),
    ("CA", "کانادا (CA)"),
    ("IT", "ایتالیا (IT)"),
    ("ES", "اسپانیا (ES)"),
    ("PL", "لهستان (PL)"),
    ("NO", "نروژ (NO)"),
    ("DK", "دانمارک (DK)"),
    ("BE", "بلژیک (BE)"),
    ("CZ", "جمهوری چک (CZ)"),
    ("RO", "رومانی (RO)"),
    ("BG", "بلغارستان (BG)"),
    ("JP", "ژاپن (JP)"),
    ("SG", "سنگاپور (SG)"),
]

PROVIDER_LABELS = {
    "custom": "پروکسی دستی",
    "warp": "کلادفلر WARP",
    "gool": "کلادفلر Gool (وارپ در وارپ)",
    "masque": "کلادفلر MASQUE",
    "tor": "شبکه Tor",
    "psiphon_cfon": "سایفون (روی WARP)",
    "psiphon_local": "سایفون محلی",
}


def _quote_torrc_path(p: Path) -> str:
    s = str(p.resolve())
    if " " in s:
        return f'"{s}"'
    return s


def _wait_tcp_port(host: str, port: int, timeout: float = 1.0) -> bool:
    try:
        with socket.create_connection((host, int(port)), timeout=timeout):
            return True
    except Exception:
        return False


def _kill_process_tree(pid: int):
    if not pid:
        return
    if os.name == "nt":
        try:
            subprocess.run(
                ["taskkill", "/PID", str(pid), "/T", "/F"],
                capture_output=True,
                creationflags=subprocess.CREATE_NO_WINDOW,
                timeout=5,
            )
            return
        except Exception:
            pass
    if HAS_PSUTIL:
        try:
            parent = psutil.Process(pid)
            for child in parent.children(recursive=True):
                try:
                    child.kill()
                except Exception:
                    pass
            parent.kill()
        except Exception:
            pass


class TunnelPluginManager:
    """مدیریت هسته‌های داخلی اختیاری: warp-plus (WARP/Gool/Psiphon)، usque (MASQUE)، Tor و Psiphon."""

    def __init__(self, base_dir: Path, data_dir: Path, log_callback=None):
        self.base_dir = Path(base_dir)
        self.data_dir = Path(data_dir)
        self.user_plugins_dir = self.data_dir / "plugins"
        self.bundled_plugins_dir = self.base_dir / "assets" / "core" / "plugins"
        self.plugins_data_dir = self.data_dir / "plugins_data"
        self.plugin_log_path = self.data_dir / "plugin.log"

        self.user_plugins_dir.mkdir(parents=True, exist_ok=True)
        self.plugins_data_dir.mkdir(parents=True, exist_ok=True)

        self._log_cb = log_callback
        self._lock = threading.RLock()
        self._process = None
        self._log_handle = None
        self._active_provider = None
        self._active_port = 0
        self._active_exe = None
        self._last_error = ""
        self._progress_text = ""

    def _log(self, msg: str):
        if callable(self._log_cb):
            try:
                self._log_cb(f"[Plugin] {msg}")
            except Exception:
                pass

    def _search_roots(self) -> list[Path]:
        return [self.user_plugins_dir, self.bundled_plugins_dir]

    def _find_first(self, rel_candidates: list[str]) -> Path | None:
        for root in self._search_roots():
            for rel in rel_candidates:
                p = root / rel
                if p.exists() and p.is_file():
                    return p
        return None

    def find_warp_plus(self) -> Path | None:
        return self._find_first([
            "warp-plus/warp-plus.exe",
            "warp-plus.exe",
            "warp/warp-plus.exe",
        ])

    def find_usque(self) -> Path | None:
        return self._find_first([
            "usque/usque.exe",
            "usque.exe",
            "masque/usque.exe",
        ])

    def find_tor(self) -> Path | None:
        return self._find_first([
            "tor/tor/tor.exe",
            "tor/tor.exe",
            "tor.exe",
        ])

    def find_tor_pt(self, names: list[str]) -> Path | None:
        cands = []
        tor_exe = self.find_tor()
        if tor_exe:
            tdir = tor_exe.parent
            for n in names:
                for p in (tdir / "pluggable_transports" / n, tdir / n):
                    if p.exists() and p.is_file():
                        return p
        for n in names:
            cands.extend([
                f"tor/tor/pluggable_transports/{n}",
                f"tor/pluggable_transports/{n}",
                f"tor/{n}",
            ])
        return self._find_first(cands)

    def find_tor_pt_config(self) -> Path | None:
        tor_exe = self.find_tor()
        if tor_exe:
            tdir = tor_exe.parent
            for p in (
                tdir / "pluggable_transports" / "pt_config.json",
                tdir / "pt_config.json",
                tdir.parent / "pluggable_transports" / "pt_config.json",
            ):
                if p.exists() and p.is_file():
                    return p
        return self._find_first([
            "tor/tor/pluggable_transports/pt_config.json",
            "tor/pluggable_transports/pt_config.json",
        ])

    def find_psiphon_core(self) -> tuple[Path | None, Path | None]:
        exe = self._find_first([
            "psiphon/psiphon-tunnel-core.exe",
            "psiphon-tunnel-core.exe",
        ])
        cfg = self._find_first([
            "psiphon/psiphon.config",
            "psiphon.config",
        ])
        return exe, cfg

    def read_tor_pt_config(self) -> dict:
        p = self.find_tor_pt_config()
        if not p:
            return {"pluggableTransports": {}, "bridges": {}}
        try:
            data = json.loads(p.read_text(encoding="utf-8", errors="ignore"))
            if isinstance(data, dict):
                return data
        except Exception:
            pass
        return {"pluggableTransports": {}, "bridges": {}}

    def get_tor_default_bridges(self, protocol: str) -> list[str]:
        """استخراج پل‌های رسمی پیش‌فرض از فایل pt_config.json داخل Tor Expert Bundle."""
        data = self.read_tor_pt_config()
        bridges = data.get("bridges") or {}
        key_map = {
            "snowflake": ["snowflake"],
            "obfs4": ["obfs4"],
            "meek_azure": ["meek-azure", "meek_azure"],
            "webtunnel": ["webtunnel"],
        }
        out = []
        for k in key_map.get(protocol, [protocol]):
            vals = bridges.get(k)
            if isinstance(vals, list):
                for line in vals:
                    s = str(line).strip()
                    if s:
                        out.append(s)
        return out

    def get_status(self) -> dict:
        wp = self.find_warp_plus()
        usq = self.find_usque()
        tor = self.find_tor()
        psi_exe, psi_cfg = self.find_psiphon_core()
        pt_cfg = self.read_tor_pt_config()
        bridges_raw = pt_cfg.get("bridges") or {}
        bridge_counts = {
            "snowflake": len(bridges_raw.get("snowflake") or []),
            "obfs4": len(bridges_raw.get("obfs4") or []),
            "webtunnel": len(bridges_raw.get("webtunnel") or []),
            "meek_azure": len((bridges_raw.get("meek-azure") or []) + (bridges_raw.get("meek_azure") or [])),
        }
        with self._lock:
            active_provider = self._active_provider
            active_port = self._active_port
            alive = self.is_alive() if active_provider else False
            progress = self._progress_text
            last_err = self._last_error
        return {
            "user_plugins_dir": str(self.user_plugins_dir),
            "warp_plus_ready": wp is not None,
            "warp_plus_path": str(wp) if wp else "",
            "usque_ready": usq is not None,
            "usque_path": str(usq) if usq else "",
            "tor_ready": tor is not None,
            "tor_path": str(tor) if tor else "",
            "tor_pt_config_ready": self.find_tor_pt_config() is not None,
            "tor_bridge_counts": bridge_counts,
            "psiphon_core_ready": (psi_exe is not None and psi_cfg is not None),
            "active_provider": active_provider,
            "active_port": active_port,
            "alive": alive,
            "progress": progress,
            "last_error": last_err,
        }

    def get_allowed_executables(self) -> list[str]:
        """لیست مسیر فایل‌های اجرایی فعال برای مجاز کردن در Kill Switch."""
        out = []
        with self._lock:
            if self._active_exe and Path(self._active_exe).exists():
                out.append(str(Path(self._active_exe).resolve()))
            prov = self._active_provider
        if prov == "tor":
            for names in (["lyrebird.exe", "obfs4proxy.exe"], ["snowflake-client.exe"], ["conjure-client.exe"]):
                p = self.find_tor_pt(names)
                if p:
                    out.append(str(p.resolve()))
        return list(dict.fromkeys(out))

    def get_logs(self, max_lines: int = 50) -> str:
        if not self.plugin_log_path.exists():
            return ""
        try:
            lines = self.plugin_log_path.read_text(encoding="utf-8", errors="ignore").splitlines()
            return "\n".join(lines[-max_lines:])
        except Exception:
            return ""

    def _read_last_error_line(self) -> str:
        txt = self.get_logs(max_lines=30)
        if not txt:
            return ""
        lines = [ln.strip() for ln in txt.splitlines() if ln.strip()]
        for ln in reversed(lines):
            low = ln.lower()
            if any(k in low for k in ("err", "fatal", "fail", "panic", "cannot", "denied")):
                return ln
        return lines[-1] if lines else ""

    def is_alive(self) -> bool:
        with self._lock:
            if self._process is None:
                return True
            return self._process.poll() is None

    def cleanup_orphans(self):
        if os.name != "nt" or not HAS_PSUTIL:
            return
        roots = [str(r.resolve()).lower() for r in self._search_roots()]
        targets = {"warp-plus.exe", "usque.exe", "tor.exe", "lyrebird.exe", "snowflake-client.exe", "psiphon-tunnel-core.exe"}
        for proc in psutil.process_iter(["pid", "name", "exe"]):
            try:
                nm = (proc.info.get("name") or "").lower()
                exe = (proc.info.get("exe") or "").lower()
                if nm in targets and exe and any(rt in exe for rt in roots):
                    _kill_process_tree(proc.info["pid"])
            except Exception:
                continue

    def stop(self):
        with self._lock:
            proc = self._process
            self._process = None
            lh = self._log_handle
            self._log_handle = None
            self._active_provider = None
            self._active_port = 0
            self._active_exe = None
            self._progress_text = ""

        if proc is not None and proc.poll() is None:
            try:
                proc.terminate()
                proc.wait(timeout=2.5)
            except Exception:
                _kill_process_tree(proc.pid)
        if lh is not None:
            try:
                lh.close()
            except Exception:
                pass

    def _spawn(self, cmd: list[str], cwd: Path, provider: str, port: int, exe_path: Path):
        self.stop()
        cwd.mkdir(parents=True, exist_ok=True)
        try:
            lh = open(self.plugin_log_path, "w", encoding="utf-8", errors="ignore")
        except Exception:
            lh = subprocess.DEVNULL

        creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        proc = subprocess.Popen(
            cmd,
            cwd=str(cwd),
            stdout=lh,
            stderr=subprocess.STDOUT,
            creationflags=creationflags,
        )
        with self._lock:
            self._process = proc
            self._log_handle = lh if lh is not subprocess.DEVNULL else None
            self._active_provider = provider
            self._active_port = port
            self._active_exe = exe_path
            self._last_error = ""
            self._progress_text = "در حال راه‌اندازی..."

    def build_torrc(self, port: int, settings: dict) -> tuple[Path, Path]:
        tor_data = self.plugins_data_dir / "tor"
        tor_state = tor_data / "state"
        tor_state.mkdir(parents=True, exist_ok=True)
        torrc_path = tor_data / "torrc"

        protocol = str(settings.get("tor_protocol", "snowflake") or "snowflake").strip().lower()
        custom_bridges_raw = str(settings.get("tor_bridges", "") or "").strip()

        lines = [
            f"SocksPort 127.0.0.1:{int(port)}",
            f"DataDirectory {_quote_torrc_path(tor_state)}",
            "AvoidDiskWrites 1",
            "Log notice stdout",
        ]

        tor_exe = self.find_tor()
        if tor_exe:
            base_tor = tor_exe.parent.parent
            geoip = base_tor / "data" / "geoip"
            geoip6 = base_tor / "data" / "geoip6"
            if geoip.exists():
                lines.append(f"GeoIPFile {_quote_torrc_path(geoip)}")
            if geoip6.exists():
                lines.append(f"GeoIPv6File {_quote_torrc_path(geoip6)}")

        if protocol != "direct":
            lines.append("UseBridges 1")
            pt_dir = None
            pt_cfg = self.read_tor_pt_config()
            pt_defs = pt_cfg.get("pluggableTransports") or {}
            pt_cfg_path = self.find_tor_pt_config()
            if pt_cfg_path:
                pt_dir = pt_cfg_path.parent

            # ثبت خطوط ClientTransportPlugin
            lyrebird = self.find_tor_pt(["lyrebird.exe", "obfs4proxy.exe"])
            snowflake = self.find_tor_pt(["snowflake-client.exe"])
            conjure = self.find_tor_pt(["conjure-client.exe"])

            if pt_dir and isinstance(pt_defs, dict) and pt_defs:
                for key, val in pt_defs.items():
                    s = str(val).strip()
                    if "${pt_path}" in s:
                        def _rep_pt(match):
                            exe_name = match.group(1)
                            full = str((pt_dir / exe_name).resolve())
                            return f'"{full}"' if " " in full else full
                        s = re.sub(r"\$\{pt_path\}([^\s]+)", _rep_pt, s)
                    if s.lower().startswith("clienttransportplugin "):
                        lines.append(s)
            else:
                if lyrebird:
                    lines.append(f"ClientTransportPlugin obfs4,meek_lite,webtunnel exec {_quote_torrc_path(lyrebird)}")
                if snowflake:
                    lines.append(f"ClientTransportPlugin snowflake exec {_quote_torrc_path(snowflake)}")
                if conjure:
                    lines.append(f"ClientTransportPlugin conjure exec {_quote_torrc_path(conjure)}")

            bridge_lines = []
            if custom_bridges_raw:
                for ln in custom_bridges_raw.splitlines():
                    s = ln.strip()
                    if not s or s.startswith("#"):
                        continue
                    if not s.lower().startswith("bridge "):
                        s = f"Bridge {s}"
                    bridge_lines.append(s)
            elif protocol != "custom":
                for b in self.get_tor_default_bridges(protocol):
                    s = b.strip()
                    if not s.lower().startswith("bridge "):
                        s = f"Bridge {s}"
                    bridge_lines.append(s)

            lines.extend(bridge_lines)

        torrc_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return torrc_path, tor_data

    def _wait_ready(self, port: int, timeout: float, cancel_event=None, require_log_token: str | None = None) -> tuple[bool, str]:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if cancel_event is not None and cancel_event.is_set():
                self.stop()
                return False, "لغو شد"
            if not self.is_alive():
                err = self._read_last_error_line() or "هسته سرویس داخلی متوقف شد"
                with self._lock:
                    self._last_error = err
                self.stop()
                return False, err

            if require_log_token and self.plugin_log_path.exists():
                try:
                    txt = self.plugin_log_path.read_text(encoding="utf-8", errors="ignore")
                    matches = re.findall(r"Bootstrapped\s+(\d+)%", txt)
                    if matches:
                        with self._lock:
                            self._progress_text = f"در حال اتصال به شبکه Tor ({matches[-1]}%)..."
                    if require_log_token.lower() in txt.lower() and _wait_tcp_port("127.0.0.1", port, timeout=0.6):
                        with self._lock:
                            self._progress_text = "آماده"
                        return True, "OK"
                except Exception:
                    pass
            else:
                if _wait_tcp_port("127.0.0.1", port, timeout=0.6):
                    with self._lock:
                        self._progress_text = "آماده"
                    return True, "OK"
            time.sleep(0.35)

        err = self._read_last_error_line() or f"زمان انتظار برای آماده شدن سرویس داخلی ({int(timeout)} ثانیه) تمام شد"
        with self._lock:
            self._last_error = err
        self.stop()
        return False, err

    def start(self, provider: str, settings: dict, find_port_fn, cancel_event=None) -> tuple[bool, str, str, int, str]:
        """
        راه‌اندازی سرویس انتخابی و برگرداندن:
        (ok, proxy_type, host, port, error_or_status_msg)
        """
        provider = (provider or "").strip().lower()
        self.cleanup_orphans()

        # ---------- 1. WARP / Gool / Psiphon-over-WARP (warp-plus) ----------
        if provider in ("warp", "gool", "psiphon_cfon"):
            exe = self.find_warp_plus()
            if not exe:
                return (
                    False, "socks", "127.0.0.1", 0,
                    f"فایل warp-plus.exe یافت نشد. آن را در پوشه {self.user_plugins_dir / 'warp-plus'} قرار دهید."
                )
            port = int(find_port_fn(10820))
            cmd = [str(exe), "-b", f"127.0.0.1:{port}"]
            if provider == "gool":
                cmd.append("--gool")
            elif provider == "psiphon_cfon":
                cmd.append("--cfon")
                cc = str(settings.get("psiphon_country", "") or "").strip().upper()
                if cc and len(cc) == 2:
                    cmd.extend(["--country", cc])
            if settings.get("warp_scan", True):
                cmd.append("--scan")
            ep = str(settings.get("warp_endpoint", "") or "").strip()
            if ep:
                cmd.extend(["-e", ep])
            key = str(settings.get("warp_key", "") or "").strip()
            if key and provider in ("warp", "gool"):
                cmd.extend(["-k", key])

            cwd = self.plugins_data_dir / "warp_plus"
            self._log(f"اجرای {provider} روی 127.0.0.1:{port}")
            self._spawn(cmd, cwd, provider, port, exe)
            timeout = 24.0 if provider == "psiphon_cfon" else 20.0
            ok, msg = self._wait_ready(port, timeout=timeout, cancel_event=cancel_event)
            if not ok:
                return False, "socks", "127.0.0.1", 0, f"خطا در اجرای {PROVIDER_LABELS.get(provider, provider)}: {msg}"
            return True, "socks", "127.0.0.1", port, "OK"

        # ---------- 2. MASQUE (usque یا پورت محلی warp-cli) ----------
        if provider == "masque":
            mode = str(settings.get("masque_mode", "usque") or "usque").lower()
            if mode == "external":
                port = int(settings.get("masque_external_port", 40000) or 40000)
                if not _wait_tcp_port("127.0.0.1", port, timeout=2.0):
                    return False, "socks", "127.0.0.1", 0, f"سرویس محلی MASQUE/WARP روی پورت {port} پاسخ نمی‌دهد."
                with self._lock:
                    self._active_provider = "masque"
                    self._active_port = port
                return True, "socks", "127.0.0.1", port, "OK"

            exe = self.find_usque()
            if not exe:
                return (
                    False, "socks", "127.0.0.1", 0,
                    f"فایل usque.exe یافت نشد. آن را در پوشه {self.user_plugins_dir / 'usque'} قرار دهید یا حالت پورت محلی (warp-cli) را انتخاب کنید."
                )
            cwd = self.plugins_data_dir / "usque"
            cwd.mkdir(parents=True, exist_ok=True)
            cfg_file = cwd / "config.json"
            creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
            if not cfg_file.exists():
                self._log("ثبت‌نام اولیه usque (MASQUE)...")
                reg_ok = False
                last_reg_err = ""
                for reg_cmd in (
                    [str(exe), "register", "-a", "-c", str(cfg_file)],
                    [str(exe), "register", "--accept-tos"],
                ):
                    try:
                        r = subprocess.run(reg_cmd, cwd=str(cwd), capture_output=True, text=True, timeout=20, creationflags=creationflags)
                        if r.returncode == 0 or cfg_file.exists():
                            reg_ok = True
                            break
                        last_reg_err = (r.stderr or r.stdout or "").strip()[:140]
                    except Exception as e:
                        last_reg_err = str(e)
                if not reg_ok and not cfg_file.exists():
                    return False, "socks", "127.0.0.1", 0, f"ثبت‌نام اولیه usque ناموفق بود: {last_reg_err}"

            port = int(find_port_fn(10825))
            cmd = [str(exe), "socks", "-b", "127.0.0.1", "-p", str(port), "-c", str(cfg_file)]
            extra = str(settings.get("masque_extra_args", "") or "").strip()
            if extra:
                try:
                    cmd.extend(shlex.split(extra))
                except Exception:
                    pass

            self._log(f"اجرای MASQUE (usque) روی 127.0.0.1:{port}")
            self._spawn(cmd, cwd, "masque", port, exe)
            ok, msg = self._wait_ready(port, timeout=25.0, cancel_event=cancel_event)
            if not ok:
                return False, "socks", "127.0.0.1", 0, f"خطا در اجرای MASQUE (usque): {msg}"
            return True, "socks", "127.0.0.1", port, "OK"

        # ---------- 3. Tor (هسته داخلی یا Tor Browser محلی) ----------
        if provider == "tor":
            mode = str(settings.get("tor_mode", "bundled") or "bundled").lower()
            if mode == "external":
                port = int(settings.get("tor_external_port", 9150) or 9150)
                if not _wait_tcp_port("127.0.0.1", port, timeout=2.0):
                    return False, "socks", "127.0.0.1", 0, f"پورت محلی Tor (127.0.0.1:{port}) در دسترس نیست. مطمئن شوید Tor Browser باز است."
                with self._lock:
                    self._active_provider = "tor"
                    self._active_port = port
                return True, "socks", "127.0.0.1", port, "OK"

            exe = self.find_tor()
            if not exe:
                return (
                    False, "socks", "127.0.0.1", 0,
                    f"فایل tor.exe یافت نشد. Tor Expert Bundle را در پوشه {self.user_plugins_dir / 'tor'} اکسترکت کنید یا حالت پورت محلی Tor Browser (9150) را انتخاب کنید."
                )
            protocol = str(settings.get("tor_protocol", "snowflake") or "snowflake").strip().lower()
            custom_bridges = str(settings.get("tor_bridges", "") or "").strip()
            if protocol not in ("direct", "custom") and not custom_bridges:
                if not self.get_tor_default_bridges(protocol):
                    return (
                        False, "socks", "127.0.0.1", 0,
                        f"پل پیش‌فرض برای پروتکل {protocol} در pt_config.json یافت نشد. خط پل را در کادر پل‌های سفارشی وارد کنید یا پروتکل مستقیم را بزنید."
                    )

            port = int(find_port_fn(10830))
            torrc_path, tor_data = self.build_torrc(port, settings)
            cmd = [str(exe), "-f", str(torrc_path)]
            self._log(f"اجرای Tor ({protocol}) روی 127.0.0.1:{port}")
            self._spawn(cmd, tor_data, "tor", port, exe)
            ok, msg = self._wait_ready(port, timeout=45.0, cancel_event=cancel_event, require_log_token="Bootstrapped 100%")
            if not ok:
                return False, "socks", "127.0.0.1", 0, f"اتصال Tor کامل نشد: {msg}"
            return True, "socks", "127.0.0.1", port, "OK"

        # ---------- 4. Psiphon محلی (برنامه Psiphon3 یا psiphon-tunnel-core) ----------
        if provider == "psiphon_local":
            ptype = str(settings.get("psiphon_local_type", "socks") or "socks").lower()
            if ptype not in ("socks", "http"):
                ptype = "socks"
            port = int(settings.get("psiphon_local_port", 1080) or 1080)
            if not _wait_tcp_port("127.0.0.1", port, timeout=2.0):
                return (
                    False, ptype, "127.0.0.1", 0,
                    f"سایفون محلی روی 127.0.0.1:{port} در دسترس نیست. برنامه Psiphon را باز کنید و شماره پورت محلی آن را در بخش Settings چک کنید."
                )
            with self._lock:
                self._active_provider = "psiphon_local"
                self._active_port = port
            return True, ptype, "127.0.0.1", port, "OK"

        return False, "socks", "127.0.0.1", 0, f"سرویس ناشناخته: {provider}"
