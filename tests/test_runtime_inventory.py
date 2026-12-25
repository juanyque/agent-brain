from contextlib import redirect_stderr
import errno
import io
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "model/SCRIPTS"))
import runtime_data_relocation as migration
import runtime_inventory as fast


def legacy_acl(path):
    return tuple(subprocess.check_output(["/bin/ls", "-lde", str(path)]).splitlines()[1:])


@unittest.skipUnless(sys.platform == "darwin", "Darwin filesystem interfaces")
class MetadataTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.file = self.root / "private fixture"
        self.file.write_bytes(b"fixture")

    def compare(self, path):
        expected = legacy_acl(path), migration.xattrs(path)
        self.assertEqual(fast.metadata(path, legacy_acl, migration.xattrs), expected)
        return expected

    def test_order_and_inheritance(self):
        def chmod(*args):
            subprocess.run(["/bin/chmod", *args], check=True)

        chmod("+a", "everyone allow read,file_inherit,directory_inherit", self.root)
        child = self.root / "child"
        child.touch()
        self.assertIn(b"inherited", b"".join(self.compare(child)[0]))
        chmod("+a#", "0", "everyone allow read", self.file)
        chmod("+a#", "0", "everyone allow write", self.file)
        before = self.compare(self.file)
        chmod("-N", self.file)
        chmod("+a#", "0", "everyone allow write", self.file)
        chmod("+a#", "0", "everyone allow read", self.file)
        self.assertNotEqual(before, self.compare(self.file))

    def test_attributes_and_link(self):
        link = self.root / "alias"
        link.symlink_to(self.file)
        for value in (b"", b"\x00\xff\n", bytes(range(256)) * 64):
            subprocess.run(["/usr/bin/xattr", "-wx", "fixture", value.hex(), self.file], check=True)
            self.compare(self.file)
        subprocess.run(["/usr/bin/xattr", "-sw", "fixture", "link", link], check=True)
        self.assertNotEqual(self.compare(self.file), self.compare(link))
        self.file.unlink()
        self.compare(link)

    def test_errors_and_changes(self):
        with self.assertRaises(OSError):
            fast.metadata(self.root / "missing", legacy_acl, migration.xattrs)
        for lengths in ((10, 9), (0, 3), (2, -1), (-1,)):
            values = iter(lengths)
            with self.assertRaises(OSError):
                fast._read(lambda buf, n: next(values))
        with patch.object(fast, "LIB", None):
            self.compare(self.file)
        with patch.object(fast, "_attributes", side_effect=PermissionError(errno.EACCES, "denied")):
            with self.assertRaises(PermissionError):
                fast.metadata(self.file, legacy_acl, migration.xattrs)
        with patch.object(fast, "_attributes", side_effect=OSError(errno.ENOTSUP, "unsupported")):
            self.compare(self.file)

    def test_socket_and_provenance(self):
        name = Path("sock")
        with socket.socket(socket.AF_UNIX) as sock:
            sock.bind(str(self.root / name))
            st = (self.root / name).lstat()
            excluded = {name: (st.st_dev, st.st_ino, st.st_ctime_ns)}
            with redirect_stderr(io.StringIO()) as log:
                records = migration.inventory(self.root, excluded)
                with patch.object(fast, "LIB", None):
                    self.assertEqual(records, migration.inventory(self.root, excluded))
            self.assertIn("excluded=1", log.getvalue())
            self.assertNotIn(name, records)
            with self.assertRaises(OSError):
                migration.inventory(self.root, {name: (0, 0, 0)})
            acl, attrs = self.compare(self.file)
            record = records[Path(self.file.name)]
            self.assertEqual(record[-2:], (acl, attrs))
            def sample(value):
                updated = dict(attrs)
                updated["com.apple.provenance"] = value
                return {name: record[:-1] + (tuple(sorted(updated.items())),)}
            with self.assertRaises(OSError):
                migration.verify_copy(sample(b"a"), sample(b"b"), False)
            self.assertEqual(migration.verify_copy(sample(b"a"), sample(b"b"), True), 1)

    def test_replacement_fails_and_reports_without_paths(self):
        def replace(path, *args):
            result = fast.metadata(path, *args)
            path.unlink()
            path.symlink_to("elsewhere")
            return result

        with redirect_stderr(io.StringIO()) as log, patch.object(migration, "metadata", replace):
            with self.assertRaisesRegex(OSError, "entry changed"):
                migration.inventory(self.file)
        self.assertIn("status=failed", log.getvalue())
        self.assertNotIn(str(self.file), log.getvalue())


class ProgressTests(unittest.TestCase):
    def test_heartbeat_and_completion(self):
        tick = threading.Event()

        class Output(io.StringIO):
            def write(self, text):
                result = super().write(text)
                if "status=running" in text:
                    tick.set()
                return result

        self.assertEqual(fast.INTERVAL, 5)
        with redirect_stderr(Output()) as log, patch.object(fast, "INTERVAL", 0.01):
            with fast.Progress(4) as progress:
                progress.entries, progress.size, progress.attrs = 2, 7, 3
                self.assertTrue(tick.wait(2))
        last = log.getvalue().splitlines()[-1]
        self.assertIn("phase=profile-backup pass=4 status=done entries=2 bytes=7 attrs=3", last)
        self.assertIn("elapsed_s=", last)
        self.assertIn("entries_s=", last)
