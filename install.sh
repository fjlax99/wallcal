#!/usr/bin/env bash
# WallCal installer for Raspberry Pi OS (64-bit, Bookworm or newer).
#
#   curl -fsSL https://raw.githubusercontent.com/fjlax99/wallcal/main/install.sh | bash
#
# Run it as your normal user (not with sudo). It will ask for your password once.
# Set WALLCAL_NO_REBOOT=1 to skip the reboot at the end.

main() {
set -euo pipefail

REPO_URL="${WALLCAL_REPO:-https://github.com/fjlax99/wallcal.git}"
BRANCH="${WALLCAL_BRANCH:-main}"
INSTALL_DIR="${WALLCAL_DIR:-$HOME/wallcal}"
TIMEZONE="${WALLCAL_TZ:-America/New_York}"

say()  { printf '\n\033[1;34m==> %s\033[0m\n' "$*"; }
warn() { printf '\033[1;33m[!] %s\033[0m\n' "$*"; }
die()  { printf '\033[1;31m[x] %s\033[0m\n' "$*"; exit 1; }

[ "$(id -u)" -ne 0 ] || die "Run this as your normal user, not with sudo (e.g. just: bash install.sh)."
command -v apt-get >/dev/null || die "This installer is for Raspberry Pi OS."
sudo -v || die "Need your password for system setup."
# Keep sudo's password check alive for the whole install (it can take over 15 minutes),
# so the reboot at the end doesn't stop and wait for the password again.
( while kill -0 "$$" 2>/dev/null; do sudo -n true 2>/dev/null; sleep 50; done ) &
SUDO_KEEPALIVE=$!
trap 'kill "$SUDO_KEEPALIVE" 2>/dev/null || true' EXIT

# ------------------------------------------------------------------ packages
say "Installing system packages (this can take 10-15 minutes the first time)"
sudo apt-get update -y
WANT=(
  git python3 python3-venv python3-pip
  wlr-randr wlopm x11-xserver-utils
  fonts-inter fonts-noto-core fonts-noto-color-emoji
  python3-pil python3-flask python3-requests python3-qrcode python3-dateutil
  python3-pyside6.qtcore python3-pyside6.qtgui python3-pyside6.qtqml
  python3-pyside6.qtquick python3-pyside6.qtnetwork
  qml6-module-qtquick qml6-module-qtquick-window qml6-module-qtqml
  qml6-module-qtqml-workerscript qt6-wayland qt6-qpa-plugins
  libheif1
)
AVAILABLE=()
for p in "${WANT[@]}"; do
  if apt-cache show "$p" >/dev/null 2>&1; then AVAILABLE+=("$p"); else warn "Package $p not available here; skipping"; fi
done
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends "${AVAILABLE[@]}"

# ------------------------------------------------------------------ code
SELF_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" 2>/dev/null && pwd || true)"
if [ -n "$SELF_DIR" ] && [ -f "$SELF_DIR/wallcal/app.py" ] && [ "$SELF_DIR" != "$INSTALL_DIR" ] && [ ! -d "$INSTALL_DIR/.git" ]; then
  say "Copying WallCal from $SELF_DIR to $INSTALL_DIR"
  mkdir -p "$INSTALL_DIR"
  cp -a "$SELF_DIR"/. "$INSTALL_DIR"/
elif [ -d "$INSTALL_DIR/.git" ]; then
  say "Updating WallCal in $INSTALL_DIR"
  git -C "$INSTALL_DIR" pull --ff-only
elif [ ! -f "$INSTALL_DIR/wallcal/app.py" ]; then
  say "Downloading WallCal to $INSTALL_DIR"
  git clone --depth 1 -b "$BRANCH" "$REPO_URL" "$INSTALL_DIR"
fi
cd "$INSTALL_DIR"
chmod +x scripts/*.sh update.sh install.sh 2>/dev/null || true

# ------------------------------------------------------------------ python env
say "Setting up Python environment"
[ -d .venv ] || python3 -m venv --system-site-packages .venv
.venv/bin/pip install --upgrade -q -r requirements.txt
.venv/bin/pip install -q pillow-heif 2>/dev/null || warn "iPhone HEIC support not installed (JPEG/PNG still work)"

qt_ok() {
  QT_QPA_PLATFORM=offscreen .venv/bin/python - <<'PY' >/dev/null 2>&1
import sys
from PySide6.QtCore import QUrl, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
app = QGuiApplication(sys.argv)
e = QQmlApplicationEngine()
e.loadData(b"import QtQuick\nimport QtQuick.Window\nWindow { width: 10; height: 10; Rectangle { radius: 3; OpacityAnimator on opacity { to: 1 } } }")
sys.exit(0 if e.rootObjects() else 1)
PY
}
if qt_ok; then
  echo "Qt (PySide6) from Raspberry Pi OS works."
else
  warn "System Qt packages incomplete; installing PySide6 with pip (large download)"
  .venv/bin/pip install -q "PySide6-Essentials>=6.5"
  qt_ok || die "Qt still isn't working. Please report this output."
fi

# ------------------------------------------------------------------ system settings
say "Setting time zone to $TIMEZONE"
sudo timedatectl set-timezone "$TIMEZONE" || warn "Couldn't set time zone"

if command -v raspi-config >/dev/null; then
  say "Turning off screen blanking and enabling desktop auto-login"
  sudo raspi-config nonint do_blanking 1 || warn "Couldn't disable screen blanking"
  sudo raspi-config nonint do_boot_behaviour B4 || warn "Couldn't set desktop auto-login"
else
  warn "raspi-config not found; make sure the Pi boots to the desktop and auto-logs in"
fi

# ------------------------------------------------------------------ services
say "Setting up autostart"
UNIT_DIR="$HOME/.config/systemd/user"
mkdir -p "$UNIT_DIR"
for u in wallcal.service wallcal-web.service; do
  sed "s|@DIR@|$INSTALL_DIR|g" "systemd/$u" > "$UNIT_DIR/$u"
done
# Remove an older desktop-autostart entry if one exists (we use systemd now)
rm -f "$HOME/.config/autostart/wallcal.desktop"
# Start our user services at boot, even before the desktop logs in
sudo loginctl enable-linger "$USER"
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
systemctl --user daemon-reload
systemctl --user enable wallcal.service wallcal-web.service
systemctl --user restart wallcal-web.service || warn "Setup page didn't start yet; it will after the reboot"

IP="$(hostname -I 2>/dev/null | awk '{print $1}')"
say "All done!"
cat <<MSG

  After the reboot the calendar starts by itself.
  On first start it shows a QR code. Scan it with your phone, or open:

      http://${IP:-<pi-address>}:8080

  (Your phone must be on the same Wi-Fi.)

MSG

if [ "${WALLCAL_NO_REBOOT:-0}" = "1" ]; then
  echo "Skipping reboot (WALLCAL_NO_REBOOT=1). Reboot later with: sudo reboot"
else
  echo "Rebooting in 15 seconds... (press Ctrl+C to cancel)"
  sleep 15
  echo "Rebooting now. This window will disconnect; the calendar appears in 1-2 minutes."
  if ! sudo reboot; then
    warn "Couldn't reboot automatically. Please type:  sudo reboot"
  fi
fi
}

main "$@"
