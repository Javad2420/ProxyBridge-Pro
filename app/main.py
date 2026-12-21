import os
import sys
import json
import threading
import webview

try:
    import pystray
    from PIL import Image
    HAS_TRAY = True
except Exception:
    HAS_TRAY = False

from app.singbox_engine import ProxyNetEngine, get_base_dir

try:
    from app.process_scanner import list_running_processes
except Exception:
    def list_running_processes():
        return ["chrome.exe", "msedge.exe", "firefox.exe", "Telegram.exe", "IDMan.exe"]


class ProxyNetApi:
    def __init__(self, engine: ProxyNetEngine):
        self.engine = engine
        self.window = None

    def set_window(self, window):
        self.window = window

    def get_state(self):
        return self.engine.get_full_state()

    def connect(self):
        return self.engine.connect()

    def connect_provider(self, provider, extra_settings=None):
        return self.engine.connect_provider(provider, extra_settings)

    def get_plugins_status(self):
        return {
            "status": self.engine.plugins.get_status(),
            "logs": self.engine.plugins.get_logs(max_lines=40),
        }

    def open_plugins_folder(self):
        p = self.engine.plugins.user_plugins_dir
        p.mkdir(parents=True, exist_ok=True)
        try:
            if os.name == "nt":
                os.startfile(str(p))
        except Exception:
            pass
        return str(p)

    def disconnect(self):
        return self.engine.disconnect()

    def save_settings(self, settings_dict):
        return self.engine.save_settings(settings_dict)

    def test_geoip(self):
        if self.engine.get_full_state().get("status") == "connected":
            return self.engine.detect_exit_geoip()
        ok, ms = self.engine.check_upstream_reachable(timeout=3.5)
        return {
            "reachable": ok,
            "ping_ms": ms,
            "message": f"پروکسی در دسترس است ({ms} ms)" if ok else "پروکسی پاسخ نمی‌دهد"
        }

    def run_diagnostics(self):
        return self.engine.run_self_diagnostics()

    def get_logs(self):
        return self.engine.get_diagnostic_logs()

    def get_processes(self):
        return list_running_processes()

    def hide_to_tray(self):
        if self.window:
            try:
                self.window.hide()
            except Exception:
                pass
        return True


