# Shared steps for update.sh, scripts/auto-update.sh and install.sh.
# Source this file; don't run it. Every function takes the install directory.

WALLCAL_UNITS=(wallcal.service wallcal-web.service wallcal-update.service wallcal-update.timer)

wallcal_systemd_env() {
  export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
}

# Write the systemd user units (with the real install path) and enable them.
wallcal_install_units() {
  local dir="$1" unit_dir="$HOME/.config/systemd/user" u
  mkdir -p "$unit_dir"
  for u in "${WALLCAL_UNITS[@]}"; do
    sed "s|@DIR@|$dir|g" "$dir/systemd/$u" > "$unit_dir/$u"
  done
  wallcal_systemd_env
  systemctl --user daemon-reload
  systemctl --user enable wallcal.service wallcal-web.service >/dev/null 2>&1
  systemctl --user enable --now wallcal-update.timer >/dev/null 2>&1
}

# Install Python packages the current version needs. No --upgrade, so a nightly
# run never pulls in surprise new versions of libraries by itself.
wallcal_pip_sync() {
  local dir="$1"
  "$dir/.venv/bin/pip" install -q -r "$dir/requirements.txt"
}

wallcal_restart() {
  wallcal_systemd_env
  systemctl --user restart wallcal-web.service wallcal.service
}

# Load both screen layouts (family and work) off-screen with sample data. Exit 0 = they work.
wallcal_selftest() {
  local dir="$1" tmp rc
  tmp="$(mktemp -d)"
  (cd "$dir" && export WALLCAL_HOME="$tmp" QT_QPA_PLATFORM=offscreen &&
     timeout 180 "${WALLCAL_PY:-$dir/.venv/bin/python}" -m wallcal.app --selftest &&
     timeout 180 "${WALLCAL_PY:-$dir/.venv/bin/python}" -m wallcal.app --selftest --demo work)
  rc=$?
  rm -rf "$tmp"
  return $rc
}
