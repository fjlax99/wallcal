"""Work feed parsing, staleness, and the Work screen view model. All data is fictional."""
import json
import os
import subprocess
import tempfile
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

os.environ.setdefault("WALLCAL_HOME", tempfile.mkdtemp())

from wallcal import work_feed as wf  # noqa: E402
from wallcal import work_view as wv  # noqa: E402

TZ = ZoneInfo("America/New_York")
NOW = datetime(2026, 12, 9, 10, 0, tzinfo=TZ)  # a Wednesday, 10 AM


def at(days=0, hours=0, minutes=0):
    return (NOW + timedelta(days=days, hours=hours, minutes=minutes)).isoformat()


GOOD = {
    "generated_at": at(minutes=-20),
    "bids": [
        {"project": "Sample Library Renovation", "gc": "Acme Builders", "due": at(days=2, hours=4),
         "location": "Springfield", "addenda_count": 2, "status": "Pricing"},
        {"project": "Example Fire Station", "gc": "Contoso Construction", "due": at(hours=30)},
        {"project": "Demo Parking Deck", "gc": "Fabrikam GC", "due": at(days=12)},
        {"project": "Old Past Bid", "gc": "Acme Builders", "due": at(days=-2)},
        {"project": "Just Missed", "gc": "Acme Builders", "due": at(hours=-5)},
    ],
    "tasks": [
        {"title": "Send insurance cert", "list": "Admin", "due": "2026-12-08", "source": "todo"},
        {"title": "Review scope sheet", "list": "Estimating", "due": at(days=1), "importance": "high", "source": "todo"},
        {"title": "Update bid log", "list": "Admin", "source": "todo"},
        {"title": "Call back about site visit", "list": "Inbox", "due": at(hours=-1), "source": "flagged_email"},
        {"title": "Order plans", "list": "Estimating", "due": "2026-12-20", "importance": "low", "source": "todo"},
    ],
    "meetings": [
        {"title": "Pre-bid walkthrough", "start": at(hours=1), "end": at(hours=2), "location": "Job site"},
        {"title": "Yesterday's call", "start": at(days=-1), "end": at(days=-1, hours=1)},
    ],
    "replies_needed": [
        {"from": "Pat Example", "subject": "RFI 12 question", "received": at(hours=-3), "project": "Sample Library Renovation"},
        {"from": "Sam Sample", "subject": "Schedule?", "received": at(hours=-1)},
    ],
    "addenda": [
        {"project": "Sample Library Renovation", "number": "3", "received": at(hours=-2), "summary": "Revised door schedule"},
        {"project": "Ancient Job", "number": "1", "received": at(days=-20)},
    ],
    "quotes": [{"project": "Example Fire Station", "from": "Northwind Electric", "received": at(hours=-4), "trade": "Electrical"}],
}


# ------------------------------------------------------------------ parsing

def test_parse_good():
    f = wf.parse(json.dumps(GOOD), TZ)
    assert f["skipped"] == 0
    assert len(f["bids"]) == 5 and f["bids"][0]["addenda_count"] == 2
    assert f["generated_at"] == NOW - timedelta(minutes=20)
    assert f["tasks"][3]["source"] == "flagged_email"
    assert f["tasks"][0]["due_date_only"] is True


def test_parse_partial_skips_bad_items():
    data = {
        "generated_at": "2026-12-09T09:00:00Z",
        "bids": [
            {"project": "Good one", "gc": "Acme Builders", "due": "2026-12-12T14:00:00-05:00"},
            {"project": "No due date", "gc": "Acme Builders"},
            {"gc": "No project", "due": "2026-12-12T14:00:00-05:00"},
            {"project": "Bad date", "due": "next Tuesday"},
            "not an object",
            {"project": "Weird types", "due": "2026-12-12", "addenda_count": "lots", "gc": ["x"]},
        ],
        "tasks": [{"title": "ok"}, {"list": "missing title"}, {"title": "bad importance", "importance": "urgent!!"}],
        "meetings": "not a list",
        # replies_needed / addenda / quotes missing entirely
    }
    f = wf.parse(json.dumps(data), TZ)
    assert [b["project"] for b in f["bids"]] == ["Good one", "Weird types"]
    assert f["bids"][1]["addenda_count"] is None and f["bids"][1]["gc"] == ""
    assert f["generated_at"].tzinfo is not None and f["generated_at"].hour == 4  # 09:00Z -> 4 AM ET
    assert [t["title"] for t in f["tasks"]] == ["ok", "bad importance"]
    assert f["tasks"][0]["list"] == "Tasks" and f["tasks"][1]["importance"] == "normal"
    assert f["meetings"] == [] and f["replies_needed"] == [] and f["quotes"] == []
    assert f["skipped"] == 4 + 1 + 1  # 4 bad bids, 1 bad task, meetings not a list


