#!/usr/bin/env bash
# Nightly automatic update, run by wallcal-update.timer (3 AM, during night mode).
#
#   * Only updates when GitHub (origin/main) has new commits; otherwise does nothing.
#   * Never resets or discards local work: if files were edited on the Pi, or the
#     update isn't a simple fast-forward, it skips and says why.
#   * Checks the new version (off-screen self-test) before restarting into it, then
#     checks the phone page and screen really come back. If not, it goes back to the
#     previous version and remembers the bad one, so it isn't retried until a newer
#     version appears.
#   * Respects the "Automatic updates" switch on the phone page.
#
# Results go to ~/.local/share/wallcal/update-status.json (shown on the phone page)
# and the journal:  journalctl --user -u wallcal-update

main() {   # wrapped in a function so updating this file can't change it mid-run
set -uo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DATA="${WALLCAL_DATA_DIR:-${XDG_DATA_HOME:-$HOME/.local/share}/wallcal}"
SETTINGS="${WALLCAL_SETTINGS:-${XDG_CONFIG_HOME:-$HOME/.config}/wallcal/settings.json}"
PORT="${WALLCAL_PORT:-8080}"
WEB_TIMEOUT="${WALLCAL_WEB_TIMEOUT:-60}"            # seconds to wait for the phone page
STATUS_JSON="$DATA/status.json"
UPDATE_JSON="$DATA/update-status.json"
BAD_FILE="$DATA/update-bad-commit"
HEALTH_TIMEOUT="${WALLCAL_HEALTH_TIMEOUT:-180}"   # seconds to wait for the screen to come back
SETTLE="${WALLCAL_HEALTH_SETTLE:-30}"             # ...and to keep running after that
BRANCH="main"

mkdir -p "$DATA"
cd "$DIR" || exit 1
# shellcheck source=scripts/lib-update.sh
. "$DIR/scripts/lib-update.sh"
wallcal_systemd_env

log() { echo "[wallcal-update] $*"; }

# record RESULT MESSAGE: save the outcome for the phone page's Status box
record() {
  log "$1: $2"
  python3 - "$UPDATE_JSON" "$1" "$2" <<'PY'
import json, os, sys, time
path, result, message = sys.argv[1:4]
try:
    data = json.load(open(path))
except Exception:
    data = {}
data.update({"last_check": time.time(), "last_result": result, "last_message": message})
if result in ("updated", "rolled-back"):
    data["last_change"] = time.time()
tmp = path + ".tmp"
with open(tmp, "w") as f:
    json.dump(data, f)
os.replace(tmp, path)
PY
}

short() { git rev-parse --short "$1" 2>/dev/null || echo "$1"; }

# json_get FILE KEY -> prints the value (empty if missing)
json_get() {
  python3 - "$1" "$2" <<'PY'
import json, sys
try:
    v = json.load(open(sys.argv[1])).get(sys.argv[2])
except Exception:
    v = None
print("" if v is None else v)
PY
}

screen_was_healthy() {
  # The screen app writes a heartbeat to status.json every minute (night mode too).
  local t
  t="$(json_get "$STATUS_JSON" time)"
  [ -n "$t" ] && python3 -c "import sys,time; sys.exit(0 if time.time()-float('$t') < 180 else 1)"
}

phone_page_ok() {
  local i
  for i in $(seq 1 "$WEB_TIMEOUT"); do
    curl -fsS -m 5 -o /dev/null "http://127.0.0.1:$PORT/api/status" && return 0
    sleep 1
  done
  return 1
}

screen_ok() {
  # started_at (written once the screen layout has loaded) must be newer than our restart,
  # and the same process must still be running a little later.
  local since="$1" deadline started pid main
  deadline=$(( $(date +%s) + HEALTH_TIMEOUT ))
  while [ "$(date +%s)" -lt "$deadline" ]; do
    started="$(json_get "$STATUS_JSON" started_at)"
    if [ -n "$started" ] && python3 -c "import sys; sys.exit(0 if float('$started') >= $since else 1)"; then
      pid="$(json_get "$STATUS_JSON" pid)"
      sleep "$SETTLE"
      main="$(systemctl --user show -p MainPID --value wallcal.service 2>/dev/null)"
      systemctl --user is-active --quiet wallcal.service && [ "$pid" = "$main" ] && return 0
      return 1
    fi
    sleep 3
  done
  return 1
}

rollback() {   # rollback REASON
  local reason="$1"
  log "Problem with $(short "$NEW"): $reason. Going back to $(short "$PREV")."
  echo "$NEW" > "$BAD_FILE"
  # --keep moves back without touching any local edits (there are none: we checked).
  if ! git reset -q --keep "$PREV"; then
    record "error" "Version $(short "$NEW") failed ($reason) and going back to $(short "$PREV") also failed. Run ~/wallcal/update.sh or ask for help."
    exit 1
  fi
  . "$DIR/scripts/lib-update.sh"
  wallcal_pip_sync "$DIR" || log "pip install during rollback had problems"
  wallcal_install_units "$DIR"
  wallcal_restart
  record "rolled-back" "Version $(short "$NEW") didn't work ($reason), so the calendar went back to $(short "$PREV"). It will try again when a newer version is published."
  exit 1
}

# ------------------------------------------------------------------ one at a time
exec 9>"$DATA/update.lock"
if ! flock -n 9; then
  log "Another update is already running; skipping."
  exit 0
fi

# ------------------------------------------------------------------ switched off?
enabled="$(python3 - "$SETTINGS" <<'PY'
import json, sys
try:
    print("1" if json.load(open(sys.argv[1])).get("auto_update", True) else "0")
except Exception:
    print("1")
PY
)"
if [ "$enabled" != "1" ]; then
  record "disabled" "Automatic updates are turned off on the phone page."
  exit 0
