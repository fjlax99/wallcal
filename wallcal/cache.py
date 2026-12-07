"""Last-good-data cache, so the screen keeps working offline and after a reboot."""
import hashlib
import json
import os
import tempfile
import time

from . import paths


def _path(name):
    return paths.CACHE_DIR / f"{name}.json"


def key_for(text):
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:16]


def write(name, payload):
    paths.ensure_dirs()
    record = {"saved_at": time.time(), "payload": payload}
    fd, tmp = tempfile.mkstemp(dir=paths.CACHE_DIR, prefix=".tmp-")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(record, f)
    os.replace(tmp, _path(name))
    return record["saved_at"]


def read(name):
    """Return (payload, saved_at) or (None, None)."""
    try:
        with open(_path(name), encoding="utf-8") as f:
            record = json.load(f)
        return record["payload"], record["saved_at"]
    except (FileNotFoundError, json.JSONDecodeError, KeyError):
        return None, None


def write_bytes(name, data: bytes):
    paths.ensure_dirs()
    fd, tmp = tempfile.mkstemp(dir=paths.CACHE_DIR, prefix=".tmp-")
    with os.fdopen(fd, "wb") as f:
        f.write(data)
    os.replace(tmp, paths.CACHE_DIR / name)
    return time.time()


def read_bytes(name):
    p = paths.CACHE_DIR / name
    try:
        return p.read_bytes(), p.stat().st_mtime
    except FileNotFoundError:
        return None, None