def test_parse_malformed():
    for bad in ("", "not json", "[1, 2, 3]", "null", '{"bids": [', b"\xff\xfe".decode("latin-1")):
        with pytest.raises(wf.FeedError):
            wf.parse(bad, TZ)
    # An empty object is fine: nothing to show
    f = wf.parse("{}", TZ)
    assert f["bids"] == [] and f["generated_at"] is None


def test_naive_times_are_local():
    f = wf.parse(json.dumps({"meetings": [{"title": "m", "start": "2026-12-09T13:00:00",
                                           "end": "2026-12-09T14:00:00"}]}), TZ)
    assert f["meetings"][0]["start"] == datetime(2026, 12, 9, 13, tzinfo=TZ)


# ------------------------------------------------------------------ staleness

def test_stale_rules():
    wed_10am = NOW
    assert wf.stale_note(wed_10am - timedelta(hours=2, minutes=59), wed_10am) == ""
    note = wf.stale_note(wed_10am - timedelta(hours=3, minutes=1), wed_10am)
    assert note == "Feed not updated since 6:59 AM"
    # Outside work hours (weekday evening, and weekend) the limit is 36 hours
    wed_9pm = datetime(2026, 12, 9, 21, tzinfo=TZ)
    assert wf.stale_note(wed_9pm - timedelta(hours=20), wed_9pm) == ""
    sat_noon = datetime(2026, 12, 12, 12, tzinfo=TZ)
    assert wf.stale_note(sat_noon - timedelta(hours=30), sat_noon) == ""
    assert wf.stale_note(sat_noon - timedelta(hours=37), sat_noon).startswith("Feed not updated since Thu Dec 10")
    assert wf.stale_note(None, NOW) != ""


# ------------------------------------------------------------------ bids

def test_countdown_text_and_colors():
    assert wv.countdown_text(NOW + timedelta(days=2, hours=4), NOW) == "2 days 4 hrs"
    assert wv.countdown_text(NOW + timedelta(days=1, minutes=30), NOW) == "1 day"
    assert wv.countdown_text(NOW + timedelta(hours=5, minutes=12), NOW) == "5 hrs 12 min"
    assert wv.countdown_text(NOW + timedelta(minutes=12), NOW) == "12 min"
    assert wv.countdown_text(NOW + timedelta(seconds=20), NOW) == "Due now"
    assert wv.countdown_text(NOW - timedelta(hours=3), NOW) == "Past due 3 hrs 0 min"
    assert wv.urgency(NOW + timedelta(hours=47, minutes=59), NOW) == "red"
    assert wv.urgency(NOW + timedelta(hours=48), NOW) == "amber"
    assert wv.urgency(NOW + timedelta(days=6, hours=23), NOW) == "amber"
    assert wv.urgency(NOW + timedelta(days=7), NOW) == "normal"
    assert wv.urgency(NOW - timedelta(hours=1), NOW) == "red"


def test_bids_sorted_and_old_past_due_dropped():
    f = wf.parse(json.dumps(GOOD), TZ)
    bids = wv.build_bids(f["bids"], NOW)
    assert [b["project"] for b in bids] == ["Just Missed", "Example Fire Station",
                                            "Sample Library Renovation", "Demo Parking Deck"]
    assert [b["urgency"] for b in bids] == ["red", "red", "amber", "normal"]
    assert bids[2]["countdown"] == "2 days 4 hrs" and bids[2]["addenda"] == 2
    assert bids[1]["due"] == "Tomorrow · 4 PM"
    assert bids[3]["due"] == "Dec 21 · 10 AM"


# ------------------------------------------------------------------ tasks

