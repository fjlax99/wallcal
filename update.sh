#!/usr/bin/env bash
# Update WallCal to the latest version now: ~/wallcal/update.sh
# Your settings and photos are kept (they live in ~/.config/wallcal and ~/.local/share/wallcal).
# (Nightly automatic updates do the same thing, with extra safety checks: scripts/auto-update.sh)

main() {   # wrapped in a function so the pull below can't change this script mid-run
set -euo pipefail
cd "$(dirname "$0")"
DATA="${XDG_DATA_HOME:-$HOME/.local/share}/wallcal"
mkdir -p "$DATA"
exec 9>"$DATA/update.lock"
flock -n 9 || { echo "An update is already running; try again in a few minutes."; exit 1; }

echo "==> Downloading the latest version"
git pull --ff-only
# shellcheck source=scripts/lib-update.sh
. scripts/lib-update.sh
echo "==> Updating Python packages"
wallcal_pip_sync "$PWD"
wallcal_install_units "$PWD"
echo "==> Restarting the calendar"
wallcal_restart
rm -f "$DATA/update-bad-commit"   # a manual update clears the "skip this version" note
echo "Done! The screen will reload in a few seconds."
}

main "$@"
