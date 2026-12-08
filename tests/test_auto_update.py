"""Scenario tests for scripts/auto-update.sh, using a local 'origin' repo and shims
for systemctl / curl / pip / the self-test, so no Pi or network is needed."""
import json
import os
import shutil
import subprocess
import textwrap
import time
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
FILES = ["scripts/auto-update.sh", "scripts/lib-update.sh", "requirements.txt",
         "systemd/wallcal.service", "systemd/wallcal-web.service",
         "systemd/wallcal-update.service", "systemd/wallcal-update.timer"]

pytestmark = pytest.mark.skipif(shutil.which("flock") is None, reason="needs flock")


def sh(*args, cwd=None, env=None, check=True):
    return subprocess.run(args, cwd=cwd, env=env, check=check, capture_output=True, text=True)


def git(cwd, *args):
    return sh("git", "-c", "user.name=t", "-c", "user.email=t@t", *args, cwd=cwd).stdout.strip()


SHIM_SYSTEMCTL = r"""#!/usr/bin/env bash
echo "systemctl $*" >> "$SHIM_LOG"
args=" $* "
if [[ "$args" == *" restart "* ]] && [ "${SHIM_SCREEN_OK:-1}" = "1" ]; then
  python3 - "$WALLCAL_DATA_DIR/status.json" <<'PY'
import json, sys, time
json.dump({"time": time.time(), "started_at": time.time() + 1, "pid": 4242}, open(sys.argv[1], "w"))
PY
fi
if [[ "$args" == *" show "* ]]; then echo 4242; fi
exit 0
"""

SHIM_CURL = """#!/usr/bin/env bash
[ "${SHIM_WEB_OK:-1}" = "1" ]
"""

SHIM_SELFTEST = """#!/usr/bin/env bash
echo "selftest $*" >> "$SHIM_LOG"
exit "${SHIM_SELFTEST_RC:-0}"
"""


@pytest.fixture
def world(tmp_path):
    origin = tmp_path / "origin.git"
    seed = tmp_path / "seed"
    pi = tmp_path / "pi"
    bin_ = tmp_path / "bin"
    data = tmp_path / "data"
    for d in (seed, bin_, data):
        d.mkdir()

    sh("git", "init", "-q", "--bare", "-b", "main", str(origin))
    sh("git", "clone", "-q", str(origin), str(seed))
    for f in FILES:
        (seed / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / f, seed / f)
    (seed / ".gitignore").write_text(".venv/\n")
    (seed / "app.txt").write_text("v1\n")
    git(seed, "add", "-A")
    git(seed, "commit", "-q", "-m", "v1")
    git(seed, "push", "-q", "origin", "main")
    sh("git", "clone", "-q", str(origin), str(pi))

    venv_bin = pi / ".venv" / "bin"
    venv_bin.mkdir(parents=True)
    (venv_bin / "pip").write_text("#!/usr/bin/env bash\nexit ${SHIM_PIP_RC:-0}\n")
    for name, body in (("systemctl", SHIM_SYSTEMCTL), ("curl", SHIM_CURL), ("selftest", SHIM_SELFTEST)):
        (bin_ / name).write_text(body)
    for p in list(bin_.iterdir()) + [venv_bin / "pip"]:
        p.chmod(0o755)

    settings = tmp_path / "settings.json"
    env = dict(os.environ,
               HOME=str(tmp_path), PATH=f"{bin_}:{os.environ['PATH']}",
               WALLCAL_DATA_DIR=str(data), WALLCAL_SETTINGS=str(settings),
               WALLCAL_PY=str(bin_ / "selftest"), WALLCAL_HEALTH_TIMEOUT="6",
               WALLCAL_HEALTH_SETTLE="0", WALLCAL_WEB_TIMEOUT="2", XDG_RUNTIME_DIR=str(tmp_path),
               SHIM_LOG=str(tmp_path / "shim.log"))

    class W:
        pass
    w = W()
    w.seed, w.pi, w.data, w.env, w.settings, w.tmp = seed, pi, data, env, settings, tmp_path

    def publish(text):
        (seed / "app.txt").write_text(text)
        git(seed, "commit", "-qam", text)
        git(seed, "push", "-q", "origin", "main")
        return git(seed, "rev-parse", "HEAD")

    def run(**extra):
        e = dict(env, **{k: str(v) for k, v in extra.items()})
        p = sh("bash", str(pi / "scripts" / "auto-update.sh"), env=e, check=False)
        status = json.loads((data / "update-status.json").read_text())
        return p, status

    def screen_heartbeat():
        (data / "status.json").write_text(json.dumps({"time": time.time(), "started_at": 1, "pid": 1}))

    w.publish, w.run, w.head = publish, run, lambda: git(pi, "rev-parse", "HEAD")
    w.screen_heartbeat = screen_heartbeat
    return w