fi

# ------------------------------------------------------------------ anything new?
if ! git fetch -q origin "$BRANCH" 2>/dev/null; then
  record "error" "Couldn't reach GitHub to check for updates. Will try again tomorrow night."
  exit 0
fi
PREV="$(git rev-parse HEAD)"
NEW="$(git rev-parse "origin/$BRANCH")"

if [ "$PREV" = "$NEW" ]; then
  record "up-to-date" "Already up to date ($(short "$PREV"))."
  exit 0
fi
if [ -f "$BAD_FILE" ] && [ "$(cat "$BAD_FILE")" = "$NEW" ]; then
  record "skipped" "Version $(short "$NEW") failed before, so it was skipped. Waiting for a newer one."
  exit 0
fi

# ------------------------------------------------------------------ safe to update?
current_branch="$(git rev-parse --abbrev-ref HEAD)"
if [ "$current_branch" != "$BRANCH" ]; then
  record "skipped" "The Pi is on branch '$current_branch', not '$BRANCH'. Not updating automatically."
  exit 0
fi
if [ -n "$(git status --porcelain --untracked-files=no)" ]; then
  record "skipped" "Files in ~/wallcal were changed on the Pi, so automatic update was skipped (nothing was touched). Run 'git -C ~/wallcal status' to see them."
  exit 0
fi
if ! git merge-base --is-ancestor HEAD "origin/$BRANCH"; then
  record "skipped" "The Pi's copy has its own changes that aren't on GitHub (not a fast-forward), so automatic update was skipped (nothing was touched)."
  exit 0
fi

# ------------------------------------------------------------------ update
was_healthy=0
screen_was_healthy && was_healthy=1
log "Updating $(short "$PREV") -> $(short "$NEW") (screen healthy before: $was_healthy)"

if ! git merge -q --ff-only "origin/$BRANCH"; then
  record "skipped" "Couldn't apply the update cleanly (git refused), so nothing was changed."
  exit 0
fi
. "$DIR/scripts/lib-update.sh"   # the new version's helpers

wallcal_pip_sync "$DIR" || rollback "installing Python packages failed"
wallcal_selftest "$DIR" || rollback "it failed its self-test"

wallcal_install_units "$DIR"
restart_at="$(date +%s)"
wallcal_restart

phone_page_ok || rollback "the phone setup page didn't come back"
if [ "$was_healthy" = "1" ]; then
  screen_ok "$restart_at" || rollback "the screen app didn't start"
else
  log "Screen wasn't running before the update, so only the phone page and self-test were checked."
fi

rm -f "$BAD_FILE"
record "updated" "Updated from $(short "$PREV") to $(short "$NEW")."
exit 0
}

main "$@"
