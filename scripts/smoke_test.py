import sys
import json
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.singbox_engine import ProxyNetEngine, ANTI_LOOP_PROCESSES, APP_VERSION
from app.tunnel_plugins import TunnelPluginManager, PLUGIN_PROCESS_NAMES


def main():
    assert APP_VERSION == "1.3.0"
    assert "ProxyNet.exe" in ANTI_LOOP_PROCESSES
    for p in ("warp-plus.exe", "usque.exe", "tor.exe", "lyrebird.exe", "snowflake-client.exe", "psiphon3.exe"):
        assert p in ANTI_LOOP_PROCESSES, f"Missing {p} in ANTI_LOOP_PROCESSES"

    eng = ProxyNetEngine()
    assert eng.settings["auto_reconnect"] is True
    assert eng.settings["traffic_watchdog"] is True
    assert eng.settings["active_provider"] == "custom"

    # Custom HTTP config
    cfg_tun = eng.build_singbox_config(use_tun=True, tun_stack="gvisor")
    assert len(cfg_tun["inbounds"]) >= 2
    assert cfg_tun["inbounds"][0]["stack"] == "gvisor"
    assert cfg_tun["route"]["final"] == "proxy"

    # Upstream override for Tor (must block UDP)
    cfg_tor = eng.build_singbox_config(
        use_tun=True,
        upstream_override={"type": "socks", "host": "127.0.0.1", "port": 10830},
        block_udp=True,
    )
    proxy_out = [o for o in cfg_tor["outbounds"] if o.get("tag") == "proxy"][0]
    assert proxy_out["type"] == "socks" and proxy_out["server_port"] == 10830
    assert any(r.get("network") == "udp" and r.get("outbound") == "block" for r in cfg_tor["route"]["rules"])

    # System proxy fallback
    cfg_sys = eng.build_singbox_config(use_tun=False)
    assert len(cfg_sys["inbounds"]) == 1

    # TunnelPluginManager + torrc generation with mock pt_config.json
    with tempfile.TemporaryDirectory() as td:
        base = Path(td) / "base"
        data = Path(td) / "data"
        pt_dir = data / "plugins" / "tor" / "tor" / "pluggable_transports"
        pt_dir.mkdir(parents=True)
        (data / "plugins" / "tor" / "tor" / "tor.exe").write_bytes(b"MZ")
        (pt_dir / "snowflake-client.exe").write_bytes(b"MZ")
        (pt_dir / "pt_config.json").write_text(json.dumps({
            "pluggableTransports": {
                "snowflake": "ClientTransportPlugin snowflake exec ${pt_path}snowflake-client.exe"
            },
            "bridges": {
                "snowflake": ["snowflake 192.0.2.3:80 2B280B23E1107BB62ABFC40DDCC8824814F80A72"]
            }
        }), encoding="utf-8")
        mgr = TunnelPluginManager(base, data)
        st = mgr.get_status()
        assert st["tor_ready"] is True
        assert st["tor_bridge_counts"]["snowflake"] == 1
        torrc, _ = mgr.build_torrc(10830, {"tor_protocol": "snowflake", "tor_bridges": ""})
        txt = torrc.read_text(encoding="utf-8")
        assert "SocksPort 127.0.0.1:10830" in txt
        assert "UseBridges 1" in txt
        assert "Bridge snowflake " in txt

    print("Smoke test passed successfully for ProxyNet v1.3.0!")


if __name__ == "__main__":
    main()
