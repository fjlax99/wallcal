"""Work feed: work-feed.json read from a PRIVATE GitHub repo with a read-only deploy key.

Something outside this project (a scheduled job on a work computer, for example)
pushes work-feed.json to that repo. The Pi only reads it, over SSH, with a key made
just for this. It never signs in to Microsoft or any other service.
Schema: docs/work-feed.md
"""
import json
import logging
import os
import re
import shutil
import subprocess
from datetime import date, datetime, timedelta

from . import paths

log = logging.getLogger(__name__)

KEY_FILE = paths.CONFIG_DIR / "feed_key"
KNOWN_HOSTS = paths.CONFIG_DIR / "feed_known_hosts"
CLONE_DIR = paths.DATA_DIR / "feed"
GIT_TIMEOUT = 60

# git@github.com:owner/repo.git  or  ssh://git@github.com/owner/repo.git
_URL_RE = re.compile(r"^(?:[\w.-]+@[\w.-]+:[\w./~-]+|ssh://[\w.-]+@[\w.-]+(?::\d+)?/[\w./~-]+)$")


class FeedError(Exception):
    pass


# --------------------------------------------------------------------------- key

def public_key():
    pub = KEY_FILE.with_suffix(".pub")
    return pub.read_text().strip() if pub.exists() else None


def create_key(replace=False):
    """Make an ed25519 key pair used only for the feed. Returns the public key."""
    paths.ensure_dirs()
    if KEY_FILE.exists() and not replace:
        return public_key()
    for p in (KEY_FILE, KEY_FILE.with_suffix(".pub")):
        if p.exists():
            p.unlink()
    p = subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "wallcal-feed-readonly",
                        "-f", str(KEY_FILE)], capture_output=True, text=True, timeout=30)
    if p.returncode != 0:
        raise FeedError(p.stderr.strip() or "ssh-keygen failed")
    os.chmod(KEY_FILE, 0o600)
    return public_key()


# --------------------------------------------------------------------------- git

def valid_url(url):
    return bool(url) and not url.startswith("-") and bool(_URL_RE.match(url))


def valid_path(rel):
    rel = (rel or "").strip()
    return bool(rel) and not rel.startswith(("/", "-")) and ".." not in rel.split("/")


def _git_env():
    env = dict(os.environ)
    env["GIT_SSH_COMMAND"] = (
        f"ssh -i '{KEY_FILE}' -o IdentitiesOnly=yes -o BatchMode=yes "
        f"-o StrictHostKeyChecking=accept-new -o UserKnownHostsFile='{KNOWN_HOSTS}' "
        f"-o ConnectTimeout=20"
    )
    env["GIT_TERMINAL_PROMPT"] = "0"
    # The clone is the app's own: ignore personal/system git settings (URL rewrites, credential
    # helpers, hooks) so only the read-only deploy key is ever used.
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    for k in list(env):
        if k.startswith(("GIT_CONFIG_KEY_", "GIT_CONFIG_VALUE_")) or k in (
                "GIT_CONFIG_COUNT", "GIT_CONFIG_PARAMETERS", "GIT_ASKPASS", "SSH_ASKPASS", "GIT_DIR",
                "GIT_WORK_TREE"):
            del env[k]
    return env


def _git(args, cwd=None, check=True):
    p = subprocess.run(["git", *args], cwd=cwd, env=_git_env(), capture_output=True,
                       text=True, timeout=GIT_TIMEOUT)
    if check and p.returncode != 0:
        raise FeedError((p.stderr or p.stdout).strip() or f"git {args[0]} failed")
    return p.stdout.strip()


def _check_ready(url, allow_any_url=False):
    if not allow_any_url and not valid_url(url):
        raise FeedError("That doesn't look like an SSH address. It should look like "
                        "git@github.com:OWNER/REPO.git")
    if not allow_any_url and not KEY_FILE.exists():
        raise FeedError("No key yet. Tap “Create key” first.")


def test_connection(url, allow_any_url=False):
    """Returns a short success message, or raises FeedError with git's exact error."""
    _check_ready(url, allow_any_url)
    out = _git(["ls-remote", "--symref", "--", url, "HEAD"])
    m = re.search(r"ref: refs/heads/(\S+)\s+HEAD", out)
    return f"Connected (default branch: {m.group(1)})" if m else "Connected"


def sync(url, allow_any_url=False):
    """Bring the data-only clone up to date with the repo's default branch.
    The clone is owned by WallCal: local state is always thrown away."""
    _check_ready(url, allow_any_url)
    paths.ensure_dirs()
    current = None
    if (CLONE_DIR / ".git").exists():
        current = _git(["config", "--get", "remote.origin.url"], cwd=CLONE_DIR, check=False)
    if current != url:
        if CLONE_DIR.exists():
            shutil.rmtree(CLONE_DIR)
        _git(["clone", "-q", "--depth", "1", "--single-branch", "--", url, str(CLONE_DIR)])
        return
    _git(["fetch", "-q", "--depth", "1", "origin", "HEAD"], cwd=CLONE_DIR)
    _git(["reset", "-q", "--hard", "FETCH_HEAD"], cwd=CLONE_DIR)
    _git(["clean", "-qfdx"], cwd=CLONE_DIR, check=False)


def read_file(rel):
    if not valid_path(rel):
        raise FeedError("The file path should be inside the repo, like work-feed.json")
    p = (CLONE_DIR / rel).resolve()
    if CLONE_DIR.resolve() not in p.parents:
        raise FeedError("The file path should be inside the repo, like work-feed.json")
    if not p.exists():
        raise FeedError(f"“{rel}” isn't in the feed repo (yet).")
    return p.read_text(encoding="utf-8-sig")


# --------------------------------------------------------------------------- parse

