"""Count authorized MD4LP thread snapshots without storing or changing them."""
import json
import sys


def identifier(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Missing thread identity")
    return value


def reply_order(root):
    """Return selectors in creation order, keeping the parent of each reply."""
    seen = {root["id"]}
    pending = [root]
    rows = []
    while pending:
        parent = pending.pop()
        for reply in parent.get("replies", []):
            key = identifier(reply["id"])
            if key in seen:
                raise ValueError("Ambiguous reply identity")
            seen.add(key)
            rows.append((reply.get("createdAt") or "", key, parent["id"]))
            pending.append(reply)
    return [{"id": key, "parentId": parent} for _, key, parent in
            sorted(rows, key=lambda row: (not row[0], row))]


def inventory(documents):
    if not isinstance(documents, list):
        raise ValueError("Expected a list of document snapshots")
    threads = {}
    for document in documents:
        project = identifier(document["projectId"])
        path = identifier(document["path"])
        if not isinstance(document["threads"], list):
            raise ValueError("Missing thread list")
        for thread in document["threads"]:
            comment = thread["comment"]
            key = (project, path, identifier(thread["owner"]), identifier(comment["id"]))
            if comment.get("filePath", path) != path:
                raise ValueError("Mismatched document")
            if key in threads and threads[key] != thread:
                raise ValueError("Conflicting snapshots, refresh before continuing")
            threads[key] = thread

    rows = []
    closed = 0
    for key, thread in sorted(threads.items()):
        comment = thread["comment"]
        if comment["status"] == "resolved":
            closed += 1
            continue
        if comment["status"] != "open" or comment.get("decision"):
            raise ValueError("Unknown or conflicting thread status")
        actions = thread.get("actions") or {}
        suggestion = isinstance(comment.get("suggestion"), str)
        allowed = ("reply", "apply", "reject", "withdraw") if suggestion else ("reply", "resolve", "dismiss")
        rows.append({
            "projectId": key[0], "path": key[1], "owner": key[2], "threadId": key[3],
            "kind": "suggestion" if suggestion else "comment",
            "replies": reply_order(comment),
            "actions": [name for name in allowed if actions.get(name) is True],
        })

    result = {"open": len(rows), "closed": closed, "askToFilter": len(rows) > 20}
    if not result["askToFilter"]:
        result["items"] = rows
    return result


if __name__ == "__main__":
    try:
        print(json.dumps(inventory(json.load(sys.stdin)), ensure_ascii=False))
    except (ValueError, KeyError, TypeError, AttributeError):
        sys.exit("Invalid or conflicting input. Refresh the authorized snapshots.")