def test_task_grouping_and_overdue():
    f = wf.parse(json.dumps(GOOD), TZ)
    groups = wv.group_tasks(f["tasks"], NOW)
    assert [g["name"] for g in groups] == ["Admin", "Estimating", "Flagged email"]
    admin = groups[0]["items"]
    assert admin[0]["title"] == "Send insurance cert" and admin[0]["overdue"]  # due yesterday (date only)
    assert admin[1]["title"] == "Update bid log" and not admin[1]["overdue"] and admin[1]["due"] == ""
    est = groups[1]["items"]
    assert est[0]["title"] == "Review scope sheet" and est[0]["star"] and est[0]["due"] == "Tomorrow"
    flagged = groups[2]["items"]
    assert flagged[0]["overdue"] and flagged[0]["email"] and groups[2]["overdue"] == 1


def test_date_only_due_today_is_not_overdue():
    t = {"title": "x", "list": "L", "due": datetime(2026, 12, 9, tzinfo=TZ), "due_date_only": True,
         "importance": "normal", "source": "todo"}
    assert not wv.is_overdue(t, NOW)
    assert wv.is_overdue(dict(t, due_date_only=False), NOW)


def test_overdue_sorts_first_then_high_importance():
    mk = lambda title, due, imp="normal": {"title": title, "list": "L", "due": due, "due_date_only": False,
                                          "importance": imp, "source": "todo"}
    later = NOW + timedelta(days=3)
    tasks = [mk("b-normal", later), mk("a-high", later, "high"), mk("late", NOW - timedelta(hours=1)), mk("none", None)]
    names = [r["title"] for r in wv.group_tasks(tasks, NOW)[0]["items"]]
    assert names == ["late", "a-high", "b-normal", "none"]


# ------------------------------------------------------------------ today + inbox

def test_today_merges_feed_meetings_with_ical():
    f = wf.parse(json.dumps(GOOD), TZ)
    ical = [{"uid": "1", "title": "Pre-bid walkthrough", "all_day": False,
             "start": NOW + timedelta(hours=1), "end": NOW + timedelta(hours=2),
             "first_day": date(2026, 12, 9), "last_day": date(2026, 12, 9), "color": "#4A90E2",
             "calendar": "", "countdown": False},
            {"uid": "2", "title": "Team standup", "all_day": False,
             "start": NOW - timedelta(hours=1), "end": NOW - timedelta(minutes=45),
             "first_day": date(2026, 12, 9), "last_day": date(2026, 12, 9), "color": "#4A90E2",
             "calendar": "", "countdown": False}]
    today = wv.build_today(f["meetings"], ical, NOW)
    assert [e["title"] for e in today] == ["Team standup", "Pre-bid walkthrough"]  # deduped, yesterday's dropped
    assert today[0]["past"] and today[1]["time"] == "11 AM"


def test_inbox_recent_only():
    f = wf.parse(json.dumps(GOOD), TZ)
    inbox = wv.build_inbox(f, NOW)
    assert [r["from"] for r in inbox["replies"]] == ["Sam Sample", "Pat Example"]
    assert [a["project"] for a in inbox["addenda"]] == ["Sample Library Renovation"]
    assert inbox["quotes"][0]["trade"] == "Electrical" and inbox["replies"][1]["age"] == "3 hr ago"


def test_build_work_view_empty_feed():
    v = wv.build_work_view(None, [], NOW)
    assert v["bids"] == [] and v["tasks"] == [] and v["today"] == []


# ------------------------------------------------------------------ git sync (local repo, no network)

def _git(cwd, *args):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=cwd,
                   check=True, capture_output=True)


