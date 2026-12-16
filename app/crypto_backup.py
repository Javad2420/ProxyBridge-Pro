import base64
import json
import os
from typing import Any, Dict

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives import hashes

MAGIC_HEADER = "PROXYBRIDGE_PRO_ENCRYPTED_BACKUP_V1"
PBKDF2_ITERATIONS = 200_000


def _derive_key(password: str, salt: bytes) -> bytes:
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=PBKDF2_ITERATIONS,
    )
    return kdf.derive(password.encode("utf-8"))


def encrypt_settings(settings: Dict[str, Any], password: str) -> str:
    if not password or len(password) < 4:
        raise ValueError("Password must be at least 4 characters long.")
    salt = os.urandom(16)
    nonce = os.urandom(12)
    key = _derive_key(password, salt)
    aesgcm = AESGCM(key)
    plaintext = json.dumps(settings, ensure_ascii=False).encode("utf-8")
    ciphertext = aesgcm.encrypt(nonce, plaintext, MAGIC_HEADER.encode("utf-8"))

    envelope = {
        "format": MAGIC_HEADER,
        "kdf": "PBKDF2-HMAC-SHA256",
        "iterations": PBKDF2_ITERATIONS,
        "cipher": "AES-256-GCM",
        "salt": base64.b64encode(salt).decode("ascii"),
        "nonce": base64.b64encode(nonce).decode("ascii"),
        "payload": base64.b64encode(ciphertext).decode("ascii"),
    }
    return json.dumps(envelope, indent=2)


def decrypt_settings(backup_text: str, password: str) -> Dict[str, Any]:
    if not password:
        raise ValueError("Password is required.")
    try:
        envelope = json.loads(backup_text)
    except Exception as exc:
        raise ValueError("Invalid backup file format.") from exc

    if envelope.get("format") != MAGIC_HEADER:
        raise ValueError("Unrecognized backup format header.")

    try:
        salt = base64.b64decode(envelope["salt"])
        nonce = base64.b64decode(envelope["nonce"])
        ciphertext = base64.b64decode(envelope["payload"])
        key = _derive_key(password, salt)
        aesgcm = AESGCM(key)
        plaintext = aesgcm.decrypt(nonce, ciphertext, MAGIC_HEADER.encode("utf-8"))
        return json.loads(plaintext.decode("utf-8"))
    except Exception as exc:
        raise ValueError("Incorrect password or corrupted backup file.") from exc
