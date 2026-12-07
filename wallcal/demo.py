"""Sample data for `python -m wallcal.app --demo` (layout testing, no accounts needed)."""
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


def load_into(backend):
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
