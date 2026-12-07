#!/usr/bin/env bash
# Waits for the Pi's desktop to be up, then runs the calendar screen.
# Started by the wallcal.service systemd user service (which restarts it if it ever exits).
set -u
DIR="$(cd "$(dirname "$0")/.." && pwd)"
RUNTIME="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
export XDG_RUNTIME_DIR="$RUNTIME"

find_wayland() {
  for s in "$RUNTIME"/wayland-*; do
    [ -S "$s" ] && { basename "$s"; return 0; }
  done
  return 1
}

echo "Waiting for the desktop session..."
for _ in $(seq 1 900); do
  if WL="$(find_wayland)"; then
    export WAYLAND_DISPLAY="$WL"
    export QT_QPA_PLATFORM="wayland"
    unset DISPLAY
    break
  fi
  if [ -S /tmp/.X11-unix/X0 ]; then
    sleep 3
    if WL="$(find_wayland)"; then continue; fi   # it was Xwayland starting; loop again
    export DISPLAY=":0"
    export XAUTHORITY="${XAUTHORITY:-$HOME/.Xauthority}"
    export QT_QPA_PLATFORM="xcb"
    break
  fi
  sleep 1
done

if [ -z "${WAYLAND_DISPLAY:-}" ] && [ -z "${DISPLAY:-}" ]; then
  echo "No desktop session found yet; will retry." >&2
  exit 1
fi

sleep 3  # let the desktop finish starting
echo "Starting WallCal on ${WAYLAND_DISPLAY:-$DISPLAY}"
exec "$DIR/.venv/bin/python" -m wallcal.app
