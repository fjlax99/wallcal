import os
import tempfile
from datetime import date, datetime
from zoneinfo import ZoneInfo

os.environ.setdefault("WALLCAL_HOME", tempfile.mkdtemp())

from wallcal import calendar_source as cs  # noqa: E402
from wallcal import settings, todoist_source, weather_source  # noqa: E402
from wallcal.backend import in_night  # noqa: E402

TZ = ZoneInfo("America/New_York")

ICS = b"""BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//Google Inc//Google Calendar 70.9054//EN
X-WR-CALNAME:Family
BEGIN:VEVENT
UID:weekly-1
DTSTART;TZID=America/New_York:20261201T160000
DTEND;TZID=America/New_York:20261201T173000
RRULE:FREQ=WEEKLY;BYDAY=TU
EXDATE;TZID=America/New_York:20261215T160000
SUMMARY:Soccer practice
END:VEVENT
BEGIN:VEVENT
UID:utc-1
DTSTART:20261208T133000Z
DTEND:20261208T141500Z
SUMMARY:Dentist
END:VEVENT
BEGIN:VEVENT
UID:allday-1
DTSTART;VALUE=DATE:20261207
DTEND;VALUE=DATE:20261210
SUMMARY:Grandma visiting
END:VEVENT
BEGIN:VEVENT
UID:bday
DTSTART;VALUE=DATE:20250312
DTEND;VALUE=DATE:20250313
RRULE:FREQ=YEARLY
SUMMARY:Mom's birthday #countdown
END:VEVENT
BEGIN:VEVENT
UID:trip
DTSTART;VALUE=DATE:20261220
DTEND;VALUE=DATE:20261222
SUMMARY:Ski trip
DESCRIPTION:Pack warm stuff #Countdown
END:VEVENT
BEGIN:VEVENT
UID:cancelled
DTSTART;TZID=America/New_York:20261208T090000
DTEND;TZID=America/New_York:20261208T100000
STATUS:CANCELLED
SUMMARY:Cancelled meeting
END:VEVENT
END:VCALENDAR
"""

META = {"name": "Family", "color": "#4A90E2", "countdowns": False}


def _events(today=date(2026, 12, 8)):
    start, end = cs.fetch_window(today)
    return cs.expand_events(ICS, META, start, end, TZ)


def test_recurrence_and_exdate():
    evs = [e for e in _events() if e["title"] == "Soccer practice"]
    days = sorted(e["first_day"] for e in evs)
    assert date(2026, 12, 1) in days and date(2026, 12, 8) in days
    assert date(2026, 12, 15) not in days  # EXDATE
    assert date(2026, 12, 22) in days


def test_utc_converted_to_local_and_cancelled_skipped():
    evs = _events()
    dentist = [e for e in evs if e["title"] == "Dentist"][0]
    assert dentist["start"].hour == 8 and dentist["start"].minute == 30
    assert not any(e["title"] == "Cancelled meeting" for e in evs)


def test_countdown_tag_hidden_and_detected():
    evs = _events()
    bday = [e for e in evs if e["title"] == "Mom's birthday"]
    assert bday and bday[0]["countdown"]
    trip = [e for e in evs if e["title"] == "Ski trip"][0]
    assert trip["countdown"]  # tag in description, any case
    assert not any("#countdown" in e["title"].lower() for e in evs)


def test_view_model():
    now = datetime(2026, 12, 8, 12, 0, tzinfo=TZ)
    view = cs.build_view(_events(), now)
    today = view["today"]
    # all-day first, then timed sorted; morning dentist is past
    assert today[0]["title"] == "Grandma visiting" and today[0]["all_day"]
    assert [e["title"] for e in today[1:]] == ["Dentist", "Soccer practice"]
    assert today[1]["past"] and not today[2]["past"]
    assert today[2]["time"] == "4 PM"
    assert view["upcoming"][0]["label"] == "Tomorrow"
    assert [e["title"] for e in view["upcoming"][0]["events"]] == ["Grandma visiting"]
    cds = view["countdowns"]
    assert [c["title"] for c in cds] == ["Ski trip", "Mom's birthday"]
    assert cds[0]["days"] == 12
    # month grid: Sunday-start, today highlighted, dots present
    flat = [d for w in view["month"]["weeks"] for d in w]
    assert flat[0]["day"] == 29  # Nov 29, 2026 is a Sunday
    t = [d for d in flat if d["today"]][0]
    assert t["day"] == 8 and "#4A90E2" in t["dots"]


