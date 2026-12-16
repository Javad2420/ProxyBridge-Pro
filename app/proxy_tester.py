import socket
import struct
import time
from typing import Any, Dict

import requests


def _test_socks5_udp_associate(host: str, port: int, username: str = "", password: str = "", timeout: float = 4.0) -> bool:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(timeout)
    try:
        sock.connect((host, int(port)))
        if username:
            sock.sendall(b"\x05\x02\x00\x02")
        else:
            sock.sendall(b"\x05\x01\x00")
        resp = sock.recv(2)
        if len(resp) < 2 or resp[0] != 0x05:
            return False
        method = resp[1]
        if method == 0x02:
            u = username.encode("utf-8")
            p = password.encode("utf-8")
            sock.sendall(bytes([0x01, len(u)]) + u + bytes([len(p)]) + p)
            auth_resp = sock.recv(2)
            if len(auth_resp) < 2 or auth_resp[1] != 0x00:
                return False
        elif method != 0x00:
            return False

        # RFC 1928 UDP ASSOCIATE (CMD=0x03) with 0.0.0.0:0
        req = b"\x05\x03\x00\x01\x00\x00\x00\x00\x00\x00"
        sock.sendall(req)
        reply = sock.recv(10)
        return len(reply) >= 4 and reply[0] == 0x05 and reply[1] == 0x00
    except Exception:
        return False
    finally:
        try:
            sock.close()
        except Exception:
            pass


def check_tcp_reachable(host: str, port: int, timeout: float = 2.5) -> bool:
    try:
        with socket.create_connection((host, int(port)), timeout=timeout):
            return True
    except Exception:
        return False


def test_proxy(preset: Dict[str, Any]) -> Dict[str, Any]:
    protocol = str(preset.get("protocol", "socks")).lower()
    host = str(preset.get("host", "127.0.0.1")).strip()
    port = int(preset.get("port", 8080))
    username = str(preset.get("username", "")).strip()
    password = str(preset.get("password", ""))

    auth = f"{username}:{password}@" if username else ""
    if protocol == "socks":
        proxy_url = f"socks5h://{auth}{host}:{port}"
    else:
        proxy_url = f"http://{auth}{host}:{port}"

    proxies = {"http": proxy_url, "https": proxy_url}

    result: Dict[str, Any] = {
        "ok": False,
        "latency_ms": None,
        "ip": "-",
        "country": "-",
        "country_code": "",
        "isp": "-",
        "udp_supported": False,
        "error": "",
    }

    # 1. Latency test
    start = time.perf_counter()
    try:
        resp = requests.get(
            "http://cp.cloudflare.com/generate_204",
            proxies=proxies,
            timeout=6,
        )
        elapsed_ms = int((time.perf_counter() - start) * 1000)
        if resp.status_code in (200, 204):
            result["ok"] = True
            result["latency_ms"] = elapsed_ms
        else:
            result["error"] = f"HTTP {resp.status_code}"
            return result
    except Exception as exc:
        result["error"] = str(exc)
        return result

    # 2. Exit IP & Country lookup
    try:
        geo = requests.get(
            "http://ip-api.com/json/?fields=status,country,countryCode,query,isp",
            proxies=proxies,
            timeout=6,
        )
        if geo.status_code == 200:
            data = geo.json()
            if data.get("status") == "success":
                result["ip"] = data.get("query", "-")
                result["country"] = data.get("country", "-")
                result["country_code"] = data.get("countryCode", "")
                result["isp"] = data.get("isp", "-")
    except Exception:
        pass

    # 3. UDP support check (SOCKS5 only; HTTP proxies are TCP-only)
    if protocol == "socks":
        result["udp_supported"] = _test_socks5_udp_associate(host, port, username, password)
    else:
        result["udp_supported"] = False

    return result
