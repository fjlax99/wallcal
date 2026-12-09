"""Glue between the data sources and the QML screen."""
import json
import logging
import os
import random
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, time as dtime
from zoneinfo import ZoneInfo

from PySide6.QtCore import Property, QObject, QTimer, QUrl, Signal, Slot

from . import (cache, calendar_source, paths, settings as settings_mod, todoist_source, weather_source,
               work_feed, work_view)
from .display_control import METHOD_LABELS, DisplayControl
from .netinfo import local_ip

log = logging.getLogger(__name__)

CALENDAR_EVERY_S = 120
TODOIST_EVERY_S = 120
WEATHER_EVERY_S = 30 * 60
WORK_EVERY_S = 5 * 60
STALE_AFTER = {"calendar": 10 * 60, "shopping": 10 * 60, "weather": 90 * 60, "work": 20 * 60}
SOURCES = ("calendar", "shopping", "weather", "work")


def _hm(s):
    h, m = s.split(":")
    return dtime(int(h), int(m))


def in_night(now: datetime, start: str, end: str) -> bool:
    a, b, t = _hm(start), _hm(end), now.time()
    if a == b:
        return False
    if a < b:
        return a <= t < b
    return t >= a or t < b


class Backend(QObject):
    clockChanged = Signal()
    calendarChanged = Signal()
    shoppingChanged = Signal()
    weatherChanged = Signal()
    photosChanged = Signal()
    setupChanged = Signal()
    nightChanged = Signal()
    shiftChanged = Signal()
    settingsChanged = Signal()
    workChanged = Signal()
    reshowWindow = Signal()
    _jobDone = Signal(str, object)

    def __init__(self, font_family, demo=False):
        super().__init__()
        self._font = font_family
        self._demo = demo
        self._settings = settings_mod.load()
        self._settings_mtime = self._mtime()
        self._tz = ZoneInfo(self._settings["timezone"])
        self._display = DisplayControl() if not demo else None
        self._display_pool = ThreadPoolExecutor(max_workers=1)
        self._running = set()
        self._run_lock = threading.Lock()
        self._expanded = {}  # url key -> (sha, date, events)

        self._clock = ""
        self._ampm = ""
        self._date = ""
        self._events = []
        self._status = {k: {"ok": None, "updated": None, "error": ""} for k in SOURCES}
        self._calendar_json = "{}"
        self._shopping_json = "{}"
        self._weather_json = "{}"
        self._shopping = None
        self._weather = None
        self._feed = None            # parsed work feed
        self._work_json = "{}"
        self._mode_override = None   # --demo work
        self._photos = []
        self._photo_order = []
        self._ip = None
        self._qr_version = 0
        self._night = False
        self._black = False
        self._night_method = None
        self._rotation_note = ""
        self._shift = (0, 0)
        self._last_day = None
        self._started_at = None

        self._jobDone.connect(self._on_job_done)

        if demo:
            from . import demo as demo_data
            demo_data.load_into(self, demo if isinstance(demo, str) else "family")
        else:
            self._load_caches()

        self._tick_clock()
        self._rebuild_views()
        self._scan_photos()
        self._check_network()

        self._timers = []
        self._every(1000, self._tick_clock)
        self._every(60_000, self._minute_tick)
        self._every(2000, self._check_settings_file)
        self._every(3000, self._scan_photos)
        self._every(4 * 60_000, self._shift_layout)
        if not demo:
            self._every(CALENDAR_EVERY_S * 1000, lambda: self._start("calendar"))
            self._every(TODOIST_EVERY_S * 1000, lambda: self._start("shopping"))
            self._every(WEATHER_EVERY_S * 1000, lambda: self._start("weather"))
            self._every(WORK_EVERY_S * 1000, lambda: self._start("work"))
            self._every(20_000, self._check_night)
            self._every(60_000, self._check_network)
            QTimer.singleShot(500, self._startup_display)
            QTimer.singleShot(1500, self.refresh_all)

    # ------------------------------------------------------------------ helpers
    def _every(self, ms, fn):
        t = QTimer(self)
        t.setInterval(ms)
        t.timeout.connect(fn)
        t.start()
        self._timers.append(t)

    def _now(self):
        return datetime.now(self._tz)

    @staticmethod
    def _mtime():
        try:
            return os.stat(paths.SETTINGS_FILE).st_mtime_ns
        except FileNotFoundError:
            return None

    # ------------------------------------------------------------------ QML properties
    @Property(str, constant=True)
    def fontFamily(self):
        return self._font

    @Property(str, notify=clockChanged)
    def clockText(self):
        return self._clock

    @Property(str, notify=clockChanged)
    def ampmText(self):
        return self._ampm

    @Property(str, notify=clockChanged)
    def dateText(self):
        return self._date

    @Property(str, notify=calendarChanged)
    def calendarJson(self):
        return self._calendar_json

    @Property(str, notify=shoppingChanged)
    def shoppingJson(self):
        return self._shopping_json

    @Property(str, notify=weatherChanged)
    def weatherJson(self):
        return self._weather_json

    @Property(int, notify=photosChanged)
    def photoCount(self):
        return len(self._photos)

    @Property(str, notify=settingsChanged)
    def screenMode(self):
        return self._mode_override or self._settings["screen_mode"]

    @Property(str, notify=workChanged)
    def workJson(self):
        return self._work_json

    @Property(int, notify=settingsChanged)
    def photoSeconds(self):
        return self._settings["photo_seconds"]

    @Property(bool, notify=setupChanged)
    def setupNeeded(self):
        return not self._demo and not self._photos and not settings_mod.is_configured(self._settings)

    @Property(str, notify=setupChanged)
    def setupUrl(self):
        return f"http://{self._ip}:{paths.WEB_PORT}" if self._ip else ""

    @Property(str, notify=setupChanged)
    def qrSource(self):
        if not self._ip or not paths.QR_FILE.exists():
            return ""
        return QUrl.fromLocalFile(str(paths.QR_FILE)).toString() + f"?v={self._qr_version}"

    @Property(bool, notify=nightChanged)
    def blackScreen(self):
        return self._black

    @Property(bool, notify=nightChanged)
    def nightMode(self):
        return self._night

    @Property(int, notify=shiftChanged)
    def shiftX(self):
        return self._shift[0]

    @Property(int, notify=shiftChanged)
    def shiftY(self):
        return self._shift[1]

    @Slot(result=str)
    def nextPhoto(self):
        if not self._photos:
            return ""
        if not self._photo_order:
            order = list(self._photos)
            random.shuffle(order)
            self._photo_order = order
        name = self._photo_order.pop()
        return QUrl.fromLocalFile(str(paths.PHOTOS_DIR / name)).toString()

    # ------------------------------------------------------------------ clock & views
    def _tick_clock(self):
        now = self._now()
        h = now.hour % 12 or 12
        clock, ampm = f"{h}:{now.minute:02d}", ("AM" if now.hour < 12 else "PM")
        date = f"{now.strftime('%A, %B')} {now.day}"
        if (clock, ampm, date) != (self._clock, self._ampm, self._date):
            self._clock, self._ampm, self._date = clock, ampm, date
            self.clockChanged.emit()
        if self._last_day is not None and now.date() != self._last_day:
            self._last_day = now.date()
            self._rebuild_views()
            if not self._night and not self._demo:
                self.refresh_all()
        self._last_day = now.date()

    def mark_started(self):
        """The screen layout loaded. Recorded so auto-update can tell the app really came up."""
        self._started_at = time.time()
        self._write_status()

    def _minute_tick(self):
        self._rebuild_views()
        self._write_status()  # heartbeat (also during night mode)
        if not self._night and self._display:
            self._display_pool.submit(self._display.keep_awake)

    def _updated_note(self, key):
        st = self._status[key]
        if not st["updated"]:
            return "", bool(st["error"])
        when = datetime.fromtimestamp(st["updated"], self._tz)
        now = self._now()
        h = when.hour % 12 or 12
        t = f"{h}:{when.minute:02d} {'AM' if when.hour < 12 else 'PM'}"
        if when.date() != now.date():
            t = f"{when.strftime('%a')} {t}"
        stale = (time.time() - st["updated"] > STALE_AFTER[key]) or bool(st["error"])
        return (f"Offline · updated {t}" if stale else f"Updated {t}"), stale

    def _rebuild_views(self):
        now = self._now()
        view = calendar_source.build_view(self._events, now)
        note, stale = self._updated_note("calendar")
        view.update({"updated": note, "stale": stale,
                     "loaded": self._status["calendar"]["updated"] is not None or self._demo,
                     "configured": bool(self._settings["calendars"]) or self._demo,
                     "error": self._status["calendar"]["error"]})
        self._set("_calendar_json", json.dumps(view), self.calendarChanged)

        note, stale = self._updated_note("shopping")
        shop = {"items": (self._shopping or {}).get("items", []),
                "configured": bool(self._settings["todoist_token"]) or self._demo,
                "loaded": self._shopping is not None,
                "updated": note, "stale": stale, "error": self._status["shopping"]["error"]}
        self._set("_shopping_json", json.dumps(shop), self.shoppingChanged)

        note, stale = self._updated_note("weather")
        w = dict(self._weather or {})
        w.update({"configured": bool(self._settings["location"]) or self._demo,
                  "loaded": self._weather is not None,
                  "updated": note, "stale": stale, "error": self._status["weather"]["error"]})
        self._set("_weather_json", json.dumps(w), self.weatherChanged)

        note, stale = self._updated_note("work")
        wv = work_view.build_work_view(self._feed, self._events, now)
        feed_note = ""
        if self._feed is not None:
            feed_note = work_feed.stale_note(self._feed.get("generated_at"), now)
        wv.update({"configured": bool(self._settings["feed_url"]) or self._demo,
                   "loaded": self._feed is not None, "updated": note, "stale": stale,
                   "error": self._status["work"]["error"], "feed_note": feed_note,
                   "skipped": (self._feed or {}).get("skipped", 0),
                   "cal_loaded": self._status["calendar"]["updated"] is not None or self._demo})
        self._set("_work_json", json.dumps(wv), self.workChanged)

    def _set(self, attr, value, signal):
        if getattr(self, attr) != value:
            setattr(self, attr, value)
            signal.emit()

    # ------------------------------------------------------------------ refresh jobs
    @Slot()
    def refresh_all(self):
        for name in SOURCES:
            self._start(name)

    def _start(self, name):
        if self._night or self._demo:
            return
        with self._run_lock:
            if name in self._running:
                return
            self._running.add(name)
        s = dict(self._settings)
        threading.Thread(target=self._run_job, args=(name, s), daemon=True, name=f"job-{name}").start()

    def _run_job(self, name, s):
        try:
            result = getattr(self, f"_job_{name}")(s)
        except Exception as e:  # never let a refresh crash the app
            log.exception("%s refresh failed", name)
            result = {"error": _friendly(e)}
        finally:
            with self._run_lock:
                self._running.discard(name)
        self._jobDone.emit(name, result)

    def _job_calendar(self, s):
        today = self._now().date()
        start, end = calendar_source.fetch_window(today)
        events, errors, oldest_ok = [], [], None
        for cal in s["calendars"]:
            key = cache.key_for(cal["url"])
            fname = f"cal_{key}.ics"
            try:
                body = calendar_source.fetch_ics(cal["url"])
                fetched = cache.write_bytes(fname, body)
            except Exception as e:
                log.warning("calendar fetch failed (%s): %s", cal.get("name") or key, e)
                errors.append(f"{cal.get('name') or 'Calendar'}: {_friendly(e)}")
                body, fetched = cache.read_bytes(fname)
                if body is None:
                    continue
            oldest_ok = fetched if oldest_ok is None else min(oldest_ok, fetched)
            sha = cache.key_for(body.decode("utf-8", "replace"))
            cached = self._expanded.get(key)
            if cached and cached[0] == sha and cached[1] == today and cached[3] == cal:
                events.extend(cached[2])
                continue
            try:
                evs = calendar_source.expand_events(body, cal, start, end, self._tz)
            except Exception as e:
                log.exception("calendar parse failed")
                errors.append(f"{cal.get('name') or 'Calendar'}: couldn't read calendar ({e})")
                continue
            self._expanded[key] = (sha, today, evs, cal)
            events.extend(evs)
        return {"events": events, "updated": oldest_ok, "error": "; ".join(errors), "failed": bool(errors)}

    def _job_shopping(self, s):
        if not s["todoist_token"]:
            return {"payload": None, "error": ""}
        try:
            data = todoist_source.fetch_shopping(s["todoist_token"], s["todoist_project"])
            data["_project_key"] = s["todoist_project"]
            ts = cache.write("shopping", data)
            return {"payload": data, "updated": ts, "error": ""}
        except Exception as e:
            log.warning("todoist failed: %s", e)
            data, ts = cache.read("shopping")
            if data and data.get("_project_key") != s["todoist_project"]:
                data, ts = None, None
            return {"payload": data, "updated": ts, "error": _friendly(e), "failed": True}

    def _job_weather(self, s):
        loc = s["location"]
        if not loc:
            return {"payload": None, "error": ""}
        try:
            geo, _ = cache.read("geocode")
            if not geo or geo.get("query") != loc:
                lat, lon, label = weather_source.geocode(loc)
                geo = {"query": loc, "lat": lat, "lon": lon, "label": label}
                cache.write("geocode", geo)
            data = weather_source.fetch_weather(geo["lat"], geo["lon"], s["timezone"])
            data["place"] = geo["label"]
            data["_query"] = loc
            ts = cache.write("weather", data)
            return {"payload": data, "updated": ts, "error": ""}
        except Exception as e:
            log.warning("weather failed: %s", e)
            data, ts = cache.read("weather")
            if data and data.get("_query") != loc:
                data, ts = None, None
            return {"payload": data, "updated": ts, "error": _friendly(e), "failed": True}

    def _job_work(self, s):
        url, rel = s["feed_url"], s["feed_path"]
        if not url:
            return {"text": None, "error": ""}
        fname = f"work_{cache.key_for(url + '|' + rel)}.json"
        try:
            work_feed.sync(url)
            text = work_feed.read_file(rel)
            work_feed.parse(text, self._tz)   # only cache a file that parses
            ts = cache.write_bytes(fname, text.encode("utf-8"))
            return {"text": text, "updated": ts, "error": ""}
        except Exception as e:
            log.warning("work feed failed: %s", e)
            body, ts = cache.read_bytes(fname)
            return {"text": body.decode("utf-8") if body else None, "updated": ts,
                    "error": _friendly(e), "failed": True}

    def _set_feed_text(self, text):
        try:
            self._feed = work_feed.parse(text, self._tz) if text else None
        except work_feed.FeedError as e:
            log.warning("cached work feed unreadable: %s", e)
            self._feed = None

    @Slot(str, object)
    def _on_job_done(self, name, result):
        if name.startswith("_night"):
            self._night_result(name, result)
            return
        st = self._status[name]
        st["error"] = result.get("error", "")
        st["ok"] = not result.get("failed") and not st["error"]
        if name == "calendar":
            if "events" in result:
                self._events = result["events"]
                st["updated"] = result.get("updated")
        elif name == "shopping":
            self._shopping = result.get("payload")
            st["updated"] = result.get("updated")
        elif name == "weather":
            self._weather = result.get("payload")
            st["updated"] = result.get("updated")
        elif name == "work":
            self._set_feed_text(result.get("text"))
            st["updated"] = result.get("updated")
        self._rebuild_views()
        self._write_status()

    def _load_caches(self):
        """Show the last good data straight away after a reboot, even offline."""
        s = self._settings
        today = self._now().date()
        start, end = calendar_source.fetch_window(today)
        oldest = None
        for cal in s["calendars"]:
            body, ts = cache.read_bytes(f"cal_{cache.key_for(cal['url'])}.ics")
            if body is None:
                continue
            try:
                self._events.extend(calendar_source.expand_events(body, cal, start, end, self._tz))
                oldest = ts if oldest is None else min(oldest, ts)
            except Exception:
                log.exception("cached calendar unreadable")
        self._status["calendar"]["updated"] = oldest
        data, ts = cache.read("shopping")
        if data and data.get("_project_key") == s["todoist_project"] and s["todoist_token"]:
            self._shopping, self._status["shopping"]["updated"] = data, ts
        data, ts = cache.read("weather")
        if data and data.get("_query") == s["location"] and s["location"]:
            self._weather, self._status["weather"]["updated"] = data, ts
        self._load_work_cache()

    def _load_work_cache(self):
        s = self._settings
        if s["feed_url"]:
            body, ts = cache.read_bytes(f"work_{cache.key_for(s['feed_url'] + '|' + s['feed_path'])}.json")
            if body:
                self._set_feed_text(body.decode("utf-8"))
                self._status["work"]["updated"] = ts

    # ------------------------------------------------------------------ settings & photos
    def _check_settings_file(self):
        m = self._mtime()
        if m == self._settings_mtime:
            return
        self._settings_mtime = m
        old = self._settings
        self._settings = settings_mod.load()
        self._tz = ZoneInfo(self._settings["timezone"])
        log.info("Settings changed; applying")
        self.settingsChanged.emit()
        self.setupChanged.emit()
        if old["rotation"] != self._settings["rotation"] and self._display and not self._night:
            self._display_pool.submit(self._apply_rotation)
        if not self._settings["calendars"]:
            self._events = []
        if (old["feed_url"], old["feed_path"]) != (self._settings["feed_url"], self._settings["feed_path"]):
            self._feed = None
            self._status["work"] = {"ok": None, "updated": None, "error": ""}
            self._load_work_cache()
        self._rebuild_views()
        self._check_night()
        self.refresh_all()

    def _scan_photos(self):
        try:
            names = sorted(p.name for p in os.scandir(paths.PHOTOS_DIR)
                           if p.is_file() and p.name.endswith(".jpg") and not p.name.startswith("."))
        except FileNotFoundError:
            names = []
        if names != self._photos:
            added = set(names) - set(self._photos)
            self._photos = names
            keep = [n for n in self._photo_order if n in set(names)]
            self._photo_order = keep + list(added)  # new uploads show up next
            self.photosChanged.emit()
            self.setupChanged.emit()

    def _check_network(self):
        ip = None if self._demo else local_ip()
        if self._demo:
            ip = "192.168.1.42"
        if ip != self._ip:
            self._ip = ip
            if ip:
                try:
                    import qrcode
                    paths.ensure_dirs()
                    img = qrcode.make(f"http://{ip}:{paths.WEB_PORT}", border=2, box_size=12)
                    img.save(paths.QR_FILE)
                    self._qr_version += 1
                except Exception:
                    log.exception("QR code generation failed")
            self.setupChanged.emit()
            self._write_status()

    def _shift_layout(self):
        self._shift = (random.randint(-6, 6), random.randint(-6, 6))
        self.shiftChanged.emit()

    # ------------------------------------------------------------------ display / night mode
    def _apply_rotation(self):
        self._rotation_note = self._display.apply_rotation(self._settings["rotation"])
        log.info("Rotation: %s", self._rotation_note)

    def _startup_display(self):
        self._display_pool.submit(self._apply_rotation)
        self._display_pool.submit(self._display.keep_awake)
        self._check_night()

    def _check_night(self):
        if self._demo:
            return
        s = self._settings
        night = s["night_enabled"] and in_night(self._now(), s["night_start"], s["night_end"])
        if night == self._night:
            return
        self._night = night
        if night:
            log.info("Night mode: turning screen off")
            fut = self._display_pool.submit(self._display.power_off)
            fut.add_done_callback(lambda f: self._jobDone.emit("_night_off", {"method": f.result()}))
        else:
            log.info("Night mode over: turning screen on")
            self._black = False
            self.nightChanged.emit()
            fut = self._display_pool.submit(self._display.power_on, s["rotation"])
            fut.add_done_callback(lambda f: self._jobDone.emit("_night_on", {}))
        self.nightChanged.emit()

    def _night_result(self, name, result):
        if name == "_night_off" and self._night:
            self._night_method = result["method"]
            self._black = self._night_method == "black-screen"
            log.info("Night mode method: %s", self._night_method)
            self.nightChanged.emit()
        elif name == "_night_on":
            self.reshowWindow.emit()
            self._rebuild_views()
            self.refresh_all()
        self._write_status()

    def _write_status(self):
        if self._demo:
            return  # never overwrite the real status with sample data
        st = {
            "time": time.time(),
            "pid": os.getpid(),
            "started_at": self._started_at,
            "ip": self._ip,
            "session": self._display.session if self._display else "demo",
            "rotation": self._rotation_note,
            "night_active": self._night,
            "night_method": self._night_method,
            "night_method_label": METHOD_LABELS.get(self._night_method or "", ""),
            "sources": self._status,
            "photos": len(self._photos),
        }
        try:
            paths.ensure_dirs()
            tmp = paths.STATUS_FILE.with_suffix(".tmp")
            tmp.write_text(json.dumps(st))
            os.replace(tmp, paths.STATUS_FILE)
        except OSError:
            log.exception("couldn't write status")


def _friendly(e):
    import requests
    if isinstance(e, work_feed.FeedError):
        return str(e)
    if isinstance(e, requests.ConnectionError):
        return "No internet connection"
    if isinstance(e, requests.Timeout):
        return "The server took too long to answer"
    if isinstance(e, requests.HTTPError) and e.response is not None:
        code = e.response.status_code
        if code == 404:
            return "Address not found (404). Check the link"
        if code in (401, 403):
            return "Access denied. Check the link or token"
        return f"Server error ({code})"
    return str(e) or e.__class__.__name__
