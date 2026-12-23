import copy
import fcntl
import importlib.util
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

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
        self.wrapper.write_text("<!-- orca-bot:boyscouter -->\n"
                                f"Lee y aplica {Path(c.__file__).with_name('SOUL.common.md')} antes de actuar. Si falla, detente.\n"
                                "\n## Ajustes locales\nLimpieza L2: sí\n")
        self.instance = Mock()
        self.instance.owner_id.return_value = "fixture-owner"
        self.instance.private_owner_message.return_value = "fixture-owner"
        canonical = patch.object(c.backlog, "DEFAULT_FILE", str(home / ".boyscout/backlog.md"))
        canonical.start()
        self.addCleanup(canonical.stop)
        ctx = patch.multiple(c, HOME=home, STATE=home / "state", WRAPPER=self.wrapper)
        ctx.start()
        self.addCleanup(ctx.stop)
        t = time.time()
        self.expected = b"## P\n### B\n- risk: high\n"
        self.r = dict(path=str(self.path), action="retirar", scope="P", review="R7", batch="L",
                      proposal="unique", proposed=t-10, expires=t+60, snapshot=c.digest(self.original),
                      result=c.digest(self.expected), items={"A": dict(target="P", summary="A",
                      eligible=True, evidence="ref", expires=t+60)})
        self.r.update(c.prepare(self.r["items"]))
        self.a = dict(owner="fixture-owner", message="msg", request=copy.deepcopy(self.r),
                      approved=t-5, explicit=True)
        self.current = dict(request=copy.deepcopy(self.r), checked=t-1)

    def run_apply(self):
        return c.apply(self.r, self.a, self.current, instance=self.instance)

    def test_exact_backup_and_replay(self):
        backup = self.run_apply()
        self.assertEqual(self.path.read_bytes(), self.expected)
        self.assertEqual(backup.read_bytes(), self.original)
        self.assertEqual(backup.stat().st_mode & 0o777, 0o600)
        with self.assertRaises(ValueError):
            self.run_apply()
        self.path.write_bytes(self.original)
        for obj in (self.r, self.a["request"], self.current["request"]):
            obj.update(c.prepare(self.r["items"]))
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

    @property
    def displaced(self):
        return c.STATE / (c.digest(b"msg") + ".swap")

    def test_edit_selected_block_in_final_gap(self):
        exchange = c.exchange
        changed = self.original.replace(b"low", b"medium")

        def race(candidate, path):
            path.write_bytes(changed)
            exchange(candidate, path)

        with patch.object(c, "exchange", race), self.assertRaises(ValueError):
            self.run_apply()
        self.assertEqual(self.displaced.read_bytes(), changed)
        self.assertEqual(self.path.read_bytes(), self.expected)
        self.assertEqual(self.displaced.with_suffix(".bak").read_bytes(), self.original)
        self.assertTrue((c.STATE / (c.digest(b"unique") + ".used")).exists())

    def test_identical_replacement_in_final_gap(self):
        exchange = c.exchange

        def race(candidate, path):
            other = path.with_suffix(".other")
            other.write_bytes(self.original)
            other.replace(path)
            exchange(candidate, path)

        with patch.object(c, "exchange", race), self.assertRaises(ValueError):
            self.run_apply()
        self.assertEqual(self.displaced.read_bytes(), self.original)

    def test_new_writer_after_exchange_is_never_rolled_back(self):
        exchange = c.exchange
        changed = self.expected.replace(b"high", b"medium")

        def race(candidate, path):
            exchange(candidate, path)
            path.write_bytes(changed)

        with patch.object(c, "exchange", race), self.assertRaises(ValueError):
            self.run_apply()
        self.assertEqual(self.path.read_bytes(), changed)
        self.assertEqual(self.displaced.read_bytes(), self.original)

    def test_old_descriptor_after_success(self):
        with self.path.open("ab") as writer:
            backup = self.run_apply()
            writer.write(b"### C\n- risk: low\n")
        self.assertEqual(self.displaced.read_bytes(), self.original + b"### C\n- risk: low\n")
        self.assertEqual(backup.read_bytes(), self.original)
        self.assertEqual(self.path.read_bytes(), self.expected)

    def test_exchange_failure_keeps_candidate_and_original(self):
        with patch.object(c, "exchange", side_effect=OSError), self.assertRaises(OSError):
            self.run_apply()
        self.assertEqual(self.path.read_bytes(), self.original)
        self.assertEqual(self.displaced.read_bytes(), self.expected)
        with self.assertRaises(FileExistsError):
            self.run_apply()

    def test_instance_required_and_author_must_match(self):
        with self.assertRaises(ValueError):
            c.apply(self.r, self.a, self.current)
        for owner, sender in [(None, None), ("different", "different"), ("fixture-owner", "other")]:
            self.instance.owner_id.return_value = owner
            self.instance.private_owner_message.return_value = sender
            with self.assertRaises(ValueError):
                self.run_apply()
        self.assertFalse(c.STATE.exists())

    def test_link_replaced_even_with_same_target(self):
        link = Path(c.backlog.DEFAULT_FILE)
        link.rename(link.with_suffix(".old"))
        link.symlink_to(self.path)
        with self.assertRaises(ValueError):
            self.run_apply()
        self.assertFalse(c.STATE.exists())

    def test_opt_in_and_override(self):
        other = self.path.with_name("custom file.md")
        other.write_bytes(self.original)
        header = self.wrapper.read_text().split("Limpieza L2:")[0]
        self.wrapper.write_text(header + f"Origen Boyscout: {other}\n")
        with self.assertRaises(ValueError):
            c.binding()
        self.wrapper.write_text(self.wrapper.read_text() + "Limpieza L2: sí\n")
        self.assertEqual(c.binding()["path"], str(other))
        for bad in (str(self.path), "../other", c.backlog.DEFAULT_FILE, str(other) + "\nLimpieza L2: sí"):
            self.wrapper.write_text(header + f"Limpieza L2: sí\nOrigen Boyscout: {bad}\n")
            with self.assertRaises(ValueError):
                c.binding()

    def test_same_bytes_replacement_and_hardlink(self):
        renamed = self.path.rename(self.path.with_suffix(".old"))
        self.path.write_bytes(self.original)
        with self.assertRaises(ValueError):
            self.run_apply()
        renamed.unlink()
        renamed.hardlink_to(self.path)
        with self.assertRaises(ValueError):
            c.binding()

    def enable_home(self):
        self.wrapper.write_text(self.wrapper.read_text() + "Confianza Home L2: sí\n")
        cli = patch.object(c.subprocess, "check_output",
                           return_value=b'{"chats":[{"self":true,"homeOf":["owner"],"id":"local"}]}')
        self.cli = cli.start()
        self.addCleanup(cli.stop)
        self.r.update(c.prepare(self.r["items"]))
        self.a.pop("owner")
        self.a["request"] = copy.deepcopy(self.r)
        self.current["request"] = copy.deepcopy(self.r)
        self.turn = dict(chat="local", private=True, latest=True, revoked=False,
                         kind="direct", id="msg", time=self.a["approved"], text=c.home_order(self.r))

    def apply_home(self):
        return c.apply(self.r, self.a, self.current, home_turn=self.turn)

    def test_home_exact_and_replay(self):
        self.enable_home()
        backup = self.apply_home()
        self.assertEqual(backup.read_bytes(), self.original)
        self.assertEqual(self.path.read_bytes(), self.expected)
        with self.assertRaises(ValueError):
            self.apply_home()

    def test_home_incomplete_or_indirect(self):
        self.enable_home()
        for change in ([dict(kind=k) for k in ("mail", "forward", "quote", "item", "worker")] +
                       [dict(chat="other"), dict(private=False), dict(latest=False), dict(revoked=True),
                        dict(id=""), dict(time=0), dict(text="sí"), dict(text="> " + self.turn["text"]),
                        dict(text=c.home_order(dict(self.r, proposal="other"))),
                        dict(text=c.home_order(dict(self.r, items={"B": {}})))]):
            with patch.dict(self.turn, change), self.assertRaises(ValueError):
                self.apply_home()
        self.turn.pop("latest")
        with self.assertRaises(ValueError):
            self.apply_home()
        self.assertFalse(c.STATE.exists())

    def test_home_context_drift_or_wrong_bot(self):
        self.enable_home()
        for data in (b"[]", b'[{"id":"local","self":false,"homeOf":"owner"}]',
                     b'[{"id":"local","self":true,"homeOf":"other"}]'):
            self.cli.return_value = data
            with self.assertRaises(ValueError):
                self.apply_home()
        self.cli.side_effect = [b'[{"id":"local","self":true,"homeOf":"owner"}]',
                                b'[{"id":"different","homeOf":"owner"}]']
        with self.assertRaises(ValueError):
            self.apply_home()
        self.assertFalse(c.STATE.exists())

    def test_home_revoked_before_swap(self):
        self.enable_home()
        write = c.exclusive
        def revoke(path, data):
            write(path, data)
            self.turn["revoked"] = True
        with patch.object(c, "exclusive", revoke), self.assertRaises(ValueError):
            self.apply_home()
        self.assertEqual(self.path.read_bytes(), self.original)

    def test_home_not_a_strict_fallback(self):
        with self.assertRaises(ValueError):
            c.apply(self.r, self.a, self.current, home_turn={})
        self.enable_home()
        self.wrapper.write_text(self.wrapper.read_text().replace("Confianza Home L2: sí", ""))
        with self.assertRaises(ValueError):
            self.apply_home()

    def test_home_summary_changed(self):
        self.enable_home()
        before = self.cli.return_value
        after = b'[{"id":"local","self":true,"homeOf":["owner"],"activity":"new"}]'
        self.cli.side_effect = [before] * 4 + [after] * 4
        with self.assertRaises(ValueError):
            self.apply_home()
        self.assertEqual(self.path.read_bytes(), self.original)