def test_sync_clones_then_hard_resets(tmp_path, monkeypatch):
    monkeypatch.setattr(wf, "CLONE_DIR", tmp_path / "clone")
    origin, seed = tmp_path / "origin.git", tmp_path / "seed"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "trunk", str(origin)], check=True)
    subprocess.run(["git", "clone", "-q", str(origin), str(seed)], check=True, capture_output=True)
    (seed / "work-feed.json").write_text('{"bids": []}')
    _git(seed, "add", "-A"); _git(seed, "commit", "-qm", "1"); _git(seed, "push", "-q", "origin", "HEAD:trunk")

    wf.sync(str(origin), allow_any_url=True)
    assert wf.read_file("work-feed.json") == '{"bids": []}'
    # Local junk in the data clone is thrown away; new commits arrive
    (wf.CLONE_DIR / "work-feed.json").write_text("garbage")
    (seed / "work-feed.json").write_text('{"bids": [1]}')
    _git(seed, "commit", "-qam", "2"); _git(seed, "push", "-q", "origin", "HEAD:trunk")
    wf.sync(str(origin), allow_any_url=True)
    assert wf.read_file("work-feed.json") == '{"bids": [1]}'
    assert "default branch: trunk" in wf.test_connection(str(origin), allow_any_url=True)
    with pytest.raises(wf.FeedError):
        wf.read_file("../secrets")


def test_url_and_path_validation():
    assert wf.valid_url("git@github.com:someone/wallcal-feed.git")
    assert wf.valid_url("ssh://git@github.com/someone/wallcal-feed.git")
    for bad in ("", "https://github.com/x/y", "--upload-pack=touch /tmp/x", "ext::sh -c touch",
                "/local/path", "git@github.com:x/y; rm -rf ~"):
        assert not wf.valid_url(bad), bad
    assert wf.valid_path("work-feed.json") and wf.valid_path("feeds/work.json")
    assert not wf.valid_path("../x") and not wf.valid_path("/etc/passwd") and not wf.valid_path("")


def test_create_key(tmp_path, monkeypatch):
    monkeypatch.setattr(wf, "KEY_FILE", tmp_path / "feed_key")
    pub = wf.create_key()
    assert pub.startswith("ssh-ed25519 ") and pub.endswith("wallcal-feed-readonly")
    assert oct((tmp_path / "feed_key").stat().st_mode & 0o777) == "0o600"
    assert wf.create_key() == pub          # not replaced unless asked
    assert wf.create_key(replace=True) != pub


def test_git_ignores_personal_git_config(monkeypatch):
    """URL rewrites or credential helpers from the user's git setup must never touch the feed."""
    monkeypatch.setenv("GIT_CONFIG_COUNT", "1")
    monkeypatch.setenv("GIT_CONFIG_KEY_0", "url.https://example.invalid/.insteadof")
    monkeypatch.setenv("GIT_CONFIG_VALUE_0", "git@github.com:")
    monkeypatch.setenv("GIT_ASKPASS", "/bin/echo")
    env = wf._git_env()
    assert not any(k.startswith("GIT_CONFIG_KEY_") for k in env)
    assert "GIT_CONFIG_COUNT" not in env and "GIT_ASKPASS" not in env
    assert env["GIT_CONFIG_GLOBAL"] == os.devnull and env["GIT_CONFIG_NOSYSTEM"] == "1"
    assert "IdentitiesOnly=yes" in env["GIT_SSH_COMMAND"]


def test_all_day_meetings():
    """Outlook all-day items (out of office, holidays) show as 'All day', on that day only."""
    feed = wf.parse(json.dumps({"generated_at": at(), "meetings": [
        {"title": "Sample office holiday", "start": "2026-12-09", "all_day": True},
        {"title": "Example trade show", "start": "2026-12-08T00:00:00-05:00",
         "end": "2026-12-10T00:00:00-05:00", "all_day": True},
        {"title": "Yesterday only", "start": "2026-12-08", "end": "2026-12-09", "all_day": True},
        {"title": "Late call", "start": at(hours=2), "end": at(hours=3)},
    ]}), TZ)
    today = wv.build_today(feed["meetings"], [], NOW)
    assert [(e["title"], e["time"]) for e in today] == [
        ("Example trade show", "All day"), ("Sample office holiday", "All day"), ("Late call", "12 PM")]