def parse_time(value, tz):
    """ISO-8601 -> aware datetime (local tz if no offset). Date-only -> start of day.
    Returns (datetime, is_date_only) or (None, False)."""
    if not isinstance(value, str) or not value.strip():
        return None, False
    v = value.strip()
    date_only = bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", v))
    if v.endswith("Z"):
        v = v[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(v)
    except ValueError:
        return None, False
    dt = dt.replace(tzinfo=tz) if dt.tzinfo is None else dt.astimezone(tz)
    return dt, date_only


def _text(item, key, required=False, limit=200):
    v = item.get(key)
    if v is None or (isinstance(v, str) and not v.strip()):
        if required:
            raise ValueError(f"missing {key}")
        return ""
    if not isinstance(v, (str, int, float)):
        if required:
            raise ValueError(f"bad {key}")
        return ""
    return str(v).strip()[:limit]


def _int(item, key):
    v = item.get(key)
    if isinstance(v, bool):
        return None
    if isinstance(v, int):
        return v
    if isinstance(v, str) and v.strip().isdigit():
        return int(v.strip())
    return None


def _when(item, key, tz, required=False):
    dt, date_only = parse_time(item.get(key), tz)
    if dt is None and required:
        raise ValueError(f"missing or bad {key}")
    return dt, date_only


def _bid(i, tz):
    due, _ = _when(i, "due", tz, True)
    return {"project": _text(i, "project", True), "gc": _text(i, "gc"), "due": due,
            "location": _text(i, "location"), "addenda_count": _int(i, "addenda_count"),
            "status": _text(i, "status", limit=40), "notes": _text(i, "notes", limit=300),
            "rfi_due": _when(i, "rfi_due", tz)[0]}


def _task(i, tz):
    due, date_only = _when(i, "due", tz)
    imp = _text(i, "importance").lower()
    src = _text(i, "source").lower()
    return {"title": _text(i, "title", True), "list": _text(i, "list") or "Tasks",
            "due": due, "due_date_only": date_only,
            "importance": imp if imp in ("low", "normal", "high") else "normal",
            "source": "flagged_email" if src == "flagged_email" else "todo"}


def _meeting(i, tz):
    start, start_date_only = _when(i, "start", tz, True)
    end, _ = _when(i, "end", tz)
    all_day = i.get("all_day") is True or start_date_only
    if all_day and (end is None or end <= start):
        end = start + timedelta(days=1)       # all-day: end is the next midnight
    if end is None or end < start:
        end = start
    return {"title": _text(i, "title", True), "start": start, "end": end,
            "location": _text(i, "location"), "all_day": all_day}


def _reply(i, tz):
    rec, _ = _when(i, "received", tz, True)
    return {"from": _text(i, "from", True), "subject": _text(i, "subject") or "(no subject)",
            "received": rec, "project": _text(i, "project")}


def _addendum(i, tz):
    rec, _ = _when(i, "received", tz, True)
    return {"project": _text(i, "project", True), "number": _text(i, "number", limit=20),
            "received": rec, "summary": _text(i, "summary", limit=300)}


def _quote(i, tz):
    rec, _ = _when(i, "received", tz, True)
    return {"project": _text(i, "project", True), "from": _text(i, "from"),
            "received": rec, "trade": _text(i, "trade")}


SECTIONS = {"bids": _bid, "tasks": _task, "meetings": _meeting,
            "replies_needed": _reply, "addenda": _addendum, "quotes": _quote}
MAX_ITEMS = 500


def parse(text, tz):
    """Parse work-feed.json leniently: bad items are skipped, never raises for item
    problems. Raises FeedError only if the file isn't a JSON object at all."""
    try:
        data = json.loads(text)
    except (ValueError, TypeError) as e:
        raise FeedError(f"work-feed.json isn't valid JSON ({e})")
    if not isinstance(data, dict):
        raise FeedError("work-feed.json should contain a JSON object { ... }")
    out = {"skipped": 0}
    out["generated_at"], _ = parse_time(data.get("generated_at"), tz)
    for key, fn in SECTIONS.items():
        items = data.get(key)
        out[key] = []
        if not isinstance(items, list):
            if items is not None:
                out["skipped"] += 1
            continue
        for item in items[:MAX_ITEMS]:
            if not isinstance(item, dict):
                out["skipped"] += 1
                continue
            try:
                out[key].append(fn(item, tz))
            except (ValueError, TypeError, AttributeError):
                out["skipped"] += 1
    return out


# --------------------------------------------------------------------------- staleness

def stale_note(generated_at, now):
    """'Feed not updated since …' when the feed is older than expected, else ''.
    Weekdays 8 AM-6 PM: older than 3 hours. Otherwise: older than 36 hours."""
    if generated_at is None:
        return "Feed has no generated_at time"
    work_hours = now.weekday() < 5 and 8 <= now.hour < 18
    limit = timedelta(hours=3) if work_hours else timedelta(hours=36)
    if now - generated_at <= limit:
        return ""
    g = generated_at.astimezone(now.tzinfo)
    h = g.hour % 12 or 12
    t = f"{h}:{g.minute:02d} {'AM' if g.hour < 12 else 'PM'}"
    when = t if g.date() == now.date() else f"{g.strftime('%a')} {g.strftime('%b')} {g.day}, {t}"
    return f"Feed not updated since {when}"


def to_jsonable(feed):
    """datetimes -> ISO strings (for the offline cache)."""
    def conv(v):
        if isinstance(v, (datetime, date)):
            return v.isoformat()
        if isinstance(v, list):
            return [conv(x) for x in v]
        if isinstance(v, dict):
            return {k: conv(x) for k, x in v.items()}
        return v
    return conv(feed)
