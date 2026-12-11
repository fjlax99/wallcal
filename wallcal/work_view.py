"""Turns the parsed work feed (+ configured iCal calendars) into what the Work screen shows."""
import re
from datetime import datetime, timedelta

from .calendar_source import _day_entry, _sorted_entries, fmt_time

RED_UNDER = timedelta(hours=48)
AMBER_UNDER = timedelta(days=7)
DROP_PAST_DUE_AFTER = timedelta(days=1)
RECENT = timedelta(days=7)          # "new" addenda / quotes
MEETING_COLOR = "#8E88A8"


def _plural(n, word):
    return f"{n} {word}{'' if n == 1 else 's'}"


def countdown_text(due: datetime, now: datetime):
    """'2 days 4 hrs', '5 hrs 12 min', '12 min', 'Due now', 'Past due 3 hrs'."""
    delta = due - now
    past = delta.total_seconds() < 0
    secs = abs(int(delta.total_seconds()))
    days, rem = divmod(secs, 86400)
    hours, rem = divmod(rem, 3600)
    mins = rem // 60
    if days:
        text = f"{_plural(days, 'day')} {_plural(hours, 'hr')}" if hours else _plural(days, "day")
    elif hours:
        text = f"{_plural(hours, 'hr')} {mins} min"
    elif mins:
        text = f"{mins} min"
    else:
        return "Due now"
    return f"Past due {text}" if past else text


def urgency(due: datetime, now: datetime):
    """'red' under 48 hours (and past due), 'amber' under 7 days, else 'normal'."""
    left = due - now
    if left < RED_UNDER:
        return "red"
    if left < AMBER_UNDER:
        return "amber"
    return "normal"


def _day_label(d: datetime, now: datetime):
    if d.date() == now.date():
        return "Today"
    if d.date() == (now + timedelta(days=1)).date():
        return "Tomorrow"
    if d.date() == (now - timedelta(days=1)).date():
        return "Yesterday"
    if abs((d.date() - now.date()).days) < 7:
        return d.strftime("%a")
    return f"{d.strftime('%b')} {d.day}"


