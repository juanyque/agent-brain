"""macOS copy and cutover checks with synthetic runtime state."""

import argparse
import contextlib
import io
import socket
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "model" / "SCRIPTS"))
import runtime_data_relocation as migration


@unittest.skipUnless(sys.platform == "darwin", "uses native macOS copy and rename")
class RuntimeDataRelocationTests(unittest.TestCase):
    def test_only_existing_provenance_value_may_change_with_opt_in(self):
        def sample(**attrs):
            return {"file": (b"payload", tuple(sorted(attrs.items())))}

        before = sample(**{"com.apple.provenance": "old", "other": "same"})
        after = sample(**{"com.apple.provenance": "new", "other": "same"})
        self.assertEqual(migration.verify_copy(before, after, True), 1)
        with self.assertRaises(OSError):
            migration.verify_copy(before, after, False)
        for invalid in (sample(other="same"), sample(**{"com.apple.provenance": "new", "other": "changed"}),
                        {"file": (b"changed", after["file"][-1])}):
            with self.assertRaises(OSError):
                migration.verify_copy(before, invalid, True)
            with self.assertRaises(OSError):
                migration.verify_copy(invalid, before, True)

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name).resolve()
        self.home = root / "home"
        self.src = self.home / ".orca" / "bots"
        self.brain = root / "brain"
        self.dest = self.brain / "_AGENTS" / "ORCA" / "bots"
        self.profile = self.home / "Library" / "Application Support" / "orca"
        self.backups = root / "backups"
        for path in (self.src, self.dest.parent, self.profile, self.backups):
            path.mkdir(mode=0o700, parents=True)
        subprocess.run(["git", "init", "-q", str(self.brain)], check=True)
        (self.brain / ".gitignore").write_text("/_AGENTS/ORCA/bots/\n")
        folder = self.src / "fixture"
        folder.mkdir(mode=0o750)
        (folder / "MEMORY.md").write_text("original\n")
        (folder / "alias").symlink_to(folder)
        (self.profile / "registry.fixture").write_text("registered fixture")
        subprocess.run(["/usr/bin/xattr", "-w", "local.fixture", "test", str(folder / "MEMORY.md")], check=True)
        subprocess.run(["/usr/bin/xattr", "-sw", "local.fixture", "test", str(folder / "alias")], check=True)

    def invoke(self, *, apply=False, rollback=False, backup="initial"):
        args = argparse.Namespace(
            brain=str(self.brain), relocate_data="orca", data_home=self.home, data_profile=self.profile, apply=apply,
            rollback_data=rollback, offline_reviewed=True, backup_dir=self.backups / backup,
        )
        with patch.object(migration, "writers", return_value=None), contextlib.redirect_stdout(io.StringIO()) as out:
            result = migration.relocate(args)
        return result, out.getvalue()

    def test_profile_daemon_socket_must_be_inactive(self):
        self.profile = self.home / "p"
        daemon = self.profile / "daemon"
        daemon.mkdir(parents=True)
        (daemon / "state").write_text("state")
        (self.profile / "registry").write_text("registered")
        (self.profile / "alias").symlink_to("registry")
        endpoint = daemon / "daemon-v75.sock"
        with socket.socket(socket.AF_UNIX) as server:
            server.bind(str(endpoint))
            server.listen()
            self.assertEqual(self.invoke()[0], 2)
        status, output = self.invoke(apply=True)
        self.assertEqual(status, 0, output)
        self.assertTrue(endpoint.is_socket())
        backup = self.backups / "initial"
        self.assertFalse((backup / "profile/daemon/daemon-v75.sock").exists())
        self.assertEqual((backup / "excluded-sockets.txt").read_text(), "daemon/daemon-v75.sock\n")

    def test_unrecognized_socket_blocks_plan(self):
        self.profile = self.home / "p"
        self.profile.mkdir()
        with socket.socket(socket.AF_UNIX) as server:
            server.bind(str(self.profile / "daemon-v75.sock"))
        self.assertEqual(self.invoke()[0], 2)

    def test_dry_run_changes_no_paths(self):
        self.assertEqual(self.invoke()[0], 0)
        self.assertTrue(self.src.is_dir())
        self.assertFalse(self.src.is_symlink())
        self.assertFalse(self.dest.exists())
        self.assertEqual(list(self.backups.iterdir()), [])

    def test_apply_and_rollback_preserve_new_writes_and_registry(self):
        status, output = self.invoke(apply=True)
        self.assertEqual(status, 0, output)
        self.assertTrue(self.src.is_symlink())
        self.assertTrue((self.src / "fixture" / "alias").samefile(self.dest / "fixture"))
        (self.src / "fixture" / "MEMORY.md").write_text("updated\n")
        status, output = self.invoke(apply=True, rollback=True, backup="rollback")
        self.assertEqual(status, 0, output)
        self.assertFalse(self.src.is_symlink())
        self.assertEqual((self.src / "fixture" / "MEMORY.md").read_text(), "updated\n")
        self.assertTrue((self.src / "fixture" / "alias").samefile(self.src / "fixture"))
        self.assertEqual((self.dest / "fixture" / "MEMORY.md").read_text(), "updated\n")
        self.assertEqual((self.profile / "registry.fixture").read_text(), "registered fixture")

    def test_existing_destination_or_exterior_link_blocks_apply(self):
        self.dest.mkdir()
        self.assertEqual(self.invoke(apply=True)[0], 2)
        self.dest.rmdir()
        (self.src / "external").symlink_to(self.profile)
        self.assertEqual(self.invoke(apply=True)[0], 2)
        self.assertEqual(list(self.backups.iterdir()), [])

    def granular_fixture(self):
        folder = self.src / "fixture"
        (folder / "bot.json").write_text("{}")
        (folder / "alias").unlink()
        (folder / ".agents").mkdir()
        (folder / ".agents" / "skills").symlink_to(folder)
        (folder / "SOUL.md").write_text("authored soul")
        (folder / "memory" / "journal").mkdir(parents=True)
        (folder / "memory" / "hand written.md").write_text("authored memory")
        (folder / "memory" / "journal" / "fixture.md").write_text("operational journal")
        skill = folder / "skills" / "authored"
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text("authored skill")
        (skill / "helper.py").write_text("# skill asset")
        rules = "".join(f"/_AGENTS/ORCA/bots/*/{item}\n" for item in migration.ORCA_GENERATED)
        (self.brain / ".gitignore").write_text(rules)
        return folder

    def track_destination(self, relative):
        path = self.dest / "fixture" / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("indexed fixture")
        subprocess.run(["git", "-C", str(self.brain), "add", "-f", str(path)], check=True)
        path.unlink()
        for parent in path.parents:
            parent.rmdir()
            if parent == self.dest:
                break

    def test_granular_migrates_authored_paths_and_preserves_partial_index(self):
        self.granular_fixture()
        self.track_destination("SOUL.md")
        status, output = self.invoke(apply=True)
        self.assertEqual(status, 0, output)
        self.assertIn("git policy: granular verified", output)
        for name in ("SOUL.md", "MEMORY.md", "memory/hand written.md", "skills/authored/helper.py"):
            result = subprocess.run(
                ["git", "-C", str(self.brain), "check-ignore", "-q", "--no-index",
                 str(self.dest / "fixture" / name)], check=False,
            )
            self.assertEqual(result.returncode, 1)
        self.assertEqual(self.invoke(apply=True, rollback=True, backup="rollback")[0], 0)

    def test_granular_rejects_missing_generated_rule_and_unknown_paths(self):
        folder = self.granular_fixture()
        ignore = self.brain / ".gitignore"
        rules = ignore.read_text()
        # Negation exposes a generated file even if Orca has not created it yet.
        ignore.write_text(rules + "!/_AGENTS/ORCA/bots/fixture/AGENTS.md\n")
        self.assertIn("generated or unknown", self.invoke()[1])
        self.assertEqual(self.invoke()[0], 2)
        ignore.write_text(rules)
        (folder / "memory" / "unknown.bin").write_text("unknown")
        self.assertEqual(self.invoke(apply=True)[0], 2)
        ignore.write_text(rules + "/_AGENTS/ORCA/bots/*/memory/*.bin\n")
        self.assertEqual(self.invoke()[0], 0)
        (folder / ".gitignore").write_text("!AGENTS.md")
        self.assertIn("Git control files", self.invoke()[1])
        self.assertEqual(list(self.backups.iterdir()), [])

    def test_granular_rejects_tracked_operational_paths(self):
        self.granular_fixture()
        self.track_destination("bot.json")
        status, output = self.invoke()
        self.assertEqual(status, 2)
        self.assertIn("Operational or unknown destination paths are tracked", output)

    def test_granular_rejects_tracked_unknown_even_when_ignored(self):
        folder = self.granular_fixture()
        (folder / "operational.bin").write_text("unknown")
        with (self.brain / ".gitignore").open("a") as rules:
            rules.write("/_AGENTS/ORCA/bots/*/operational.bin\n")
        self.track_destination("operational.bin")
        status, output = self.invoke()
        self.assertEqual(status, 2)
        self.assertIn("Operational or unknown destination paths are tracked", output)

    def test_total_covers_unknown_paths_but_rejects_any_tracked_path(self):
        (self.src / "fixture" / "unknown.bin").write_text("unknown")
        self.assertEqual(self.invoke()[0], 0)
        self.track_destination("unknown.bin")
        status, output = self.invoke()
        self.assertEqual(status, 2)
        self.assertIn("fully excluded destination contains tracked paths", output)