def test_nothing_new(world):
    before = world.head()
    p, st = world.run()
    assert st["last_result"] == "up-to-date" and world.head() == before
    assert p.returncode == 0


def test_updates_and_installs_timer(world):
    new = world.publish("v2")
    world.screen_heartbeat()
    p, st = world.run()
    assert st["last_result"] == "updated", p.stdout + p.stderr
    assert world.head() == new
    units = world.tmp / ".config" / "systemd" / "user"
    assert (units / "wallcal-update.timer").exists()
    assert str(world.pi) in (units / "wallcal-update.service").read_text()
    log = (world.tmp / "shim.log").read_text()
    assert "enable --now wallcal-update.timer" in log and "restart wallcal-web.service wallcal.service" in log


def test_local_changes_are_left_alone(world):
    before = world.head()
    world.publish("v2")
    (world.pi / "app.txt").write_text("edited on the pi\n")
    p, st = world.run()
    assert st["last_result"] == "skipped" and "changed on the Pi" in st["last_message"]
    assert world.head() == before
    assert (world.pi / "app.txt").read_text() == "edited on the pi\n"


def test_not_fast_forward_is_skipped(world):
    world.publish("v2")
    (world.pi / "local.txt").write_text("x")
    git(world.pi, "add", "local.txt")
    git(world.pi, "commit", "-qm", "local commit")
    local = world.head()
    p, st = world.run()
    assert st["last_result"] == "skipped" and "fast-forward" in st["last_message"]
    assert world.head() == local


def test_selftest_failure_rolls_back_and_remembers(world):
    before = world.head()
    bad = world.publish("v2-bad")
    p, st = world.run(SHIM_SELFTEST_RC=1)
    assert st["last_result"] == "rolled-back" and world.head() == before
    assert (world.data / "update-bad-commit").read_text().strip() == bad
    # Same bad version is not retried, even if it would now pass
    p, st = world.run()
    assert st["last_result"] == "skipped" and "failed before" in st["last_message"]
    assert world.head() == before
    # A newer version is tried, and clears the note
    good = world.publish("v3")
    p, st = world.run()
    assert st["last_result"] == "updated" and world.head() == good
    assert not (world.data / "update-bad-commit").exists()


def test_screen_not_coming_back_rolls_back(world):
    before = world.head()
    world.publish("v2")
    world.screen_heartbeat()  # the screen was running before the update
    p, st = world.run(SHIM_SCREEN_OK=0)
    assert st["last_result"] == "rolled-back" and "screen" in st["last_message"]
    assert world.head() == before


def test_phone_page_not_coming_back_rolls_back(world):
    before = world.head()
    world.publish("v2")
    p, st = world.run(SHIM_WEB_OK=0)
    assert st["last_result"] == "rolled-back" and world.head() == before


def test_switched_off(world):
    before = world.head()
    world.publish("v2")
    world.settings.write_text(json.dumps({"auto_update": False}))
    p, st = world.run()
    assert st["last_result"] == "disabled" and world.head() == before
