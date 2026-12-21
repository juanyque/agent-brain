import copy
import fcntl
import importlib.util
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("cleanup", Path(__file__).resolve().parents[1] /
                                             "bots/boyscouter/approved_cleanup.py")
c = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c)


class Cleanup(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = Path(tmp.name).resolve()
        self.path = home / "fixture.md"
        self.original = b"## P\n### A\n- risk: low\n### B\n- risk: high\n"
        self.path.write_bytes(self.original)
        (home / ".boyscout").mkdir()
        (home / ".boyscout/backlog.md").symlink_to(self.path)
        self.wrapper = home / "SOUL.md"
        self.wrapper.write_text("Nivel máximo 2 solo para limpieza. Nivel 1 para el resto.\n"
                                f"Limpieza L2: {self.path}\n")
        ctx = patch.multiple(c, HOME=home, STATE=home / "state", WRAPPER=self.wrapper)
        ctx.start()
        self.addCleanup(ctx.stop)
        t = time.time()
        self.expected = b"## P\n### B\n- risk: high\n"
        self.r = dict(path=str(self.path), action="retirar", scope="P", review="R7", batch="L",
                      proposal="unique", proposed=t-10, expires=t+60, snapshot=c.digest(self.original),
                      result=c.digest(self.expected), items={"A": dict(target="P", summary="A",
                      eligible=True, evidence="ref", expires=t+60)})
        self.a = dict(owner="Juan", message="msg", request=copy.deepcopy(self.r),
                      approved=t-5, explicit=True)
        self.current = dict(request=copy.deepcopy(self.r), checked=t-1)

    def run_apply(self):
        return c.apply(self.r, self.a, self.current)

    def test_exact_backup_and_replay(self):
        backup = self.run_apply()
        self.assertEqual(self.path.read_bytes(), self.expected)
        self.assertEqual(backup.read_bytes(), self.original)
        self.assertEqual(backup.stat().st_mode & 0o777, 0o600)
        with self.assertRaises(ValueError):
            self.run_apply()
        self.path.write_bytes(self.original)
        with self.assertRaises(FileExistsError):
            self.run_apply()
        self.a["message"] = "other"
        with self.assertRaises(FileExistsError):
            self.run_apply()
        self.assertEqual(self.path.read_bytes(), self.original)

    def test_approval(self):
        for changes in (dict(owner="Other"), dict(explicit=False), dict(message=" "),
                        dict(approved=0), dict(request=dict(self.r, review="R6"))):
            with patch.dict(self.a, changes), self.assertRaises(ValueError):
                self.run_apply()
        self.current["request"]["scope"] = "other"
        with self.assertRaises(ValueError):
            self.run_apply()
        self.assertEqual(self.path.read_bytes(), self.original)

    def test_expired_evidence_and_diff(self):
        for key in ("expires", "result"):
            for obj in (self.r, self.a["request"], self.current["request"]):
                obj[key] = 0 if key == "expires" else "unexpected"
            with self.assertRaises(ValueError):
                self.run_apply()
            if key == "expires":
                for obj in (self.r, self.a["request"], self.current["request"]):
                    obj[key] = self.r["items"]["A"]["expires"]
        self.assertEqual(self.path.read_bytes(), self.original)

    def test_evidence(self):
        for obj in (self.r, self.a["request"], self.current["request"]):
            obj["items"]["A"]["expires"] = 0
        with self.assertRaises(ValueError):
            self.run_apply()

    def test_lock_and_scope(self):
        with self.path.open() as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            with self.assertRaises(BlockingIOError):
                self.run_apply()
        self.wrapper.write_text("Nivel máximo 1.")
        with self.assertRaises(ValueError):
            self.run_apply()

    def test_concurrent_change(self):
        write = c.exclusive
        def race(path, data):
            write(path, data)
            self.path.write_bytes(b"concurrent")
        with patch.object(c, "exclusive", race), self.assertRaises(ValueError):
            self.run_apply()
        self.assertEqual(self.path.read_bytes(), b"concurrent")

    def test_ambiguous(self):
        with self.assertRaises(ValueError):
            c.plan(self.original * 2, self.r["items"])

    def test_outside_project(self):
        for obj in (self.r, self.a["request"], self.current["request"]):
            obj["scope"] = "elsewhere"
        with self.assertRaises(ValueError):
            self.run_apply()
        self.assertFalse(c.STATE.exists())

    def test_batch(self):
        self.r["items"]["B"] = dict(self.r["items"]["A"], summary="B")
        self.r["result"] = c.digest(b"## P\n")
        for obj in (self.a, self.current):
            obj["request"] = copy.deepcopy(self.r)
        self.run_apply()
        self.assertEqual(self.path.read_bytes(), b"## P\n")