def _age(d: datetime, now: datetime):
    mins = int((now - d).total_seconds() // 60)
    if mins < 1:
        return "now"
    if mins < 60:
        return f"{mins} min ago"
    if mins < 24 * 60:
        return f"{mins // 60} hr ago"
    return _day_label(d, now)


def build_bids(bids, now):
    out = []
    for b in sorted(bids, key=lambda b: b["due"]):
        if now - b["due"] > DROP_PAST_DUE_AFTER:
            continue
        due = b["due"]
        out.append({
            "project": b["project"], "gc": b["gc"], "location": b["location"],
            "addenda": b["addenda_count"], "status": b["status"],
            "due": f"{_day_label(due, now)} · {fmt_time(due)}",
            "countdown": countdown_text(due, now),
            "urgency": urgency(due, now),
        })
    return out


def is_overdue(task, now):
    due = task["due"]
    if due is None:
        return False
    if task["due_date_only"]:
        return due.date() < now.date()
    return due < now


def group_tasks(tasks, now):
    """Groups by To Do list (in first-seen order); flagged emails get their own group
    at the end. Inside a group: overdue first, then by due date, then high importance."""
    groups, order = {}, []
    for t in tasks:
        name = "Flagged email" if t["source"] == "flagged_email" else t["list"]
        if name not in groups:
            groups[name] = []
            order.append(name)
        groups[name].append(t)
    if "Flagged email" in order:
        order.remove("Flagged email")
        order.append("Flagged email")

    far = now + timedelta(days=36500)
    out = []
    for name in order:
        items = sorted(groups[name], key=lambda t: (
            not is_overdue(t, now),
            t["due"] is None,
            t["due"] or far,
            t["importance"] != "high",
            t["title"].lower()))
        rows = []
        for t in items:
            overdue = is_overdue(t, now)
            due = ""
            if t["due"] is not None:
                due = _day_label(t["due"], now)
                if not t["due_date_only"] and t["due"].date() == now.date():
                    due = fmt_time(t["due"])
            rows.append({"title": t["title"], "due": due, "overdue": overdue,
                         "star": t["importance"] == "high",
                         "email": t["source"] == "flagged_email"})
        out.append({"name": name, "items": rows,
                    "overdue": sum(r["overdue"] for r in rows)})
    return out


def build_today(meetings, cal_events, now):
    """Feed meetings for today merged with today's events from the iCal calendars."""
    today = now.date()
    entries = []
    for ev in cal_events:
        if ev["first_day"] <= today <= ev["last_day"]:
            e = _day_entry(ev, today, now)
            e["location"] = ""
            entries.append(e)
    for m in meetings:
        first = m["start"].date()
        last = (m["end"] - timedelta(microseconds=1)).date() if m["end"] > m["start"] else first
        if not (first <= today <= last):
            continue
        ev = {"title": m["title"], "all_day": bool(m.get("all_day")), "start": m["start"], "end": m["end"],
              "first_day": first, "last_day": last, "color": MEETING_COLOR}
        e = _day_entry(ev, today, now)
        e["location"] = m["location"]
        entries.append(e)
    # Same meeting in both the feed and a calendar -> show once
    seen, merged = set(), []
    for e in sorted(entries, key=lambda e: e["_sort"]):
        key = (e["title"].casefold(), e["time"])
        if key in seen:
            continue
        seen.add(key)
        merged.append(e)
    return _sorted_entries(merged)


def build_inbox(feed, now):
    replies = [{"from": r["from"], "subject": r["subject"], "project": r["project"],
                "age": _age(r["received"], now)}
               for r in sorted(feed.get("replies_needed", []), key=lambda r: r["received"], reverse=True)]
    addenda = [{"project": a["project"], "number": a["number"], "summary": a["summary"],
                "age": _age(a["received"], now)}
               for a in sorted(feed.get("addenda", []), key=lambda a: a["received"], reverse=True)
               if now - a["received"] <= RECENT]
    quotes = [{"project": q["project"], "from": q["from"], "trade": q["trade"],
               "age": _age(q["received"], now)}
              for q in sorted(feed.get("quotes", []), key=lambda q: q["received"], reverse=True)
              if now - q["received"] <= RECENT]
    return {"replies": replies, "addenda": addenda, "quotes": quotes}


def _num(v):
    m = re.search(r"\d+", v or "")
    return int(m.group()) if m else None


def build_coverage(feed, now):
    """One row per open bid (soonest first): who has quoted it, the latest addendum and the
    RFI deadline. Quotes and addenda that don't name a bid on the board are ignored."""
    quotes, addenda = feed.get("quotes", []), feed.get("addenda", [])
    out = []
    for b in sorted(feed.get("bids", []), key=lambda b: b["due"]):
        if b["due"] < now:
            continue
        key = b["project"].casefold()
        senders = []
        for q in sorted((q for q in quotes if q["project"].casefold() == key), key=lambda q: q["received"]):
            name = q["from"] or "Quote"
            if name not in senders:
                senders.append(name)
        nums = [n for n in (_num(a["number"]) for a in addenda if a["project"].casefold() == key) if n]
        add = max(nums + ([b["addenda_count"]] if b["addenda_count"] else []), default=0)
        rfi = ""
        if b.get("rfi_due"):
            r = b["rfi_due"]
            rfi = "RFIs closed" if r < now else f"RFIs due {_day_label(r, now)}"
        left = b["due"] - now
        out.append({
            "project": b["project"], "urgency": urgency(b["due"], now),
            "due": _day_label(b["due"], now),
            "count": len(senders), "from": senders,
            # no pricing yet and due within a week: worth chasing
            "needs": not senders and left < AMBER_UNDER,
            "addendum": add, "rfi": rfi,
        })
    return out


def build_work_view(feed, cal_events, now):
    feed = feed or {}
    return {
        "bids": build_bids(feed.get("bids", []), now),
        "tasks": group_tasks(feed.get("tasks", []), now),
        "today": build_today(feed.get("meetings", []), cal_events, now),
        "inbox": build_inbox(feed, now),
        "coverage": build_coverage(feed, now),
    }
