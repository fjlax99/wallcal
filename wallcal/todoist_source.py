"""Shopping list from Todoist (API v1, https://api.todoist.com/api/v1)."""
import re

import requests

API = "https://api.todoist.com/api/v1"
TIMEOUT = 20


class TodoistError(Exception):
    pass


def _paged(session, path, params=None):
    params = dict(params or {})
    params.setdefault("limit", 200)
    cursor = None
    for _ in range(100):  # hard stop, ~20k items
        if cursor:
            params["cursor"] = cursor
        r = session.get(f"{API}/{path}", params=params, timeout=TIMEOUT)
        if r.status_code in (401, 403):
            raise TodoistError("Todoist rejected the API token. Copy it again from "
                               "Todoist Settings > Integrations > Developer.")
        r.raise_for_status()
        data = r.json()
        if isinstance(data, list):  # defensive: unpaginated response
            yield from data
            return
        yield from data.get("results", [])
        cursor = data.get("next_cursor")
        if not cursor:
            return


def _session(token):
    s = requests.Session()
    s.headers["Authorization"] = f"Bearer {token}"
    s.headers["User-Agent"] = "WallCal/1.0"
    return s


def find_project(session, name):
    wanted = name.strip().casefold()
    projects = list(_paged(session, "projects"))
    for p in projects:
        if str(p.get("name", "")).strip().casefold() == wanted:
            return p
    names = ", ".join(sorted(str(p.get("name", "")) for p in projects)[:12])
    raise TodoistError(f"No Todoist project named “{name}”. Your projects: {names}")


_MD_LINK = re.compile(r"\[([^\]]+)\]\([^)]+\)")


def clean_content(text):
    text = _MD_LINK.sub(r"\1", text or "")
    text = re.sub(r"(\*\*|__|~~|`)", "", text)
    return text.strip()


def fetch_shopping(token, project_name):
    """Return the open tasks in the project, parents before their sub-items."""
    if not token:
        raise TodoistError("No Todoist token yet.")
    session = _session(token)
    project = find_project(session, project_name)
    tasks = [t for t in _paged(session, "tasks", {"project_id": project["id"]})
             if not t.get("checked") and not t.get("is_deleted") and not t.get("completed_at")]

    children = {}
    for t in tasks:
        children.setdefault(t.get("parent_id"), []).append(t)
    ids = {t["id"] for t in tasks}
    for lst in children.values():
        lst.sort(key=lambda t: (t.get("child_order", 0), t.get("added_at") or ""))

    out = []

    def walk(parent, depth):
        for t in children.get(parent, []):
            content = clean_content(t.get("content", ""))
            if content:
                out.append({"text": content, "indent": min(depth, 2)})
            walk(t["id"], depth + 1)

    # roots: tasks without a parent, or whose parent isn't in this list
    roots = [t for t in tasks if not t.get("parent_id") or t.get("parent_id") not in ids]
    children["__roots__"] = sorted(roots, key=lambda t: (t.get("section_id") or "",
                                                         t.get("child_order", 0)))
    walk("__roots__", 0)
    return {"project": project.get("name", project_name), "items": out}
