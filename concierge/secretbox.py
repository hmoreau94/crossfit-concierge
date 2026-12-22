"""Encrypts the Deciplus passwords stored in SQLite (Fernet: AES-128-CBC + HMAC).

The key comes from CONCIERGE_SECRET_KEY or, by default, a file next to the database that is created once.
That protects database copies and backups; it does not protect against someone who can read the whole data folder.
"""
import os
from pathlib import Path

from cryptography.fernet import Fernet


class Box:
    def __init__(self, key: bytes):
        self._f = Fernet(key)

    def encrypt(self, text: str) -> bytes:
        return self._f.encrypt(text.encode())

    def decrypt(self, blob: bytes) -> str:
        return self._f.decrypt(bytes(blob)).decode()


def load_box(data_dir: Path) -> Box:
    env = os.environ.get("CONCIERGE_SECRET_KEY")
    if env:
        return Box(env.encode())
    path = Path(data_dir) / "secret.key"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as f:
            f.write(Fernet.generate_key())
    return Box(path.read_bytes().strip())
