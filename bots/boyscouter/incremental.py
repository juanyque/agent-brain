"""One explicit decision per call. No backlog access, polling or execution."""
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys


def check(ok):
    if not ok:
        raise ValueError("Invalid or conflicting decision")


def update(db, event):
    fields = {"scope", "key", "id", "action", "version", "reason", "evidence", "query"}
    check(set(event) <= fields)
    for name in ("scope", "key", "id", "action"):
        check(isinstance(event[name], str) and 0 < len(event[name].strip()) <= 160)
    for name in ("reason", "evidence", "query"):
        if name in event:
            check(isinstance(event[name], str) and len(event[name]) <= 400)
    check(type(event["version"]) is int)
    scope, key, action = event["scope"], event["key"], event["action"]
    digest = hashlib.sha256(json.dumps(event, sort_keys=True).encode()).hexdigest()
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS cards(scope TEXT, k TEXT, body TEXT, PRIMARY KEY(scope,k))")
        db.execute("CREATE TABLE IF NOT EXISTS events(scope TEXT, id TEXT, digest TEXT, PRIMARY KEY(scope,id))")
        db.execute("CREATE TABLE IF NOT EXISTS focus(scope TEXT PRIMARY KEY, k TEXT)")
        seen = db.execute("SELECT digest FROM events WHERE scope=? AND id=?",
                          (scope, event["id"])).fetchone()
        row = db.execute("SELECT body FROM cards WHERE scope=? AND k=?", (scope, key)).fetchone()
        card = json.loads(row[0]) if row else dict(key=key, version=0, state="pending")
        if seen:
            check(seen[0] == digest)
            return dict(card, effect="none")
        check(event["version"] == card["version"])
        active = db.execute("SELECT k FROM focus WHERE scope=?", (scope,)).fetchone()
        focused = active == (key,)
        effect = "none"
        if action == "present":
            check(not active and card["state"] in ("pending", "deferred"))
            db.execute("INSERT INTO focus VALUES (?,?)", (scope, key))
            card["state"] = "shown"
            effect = "card"
        elif action in ("defer", "finish"):
            check(action == "defer" or (card["state"] == "selected" and not card.get("query")))
            check(focused)
            db.execute("DELETE FROM focus WHERE scope=?", (scope,))
            card["state"] = "deferred" if action == "defer" else "done"
        elif action == "attend":
            check(focused and card["state"] == "shown")
            card["state"] = "selected"
            effect = "reuse" if card.get("query") else "assess"
        elif action == "detail":
            check(focused)
            effect = "cached_detail"
        elif action == "save":
            check(row and (focused and card["state"] == "selected" or
                           card.get("query") and event.get("query") == card["query"]
                           and event.get("evidence")))
            if card.get("query"):
                check(event.get("query") == card["query"] and event.get("evidence"))
                card.pop("query")
            elif event.get("query"):
                card["query"] = event["query"]
        else:
            raise ValueError("Unknown decision")
        if action in ("present", "defer", "save", "finish"):
            for name in ("reason", "evidence"):
                if event.get(name):
                    card[name] = event[name]
        card["version"] += 1
        db.execute("INSERT OR REPLACE INTO cards VALUES (?,?,?)", (scope, key, json.dumps(card)))
        db.execute("INSERT INTO events VALUES (?,?,?)", (scope, event["id"], digest))
        return dict(card, effect=effect)


def main():
    os.umask(0o077)
    root = Path.home() / ".local/state/boyscouter-queue"
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = root / "queue.sqlite"
    for entry in (root, path):
        check(not entry.is_symlink())
        if entry.exists():
            check(entry.stat().st_uid == os.getuid() and entry.stat().st_mode & 0o077 == 0)
    db = sqlite3.connect(path)
    try:
        event = json.load(sys.stdin)
        if event.get("action") == "resume":
            check(set(event) <= {"scope", "key", "action"})
            if not db.execute("SELECT 1 FROM sqlite_master WHERE name='cards'").fetchone():
                return print("null")
            row = db.execute("SELECT body FROM cards WHERE scope=? AND k=COALESCE(?,"
                             "(SELECT k FROM focus WHERE scope=?))",
                             (event["scope"], event.get("key"), event["scope"])).fetchone()
            print(row[0] if row else "null")
        else:
            print(json.dumps(update(db, event)))
    finally:
        db.close()


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, TypeError, AttributeError, OSError, sqlite3.Error):
        sys.exit("Queue unavailable or stale event. Resume without retrying actions.")
