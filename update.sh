#!/usr/bin/env bash
# Update WallCal to the latest version: ~/wallcal/update.sh
# Your settings and photos are kept (they live in ~/.config/wallcal and ~/.local/share/wallcal).
set -euo pipefail
cd "$(dirname "$0")"
echo "==> Downloading the latest version"
git pull --ff-only
echo "==> Updating Python packages"
.venv/bin/pip install --upgrade -q -r requirements.txt
mkdir -p "$HOME/.config/systemd/user"
for u in wallcal.service wallcal-web.service; do
  sed "s|@DIR@|$PWD|g" "systemd/$u" > "$HOME/.config/systemd/user/$u"
done
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
systemctl --user daemon-reload
echo "==> Restarting the calendar"
systemctl --user restart wallcal-web.service wallcal.service
echo "Done! The screen will reload in a few seconds."
