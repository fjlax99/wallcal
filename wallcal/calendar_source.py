"""Calendars via iCal (.ics) links (Google secret address, published Outlook calendar, ...)."""
import logging
import re
from datetime import date, datetime, time as dtime, timedelta

import icalendar
import recurring_ical_events
import requests

log = logging.getLogger(__name__)

USER_AGENT = "WallCal/1.0 (Raspberry Pi wall display)"


# --------------------------------------------------------------------------- fetch

def fetch_ics(url, timeout=30):
    if url.startswith("webcal://"):
        url = "https://" + url[len("webcal://"):]
    r = requests.get(url, timeout=timeout, headers={"User-Agent": USER_AGENT})
    r.raise_for_status()
    body = r.content
    if b"BEGIN:VCALENDAR" not in body[:2000]:
        raise ValueError("That address didn't return a calendar. Use an iCal (.ics) link, "
                         "for example Outlook's published ICS link.")
    return body


def calendar_name(ics_bytes):
    try:
        cal = icalendar.Calendar.from_ical(ics_bytes)
        name = cal.get("X-WR-CALNAME")
        return str(name) if name else ""
    except Exception:
        return ""


# --------------------------------------------------------------------------- parse

def clean_title(text):
    text = re.sub(r"\s{2,}", " ", text or "").strip()
    return text or "(No title)"


def _local(value, tz):
    if isinstance(value, datetime):
        if value.tzinfo is None:
            return value.replace(tzinfo=tz)
        return value.astimezone(tz)
    return value


def expand_events(ics_bytes, cal_meta, window_start: date, window_end: date, tz):
    """Expand one calendar into a list of event dicts between two dates (inclusive start)."""
    cal = icalendar.Calendar.from_ical(ics_bytes)
    try:
        query = recurring_ical_events.of(cal, skip_bad_series=True)
    except TypeError:  # older library versions
        query = recurring_ical_events.of(cal)
    occurrences = query.between(window_start, window_end)

    events = []
    for comp in occurrences:
        if comp.name != "VEVENT":
            continue
        if str(comp.get("STATUS", "")).upper() == "CANCELLED":
            continue
        dtstart = comp.get("DTSTART")
        if dtstart is None:
            continue
        start = _local(dtstart.dt, tz)
        dtend = comp.get("DTEND")
        duration = comp.get("DURATION")
        all_day = not isinstance(start, datetime)

        if all_day:
            end = dtend.dt if dtend is not None else None
            if isinstance(end, datetime):
                end = end.date()
            if end is None and duration is not None:
                end = start + duration.dt
            if end is None or end <= start:
                end = start + timedelta(days=1)
            first_day, last_day = start, end - timedelta(days=1)
        else:
            end = _local(dtend.dt, tz) if dtend is not None else None
            if end is not None and not isinstance(end, datetime):
                end = datetime.combine(end, dtime.min, tz)
            if end is None and duration is not None:
                end = start + duration.dt
            if end is None or end < start:
                end = start
            first_day = start.date()
            last_day = (end - timedelta(microseconds=1)).date() if end > start else start.date()

        summary = str(comp.get("SUMMARY", ""))

        events.append({
            "uid": str(comp.get("UID", "")),
            "title": clean_title(summary),
            "all_day": all_day,
            "start": start,
            "end": end,
            "first_day": first_day,
            "last_day": last_day,
            "color": cal_meta.get("color", "#4A90E2"),
            "calendar": cal_meta.get("name", ""),
        })
    return events


def fetch_window(today: date):
    """Dates to expand. The screen only shows today; a little margin covers the day changing."""
    return today - timedelta(days=1), today + timedelta(days=2)


# --------------------------------------------------------------------------- view helpers

def fmt_time(dt: datetime):
    h = dt.hour % 12 or 12
    suffix = "AM" if dt.hour < 12 else "PM"
    return f"{h} {suffix}" if dt.minute == 0 else f"{h}:{dt.minute:02d} {suffix}"


def _day_entry(ev, day: date, now: datetime):
    """How an event appears on one particular day."""
    if ev["all_day"]:
        label, sort_key, all_day, past = "All day", (0, ev["title"].lower()), True, False
    else:
        starts_today = ev["first_day"] == day
        ends_today = ev["last_day"] == day
        past = ev["end"] <= now
        if starts_today:
            label = fmt_time(ev["start"])
            sort_key, all_day = (1, ev["start"].timestamp(), ev["title"].lower()), False
        elif ends_today:
            label = "Until " + fmt_time(ev["end"])
            sort_key, all_day = (0, ev["title"].lower()), True
        else:
            label, sort_key, all_day = "All day", (0, ev["title"].lower()), True
    end_label = ""
    if not ev["all_day"] and ev["first_day"] == day and ev["end"] > ev["start"]:
        end_label = fmt_time(ev["end"]) if ev["last_day"] == day else ""
    return {
        "title": ev["title"],
        "time": label,
        "end": end_label,
        "all_day": all_day,
        "color": ev["color"],
        "past": past,
        "_sort": sort_key,
    }


def _sorted_entries(entries):
    entries.sort(key=lambda e: e["_sort"])
    seen, out = set(), []
    for e in entries:
        key = (e["title"], e["time"], e["color"])
        if key in seen:
            continue
        seen.add(key)
        e = dict(e)
        e.pop("_sort")
        out.append(e)
    return out
