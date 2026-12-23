import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "bots/boyscouter/incremental.py"


class Incremental(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = tmp.name

    def send(self, action, version=None, key="A", scope="fixture/P", ok=True, **extra):
        event = dict(action=action, scope=scope, **extra)
        if key:
            event["key"] = key
        if version is not None:
            event.update(version=version, id=f"{key}-{action}-{version}")
        result = subprocess.run([sys.executable, "-B", SCRIPT], input=json.dumps(event),
                                text=True, capture_output=True, env=dict(os.environ, HOME=self.home))
        self.assertEqual(result.returncode == 0, ok, result.stderr)
        if ok:
            return json.loads(result.stdout)

    def test_one_card_and_restart(self):
        self.assertIsNone(self.send("resume", key=None))
        self.assertEqual(self.send("present", 0)["effect"], "card")
        self.assertEqual(self.send("present", 0)["effect"], "none")
        self.send("present", 0, "B", ok=False)
        self.send("save", 1, ok=False)
        self.assertEqual(self.send("detail", 1)["effect"], "cached_detail")
        self.send("attend", 1, ok=False)
        self.send("defer", 2, reason="later")
        self.assertIsNone(self.send("resume", key=None))
        self.assertEqual(self.send("resume")["reason"], "later")
        self.assertIsNone(self.send("resume", scope="fixture/Q"))
        self.assertIsNone(self.send("resume", key="B"))

    def test_query_and_late_answer(self):
        self.send("present", 0)
        self.send("attend", 1)
        self.send("save", 2, query="q1")
        self.send("defer", 3)
        self.send("present", 4)
        self.assertEqual(self.send("attend", 5)["effect"], "reuse")
        self.send("finish", 6, ok=False)
        self.send("defer", 6)
        self.send("present", 0, "B")
        self.send("save", 7, query="wrong", evidence="ref", ok=False)
        self.send("save", 7, query="q1", evidence="dated ref")
        self.assertEqual(self.send("resume", key=None)["key"], "B")
        self.assertEqual(self.send("resume")["state"], "deferred")
        self.assertEqual(self.send("resume")["evidence"], "dated ref")

    def test_no_execution_or_automatic_advance(self):
        self.send("present", 0)
        self.send("attend", 1)
        self.assertEqual(self.send("attend", 1)["effect"], "none")
        self.send("save", 2, approval=True, ok=False)
        self.send("apply", 2, ok=False)
        self.send("finish", 2, reason="resolved")
        self.assertIsNone(self.send("resume", key=None))
        self.assertEqual(self.send("resume")["reason"], "resolved")
        self.send("present", 3, ok=False)

    def test_theme_restart_and_individual_acceptance(self):
        batch = dict(members=["B", "C", "D"], pending=["E"])
        self.send("present", 0, **batch)
        self.send("attend", 1)
        record = dict(evidence="fixture 2026-01-01", validity="current",
                      result="verified", acceptance="dry run")
        self.send("save", 2, results={"B": record})
        self.send("finish", 3, ok=False)
        self.send("save", 3, results={"E": record}, ok=False)
        self.send("save", 3, results={"C": dict(record, approval=True)}, ok=False)
        self.send("defer", 3)
        self.send("present", 4, members=["C"], ok=False)
        self.send("present", 4)
        self.send("attend", 5)
        resumed = self.send("resume", key=None)
        self.assertEqual(resumed["pending"], ["E"])
        self.assertEqual(resumed["results"], {"B": record})
        self.send("save", 6, results={"C": record, "D": dict(record, result="pending")})
        self.send("finish", 7)
        self.assertIsNone(self.send("resume", key=None))
        self.assertEqual(self.send("resume")["results"]["D"]["result"], "pending")
        self.assertEqual(self.send("resume")["pending"], ["E"])

    def test_batch_boundaries(self):
        for members in ([], ["B", "B"], ["B", "C", "D", "E"], [" B"], ["E"]):
            self.send("present", 0, members=members, pending=["E"], ok=False)
        self.send("present", 0, members=["B"])
        self.assertEqual(self.send("resume")["members"], ["B"])
