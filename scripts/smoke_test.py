import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.singbox_engine import ProxyNetEngine


def main():
    eng = ProxyNetEngine()
    cfg = eng.build_singbox_config()
    assert "inbounds" in cfg and len(cfg["inbounds"]) >= 1
    assert "outbounds" in cfg and any(o.get("tag") == "proxy" for o in cfg["outbounds"])
    assert "route" in cfg and cfg["route"].get("final") == "proxy"
    print("Smoke test passed successfully for ProxyNet v1.2.1!")


if __name__ == "__main__":
    main()
