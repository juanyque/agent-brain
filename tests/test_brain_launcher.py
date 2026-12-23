import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class LauncherTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="brain installation ")
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.cwd = self.home / "other project"
        self.cwd.mkdir()
        self.repo = self.home / "custom checkout"
        tools = self.repo / "model/SCRIPTS"
        tools.mkdir(parents=True)
        for file in ("bootstrap-zero.sh", "brain", "install_launcher.py"):
            shutil.copy2(ROOT / "model/SCRIPTS" / file, tools)
        self.bootstrap = tools / "bootstrap-zero.sh"
        self.source = tools / "brain"
        self.scripts = self.repo / "skills/brain/scripts"
        self.scripts.mkdir(parents=True)
        for name in ("find_home", "session_open", "session_close"):
            (self.scripts / f"{name}.py").write_text(
                "import os, sys\nprint(os.getcwd(), sys.argv)\n"
                "print('diagnostic', file=sys.stderr)\nsys.exit(17)\n"
            )
        self.bin = self.home / "custom commands"
        self.link = self.bin / "brain"
        self.env = dict(HOME=str(self.home), BRAIN_BIN_DIR=str(self.bin),
                        PATH=os.pathsep.join([str(self.bin), str(Path(sys.executable).parent), os.defpath]))

    def invoke(self, *args):
        return subprocess.run(args, cwd=self.cwd, env=self.env, capture_output=True, text=True)

    def install(self, *args):
        return self.invoke("bash", self.bootstrap, "--launcher-only", *args)

    def test_apply_repeat_repair_and_dispatch(self):
        self.assertEqual(self.install().returncode, 0)
        self.assertFalse(self.bin.exists())
        self.install("--apply").check_returncode()
        inode = self.link.lstat().st_ino
        self.install("--apply").check_returncode()
        self.assertEqual(self.link.lstat().st_ino, inode)
        self.link.unlink()
        check = self.source.with_name("install_launcher.py")
        self.assertNotEqual(self.invoke("python3", check, "--check").returncode, 0)
        self.install("--apply").check_returncode()
        for command in ("find-home", "session-open", "session-close"):
            script = self.scripts / (command.replace("-", "_") + ".py")
            args = ["a b", "", "$HOME", "--", "*"]
            result = self.invoke("sh", "-c", 'exec brain "$@"', "sh", command, *args)
            self.assertEqual(result.returncode, 17, result.stderr)
            self.assertEqual(result.stdout, f"{self.cwd} {[str(script), *args]}\n")
            self.assertEqual(result.stderr, "diagnostic\n")
        self.assertNotEqual(self.invoke("brain", "../unknown").returncode, 0)
        script.unlink()
        self.assertIn("Reinstall", self.invoke("brain", "session-close").stderr)

    def test_refuse_collisions_permissions_and_unreachable_bin(self):
        self.bin.mkdir()
        self.link.write_text("foreign")
        self.assertNotEqual(self.install("--apply").returncode, 0)
        self.assertEqual(self.link.read_text(), "foreign")
        self.link.unlink()
        self.link.symlink_to("missing-foreign")
        self.assertNotEqual(self.install("--apply").returncode, 0)
        self.assertEqual(os.readlink(self.link), "missing-foreign")
        self.link.unlink()
        self.source.chmod(0o644)
        self.assertNotEqual(self.install("--apply").returncode, 0)
        self.source.chmod(0o755)
        self.env["BRAIN_BIN_DIR"] = str(self.cwd)
        self.assertNotEqual(self.install("--apply").returncode, 0)
        self.env["BRAIN_BIN_DIR"] = str(self.bin)
        foreign = self.cwd / "brain"
        foreign.write_text("#!/bin/sh\nexit 0\n")
        foreign.chmod(0o755)
        self.env["PATH"] += os.pathsep + str(self.cwd)
        self.assertNotEqual(self.install("--apply").returncode, 0)
        self.assertFalse(self.link.exists())
