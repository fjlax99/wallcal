"""Optional PIN for the phone page.

The PIN is never stored, only a salted PBKDF2 hash in settings.json ("pin_hash").
Remove a forgotten PIN on the Pi with:  ~/wallcal/.venv/bin/python -m wallcal.web.server --clear-pin
"""
import hashlib
import hmac
import os
import re
import secrets
import time

from .. import paths

ITERATIONS = 200_000
PIN_RE = re.compile(r"^\d{4,12}$")
MAX_FAILS = 5            # wrong PINs allowed per address ...
LOCK_SECONDS = 60        # ... before it has to wait this long


def valid_pin(pin):
    return bool(PIN_RE.match(str(pin or "")))


def hash_pin(pin):
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", str(pin).encode(), salt, ITERATIONS)
    return f"pbkdf2_sha256${ITERATIONS}${salt.hex()}${dk.hex()}"


def check_pin(pin, stored):
    try:
        algo, iters, salt, want = stored.split("$")
        if algo != "pbkdf2_sha256":
            return False
        dk = hashlib.pbkdf2_hmac("sha256", str(pin).encode(), bytes.fromhex(salt), int(iters))
        return hmac.compare_digest(dk.hex(), want)
    except (ValueError, AttributeError):
        return False


def fingerprint(stored):
    """Short tag of the current PIN hash; changing the PIN signs out every phone."""
    return hashlib.sha256(stored.encode()).hexdigest()[:16] if stored else ""


def secret_key():
    """Random key for signing the login cookie, kept in ~/.config/wallcal/web_secret (chmod 600)."""
    f = paths.CONFIG_DIR / "web_secret"
    try:
        key = f.read_bytes()
        if len(key) >= 32:
            return key
    except OSError:
        pass
    key = secrets.token_bytes(32)
    paths.CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    fd = os.open(f, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as fh:
        fh.write(key)
    return key


class Limiter:
    """Slow down PIN guessing: MAX_FAILS wrong tries per address, then a LOCK_SECONDS wait."""

    def __init__(self, max_fails=MAX_FAILS, lock_seconds=LOCK_SECONDS, clock=time.monotonic):
        self.max_fails, self.lock_seconds, self.clock = max_fails, lock_seconds, clock
        self._fails = {}

    def wait_left(self, who):
        n, until = self._fails.get(who, (0, 0))
        return max(0, int(until - self.clock() + 0.999)) if n >= self.max_fails else 0

    def failed(self, who):
        n, _ = self._fails.get(who, (0, 0))
        if n >= self.max_fails:        # lock expired: start counting again
            n = 0
        n += 1
        self._fails[who] = (n, self.clock() + self.lock_seconds)

    def ok(self, who):
        self._fails.pop(who, None)
