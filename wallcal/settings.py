"""Settings shared by the screen app and the phone setup page (one JSON file)."""
import json
import os
import re
import tempfile
import threading

from . import paths

PALETTE = ["#4A90E2", "#9B6DD6", "#E2679A", "#E0A325", "#3BAA7A", "#E5734A", "#4FB3BF", "#7A8699"]

DEFAULTS = {
    # [{"name": "Family", "url": "https://calendar.google.com/...basic.ics",
    #   "color": "#4A90E2", "countdowns": false}]
    "calendars": [],
    "todoist_token": "",
    "todoist_project": "Shopping List",
    "rotation": "none",               # none (landscape) | clockwise | counterclockwise
    "location": "",                   # ZIP code or "City, ST"
    "photo_seconds": 30,
    "night_enabled": True,
    "night_start": "00:00",
    "night_end": "06:00",
    "timezone": "America/New_York",
    "auto_update": True,              # nightly update check (scripts/auto-update.sh)
    "screen_mode": "family",          # family | work
    "feed_url": "",                   # work feed repo, SSH address (git@github.com:OWNER/REPO.git)
    "feed_path": "work-feed.json",    # file inside that repo
    "pin_hash": "",                   # phone page PIN (hashed); empty = no PIN
}

_lock = threading.Lock()
_TIME_RE = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")
_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def load():
    data = dict(DEFAULTS)
    try:
        with open(paths.SETTINGS_FILE, encoding="utf-8") as f:
            stored = json.load(f)
        if isinstance(stored, dict):
            data.update(stored)
    except (FileNotFoundError, json.JSONDecodeError):
        pass
    return normalize(data)


def save(data):
    data = normalize(data)
    paths.ensure_dirs()
    with _lock:
        fd, tmp = tempfile.mkstemp(dir=paths.CONFIG_DIR, prefix=".settings-")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        os.chmod(tmp, 0o600)
        os.replace(tmp, paths.SETTINGS_FILE)
    return data


def normalize(data):
    out = dict(DEFAULTS)
    out.update({k: v for k, v in data.items() if k in DEFAULTS})

    cals = []
    for i, c in enumerate(out.get("calendars") or []):
        if not isinstance(c, dict):
            continue
        url = str(c.get("url", "")).strip()
        if not url:
            continue
        if url.startswith("webcal://"):
            url = "https://" + url[len("webcal://"):]
        color = str(c.get("color", "")).strip()
        if not _COLOR_RE.match(color):
            color = PALETTE[i % len(PALETTE)]
        cals.append({
            "name": str(c.get("name", "")).strip()[:60],
            "url": url,
            "color": color,
            "countdowns": bool(c.get("countdowns", False)),
        })
    out["calendars"] = cals

    out["todoist_token"] = str(out.get("todoist_token") or "").strip()
    out["todoist_project"] = str(out.get("todoist_project") or "").strip() or DEFAULTS["todoist_project"]
    if out.get("rotation") not in ("clockwise", "counterclockwise", "none"):
        out["rotation"] = DEFAULTS["rotation"]
    out["location"] = str(out.get("location") or "").strip()[:100]
    try:
        out["photo_seconds"] = max(5, min(3600, int(out.get("photo_seconds"))))
    except (TypeError, ValueError):
        out["photo_seconds"] = DEFAULTS["photo_seconds"]
    out["night_enabled"] = bool(out.get("night_enabled"))
    out["auto_update"] = bool(out.get("auto_update"))
    if out.get("screen_mode") not in ("family", "work"):
        out["screen_mode"] = "family"
    out["feed_url"] = str(out.get("feed_url") or "").strip()[:300]
    out["feed_path"] = str(out.get("feed_path") or "").strip().lstrip("/")[:200] or DEFAULTS["feed_path"]
    out["pin_hash"] = str(out.get("pin_hash") or "")
    for key in ("night_start", "night_end"):
        val = str(out.get(key) or "")
        m = _TIME_RE.match(val)
        out[key] = f"{int(m.group(1)):02d}:{m.group(2)}" if m else DEFAULTS[key]
    out["timezone"] = str(out.get("timezone") or DEFAULTS["timezone"])
    return out


def is_configured(s):
    """True once the user has saved settings from the phone page at least once
    (or entered a data source). Until then the screen shows the setup QR code."""
    return bool(s["calendars"] or s["todoist_token"] or s["location"]
                or paths.SETTINGS_FILE.exists())
