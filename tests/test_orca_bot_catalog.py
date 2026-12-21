import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills/orca-bot/scripts/catalog.py"


class CatalogTest(unittest.TestCase):
    def test_lifecycle(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp).resolve()
            (home / "_COMMON").symlink_to(ROOT / "model")
            base = home / "_AGENTS/ORCA/bots"
            (home / ".orca").mkdir()
            (home / ".orca/bots").symlink_to(base)
            folder = base / "boyscouter"
            soul = folder / "SOUL.md"

            def call(action, *args, ok=True):
                result = subprocess.run(
                    [sys.executable, "-B", SCRIPT, action, "boyscouter",
                     "--brain", home, "--skills", ROOT / "skills", *args],
                    env=dict(os.environ, HOME=tmp), capture_output=True, text=True)
                self.assertEqual(result.returncode == 0, ok, result.stderr)
                return result.stdout

            apply = ("--apply", "--confirm-registered", "boyscouter")
            call("catalog")
            call("install")
            call("install", *apply, ok=False)
            self.assertFalse(base.exists())
            folder.mkdir(parents=True)
            call("install", *apply, ok=False)
            (folder / "bot.json").write_text("{}")
            call("install", "--apply", ok=False)
            call("install")
            self.assertFalse(soul.exists())
            call("install", *apply)
            self.assertEqual(soul.read_text(), call("preview"))
            custom = soul.read_text() + "Local scope only"
            soul.write_text(custom)
            call("install", *apply)
            call("doctor")
            self.assertEqual(soul.read_text(), custom)
            soul.write_text("Independent")
            call("install", *apply, ok=False)
            self.assertEqual(soul.read_text(), "Independent")
            soul.unlink()
            soul.symlink_to(home / "missing")
            call("install", *apply, ok=False)
            self.assertFalse((home / "missing").exists())

    def test_portable_homes(self):
        with tempfile.TemporaryDirectory() as tmp:
            previews = []
            for user in ("first", "second user"):
                home = Path(tmp).resolve() / user
                alias = home / ".local/share/agent-brain"
                alias.parent.mkdir(parents=True)
                (home / "_COMMON").symlink_to(ROOT / "model")
                folder = home / "_AGENTS/ORCA/bots/boyscouter"
                folder.mkdir(parents=True)
                (folder / "bot.json").write_text("{}")
                (home / ".orca").mkdir()
                (home / ".orca/bots").symlink_to(folder.parent)
                soul = folder / "SOUL.md"

                def run(action, *args, ok=True):
                    result = subprocess.run(
                        [sys.executable, "-B", SCRIPT, action, "boyscouter",
                         "--brain", "~", "--skills", "~/.local/share/agent-brain/skills", *args],
                        env=dict(os.environ, HOME=str(home)), capture_output=True, text=True)
                    self.assertEqual(result.returncode == 0, ok, result.stderr)
                    return result.stdout

                alias.symlink_to(home)
                legacy = run("preview")
                self.assertIn(str(ROOT / "bots"), legacy)
                alias.unlink()
                alias.symlink_to(ROOT)
                previews.append(run("preview"))
                self.assertIn("~/.local/share/agent-brain/bots/", previews[-1])
                apply = ("--apply", "--confirm-registered", "boyscouter")
                run("install", *apply)
                self.assertEqual(soul.read_text(), previews[0])
                for header in (legacy, previews[0]):
                    custom = header + "Local settings"
                    soul.write_text(custom)
                    run("doctor")
                    run("install", *apply)
                    self.assertEqual(soul.read_text(), custom)
                detached = custom.replace("orca-bot:", "detached:")
                soul.write_text(detached)
                run("install", *apply, ok=False)
                run("doctor", ok=False)
                self.assertEqual(soul.read_text(), detached)
                soul.write_text(custom)
                alias.unlink()
                run("doctor", ok=False)
                run("install", *apply, ok=False)
                self.assertEqual(soul.read_text(), custom)
