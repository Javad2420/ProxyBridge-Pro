import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.singbox_engine import ProxyNetEngine, ANTI_LOOP_PROCESSES, APP_VERSION


def main():
    assert APP_VERSION == "1.2.3"
    assert "ProxyNet.exe" in ANTI_LOOP_PROCESSES
    eng = ProxyNetEngine()
    assert eng.settings["auto_reconnect"] is True
    assert eng.settings["traffic_watchdog"] is True
    assert callable(getattr(eng, "check_end_to_end_traffic", None))

    cfg_tun = eng.build_singbox_config(use_tun=True, tun_stack="gvisor")
    assert "inbounds" in cfg_tun and len(cfg_tun["inbounds"]) >= 2
    assert cfg_tun["inbounds"][0]["stack"] == "gvisor"
    assert cfg_tun["log"]["level"] == "info"
    assert "outbounds" in cfg_tun and any(o.get("tag") == "proxy" for o in cfg_tun["outbounds"])
    assert "route" in cfg_tun and cfg_tun["route"].get("final") == "proxy"

    cfg_sys = eng.build_singbox_config(use_tun=False)
    assert len(cfg_sys["inbounds"]) == 1
    print("Smoke test passed successfully for ProxyNet v1.2.3!")


if __name__ == "__main__":
    main()
