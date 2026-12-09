"""Phone setup page: `python -m wallcal.web.server` (port 8080).

LAN only. By default anyone on the same Wi-Fi can open it; an optional PIN
(recommended in Work mode, e.g. on a shared office network) locks it.
"""
import argparse
import json
import logging
import subprocess
import time

from datetime import timedelta

from flask import (Flask, abort, jsonify, redirect, render_template, request, send_from_directory,
                   session, url_for)

from .. import (calendar_source, paths, photos, settings as settings_mod, todoist_source, weather_source,
                work_feed)
from ..netinfo import local_ip
from . import pin as pin_mod

log = logging.getLogger(__name__)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 60 * 1024 * 1024  # per request (one photo per request)
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(days=90)
app.config["SESSION_COOKIE_SAMESITE"] = "Strict"
app.secret_key = None            # set in _ensure_secret() on first request
limiter = pin_mod.Limiter()
OPEN_ENDPOINTS = {"login", "manifest", "static"}


@app.before_request
def _require_pin():
    if not app.secret_key:
        app.secret_key = pin_mod.secret_key()
    stored = settings_mod.load()["pin_hash"]
    if not stored or request.endpoint in OPEN_ENDPOINTS:
        return None
    if session.get("pin") == pin_mod.fingerprint(stored):
        return None
    if request.path.startswith("/api/") or request.path.startswith("/thumbs/"):
        return jsonify({"ok": False, "error": "PIN needed. Reload the page."}), 401
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    stored = settings_mod.load()["pin_hash"]
    if not stored:
        return redirect(url_for("index"))
    error, who = "", request.remote_addr or "?"
    if request.method == "POST":
        wait = limiter.wait_left(who)
        if wait:
            error = f"Too many tries. Wait {wait} seconds."
        elif pin_mod.check_pin(request.form.get("pin", ""), stored):
            limiter.ok(who)
            session.permanent = True
            session["pin"] = pin_mod.fingerprint(stored)
            return redirect(url_for("index"))
        else:
            limiter.failed(who)
            wait = limiter.wait_left(who)
            error = f"Wrong PIN. Wait {wait} seconds." if wait else "Wrong PIN."
    return render_template("login.html", error=error), (401 if error else 200)


@app.post("/api/pin")
def set_pin():
    """Set, change or remove the PIN. Changing or removing needs the current PIN."""
    body = request.get_json(force=True, silent=True) or {}
    s = settings_mod.load()
    if s["pin_hash"]:
        who = request.remote_addr or "?"
        wait = limiter.wait_left(who)
        if wait:
            return jsonify({"ok": False, "error": f"Too many tries. Wait {wait} seconds."}), 429
        if not pin_mod.check_pin(body.get("current", ""), s["pin_hash"]):
            limiter.failed(who)
            return jsonify({"ok": False, "error": "Current PIN is wrong."}), 403
        limiter.ok(who)
    new_pin = str(body.get("new") or "").strip()
    if body.get("remove"):
        s["pin_hash"] = ""
    elif pin_mod.valid_pin(new_pin):
        s["pin_hash"] = pin_mod.hash_pin(new_pin)
    else:
        return jsonify({"ok": False, "error": "Use 4 to 12 digits."}), 400
    settings_mod.save(s)
    session.permanent = True
    session["pin"] = pin_mod.fingerprint(s["pin_hash"])
    return jsonify({"ok": True, "pin_set": bool(s["pin_hash"])})


def _mask(token):
    return ("•" * 8 + token[-4:]) if token else ""


def _public_settings():
    s = settings_mod.load()
    s["todoist_token_set"] = bool(s["todoist_token"])
    s["todoist_token_hint"] = _mask(s["todoist_token"])
    s.pop("todoist_token")
    s["pin_set"] = bool(s.pop("pin_hash"))
    s["feed_key"] = work_feed.public_key() or ""
    return s


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/manifest.webmanifest")
def manifest():
    return jsonify({"name": "Wall Calendar", "short_name": "WallCal", "start_url": "/",
                    "display": "standalone", "background_color": "#FBF7F2", "theme_color": "#FBF7F2"})


@app.get("/api/settings")
def get_settings():
    return jsonify(_public_settings())


@app.post("/api/settings")
def post_settings():
    incoming = request.get_json(force=True, silent=True) or {}
    current = settings_mod.load()
    new = dict(current)
    for key in ("calendars", "todoist_project", "rotation", "location", "photo_seconds",
                "night_enabled", "night_start", "night_end", "auto_update", "screen_mode",
                "feed_url", "feed_path"):
        if key in incoming:
            new[key] = incoming[key]
    new["feed_url"] = str(new.get("feed_url") or "").strip()
    new["feed_path"] = str(new.get("feed_path") or "").strip() or "work-feed.json"
    if new["feed_url"] and not work_feed.valid_url(new["feed_url"]):
        return jsonify({"ok": False, "error": "The feed repo should be an SSH address like "
                                              "git@github.com:OWNER/REPO.git"}), 400
    if not work_feed.valid_path(new["feed_path"]):
        return jsonify({"ok": False, "error": "The feed file path should be inside the repo, "
                                              "like work-feed.json"}), 400
    # The token is never sent back to the phone; blank means "keep the saved one".
    token = str(incoming.get("todoist_token") or "").strip()
    if token:
        new["todoist_token"] = token
    if incoming.get("todoist_token_clear"):
        new["todoist_token"] = ""
    saved = settings_mod.save(new)
    return jsonify({"ok": True, "settings": _public_settings(), "calendars": len(saved["calendars"])})


