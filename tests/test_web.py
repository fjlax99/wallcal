"""Phone page: PIN lock, work feed settings and endpoints. All data is fictional."""
import os
import tempfile

import pytest

os.environ.setdefault("WALLCAL_HOME", tempfile.mkdtemp())

from wallcal import paths, settings as settings_mod  # noqa: E402
from wallcal.web import pin as pin_mod  # noqa: E402
from wallcal.web import server  # noqa: E402


@pytest.fixture
def client():
    paths.ensure_dirs()
    if paths.SETTINGS_FILE.exists():
        paths.SETTINGS_FILE.unlink()
    server.limiter._fails.clear()
    server.app.config["TESTING"] = True
    return server.app.test_client()


def test_pin_hash_roundtrip():
    h = pin_mod.hash_pin("2468")
    assert "2468" not in h and h.startswith("pbkdf2_sha256$")
    assert pin_mod.check_pin("2468", h)
    assert not pin_mod.check_pin("1357", h)
    assert not pin_mod.check_pin("2468", "garbage")
    assert pin_mod.hash_pin("2468") != h          # salted
    assert pin_mod.valid_pin("1234") and not pin_mod.valid_pin("12") and not pin_mod.valid_pin("abcd")


def test_limiter_locks_then_releases():
    t = [0.0]
    lim = pin_mod.Limiter(max_fails=3, lock_seconds=60, clock=lambda: t[0])
    for _ in range(2):
        lim.failed("a")
    assert lim.wait_left("a") == 0
    lim.failed("a")
    assert lim.wait_left("a") == 60 and lim.wait_left("b") == 0
    t[0] = 61
    assert lim.wait_left("a") == 0


def test_no_pin_by_default(client):
    assert client.get("/").status_code == 200
    s = client.get("/api/settings").get_json()
    assert s["pin_set"] is False and "pin_hash" not in s
    assert s["feed_path"] == "work-feed.json" and s["feed_url"] == ""
    assert "todoist_token" not in s and "screen_mode" not in s


def test_pin_protects_everything_but_login(client):
    assert client.post("/api/pin", json={"new": "4321"}).get_json()["ok"]
    stored = settings_mod.load()["pin_hash"]
    assert stored and "4321" not in stored
    other = server.app.test_client()   # a second phone
    assert other.get("/").status_code == 302
    assert other.get("/api/settings").status_code == 401
    assert other.post("/api/feed/key").status_code == 401
    assert other.get("/manifest.webmanifest").status_code == 200
    assert other.post("/login", data={"pin": "0000"}).status_code == 401
    assert other.post("/login", data={"pin": "4321"}).status_code == 302
    assert other.get("/api/settings").status_code == 200
    # changing needs the current PIN; removing works with it
    assert client.post("/api/pin", json={"current": "1111", "new": "5555"}).status_code == 403
    assert client.post("/api/pin", json={"current": "4321", "remove": True}).get_json()["pin_set"] is False


def test_changing_pin_signs_out_other_phones(client):
    client.post("/api/pin", json={"new": "4321"})
    other = server.app.test_client()   # a second phone
    other.post("/login", data={"pin": "4321"})
    assert other.get("/api/status").status_code == 200
    client.post("/api/pin", json={"current": "4321", "new": "8642"})
    assert other.get("/api/status").status_code == 401


def test_login_rate_limited(client):
    client.post("/api/pin", json={"new": "4321"})
    other = server.app.test_client()   # a second phone
    for _ in range(pin_mod.MAX_FAILS):
        other.post("/login", data={"pin": "0000"})
    r = other.post("/login", data={"pin": "4321"})   # right PIN, but locked out for now
    assert r.status_code == 401 and b"Too many tries" in r.data


def test_feed_settings_validated(client):
    ok = client.post("/api/settings", json={"feed_url": "git@github.com:example-owner/sample-feed.git",
                                           "feed_path": "feeds/work-feed.json"})
    assert ok.status_code == 200
    s = settings_mod.load()
    assert s["feed_path"] == "feeds/work-feed.json"
    for bad in ({"feed_url": "--upload-pack=touch /tmp/x"}, {"feed_url": "ext::sh -c id"},
                {"feed_url": "git@github.com:a/b.git", "feed_path": "../../etc/passwd"}):
        assert client.post("/api/settings", json=bad).status_code == 400
    assert settings_mod.load()["feed_url"] == "git@github.com:example-owner/sample-feed.git"
    client.post("/api/settings", json={"todoist_token": "ignored"})
    assert "todoist_token" not in settings_mod.load()


def test_feed_key_endpoint(client):
    j = client.post("/api/feed/key").get_json()
    assert j["ok"] and j["public_key"].startswith("ssh-ed25519 ")
    assert client.get("/api/settings").get_json()["feed_key"] == j["public_key"]
    key = paths.CONFIG_DIR / "feed_key"
    assert oct(key.stat().st_mode & 0o777) == "0o600"
    txt = client.get("/feed-key.txt")
    assert txt.status_code == 200 and txt.data.decode().strip() == j["public_key"]
    assert "\n" not in j["public_key"] and len(j["public_key"].split()) == 3
    # asking again keeps the same key unless replace is requested
    assert client.post("/api/feed/key").get_json()["public_key"] == j["public_key"]
    assert client.post("/api/feed/key", json={"replace": True}).get_json()["public_key"] != j["public_key"]


def test_feed_test_reports_problem(client):
    r = client.post("/api/feed/test", json={"feed_url": "not a repo"}).get_json()
    assert r["ok"] is False and "SSH address" in r["message"]
    r = client.post("/api/feed/test", json={}).get_json()
    assert r["ok"] is False
