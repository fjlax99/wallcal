import os
import tempfile
from datetime import date, datetime
from zoneinfo import ZoneInfo

os.environ.setdefault("WALLCAL_HOME", tempfile.mkdtemp())

from wallcal import calendar_source as cs  # noqa: E402
from wallcal import settings, weather_source  # noqa: E402
from wallcal.backend import in_night  # noqa: E402

TZ = ZoneInfo("America/New_York")

ICS = b"""BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//Google Inc//Google Calendar 70.9054//EN
X-WR-CALNAME:Office
BEGIN:VEVENT
UID:weekly-1
DTSTART;TZID=America/New_York:20261201T160000
DTEND;TZID=America/New_York:20261201T173000
RRULE:FREQ=WEEKLY;BYDAY=TU
EXDATE;TZID=America/New_York:20261215T160000
SUMMARY:Weekly team meeting
END:VEVENT
BEGIN:VEVENT
UID:utc-1
DTSTART:20261208T133000Z
DTEND:20261208T141500Z
SUMMARY:Supplier call
END:VEVENT
BEGIN:VEVENT
UID:allday-1
DTSTART;VALUE=DATE:20261207
DTEND;VALUE=DATE:20261210
SUMMARY:Trade show
END:VEVENT
BEGIN:VEVENT
UID:bday
DTSTART;VALUE=DATE:20250312
DTEND;VALUE=DATE:20250313
RRULE:FREQ=YEARLY
SUMMARY:Annual review
END:VEVENT
BEGIN:VEVENT
UID:trip
DTSTART;VALUE=DATE:20261220
DTEND;VALUE=DATE:20261222
SUMMARY:Office closed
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

META = {"name": "Office", "color": "#8FA3BC"}


def _events(today=date(2026, 12, 8)):
    start, end = cs.fetch_window(today)
    return cs.expand_events(ICS, META, start, end, TZ)


def test_recurrence_and_exdate():
    evs = cs.expand_events(ICS, META, date(2026, 11, 25), date(2026, 12, 31), TZ)
    evs = [e for e in evs if e["title"] == "Weekly team meeting"]
    days = sorted(e["first_day"] for e in evs)
    assert date(2026, 12, 1) in days and date(2026, 12, 8) in days
    assert date(2026, 12, 15) not in days  # EXDATE
    assert date(2026, 12, 22) in days


def test_utc_converted_to_local_and_cancelled_skipped():
    evs = _events()
    call = [e for e in evs if e["title"] == "Supplier call"][0]
    assert call["start"].hour == 8 and call["start"].minute == 30
    assert not any(e["title"] == "Cancelled meeting" for e in evs)


def test_calendar_feeds_today_card():
    """A plain .ics calendar (e.g. published Outlook) shows in the Today card, multi-day events too."""
    from wallcal import work_view
    now = datetime(2026, 12, 8, 12, 0, tzinfo=TZ)
    today = work_view.build_today([], _events(now.date()), now)
    assert [e["title"] for e in today] == ["Trade show", "Supplier call", "Weekly team meeting"]
    assert today[0]["all_day"] and today[1]["past"] and today[2]["time"] == "4 PM"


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
                            "night_start": "7:5", "rotation": "sideways", "todoist_token": "old",
                            "screen_mode": "family", "photo_seconds": 30})
    assert s["calendars"][0]["url"] == "https://x/y.ics" and len(s["calendars"]) == 1
    assert s["calendars"][0]["color"].startswith("#")
    assert s["night_start"] == "00:00" and s["rotation"] == "none"
    # settings left over from the old family screen are dropped
    assert not {"todoist_token", "screen_mode", "photo_seconds"} & set(s)
