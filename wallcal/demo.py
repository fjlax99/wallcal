"""Sample data for `python -m wallcal.app --demo [family|work]` (layout testing, no accounts needed).

Everything here is made up. Work demo names are deliberately generic ("Sample …", "Example …").
"""
import json
import time
from datetime import datetime, timedelta


def _ev(title, day, color, start=None, end=None, countdown=False, days=1):
    if start is None:
        return {"uid": title, "title": title, "all_day": True, "start": day, "end": day + timedelta(days=days),
                "first_day": day, "last_day": day + timedelta(days=days - 1), "color": color,
                "calendar": "", "countdown": countdown}
    return {"uid": title, "title": title, "all_day": False, "start": start, "end": end,
            "first_day": start.date(), "last_day": end.date(), "color": color, "calendar": "",
            "countdown": countdown}


def load_into(backend, mode="family"):
    if mode == "work":
        return load_work(backend)
    tz = backend._tz
    now = datetime.now(tz)
    today = now.date()

    def at(d, h, m=0):
        return datetime(d.year, d.month, d.day, h, m, tzinfo=tz)

    blue, purple, pink, green = "#4A90E2", "#9B6DD6", "#E2679A", "#3BAA7A"
    d = lambda n: today + timedelta(days=n)
    backend._events = [
        _ev("Trash & recycling", today, green),
        _ev("Dentist – Emma", None, blue, at(today, 8, 30), at(today, 9, 15)),
        _ev("Soccer practice", None, purple, at(today, 16), at(today, 17, 30)),
        _ev("Dinner with the Parkers", None, pink, at(today, 18, 30), at(today, 20)),
        _ev("Piano lesson", None, purple, at(d(1), 15, 30), at(d(1), 16, 15)),
        _ev("Book club", None, pink, at(d(1), 19), at(d(1), 21)),
        _ev("Early dismissal", d(2), blue),
        _ev("Grocery pickup", None, green, at(d(2), 10), at(d(2), 10, 30)),
        _ev("Movie night", None, pink, at(d(3), 19), at(d(3), 21)),
        _ev("Mom's birthday", d(5), pink, countdown=True),
        _ev("Beach vacation", d(18), blue, countdown=True, days=6),
        _ev("Emma's recital", None, purple, at(d(31), 18), at(d(31), 19), countdown=True),
        _ev("Field trip", d(9), blue),
        _ev("Swim lessons", None, purple, at(d(4), 9), at(d(4), 10)),
        _ev("Farmers market", None, green, at(d(4), 11), at(d(4), 12)),
        _ev("Birthday party – Liam", None, pink, at(d(4), 14), at(d(4), 16)),
        _ev("Church", None, blue, at(d(5), 10), at(d(5), 11, 30)),
        _ev("Family dinner at Grandma's", None, pink, at(d(5), 17), at(d(5), 19)),
        _ev("Yoga", None, green, at(d(6), 7), at(d(6), 8)),
        _ev("Parent-teacher conference", None, blue, at(d(6), 15, 30), at(d(6), 16)),
        _ev("Haircut", None, green, at(d(12), 11), at(d(12), 12)),
        _ev("Game night", None, purple, at(d(-3), 19), at(d(-3), 21)),
        _ev("Recycling", d(7), green),
        _ev("Recycling", d(14), green),
    ]
    backend._shopping = {"items": [{"text": t, "indent": 0} for t in
                                   ["Bananas", "Milk (2%)", "Eggs", "Sourdough bread", "Apples",
                                    "Chicken thighs", "Paper towels", "Coffee", "Greek yogurt", "Spinach"]]}
    backend._weather = {"temp": 42, "high": 48, "low": 31, "rain": 20, "desc": "Partly cloudy",
                        "icon": "⛅", "place": "Brooklyn, New York"}
    for k in backend._status:
        backend._status[k]["updated"] = time.time()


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
             "location": "Springfield", "addenda_count": 3, "status": "Pricing"},
            {"project": "Example Fire Station No. 4", "gc": "Demo Construction Co.", "due": soon(days=4, hours=3),
             "location": "Riverton", "addenda_count": 1, "status": "Takeoff"},
            {"project": "Placeholder Middle School Addition", "gc": "Sample General Contractors",
             "due": soon(days=9, hours=5), "location": "Lakeside", "addenda_count": 0, "status": "Invited"},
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
        ],
    }


def load_work(backend):
    from . import work_feed
    tz = backend._tz
    now = datetime.now(tz)
    today = now.date()
    backend._feed = work_feed.parse(json.dumps(work_feed_dict(now)), tz)
    # A couple of "Outlook calendar" events, as if from a published .ics
    rel = lambda minutes: now + timedelta(minutes=minutes)
    backend._events = [
        _ev("Office closed – holiday party", today, "#3BAA7A"),
        _ev("Lunch with the estimating team", None, "#4A90E2", rel(-60), rel(-10)),
        _ev("Plan room pickup", None, "#4A90E2", rel(130), rel(145)),
    ]
    backend._shopping = {"items": []}
    backend._weather = {"temp": 42, "high": 48, "low": 31, "rain": 20, "desc": "Partly cloudy",
                        "icon": "⛅", "place": "Springfield"}
    backend._mode_override = "work"
    for k in backend._status:
        backend._status[k]["updated"] = time.time()
