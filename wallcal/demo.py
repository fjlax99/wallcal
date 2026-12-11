"""Sample data for `python -m wallcal.app --demo` (layout testing, no accounts needed).

Everything here is made up. Names are deliberately generic ("Sample …", "Example …").
"""
import json
import time
from datetime import datetime, timedelta


def _ev(title, day, color, start=None, end=None, days=1):
    if start is None:
        return {"uid": title, "title": title, "all_day": True, "start": day, "end": day + timedelta(days=days),
                "first_day": day, "last_day": day + timedelta(days=days - 1), "color": color,
                "calendar": ""}
    return {"uid": title, "title": title, "all_day": False, "start": start, "end": end,
            "first_day": start.date(), "last_day": end.date(), "color": color, "calendar": ""}


def work_feed_dict(now):
    """A fictional work feed, with times relative to `now` so countdowns look realistic."""
    today = now.date()
    tz = now.tzinfo

    def at(days, h, m=0):
        d = today + timedelta(days=days)
        return datetime(d.year, d.month, d.day, h, m, tzinfo=tz).isoformat()

    ago = lambda **kw: (now - timedelta(**kw)).isoformat()
    soon = lambda **kw: (now + timedelta(**kw)).isoformat()
    return {
        "generated_at": ago(minutes=7),
        "bids": [
            {"project": "Sample Library Renovation", "gc": "Acme Builders", "due": soon(hours=26, minutes=40),
             "location": "Springfield", "addenda_count": 3, "status": "Pricing", "rfi_due": ago(days=2)},
            {"project": "Example Fire Station No. 4", "gc": "Demo Construction Co.", "due": soon(days=4, hours=3),
             "location": "Riverton", "addenda_count": 1, "status": "Takeoff", "rfi_due": soon(days=1)},
            {"project": "Placeholder Middle School Addition", "gc": "Sample General Contractors",
             "due": soon(days=9, hours=5), "location": "Lakeside", "addenda_count": 0, "status": "Invited", "rfi_due": soon(days=4)},
            {"project": "Fictional Medical Office Fit-out", "gc": "Acme Builders", "due": soon(hours=5, minutes=12),
             "location": "Centerville", "addenda_count": 2, "status": "Final numbers"},
            {"project": "Test Park Pavilion", "gc": "Example Builders Inc.", "due": soon(days=13),
             "location": "Hill Valley", "status": "Reviewing plans"},
        ],
        "tasks": [
            {"title": "Send insurance certificate", "list": "Admin", "due": at(-1, 17), "importance": "high"},
            {"title": "Renew sample license", "list": "Admin", "due": at(6, 9)},
            {"title": "Call back about door hardware", "list": "Estimating", "due": at(0, 15)},
            {"title": "Update unit price sheet", "list": "Estimating", "importance": "high"},
            {"title": "Review alternate 2 scope", "list": "Estimating", "due": at(2, 12)},
            {"title": "Order plan set copies", "list": "Estimating"},
            {"title": "Approve timesheets", "list": "Tasks", "due": at(1, 12)},
            {"title": "RE: Example Fire Station – bid form", "list": "Flagged email", "source": "flagged_email",
             "importance": "high"},
            {"title": "Quote request – fictional elevator", "list": "Flagged email", "source": "flagged_email",
             "due": at(-2, 9)},
        ],
        # relative to now so the demo always has something past, current and coming up
        "meetings": [
            {"title": "Estimating stand-up", "start": ago(hours=2), "end": ago(hours=1, minutes=45),
             "location": "Video call"},
            {"title": "Pre-bid walkthrough", "start": soon(minutes=40), "end": soon(hours=1, minutes=40),
             "location": "Job site"},
            {"title": "Scope review – Sample Library", "start": soon(hours=2), "end": soon(hours=3)},
            {"title": "Subcontractor call", "start": soon(hours=3, minutes=30), "end": soon(hours=4)},
        ],
        "replies_needed": [
            {"from": "Pat Example", "subject": "RFI 12 question", "received": ago(hours=2),
             "project": "Sample Library Renovation"},
            {"from": "Sam Sample", "subject": "Bid date confirmation", "received": ago(hours=5)},
            {"from": "Alex Placeholder", "subject": "Revised drawings?", "received": ago(days=1, hours=3),
             "project": "Example Fire Station No. 4"},
        ],
        "addenda": [
            {"project": "Sample Library Renovation", "number": "3", "received": ago(hours=1, minutes=20),
             "summary": "Revised door schedule"},
            {"project": "Example Fire Station No. 4", "number": "1", "received": ago(days=1),
             "summary": "Bid date unchanged"},
        ],
        "quotes": [
            {"project": "Example Fire Station No. 4", "from": "Northwind Electric", "received": ago(hours=3),
             "trade": "Electrical"},
            {"project": "Example Fire Station No. 4", "from": "Sample Sheet Metal", "received": ago(days=1),
             "trade": "Ductwork"},
            {"project": "Fictional Medical Office Fit-out", "from": "Acme Air Balance", "received": ago(days=2)},
            {"project": "Fictional Medical Office Fit-out", "from": "Demo Controls Co.", "received": ago(days=1)},
            {"project": "Fictional Medical Office Fit-out", "from": "Placeholder Equipment", "received": ago(hours=6)},
            {"project": "Test Park Pavilion", "from": "Example Insulation", "received": ago(days=3)},
        ],
    }


def load_into(backend):
    from . import work_feed
    tz = backend._tz
    now = datetime.now(tz)
    today = now.date()
    backend._feed = work_feed.parse(json.dumps(work_feed_dict(now)), tz)
    # A couple of "Outlook calendar" events, as if from a published .ics
    rel = lambda minutes: now + timedelta(minutes=minutes)
    backend._events = [
        _ev("Office closed – holiday party", today, "#8FA89A"),
        _ev("Lunch with the estimating team", None, "#8FA3BC", rel(-60), rel(-10)),
        _ev("Plan room pickup", None, "#8FA3BC", rel(130), rel(145)),
    ]
    backend._weather = {"temp": 42, "high": 48, "low": 31, "rain": 20, "desc": "Partly cloudy",
                        "icon": "⛅", "place": "Springfield"}
    for k in backend._status:
        backend._status[k]["updated"] = time.time()