@app.post("/api/check")
def check():
    """Try every source right now so the phone page can show what works."""
    s = settings_mod.load()
    out = {"calendars": [], "todoist": None, "weather": None, "feed": None}
    for cal in s["calendars"]:
        try:
            body = calendar_source.fetch_ics(cal["url"], timeout=20)
            name = calendar_source.calendar_name(body)
            out["calendars"].append({"ok": True, "name": cal["name"] or name,
                                     "message": f"Connected{(' to “' + name + '”') if name else ''}"})
        except Exception as e:
            out["calendars"].append({"ok": False, "name": cal["name"], "message": _err(e)})
    if s["todoist_token"]:
        try:
            data = todoist_source.fetch_shopping(s["todoist_token"], s["todoist_project"])
            n = len(data["items"])
            out["todoist"] = {"ok": True, "message": f"Found “{data['project']}” with {n} item{'s' if n != 1 else ''}"}
        except Exception as e:
            out["todoist"] = {"ok": False, "message": _err(e)}
    if s["location"]:
        try:
            _, _, label = weather_source.geocode(s["location"])
            out["weather"] = {"ok": True, "message": f"Weather for {label}"}
        except Exception as e:
            out["weather"] = {"ok": False, "message": _err(e)}
    if s["feed_url"]:
        try:
            out["feed"] = {"ok": True, "message": work_feed.test_connection(s["feed_url"])}
        except work_feed.FeedError as e:
            out["feed"] = {"ok": False, "message": str(e)}
    return jsonify(out)


def _err(e):
    import requests
    if isinstance(e, requests.ConnectionError):
        return "Couldn't connect. Is the Pi online?"
    if isinstance(e, requests.HTTPError) and e.response is not None:
        if e.response.status_code == 404:
            return "Address not found (404). Copy the secret iCal address again."
        if e.response.status_code in (401, 403):
            return "Access denied. Check the address or token."
        return f"Server error {e.response.status_code}"
    return str(e)


@app.post("/api/feed/key")
def feed_key():
    """Make the read-only deploy key (once). Returns the public half to paste into GitHub."""
    replace = bool((request.get_json(force=True, silent=True) or {}).get("replace"))
    try:
        key = work_feed.create_key(replace=replace)
    except work_feed.FeedError as e:
        return jsonify({"ok": False, "error": str(e)}), 500
    return jsonify({"ok": True, "public_key": key})


@app.post("/api/feed/test")
def feed_test():
    """Check the Pi can read the feed repo with its key. Shows git's own error when it can't."""
    body = request.get_json(force=True, silent=True) or {}
    url = str(body.get("feed_url") or settings_mod.load()["feed_url"]).strip()
    if not url:
        return jsonify({"ok": False, "message": "Enter the feed repo address first."})
    try:
        return jsonify({"ok": True, "message": work_feed.test_connection(url)})
    except work_feed.FeedError as e:
        return jsonify({"ok": False, "message": str(e)})


@app.get("/api/status")
def status():
    try:
        st = json.loads(paths.STATUS_FILE.read_text())
    except (OSError, ValueError):
        st = {}
    st["screen_running"] = bool(st.get("time")) and time.time() - st.get("time", 0) < 15 * 60
    st["ip"] = st.get("ip") or local_ip()
    st["version"] = _version()
    try:
        st["update"] = json.loads(paths.UPDATE_STATUS_FILE.read_text())
    except (OSError, ValueError):
        st["update"] = {}
    s = settings_mod.load()
    st["update"]["enabled"] = s["auto_update"]
    st["screen_mode"] = s["screen_mode"]
    st["feed_configured"] = bool(s["feed_url"])
    return jsonify(st)


def _version():
    """Installed version: short commit and its date, from the git checkout."""
    try:
        out = subprocess.run(["git", "-C", str(paths.APP_DIR), "log", "-1", "--format=%h|%cs"],
                             capture_output=True, text=True, timeout=5).stdout.strip()
        commit, date = out.split("|")
        return {"commit": commit, "date": date}
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return {"commit": "", "date": ""}


@app.get("/api/photos")
def list_photos():
    return jsonify([{"name": p.name} for p in photos.list_photos()])


@app.post("/api/photos")
def upload_photos():
    files = request.files.getlist("photos")
    if not files:
        return jsonify({"ok": False, "error": "No photos received"}), 400
    saved, failed = [], []
    for f in files:
        try:
            saved.append(photos.save_upload(f.stream))
        except Exception as e:
            log.warning("upload failed for %s: %s", f.filename, e)
            failed.append(f.filename or "photo")
    return jsonify({"ok": not failed, "saved": saved, "failed": failed})


@app.delete("/api/photos/<name>")
def delete_photo(name):
    if not photos.delete(name):
        abort(404)
    return jsonify({"ok": True})


@app.get("/thumbs/<name>")
def thumb(name):
    if not photos.NAME_RE.match(name):
        abort(404)
    d = paths.THUMBS_DIR if (paths.THUMBS_DIR / name).exists() else paths.PHOTOS_DIR
    resp = send_from_directory(d, name, max_age=86400)
    return resp


@app.errorhandler(413)
def too_large(_):
    return jsonify({"ok": False, "error": "That photo is too large (60 MB max)."}), 413


def main():
    ap = argparse.ArgumentParser(description="WallCal phone setup page")
    ap.add_argument("--clear-pin", action="store_true", help="remove the phone page PIN and exit")
    args = ap.parse_args()
    if args.clear_pin:
        s = settings_mod.load()
        s["pin_hash"] = ""
        settings_mod.save(s)
        print("PIN removed. The phone page is open again (no restart needed).")
        return
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    paths.ensure_dirs()
    app.run(host="0.0.0.0", port=paths.WEB_PORT, threaded=True)


if __name__ == "__main__":
    main()