def test_windows_exporter_output_shape():
    """The shape Export-WorkFeed.ps1 writes on Windows PowerShell 5.1: BOM-less UTF-8, \\u0027-style
    escapes, date-only task dues, all-day meetings, optional fields left out. Nothing skipped."""
    text = (
        '{\r\n    "generated_at":  "2026-12-09T09:45:00-05:00",\r\n'
        '    "bids":  [ { "project":  "Sample Library Renovation", "due":  "2026-12-11T14:00:00-05:00",'
        ' "gc":  "Acme Builders", "location":  "Springfield", "addenda_count":  2, "status":  "Pricing" },'
        ' { "project":  "Example Fire Station", "due":  "2026-12-18T10:00:00-05:00" } ],\r\n'
        '    "tasks":  [ { "title":  "Send insurance cert", "list":  "Tasks", "source":  "todo",'
        ' "due":  "2026-12-08", "importance":  "high" },'
        ' { "title":  "RE: Bidder\\u0027s list", "list":  "Flagged email", "source":  "flagged_email" } ],\r\n'
        '    "meetings":  [ { "title":  "Sample holiday", "start":  "2026-12-09", "end":  "2026-12-10", "all_day":  true },'
        ' { "title":  "Pre-bid walkthrough", "start":  "2026-12-09T11:00:00-05:00",'
        ' "end":  "2026-12-09T12:00:00-05:00", "location":  "Job site" } ],\r\n'
        '    "replies_needed":  [ { "from":  "Pat Example", "subject":  "RFI 12 question",'
        ' "received":  "2026-12-09T07:15:00-05:00", "project":  "Sample Library Renovation" } ],\r\n'
        '    "addenda":  [ { "project":  "Sample Library Renovation", "received":  "2026-12-09T08:02:00-05:00",'
        ' "number":  "3", "summary":  "Addendum 3 - Sample Library Renovation" } ],\r\n'
        '    "quotes":  [ ]\r\n}'
    )
    feed = wf.parse(text, TZ)
    assert feed["skipped"] == 0
    view = wv.build_work_view(feed, [], NOW)
    assert [b["project"] for b in view["bids"]] == ["Sample Library Renovation", "Example Fire Station"]
    groups = {g["name"]: g for g in view["tasks"]}
    assert groups["Tasks"]["items"][0]["overdue"] and groups["Tasks"]["items"][0]["star"]
    assert groups["Flagged email"]["items"][0]["title"] == "RE: Bidder's list"
    assert view["today"][0]["time"] == "All day"
    assert view["inbox"]["replies"][0]["from"] == "Pat Example"


def test_bid_coverage():
    tz = ZoneInfo("America/New_York")
    now = datetime(2026, 3, 2, 9, 0, tzinfo=tz)
    feed = wf.parse(json.dumps({
        "bids": [
            {"project": "Sample Library", "due": "2026-03-04T14:00:00-05:00", "addenda_count": 1,
             "rfi_due": "2026-03-01T12:00:00-05:00"},
            {"project": "Example Hall", "due": "2026-03-05T14:00:00-05:00",
             "rfi_due": "2026-03-03T12:00:00-05:00"},
            {"project": "Far Away Pavilion", "due": "2026-04-30T14:00:00-05:00"},
            {"project": "Old Job", "due": "2026-02-01T14:00:00-05:00"},
        ],
        "quotes": [
            {"project": "Sample Library", "from": "Acme Air", "received": "2026-02-27T10:00:00-05:00"},
            {"project": "Sample Library", "from": "Demo Controls", "received": "2026-02-28T10:00:00-05:00"},
            {"project": "sample library", "from": "Acme Air", "received": "2026-03-01T10:00:00-05:00"},
            {"project": "Not On Board", "from": "Someone", "received": "2026-03-01T10:00:00-05:00"},
        ],
        "addenda": [
            {"project": "Sample Library", "number": "3", "received": "2026-02-28T10:00:00-05:00"},
            {"project": "Sample Library", "number": "2", "received": "2026-02-27T10:00:00-05:00"},
        ],
    }), tz)
    cov = wv.build_work_view(feed, [], now)["coverage"]
    assert [c["project"] for c in cov] == ["Sample Library", "Example Hall", "Far Away Pavilion"]
    lib, hall, far = cov
    assert lib["count"] == 2 and lib["from"] == ["Acme Air", "Demo Controls"]
    assert lib["addendum"] == 3 and lib["rfi"] == "RFIs closed" and not lib["needs"]
    assert hall["count"] == 0 and hall["needs"] and hall["rfi"] == "RFIs due Tomorrow"
    assert far["count"] == 0 and not far["needs"] and far["rfi"] == ""
