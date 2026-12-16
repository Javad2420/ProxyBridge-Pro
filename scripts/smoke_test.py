import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config_manager import ConfigManager
from app.crypto_backup import decrypt_settings, encrypt_settings
from app.singbox_engine import SingBoxEngine

with tempfile.TemporaryDirectory() as tmp:
    tmp_dir = Path(tmp)
    cfg_mgr = ConfigManager(tmp_dir)
    settings = cfg_mgr.get_all()
    preset = cfg_mgr.get_active_preset()

    assert preset["host"] == "192.168.1.102", f"Expected 192.168.1.102, got {preset['host']}"
    assert preset["port"] == 8080, f"Expected 8080, got {preset['port']}"

    enc = encrypt_settings(settings, "TestPassword123!")
    dec = decrypt_settings(enc, "TestPassword123!")
    assert dec["active_preset_id"] == settings["active_preset_id"]

    engine = SingBoxEngine(tmp_dir)
    sb_cfg = engine.build_config(settings, preset, killswitch_lockdown=False)
    test_cfg_path = tmp_dir / "test_singbox.json"
    test_cfg_path.write_text(json.dumps(sb_cfg, indent=2), encoding="utf-8")

    sb_bin = Path("assets/core/sing-box.exe")
    if sb_bin.exists():
        res = subprocess.run([str(sb_bin), "check", "-c", str(test_cfg_path)], capture_output=True, text=True)
        if res.returncode != 0:
            raise SystemExit(f"sing-box config validation FAILED:\n{res.stderr}\n{res.stdout}")
        print("sing-box check PASSED!")
    else:
        print("sing-box binary not present locally; skipped binary check.")

print("All smoke tests PASSED!")
