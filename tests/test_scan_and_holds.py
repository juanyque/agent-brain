"""Synthetic filesystem faults shared by discovery and attachment audits."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills/brain/scripts"
MODEL = ROOT / "model/SCRIPTS"
sys.path.insert(0, str(SCRIPTS))
import attachments_audit as audit
import find_home
from attachment_holds import BusyTree, reserve


class ScanAndHolds(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.scope = self.root / "JOURNAL/ATTACHMENTS/project"
        self.scope.mkdir(parents=True)
        self.source = self.scope / "a.pdf"
        self.source.write_bytes(b"synthetic")
        self.notes = self.root / "notes"
        self.notes.mkdir()
        self.target = self.root / "QUARANTINE/ATTACHMENTS/a.pdf"

    def run_audit(self, apply=True, holds=(), scope="JOURNAL"):
        args = SimpleNamespace(brain_root=self.root, scope_root=scope, hold=holds,
                               quarantine_dir="QUARANTINE/ATTACHMENTS", apply=apply)
        audit.run(args, Mock())

    def unchanged(self):
        self.assertEqual(self.source.read_bytes(), b"synthetic")
        self.assertFalse(self.target.parent.exists())

    def denied(self, method, blocked):
        original = getattr(Path, method)

        def invoke(path, *args, **kwargs):
            if path == blocked:
                raise PermissionError("synthetic")
            return original(path, *args, **kwargs)

        return patch.object(Path, method, invoke)

    def test_partial_scan_keeps_conflicts_and_never_chooses(self):
        (self.root / "JOURNAL/_COMMON").symlink_to(ROOT / "model")
        (self.root / "broken/_COMMON").mkdir(parents=True)
        for method in ("is_symlink", "is_dir", "resolve", "iterdir"):
            with self.subTest(method=method), self.denied(method, self.notes), \
                    patch.object(Path, "home", return_value=self.root), \
                    patch.object(find_home, "read_default", return_value=SimpleNamespace(status="missing")):
                data, resolved = find_home.resolve_from_path(self.root, True)
                self.assertFalse(resolved)
                self.assertEqual(data["status"], "partial")
                self.assertTrue(data["warning"])
                self.assertEqual(data["homes"], [])
                self.assertEqual(len(data["candidates"]), 1)
                self.assertEqual(len(data["conflicts"]), 1)

    def test_hidden_before_metadata_and_explicit_root_errors(self):
        hidden = self.root / ".private"
        hidden.mkdir()
        with self.denied("is_symlink", hidden), self.denied("is_dir", hidden):
            warnings = []
            find_home.find_implanted_under(self.root, warnings=warnings)
            find_home.find_candidates_under(self.root, warnings=warnings)
            self.assertEqual(warnings, [])
        with self.denied("iterdir", self.root):
            for scan in (find_home.find_implanted_under, find_home.find_candidates_under):
                with self.assertRaises(PermissionError):
                    scan(self.root)

    def test_incomplete_references_block_even_narrow_scope(self):
        note = self.notes / "owner.md"
        note.write_text("[[a.pdf]]")
        for method, blocked in (("iterdir", self.notes), ("read_text", note)):
            with self.denied(method, blocked):
                for apply in (False, True):
                    with self.assertRaises(PermissionError):
                        self.run_audit(apply, scope=self.scope)
                    self.unchanged()
        note.write_bytes(b"\xff")
        with self.assertRaises(UnicodeError):
            self.run_audit()
        note.write_text("possible owner a.pdf")
        self.run_audit()
        self.unchanged()

    def test_manual_holds_and_scope_limits(self):
        for hold in ("journal/ATTACHMENTS/project", "JOURNAL/in use", "QUARANTINE",
                     "../other", "/outside", "", ".git"):
            for apply in (False, True):
                with self.assertRaises(ValueError):
                    self.run_audit(apply, ("other", hold))
                self.unchanged()
        self.run_audit(holds=("JOURNAL/ATTACHMENTS/project2",), scope=self.scope)
        self.assertTrue(self.target.exists())
        self.assertTrue(self.scope.parent.exists())

    def test_cross_process_release_after_crash(self):
        code = ("import sys; from pathlib import Path; sys.path.insert(0, sys.argv[1]); "
                "from attachment_holds import reserve\n"
                "with reserve(Path(sys.argv[2]), [Path(sys.argv[3])]):\n"
                "    print('ready', flush=True)\n    sys.stdin.readline()")
        with subprocess.Popen([sys.executable, "-c", code, str(MODEL), str(self.root),
                               str(self.source)], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as producer:
            try:
                self.assertEqual(producer.stdout.readline(), b"ready\n")
                with self.assertRaises(BusyTree):
                    self.run_audit()
                self.unchanged()
            finally:
                producer.kill()
                producer.communicate()
        self.run_audit()
        self.assertTrue(self.target.exists())

    def test_destinations_barrier_and_real_setup(self):
        for path in (self.target, self.target.parent):
            with reserve(self.root, [path]):
                for apply in (False, True):
                    with self.assertRaises(BusyTree):
                        self.run_audit(apply)
                    self.unchanged()
        (self.notes / "owner.md").write_text("[[a.pdf#page=1]]")
        with reserve(self.root, [self.notes / "ATTACHMENTS"]):
            with self.assertRaises(BusyTree):
                self.run_audit()
        with reserve(self.root, references=True):
            with self.assertRaises(BusyTree):
                self.run_audit()
        with reserve(self.root, [self.scope], audit=True):
            result = subprocess.run([sys.executable, str(MODEL / "home_setup.py"), "--brain",
                                     str(self.root), "--apply"], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Setup blocked", result.stderr)
            self.assertFalse((self.root / "_COMMON").exists())
        self.unchanged()

    def test_aliases_and_links(self):
        alias = self.root / "alias"
        alias.symlink_to(self.scope)
        for scope in (alias, self.root.parent):
            with self.assertRaises(ValueError):
                self.run_audit(scope=scope)
        alias.unlink()
        (self.root / "QUARANTINE").symlink_to(self.notes)
        with self.assertRaises(ValueError):
            self.run_audit()
        (self.root / "QUARANTINE").unlink()
        os.link(self.source, self.notes / "hardlink")
        with self.assertRaises(ValueError):
            self.run_audit()
        self.unchanged()

    def test_changed_plan_before_first_move(self):
        original = audit._plan

        def changed(*args):
            result = original(*args)
            (self.notes / "owner.md").write_text("[[a.pdf]]")
            return result

        with patch.object(audit, "_plan", changed), self.assertRaises(ValueError):
            self.run_audit()
        self.unchanged()

    def test_git_late_untracked_source_and_success(self):
        def git(*args):
            return subprocess.check_output(["git", *args], cwd=self.root)

        git("init", "-q")
        git("add", ".")
        other = self.scope / "z.pdf"
        other.write_bytes(b"untracked")
        before = git("ls-files", "--stage")
        for apply in (False, True):
            with self.assertRaises(subprocess.CalledProcessError):
                self.run_audit(apply)
            self.assertEqual(git("ls-files", "--stage"), before)
            self.unchanged()
        git("add", ".")
        self.run_audit()
        self.assertIn(b"QUARANTINE/ATTACHMENTS/a.pdf", git("ls-files"))

    def test_late_collision_blocks_whole_batch(self):
        (self.scope / "z.pdf").write_bytes(b"second")
        self.target.parent.mkdir(parents=True)
        collision = self.target.with_name("z.pdf")
        collision.write_bytes(b"existing")
        for apply in (False, True):
            with self.assertRaises(ValueError):
                self.run_audit(apply)
            self.assertTrue(self.source.exists())
            self.assertFalse(self.target.exists())
            self.assertEqual(collision.read_bytes(), b"existing")

    def test_sibling_and_failed_producer_release(self):
        with reserve(self.root, [self.scope.parent / "other"]):
            self.run_audit(False, scope=self.scope)
            with self.assertRaises(BusyTree):
                self.run_audit(False)
        with self.assertRaisesRegex(RuntimeError, "synthetic"):
            with reserve(self.root, [self.source], references=True):
                raise RuntimeError("synthetic")
        self.run_audit(False)
        self.unchanged()

    def test_producer_cannot_start_during_move(self):
        move = audit._move

        def competing_writer(*args):
            for path in (self.source, self.target):
                with self.assertRaises(BusyTree):
                    with reserve(self.root, [path]):
                        self.fail("producer entered during move")
            return move(*args)

        with patch.object(audit, "_move", competing_writer):
            self.run_audit()
        self.assertTrue(self.target.exists())

    def test_existing_index_lock_prevents_directory_creation(self):
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        subprocess.run(["git", "add", "."], cwd=self.root, check=True)
        (self.root / ".git/index.lock").touch()
        for apply in (False, True):
            with self.assertRaisesRegex(OSError, "Git index locked"):
                self.run_audit(apply)
            self.unchanged()

    def test_destination_permission_blocks_before_first_move(self):
        note = self.notes / "owner.md"
        note.write_text("[[z.pdf]]")
        (self.scope / "z.pdf").write_bytes(b"second")
        with patch.object(audit.os, "access", side_effect=lambda path, mode: path != self.notes):
            for apply in (False, True):
                with self.assertRaises(PermissionError):
                    self.run_audit(apply)
                self.unchanged()
