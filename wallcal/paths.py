"""Where WallCal keeps its settings, cache and photos on the Pi."""
import os
from pathlib import Path

_home = Path(os.environ.get("WALLCAL_HOME", "")) if os.environ.get("WALLCAL_HOME") else None

if _home:
    CONFIG_DIR = _home / "config"
    DATA_DIR = _home / "data"
else:
    CONFIG_DIR = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "wallcal"
    DATA_DIR = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "wallcal"

SETTINGS_FILE = CONFIG_DIR / "settings.json"
CACHE_DIR = DATA_DIR / "cache"
PHOTOS_DIR = DATA_DIR / "photos"
THUMBS_DIR = DATA_DIR / "thumbs"
STATUS_FILE = DATA_DIR / "status.json"
QR_FILE = DATA_DIR / "setup-qr.png"
UPDATE_STATUS_FILE = DATA_DIR / "update-status.json"   # written by scripts/auto-update.sh
APP_DIR = Path(__file__).resolve().parent.parent

WEB_PORT = int(os.environ.get("WALLCAL_PORT", "8080"))


def ensure_dirs():
    for d in (CONFIG_DIR, DATA_DIR, CACHE_DIR, PHOTOS_DIR, THUMBS_DIR):
        d.mkdir(parents=True, exist_ok=True)
