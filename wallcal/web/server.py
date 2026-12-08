"""Phone setup page: `python -m wallcal.web.server` (port 8080).

LAN only, no login: anyone on your home Wi-Fi can open it.
"""
import json
import logging
import subprocess
import time

from flask import Flask, abort, jsonify, render_template, request, send_from_directory

from .. import calendar_source, paths, photos, settings as settings_mod, todoist_source, weather_source
from ..netinfo import local_ip

log = logging.getLogger(__name__)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 60 * 1024 * 1024  # per request (one photo per request)


def _mask(token):
    return ("•" * 8 + token[-4:]) if token else ""


def _public_settings():
    s = settings_mod.load()
    s["todoist_token_set"] = bool(s["todoist_token"])
    s["todoist_token_hint"] = _mask(s["todoist_token"])
    s.pop("todoist_token")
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
                "night_enabled", "night_start", "night_end", "auto_update"):
        if key in incoming:
            new[key] = incoming[key]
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
    out = {"calendars": [], "todoist": None, "weather": None}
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
    st["update"]["enabled"] = settings_mod.load()["auto_update"]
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
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    paths.ensure_dirs()
    app.run(host="0.0.0.0", port=paths.WEB_PORT, threaded=True)


if __name__ == "__main__":
    main()