def test_countdown_today_and_calendar_flag():
    meta = dict(META, countdowns=True)
    start, end = cs.fetch_window(date(2026, 12, 20))
    evs = cs.expand_events(ICS, meta, start, end, TZ)
    view = cs.build_view(evs, datetime(2026, 12, 20, 9, tzinfo=TZ))
    assert view["countdowns"][0]["title"] == "Ski trip" and view["countdowns"][0]["days"] == 0
    assert len(view["countdowns"]) == 3  # every event on the calendar counts


def test_todoist_pagination(monkeypatch):
    pages = {
        ("projects", None): {"results": [{"id": "1", "name": "Inbox"}], "next_cursor": "c2"},
        ("projects", "c2"): {"results": [{"id": "9", "name": "shopping list"}], "next_cursor": None},
        ("tasks", None): {"results": [
            {"id": "a", "content": "**Milk**", "child_order": 2},
            {"id": "b", "content": "Bananas", "child_order": 1},
        ], "next_cursor": "t2"},
        ("tasks", "t2"): {"results": [
            {"id": "c", "content": "ripe ones", "parent_id": "b", "child_order": 1},
            {"id": "d", "content": "Done thing", "checked": True},
        ], "next_cursor": None},
    }

    class Resp:
        status_code = 200

        def __init__(self, data):
            self.data = data

        def raise_for_status(self):
            pass

        def json(self):
            return self.data

    def fake_get(self, url, params=None, timeout=None):
        path = url.rsplit("/", 1)[1]
        if path == "tasks":
            assert params["project_id"] == "9"
        return Resp(pages[(path, params.get("cursor"))])

    monkeypatch.setattr("requests.Session.get", fake_get)
    out = todoist_source.fetch_shopping("tok", "Shopping List")
    assert out["items"] == [
        {"text": "Bananas", "indent": 0},
        {"text": "ripe ones", "indent": 1},
        {"text": "Milk", "indent": 0},
    ]


def test_night_window():
    at = lambda h, m=0: datetime(2026, 12, 8, h, m, tzinfo=TZ)
    assert in_night(at(0), "00:00", "06:00")
    assert in_night(at(5, 59), "00:00", "06:00")
    assert not in_night(at(6), "00:00", "06:00")
    assert in_night(at(23, 30), "22:00", "06:00") and in_night(at(3), "22:00", "06:00")
    assert not in_night(at(12), "22:00", "06:00")
    assert not in_night(at(12), "06:00", "06:00")


def test_weather_summary():
    s = weather_source.summarize({
        "current": {"temperature_2m": 41.6, "weather_code": 61, "is_day": 1},
        "daily": {"temperature_2m_max": [48.2], "temperature_2m_min": [30.9],
                  "precipitation_probability_max": [70], "weather_code": [61]},
    })
    assert s == {"temp": 42, "high": 48, "low": 31, "rain": 70, "code": 61,
                 "desc": "Light rain", "icon": "🌦️"}


def test_settings_normalize():
    s = settings.normalize({"calendars": [{"url": "webcal://x/y.ics", "color": "bad"}, {"url": ""}],
                            "photo_seconds": "2", "night_start": "7:5", "rotation": "sideways"})
    assert s["calendars"][0]["url"] == "https://x/y.ics" and len(s["calendars"]) == 1
    assert s["calendars"][0]["color"].startswith("#")
    assert s["photo_seconds"] == 5 and s["night_start"] == "00:00" and s["rotation"] == "clockwise"
