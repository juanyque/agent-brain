import copy
import importlib.util
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills/md4lp/scripts/review_queue.py"
spec = importlib.util.spec_from_file_location("review_queue", SCRIPT)
queue = importlib.util.module_from_spec(spec)
spec.loader.exec_module(queue)


def fixture(count):
    return [{"projectId": "p", "path": "guide.md", "threads": [
        {"owner": "reader", "comment": {"id": str(i), "status": "open", "replies": []}}
        for i in range(count)
    ]}]


class ReviewQueueTests(unittest.TestCase):
    def test_limit_counts_distinct_open_roots_only(self):
        for size in (0, 1, 20, 21):
            with self.subTest(size=size):
                docs = fixture(size + 1)
                docs[0]["threads"][0]["comment"]["status"] = "resolved"
                docs[0]["threads"][-1]["comment"]["replies"] = [{"id": f"reply-{i}"} for i in range(30)]
                result = queue.inventory(docs + docs)
                self.assertEqual((result["open"], result["closed"]), (size, 1))
                self.assertEqual(result["askToFilter"], size > 20)
                if size > 20:
                    self.assertNotIn("items", result)
                else:
                    self.assertEqual(len(result["items"]), size)

    def test_permissions_deletion_and_no_content_echo(self):
        docs = fixture(2)
        thread = docs[0]["threads"][1]
        thread["comment"].update(suggestion="", body="private", author="private")
        thread["actions"] = {"apply": False, "reply": True, "resolve": True, "reject": "true"}
        result = queue.inventory(docs)
        self.assertNotIn("private", str(result))
        first, second = result["items"]
        self.assertEqual(first["actions"], [])
        self.assertEqual(second["kind"], "suggestion")
        self.assertEqual(second["actions"], ["reply"])

    def test_nested_replies_preserve_parent_and_creation_order(self):
        docs = fixture(1)
        root = docs[0]["threads"][0]["comment"]
        root["replies"] = [
            {"id": "b", "createdAt": "2025-01-02"},
            {"id": "a", "createdAt": "2025-01-01", "replies": [
                {"id": "nested", "createdAt": "2025-01-03", "body": "private"}
            ]},
        ]
        rows = queue.inventory(docs)["items"][0]["replies"]
        self.assertEqual([r["id"] for r in rows], ["a", "b", "nested"])
        self.assertEqual(rows[-1], {"id": "nested", "parentId": "a"})
        root["replies"].append({"id": "nested"})
        with self.assertRaises(ValueError):
            queue.inventory(docs)

    def test_scope_and_replay(self):
        docs = fixture(1)
        other = copy.deepcopy(docs)
        other[0]["projectId"] = "other"
        self.assertEqual(queue.inventory(docs + other)["open"], 2)
        self.assertEqual(queue.inventory(docs), queue.inventory(docs + docs))
        other[0]["projectId"] = "p"
        other[0]["threads"][0]["comment"]["status"] = "resolved"
        self.assertEqual(queue.inventory(other)["open"], 0)
        with self.assertRaises(ValueError):
            queue.inventory(docs + other)

    def test_incomplete_or_unknown_input_fails_closed(self):
        for changes in ({"status": "unknown"}, {"filePath": "elsewhere.md"}, {"decision": "resolved"}):
            docs = fixture(1)
            docs[0]["threads"][0]["comment"].update(changes)
            with self.assertRaises(ValueError):
                queue.inventory(docs)
