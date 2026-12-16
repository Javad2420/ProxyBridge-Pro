import json
import os
import uuid
from pathlib import Path
from typing import Any, Dict, List


def get_app_data_dir() -> Path:
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        base = Path(local_app_data) / "ProxyBridgePro"
    else:
        base = Path.home() / ".proxybridge_pro"
    base.mkdir(parents=True, exist_ok=True)
    return base


DEFAULT_PRESETS: List[Dict[str, Any]] = [
    {
        "id": "preset-lan-8080",
        "name": "LAN Proxy (192.168.1.102:8080)",
        "protocol": "http",
        "host": "192.168.1.102",
        "port": 8080,
        "username": "",
        "password": "",
        "builtin": True,
        "tag": "LAN",
    },
    {
        "id": "preset-v2rayn-socks",
        "name": "v2rayN / Hiddify (SOCKS5)",
        "protocol": "socks",
        "host": "127.0.0.1",
        "port": 10808,
        "username": "",
        "password": "",
        "builtin": True,
        "tag": "Local",
    },
    {
        "id": "preset-v2rayn-http",
        "name": "v2rayN / Hiddify (HTTP)",
        "protocol": "http",
        "host": "127.0.0.1",
        "port": 10809,
        "username": "",
        "password": "",
        "builtin": True,
        "tag": "Local",
    },
    {
        "id": "preset-clash",
        "name": "Clash / Mihomo (SOCKS5)",
        "protocol": "socks",
        "host": "127.0.0.1",
        "port": 7890,
        "username": "",
        "password": "",
        "builtin": True,
        "tag": "Local",
    },
    {
        "id": "preset-nekoray",
        "name": "Nekoray / Nekobox (SOCKS5)",
        "protocol": "socks",
        "host": "127.0.0.1",
        "port": 2080,
        "username": "",
        "password": "",
        "builtin": True,
        "tag": "Local",
    },
    {
        "id": "preset-std-socks",
        "name": "Standard SOCKS5 (1080)",
        "protocol": "socks",
        "host": "127.0.0.1",
        "port": 1080,
        "username": "",
        "password": "",
        "builtin": True,
        "tag": "Standard",
    },
    {
        "id": "preset-std-http",
        "name": "Standard HTTP (8080)",
        "protocol": "http",
        "host": "127.0.0.1",
        "port": 8080,
        "username": "",
        "password": "",
        "builtin": True,
        "tag": "Standard",
    },
    {
        "id": "preset-privoxy",
        "name": "Privoxy HTTP (8118)",
        "protocol": "http",
        "host": "127.0.0.1",
        "port": 8118,
        "username": "",
        "password": "",
        "builtin": True,
        "tag": "Standard",
    },
]


DEFAULT_SETTINGS: Dict[str, Any] = {
    "version": "1.0.0",
    "language": "fa",
    "theme": "dark",
    "ui_mode": "simple",
    "active_preset_id": "preset-lan-8080",
    "presets": DEFAULT_PRESETS,
    "features": {
        "kill_switch": True,
        "dns_leak_protection": True,
        "ad_blocker": True,
        "direct_iran": True,
        "lan_bypass": True,
        "block_quic_on_http": True,
    },
    "dns": {
        "remote_dns": "https://1.1.1.1/dns-query",
        "direct_dns": "8.8.8.8",
    },
    "bypass_apps": [
        "IDMan.exe",
        "AnyDesk.exe",
    ],
    "custom_direct_domains": [],
    "custom_block_domains": [],
    "clash_api_port": 19090,
}


class ConfigManager:
    def __init__(self, data_dir: Path | None = None):
        self.data_dir = data_dir or get_app_data_dir()
        self.settings_path = self.data_dir / "settings.json"
        self.settings = self._load()

    def _deep_merge(self, base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
        result = json.loads(json.dumps(base))
        for k, v in override.items():
            if isinstance(v, dict) and isinstance(result.get(k), dict):
                result[k] = self._deep_merge(result[k], v)
            else:
                result[k] = v
        return result

    def _load(self) -> Dict[str, Any]:
        if not self.settings_path.exists():
            data = json.loads(json.dumps(DEFAULT_SETTINGS))
            self._write(data)
            return data
        try:
            raw = json.loads(self.settings_path.read_text(encoding="utf-8"))
            merged = self._deep_merge(DEFAULT_SETTINGS, raw)
            if not merged.get("presets"):
                merged["presets"] = json.loads(json.dumps(DEFAULT_PRESETS))
            return merged
        except Exception:
            data = json.loads(json.dumps(DEFAULT_SETTINGS))
            self._write(data)
            return data

    def _write(self, data: Dict[str, Any]) -> None:
        self.settings_path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def get_all(self) -> Dict[str, Any]:
        return json.loads(json.dumps(self.settings))

    def save_all(self, new_settings: Dict[str, Any]) -> Dict[str, Any]:
        self.settings = self._deep_merge(DEFAULT_SETTINGS, new_settings)
        self._write(self.settings)
        return self.get_all()

    def get_active_preset(self) -> Dict[str, Any]:
        active_id = self.settings.get("active_preset_id")
        for p in self.settings.get("presets", []):
            if p.get("id") == active_id:
                return p
        return self.settings["presets"][0]

    def add_or_update_preset(self, preset: Dict[str, Any]) -> Dict[str, Any]:
        preset_id = preset.get("id") or f"preset-{uuid.uuid4().hex[:8]}"
        cleaned = {
            "id": preset_id,
            "name": str(preset.get("name", "Custom Proxy")).strip() or "Custom Proxy",
            "protocol": "http" if str(preset.get("protocol", "socks")).lower() == "http" else "socks",
            "host": str(preset.get("host", "127.0.0.1")).strip(),
            "port": int(preset.get("port", 8080)),
            "username": str(preset.get("username", "")).strip(),
            "password": str(preset.get("password", "")),
            "builtin": bool(preset.get("builtin", False)),
            "tag": str(preset.get("tag", "Custom")).strip() or "Custom",
        }
        presets = self.settings.get("presets", [])
        updated = False
        for i, existing in enumerate(presets):
            if existing.get("id") == preset_id:
                presets[i] = cleaned
                updated = True
                break
        if not updated:
            presets.insert(0, cleaned)
        self.settings["presets"] = presets
        self.settings["active_preset_id"] = preset_id
        self._write(self.settings)
        return self.get_all()

    def delete_preset(self, preset_id: str) -> Dict[str, Any]:
        presets = [p for p in self.settings.get("presets", []) if p.get("id") != preset_id]
        if not presets:
            presets = json.loads(json.dumps(DEFAULT_PRESETS))
        self.settings["presets"] = presets
        if self.settings.get("active_preset_id") == preset_id:
            self.settings["active_preset_id"] = presets[0]["id"]
        self._write(self.settings)
        return self.get_all()

    def set_bypass_apps(self, apps: List[str]) -> Dict[str, Any]:
        cleaned = sorted(list({a.strip() for a in apps if a and a.strip()}), key=str.lower)
        self.settings["bypass_apps"] = cleaned
        self._write(self.settings)
        return self.get_all()
