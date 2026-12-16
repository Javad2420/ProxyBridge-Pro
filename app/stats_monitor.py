import json
import threading
import time
from typing import Any, Dict, List

import requests


class StatsMonitor:
    def __init__(self, clash_port: int = 19090):
        self.clash_port = clash_port
        self.up_bps: int = 0
        self.down_bps: int = 0
        self.total_up: int = 0
        self.total_down: int = 0
        self.connections_count: int = 0
        self.connections: List[Dict[str, Any]] = []
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self, clash_port: int = 19090) -> None:
        self.stop()
        self.clash_port = clash_port
        self.up_bps = 0
        self.down_bps = 0
        self.total_up = 0
        self.total_down = 0
        self.connections = []
        self._stop.clear()
        self._thread = threading.Thread(target=self._poll_loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self.up_bps = 0
        self.down_bps = 0
        self.connections = []
        self.connections_count = 0

    def _poll_loop(self) -> None:
        prev_up = 0
        prev_down = 0
        first = True
        url = f"http://127.0.0.1:{self.clash_port}/connections"

        while not self._stop.is_set():
            try:
                resp = requests.get(url, timeout=1.5)
                if resp.status_code == 200:
                    data = resp.json()
                    cur_up = int(data.get("uploadTotal", 0))
                    cur_down = int(data.get("downloadTotal", 0))
                    if not first:
                        self.up_bps = max(0, cur_up - prev_up)
                        self.down_bps = max(0, cur_down - prev_down)
                    first = False
                    prev_up = cur_up
                    prev_down = cur_down
                    self.total_up = cur_up
                    self.total_down = cur_down

                    raw_conns = data.get("connections") or []
                    self.connections_count = len(raw_conns)
                    parsed = []
                    for c in raw_conns[:60]:
                        meta = c.get("metadata") or {}
                        host = meta.get("host") or meta.get("destinationIP") or "-"
                        port = meta.get("destinationPort") or ""
                        chains = c.get("chains") or []
                        parsed.append(
                            {
                                "id": c.get("id", ""),
                                "process": meta.get("processPath", "").split("\\")[-1] or meta.get("process", "-") or "-",
                                "network": (meta.get("network") or "tcp").upper(),
                                "target": f"{host}:{port}" if port else host,
                                "rule": c.get("rule", ""),
                                "outbound": chains[0] if chains else "-",
                                "up": int(c.get("upload", 0)),
                                "down": int(c.get("download", 0)),
                            }
                        )
                    self.connections = parsed
            except Exception:
                self.up_bps = 0
                self.down_bps = 0
            time.sleep(1.0)

    def snapshot(self) -> Dict[str, Any]:
        return {
            "up_bps": self.up_bps,
            "down_bps": self.down_bps,
            "total_up": self.total_up,
            "total_down": self.total_down,
            "connections_count": self.connections_count,
            "connections": self.connections,
        }
