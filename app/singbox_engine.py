import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import requests

from app.proxy_tester import check_tcp_reachable


# Prevent infinite routing loops when user connects to a local proxy client
ANTI_LOOP_PROCESSES = [
    "sing-box.exe",
    "ProxyBridgePro.exe",
    "xray.exe",
    "v2ray.exe",
    "v2rayN.exe",
    "Hiddify.exe",
    "HiddifyCli.exe",
    "mihomo.exe",
    "clash.exe",
    "clash-meta.exe",
    "clash-verge.exe",
    "nekobox.exe",
    "nekobox_core.exe",
    "nekoray.exe",
    "privoxy.exe",
    "tor.exe",
]

RULE_SET_URLS = {
    "geoip-ir.srs": "https://raw.githubusercontent.com/SagerNet/sing-geoip/rule-set/geoip-ir.srs",
    "geosite-ir.srs": "https://raw.githubusercontent.com/SagerNet/sing-geosite/rule-set/geosite-ir.srs",
    "geosite-ads.srs": "https://raw.githubusercontent.com/SagerNet/sing-geosite/rule-set/geosite-category-ads-all.srs",
}


def get_resource_root() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent.parent


class SingBoxEngine:
    def __init__(self, data_dir: Path, on_status_change: Optional[Callable[[Dict[str, Any]], None]] = None):
        self.data_dir = data_dir
        self.rules_dir = self.data_dir / "rules"
        self.rules_dir.mkdir(parents=True, exist_ok=True)
        self.config_path = self.data_dir / "singbox_runtime.json"
        self.cache_db_path = self.data_dir / "cache.db"
        self.log_path = self.data_dir / "singbox.log"

        self.process: Optional[subprocess.Popen] = None
        self.status: str = "disconnected"  # disconnected | connecting | connected | killswitch_triggered | error
        self.last_error: str = ""
        self.active_settings: Optional[Dict[str, Any]] = None
        self.active_preset: Optional[Dict[str, Any]] = None
        self.connected_since: Optional[float] = None

        self._lock = threading.Lock()
        self._stop_watchdog = threading.Event()
        self._watchdog_thread: Optional[threading.Thread] = None
        self._on_status_change = on_status_change

        self._ensure_local_rules()

    def _get_singbox_binary(self) -> Path:
        root = get_resource_root()
        candidates = [
            root / "assets" / "core" / "sing-box.exe",
            Path.cwd() / "assets" / "core" / "sing-box.exe",
            root / "sing-box.exe",
        ]
        for c in candidates:
            if c.exists():
                return c
        return candidates[0]

    def _ensure_local_rules(self) -> None:
        bundled_dir = get_resource_root() / "assets" / "rules"
        for filename in RULE_SET_URLS:
            dst = self.rules_dir / filename
            src = bundled_dir / filename
            if not dst.exists() and src.exists():
                dst.write_bytes(src.read_bytes())

    def update_rule_sets(self, use_proxy_preset: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        proxies = None
        if use_proxy_preset:
            proto = use_proxy_preset.get("protocol", "socks")
            host = use_proxy_preset.get("host", "127.0.0.1")
            port = use_proxy_preset.get("port", 8080)
            u = use_proxy_preset.get("username", "")
            p = use_proxy_preset.get("password", "")
            auth = f"{u}:{p}@" if u else ""
            url = f"{'socks5h' if proto == 'socks' else 'http'}://{auth}{host}:{port}"
            proxies = {"http": url, "https": url}

        updated = []
        errors = []
        for filename, url in RULE_SET_URLS.items():
            try:
                resp = requests.get(url, proxies=proxies, timeout=15)
                resp.raise_for_status()
                (self.rules_dir / filename).write_bytes(resp.content)
                updated.append(filename)
            except Exception as exc:
                errors.append(f"{filename}: {exc}")
        return {"ok": len(errors) == 0, "updated": updated, "errors": errors}

    def build_config(
        self,
        settings: Dict[str, Any],
        preset: Dict[str, Any],
        killswitch_lockdown: bool = False,
    ) -> Dict[str, Any]:
        features = settings.get("features", {})
        kill_switch = bool(features.get("kill_switch", True))
        dns_leak = bool(features.get("dns_leak_protection", True))
        ad_blocker = bool(features.get("ad_blocker", True))
        direct_iran = bool(features.get("direct_iran", True))
        lan_bypass = bool(features.get("lan_bypass", True))
        block_quic_on_http = bool(features.get("block_quic_on_http", True))

        dns_cfg = settings.get("dns", {})
        remote_dns = dns_cfg.get("remote_dns", "https://1.1.1.1/dns-query")
        direct_dns = dns_cfg.get("direct_dns", "8.8.8.8")
        clash_port = int(settings.get("clash_api_port", 19090))

        proto = str(preset.get("protocol", "socks")).lower()
        proxy_outbound: Dict[str, Any] = {
            "type": "http" if proto == "http" else "socks",
            "tag": "proxy",
            "server": str(preset.get("host", "127.0.0.1")).strip(),
            "server_port": int(preset.get("port", 8080)),
        }
        if proto == "socks":
            proxy_outbound["version"] = "5"
        if preset.get("username"):
            proxy_outbound["username"] = str(preset["username"])
            proxy_outbound["password"] = str(preset.get("password", ""))

        # Rule sets (use local .srs when available, otherwise remote)
        rule_sets: List[Dict[str, Any]] = []
        active_rs_tags = set()

        def register_rule_set(tag: str, filename: str) -> None:
            local_file = self.rules_dir / filename
            if local_file.exists() and local_file.stat().st_size > 0:
                rule_sets.append(
                    {
                        "tag": tag,
                        "type": "local",
                        "format": "binary",
                        "path": str(local_file),
                    }
                )
            else:
                rule_sets.append(
                    {
                        "tag": tag,
                        "type": "remote",
                        "format": "binary",
                        "url": RULE_SET_URLS[filename],
                        "download_detour": "proxy" if not killswitch_lockdown else "direct",
                    }
                )
            active_rs_tags.add(tag)

        if ad_blocker:
            register_rule_set("geosite-ads", "geosite-ads.srs")
        if direct_iran:
            register_rule_set("geosite-ir", "geosite-ir.srs")
            register_rule_set("geoip-ir", "geoip-ir.srs")

        # Bypass processes (user-selected + anti-loop)
        user_bypass = [a.strip() for a in settings.get("bypass_apps", []) if a and a.strip()]
        all_bypass_procs = sorted(list(set(ANTI_LOOP_PROCESSES + user_bypass)), key=str.lower)

        # DNS section
        dns_rules: List[Dict[str, Any]] = [
            {"outbound": "any", "server": "dns-direct"},
        ]
        if ad_blocker and "geosite-ads" in active_rs_tags:
            dns_rules.append({"rule_set": ["geosite-ads"], "server": "dns-block", "disable_cache": True})
        if user_bypass:
            dns_rules.append({"process_name": user_bypass, "server": "dns-direct"})
        if direct_iran and "geosite-ir" in active_rs_tags:
            dns_rules.append({"rule_set": ["geosite-ir"], "server": "dns-direct"})

        custom_direct_domains = [d.strip() for d in settings.get("custom_direct_domains", []) if d.strip()]
        custom_block_domains = [d.strip() for d in settings.get("custom_block_domains", []) if d.strip()]

        if custom_block_domains:
            dns_rules.append({"domain_suffix": custom_block_domains, "server": "dns-block", "disable_cache": True})
        if custom_direct_domains:
            dns_rules.append({"domain_suffix": custom_direct_domains, "server": "dns-direct"})

        dns_final = "dns-block" if killswitch_lockdown else ("dns-proxy" if dns_leak else "dns-direct")

        dns_block: Dict[str, Any] = {
            "servers": [
                {
                    "tag": "dns-proxy",
                    "address": remote_dns,
                    "detour": "proxy",
                },
                {
                    "tag": "dns-direct",
                    "address": direct_dns,
                    "detour": "direct",
                },
                {
                    "tag": "dns-block",
                    "address": "rcode://success",
                },
            ],
            "rules": dns_rules,
            "final": dns_final,
            "strategy": "prefer_ipv4",
            "independent_cache": True,
        }

        # Route rules
        route_rules: List[Dict[str, Any]] = [
            {"protocol": "dns", "outbound": "dns-out"},
            {"process_name": all_bypass_procs, "outbound": "direct"},
        ]

        if lan_bypass:
            route_rules.append({"ip_is_private": True, "outbound": "direct"})

        if ad_blocker and "geosite-ads" in active_rs_tags:
            route_rules.append({"rule_set": ["geosite-ads"], "outbound": "block"})

        if custom_block_domains:
            route_rules.append({"domain_suffix": custom_block_domains, "outbound": "block"})

        if direct_iran and "geosite-ir" in active_rs_tags and "geoip-ir" in active_rs_tags:
            route_rules.append({"rule_set": ["geosite-ir", "geoip-ir"], "outbound": "direct"})

        if custom_direct_domains:
            route_rules.append({"domain_suffix": custom_direct_domains, "outbound": "direct"})

        if proto == "http" and block_quic_on_http and not killswitch_lockdown:
            route_rules.append({"network": "udp", "port": 443, "outbound": "block"})

        final_outbound = "block" if killswitch_lockdown else "proxy"

        config: Dict[str, Any] = {
            "log": {
                "level": "info",
                "output": str(self.log_path),
                "timestamp": True,
            },
            "dns": dns_block,
            "inbounds": [
                {
                    "type": "tun",
                    "tag": "tun-in",
                    "interface_name": "ProxyBridgeTUN",
                    "inet4_address": "172.19.0.1/30",
                    "mtu": 9000,
                    "auto_route": True,
                    "strict_route": True if kill_switch else False,
                    "stack": "system",
                    "sniff": True,
                    "sniff_override_destination": False,
                }
            ],
            "outbounds": [
                proxy_outbound,
                {"type": "direct", "tag": "direct"},
                {"type": "block", "tag": "block"},
                {"type": "dns", "tag": "dns-out"},
            ],
            "route": {
                "rules": route_rules,
                "rule_set": rule_sets,
                "final": final_outbound,
                "auto_detect_interface": True,
            },
            "experimental": {
                "cache_file": {
                    "enabled": True,
                    "path": str(self.cache_db_path),
                },
                "clash_api": {
                    "external_controller": f"127.0.0.1:{clash_port}",
                },
            },
        }
        return config

    def _emit_status(self) -> None:
        if self._on_status_change:
            try:
                self._on_status_change(self.get_status())
            except Exception:
                pass

    def _spawn_singbox(self, config: Dict[str, Any]) -> None:
        binary = self._get_singbox_binary()
        if not binary.exists():
            raise FileNotFoundError(
                f"sing-box.exe not found at {binary}. Please build via GitHub Actions or place sing-box.exe in assets/core/."
            )

        self.config_path.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")

        creation_flags = 0
        if os.name == "nt":
            creation_flags = subprocess.CREATE_NO_WINDOW

        self.process = subprocess.Popen(
            [str(binary), "run", "-c", str(self.config_path)],
            cwd=str(binary.parent),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            creationflags=creation_flags,
        )
        time.sleep(0.9)
        if self.process.poll() is not None:
            err = ""
            try:
                err = self.process.stderr.read().decode("utf-8", errors="ignore")
            except Exception:
                pass
            raise RuntimeError(err.strip() or "sing-box exited unexpectedly. Ensure app is running as Administrator.")

    def _kill_process(self) -> None:
        if self.process is not None:
            try:
                self.process.terminate()
                self.process.wait(timeout=3)
            except Exception:
                try:
                    self.process.kill()
                except Exception:
                    pass
            self.process = None

    def _watchdog_loop(self) -> None:
        failures = 0
        while not self._stop_watchdog.is_set():
            time.sleep(3.0)
            if self._stop_watchdog.is_set():
                break

            with self._lock:
                if self.status not in ("connected", "killswitch_triggered"):
                    break
                if self.process is None or self.process.poll() is not None:
                    self.status = "error"
                    self.last_error = "sing-box core stopped unexpectedly."
                    self._emit_status()
                    break

                preset = self.active_preset
                settings = self.active_settings
                if not preset or not settings:
                    continue

                kill_switch = bool(settings.get("features", {}).get("kill_switch", True))
                if not kill_switch:
                    continue

                reachable = check_tcp_reachable(preset["host"], int(preset["port"]), timeout=2.5)
                if not reachable:
                    failures += 1
                    if failures >= 2 and self.status != "killswitch_triggered":
                        self._kill_process()
                        lockdown_cfg = self.build_config(settings, preset, killswitch_lockdown=True)
                        try:
                            self._spawn_singbox(lockdown_cfg)
                            self.status = "killswitch_triggered"
                            self.last_error = f"Proxy {preset['host']}:{preset['port']} unreachable — Kill Switch active!"
                        except Exception as exc:
                            self.status = "error"
                            self.last_error = str(exc)
                        self._emit_status()
                else:
                    failures = 0
                    if self.status == "killswitch_triggered":
                        self._kill_process()
                        normal_cfg = self.build_config(settings, preset, killswitch_lockdown=False)
                        try:
                            self._spawn_singbox(normal_cfg)
                            self.status = "connected"
                            self.last_error = ""
                        except Exception as exc:
                            self.status = "error"
                            self.last_error = str(exc)
                        self._emit_status()

    def connect(self, settings: Dict[str, Any], preset: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            self._stop_watchdog.set()
            self._kill_process()
            self.status = "connecting"
            self.last_error = ""
            self.active_settings = settings
            self.active_preset = preset
            self._emit_status()

            try:
                cfg = self.build_config(settings, preset, killswitch_lockdown=False)
                self._spawn_singbox(cfg)
                self.status = "connected"
                self.connected_since = time.time()
                self._stop_watchdog.clear()
                self._watchdog_thread = threading.Thread(target=self._watchdog_loop, daemon=True)
                self._watchdog_thread.start()
            except Exception as exc:
                self._kill_process()
                self.status = "error"
                self.last_error = str(exc)
                self.connected_since = None

            self._emit_status()
            return self.get_status()

    def disconnect(self) -> Dict[str, Any]:
        with self._lock:
            self._stop_watchdog.set()
            self._kill_process()
            self.status = "disconnected"
            self.last_error = ""
            self.connected_since = None
            self._emit_status()
            return self.get_status()

    def get_status(self) -> Dict[str, Any]:
        uptime = int(time.time() - self.connected_since) if self.connected_since else 0
        return {
            "status": self.status,
            "error": self.last_error,
            "uptime_sec": uptime,
            "active_preset": self.active_preset,
        }

    def get_recent_logs(self, lines: int = 80) -> List[str]:
        if not self.log_path.exists():
            return []
        try:
            content = self.log_path.read_text(encoding="utf-8", errors="ignore").splitlines()
            return content[-lines:]
        except Exception:
            return []