class TrayController:
    def __init__(self, engine: ProxyNetEngine, api: ProxyNetApi):
        self.engine = engine
        self.api = api
        self.icon = None
        self._exit_requested = False

    @property
    def exit_requested(self):
        return self._exit_requested

    def _load_tray_image(self):
        icon_path = get_base_dir() / "assets" / "icon.ico"
        if icon_path.exists():
            try:
                return Image.open(str(icon_path))
            except Exception:
                pass
        return Image.new("RGBA", (64, 64), (14, 165, 233, 255))

    def _status_label(self, _item=None):
        st = self.engine.get_full_state()
        status = st.get("status", "disconnected")
        geo = st.get("geo", {})
        if status == "connected":
            prov = st.get("active_provider_label") or ""
            country = geo.get("country_name_fa") or "متصل"
            ip = geo.get("ip", "---")
            return f"وضعیت: متصل ({prov}) | {country} ({ip})"
        elif status == "reconnecting":
            att = st.get("reconnect_attempt", 1)
            return f"وضعیت: تلاش مجدد نامحدود ({att})..."
        elif status == "connecting":
            return "وضعیت: در حال اتصال..."
        return "وضعیت: قطع (Disconnected)"

    def _toggle_label(self, _item=None):
        status = self.engine.get_full_state().get("status", "disconnected")
        if status in ("connected", "connecting", "reconnecting"):
            return "قطع اتصال پروکسی"
        return "اتصال به پروکسی"

    def _ks_checked(self, _item=None):
        return bool(self.engine.get_full_state().get("settings", {}).get("kill_switch", False))

    def _startup_checked(self, _item=None):
        return bool(self.engine.get_full_state().get("settings", {}).get("start_with_windows", False))

    def _on_toggle_connect(self, icon, item):
        status = self.engine.get_full_state().get("status", "disconnected")
        if status in ("connected", "connecting", "reconnecting"):
            threading.Thread(target=self.engine.disconnect, daemon=True).start()
        else:
            threading.Thread(target=self.engine.connect, daemon=True).start()

    def _on_refresh_geo(self, icon, item):
        threading.Thread(target=self.api.test_geoip, daemon=True).start()

    def _on_toggle_ks(self, icon, item):
        cur = self._ks_checked()
        self.engine.save_settings({"kill_switch": not cur})

    def _on_toggle_startup(self, icon, item):
        cur = self._startup_checked()
        self.engine.save_settings({"start_with_windows": not cur})

    def _on_show_window(self, icon=None, item=None):
        if self.api.window:
            try:
                self.api.window.show()
                self.api.window.restore()
            except Exception:
                pass

    def _on_exit_app(self, icon=None, item=None):
        self._exit_requested = True
        try:
            self.engine.shutdown()
        except Exception:
            pass
        if self.icon:
            try:
                self.icon.stop()
            except Exception:
                pass
        if self.api.window:
            try:
                self.api.window.destroy()
            except Exception:
                pass
        os._exit(0)

    def update_state(self, state: dict):
        if not self.icon:
            return
        try:
            status = state.get("status", "disconnected")
            geo = state.get("geo", {})
            if status == "connected":
                country = geo.get("country_name_fa") or ""
                ip = geo.get("ip", "")
                self.icon.title = f"ProxyNet — متصل ({country} {ip})".strip()[:63]
            elif status == "reconnecting":
                att = state.get("reconnect_attempt", 1)
                self.icon.title = f"ProxyNet — تلاش مجدد نامحدود ({att})..."[:63]
            else:
                self.icon.title = "ProxyNet — قطع"
            self.icon.update_menu()
        except Exception:
            pass

    def start(self):
        if not HAS_TRAY:
            return
        menu = pystray.Menu(
            pystray.MenuItem(self._status_label, None, enabled=False),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(self._toggle_label, self._on_toggle_connect, default=True),
            pystray.MenuItem("به‌روزرسانی IP و کشور", self._on_refresh_geo),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Kill Switch (محافظت از نشت IP)", self._on_toggle_ks, checked=self._ks_checked),
            pystray.MenuItem("اجرا هنگام شروع ویندوز", self._on_toggle_startup, checked=self._startup_checked),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("باز کردن پنجره ProxyNet", self._on_show_window),
            pystray.MenuItem("خروج کامل از برنامه", self._on_exit_app)
        )
        self.icon = pystray.Icon(
            "ProxyNet",
            self._load_tray_image(),
            "ProxyNet — آماده اتصال",
            menu
        )
        threading.Thread(target=self.icon.run, daemon=True).start()


def main():
    start_minimized = "--minimized" in sys.argv
    base_dir = get_base_dir()
    html_path = base_dir / "web" / "index.html"

    tray_holder = {"ctrl": None}
    api_holder = {"api": None}

    def handle_state_change(state: dict):
        if tray_holder["ctrl"]:
            tray_holder["ctrl"].update_state(state)
        win = api_holder["api"].window if api_holder["api"] else None
        if win:
            try:
                payload = json.dumps(state, ensure_ascii=False)
                win.evaluate_js(f"window.__onBackendState && window.__onBackendState({payload});")
            except Exception:
                pass

    engine = ProxyNetEngine(on_state_change=handle_state_change)
    api = ProxyNetApi(engine)
    api_holder["api"] = api

    tray = TrayController(engine, api)
    tray_holder["ctrl"] = tray
    tray.start()

    window = webview.create_window(
        title="ProxyNet v1.3.0",
        url=html_path.as_uri(),
        js_api=api,
        width=1000,
        height=700,
        min_size=(860, 600),
        hidden=start_minimized
    )
    api.set_window(window)

    def on_closing():
        if tray.exit_requested:
            return True
        if HAS_TRAY and engine.get_full_state().get("settings", {}).get("minimize_to_tray", True):
            try:
                window.hide()
            except Exception:
                pass
            return False
        engine.shutdown()
        return True

    window.events.closing += on_closing

    def on_loaded():
        st = engine.get_full_state()
        handle_state_change(st)
        if st.get("settings", {}).get("auto_connect_on_launch", False):
            threading.Thread(target=engine.connect, daemon=True).start()

    window.events.loaded += on_loaded
    webview.start()


if __name__ == "__main__":
    main()
