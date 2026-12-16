import os
import sys
from pathlib import Path
from typing import Any, Dict, List

# Configure WebView2 data directory BEFORE importing webview
# Prevents permission errors when running as Administrator from Program Files
from app.config_manager import ConfigManager, get_app_data_dir

DATA_DIR = get_app_data_dir()
os.environ["WEBVIEW2_USER_DATA_FOLDER"] = str(DATA_DIR / "webview2")

import webview

from app.crypto_backup import decrypt_settings, encrypt_settings
from app.process_scanner import scan_apps
from app.proxy_tester import test_proxy
from app.singbox_engine import SingBoxEngine, get_resource_root
from app.stats_monitor import StatsMonitor


class BridgeAPI:
    def __init__(self):
        self.cfg = ConfigManager(DATA_DIR)
        self.engine = SingBoxEngine(DATA_DIR)
        self.stats = StatsMonitor(int(self.cfg.settings.get("clash_api_port", 19090)))
        self._window = None

    def set_window(self, window) -> None:
        self._window = window

    # --- Settings & Presets ---
    def get_settings(self) -> Dict[str, Any]:
        return self.cfg.get_all()

    def save_settings(self, new_settings: Dict[str, Any]) -> Dict[str, Any]:
        saved = self.cfg.save_all(new_settings)
        # If currently connected, hot-reconnect so new rules take effect immediately
        if self.engine.status in ("connected", "killswitch_triggered"):
            preset = self.cfg.get_active_preset()
            self.engine.connect(saved, preset)
        return saved

    def save_preset(self, preset: Dict[str, Any]) -> Dict[str, Any]:
        return self.cfg.add_or_update_preset(preset)

    def delete_preset(self, preset_id: str) -> Dict[str, Any]:
        return self.cfg.delete_preset(preset_id)

    def set_active_preset(self, preset_id: str) -> Dict[str, Any]:
        s = self.cfg.get_all()
        s["active_preset_id"] = preset_id
        saved = self.cfg.save_all(s)
        if self.engine.status in ("connected", "killswitch_triggered"):
            self.engine.connect(saved, self.cfg.get_active_preset())
        return saved

    # --- Connection Control ---
    def connect(self) -> Dict[str, Any]:
        settings = self.cfg.get_all()
        preset = self.cfg.get_active_preset()
        res = self.engine.connect(settings, preset)
        if res.get("status") == "connected":
            self.stats.start(int(settings.get("clash_api_port", 19090)))
        return res

    def disconnect(self) -> Dict[str, Any]:
        self.stats.stop()
        return self.engine.disconnect()

    def get_status(self) -> Dict[str, Any]:
        st = self.engine.get_status()
        st["stats"] = self.stats.snapshot()
        return st

    def get_logs(self) -> List[str]:
        return self.engine.get_recent_logs(100)

    # --- Proxy Tester ---
    def test_preset(self, preset: Dict[str, Any]) -> Dict[str, Any]:
        return test_proxy(preset)

    # --- App Bypass ---
    def scan_apps(self) -> List[Dict[str, Any]]:
        return scan_apps()

    def save_bypass_apps(self, apps: List[str]) -> Dict[str, Any]:
        saved = self.cfg.set_bypass_apps(apps)
        if self.engine.status in ("connected", "killswitch_triggered"):
            self.engine.connect(saved, self.cfg.get_active_preset())
        return saved

    # --- Rule Sets ---
    def update_rules(self) -> Dict[str, Any]:
        preset = self.cfg.get_active_preset() if self.engine.status == "connected" else None
        return self.engine.update_rule_sets(preset)

    # --- Encrypted Backup ---
    def export_encrypted_backup(self, password: str) -> Dict[str, Any]:
        if not self._window:
            return {"ok": False, "error": "Window not ready"}
        try:
            encrypted = encrypt_settings(self.cfg.get_all(), password)
            file_path = self._window.create_file_dialog(
                webview.SAVE_DIALOG,
                save_filename="ProxyBridgePro-Backup.pbbackup",
                file_types=("ProxyBridge Encrypted Backup (*.pbbackup)", "All files (*.*)"),
            )
            if not file_path:
                return {"ok": False, "cancelled": True}
            target = file_path[0] if isinstance(file_path, (list, tuple)) else file_path
            Path(target).write_text(encrypted, encoding="utf-8")
            return {"ok": True, "path": str(target)}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def import_encrypted_backup(self, password: str) -> Dict[str, Any]:
        if not self._window:
            return {"ok": False, "error": "Window not ready"}
        try:
            file_path = self._window.create_file_dialog(
                webview.OPEN_DIALOG,
                allow_multiple=False,
                file_types=("ProxyBridge Encrypted Backup (*.pbbackup)", "All files (*.*)"),
            )
            if not file_path:
                return {"ok": False, "cancelled": True}
            target = file_path[0] if isinstance(file_path, (list, tuple)) else file_path
            raw = Path(target).read_text(encoding="utf-8")
            restored = decrypt_settings(raw, password)
            saved = self.cfg.save_all(restored)
            return {"ok": True, "settings": saved}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def shutdown(self) -> None:
        self.stats.stop()
        self.engine.disconnect()


def main() -> None:
    api = BridgeAPI()
    web_dir = get_resource_root() / "web"
    index_file = web_dir / "index.html"

    window = webview.create_window(
        title="ProxyBridge Pro",
        url=index_file.as_uri(),
        js_api=api,
        width=1120,
        height=740,
        min_size=(900, 620),
        background_color="#0f172a",
    )
    api.set_window(window)

    def on_closing():
        api.shutdown()

    window.events.closing += on_closing
    webview.start(debug=False)


if __name__ == "__main__":
    main()
