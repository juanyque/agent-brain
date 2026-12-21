"""One-shot local cleanup. The caller authenticates the owner in Orca."""
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import tempfile
import time

spec = importlib.util.spec_from_file_location("backlog", Path(__file__).resolve().parents[2] /
                                             "skills/boyscout/scripts/backlog.py")
backlog = importlib.util.module_from_spec(spec)
spec.loader.exec_module(backlog)
HOME = Path.home()
STATE = HOME / ".local/state/boyscouter-cleanup"
WRAPPER = HOME / ".orca/bots/boyscouter/SOUL.md"


def require(condition):
    if not condition:
        raise ValueError("Cleanup refused")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def exclusive(path, data):
    with open(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def plan(data, items):
    lines = data.decode().splitlines(keepends=True)
    records, errors = backlog.parse(lines)
    require(not errors and 1 <= len(items) <= 3)
    removed = set()
    for key, item in items.items():
        require(key.strip() and item["target"].strip() and item["summary"].strip())
        matches = [r for r in records if (r.target, r.summary) == (item["target"], item["summary"])]
        require(len(matches) == 1)
        record = matches[0]
        require(record.fields and record.start not in removed)
        end = record.end
        while end > record.start and not lines[end - 1].strip():
            end -= 1
        require(all(backlog.PROP_RE.match(line) or not line.strip()
                    for line in lines[record.start + 1:end]))
        removed.update(range(record.start, end))
    result = [line for n, line in enumerate(lines) if n not in removed]
    after, errors = backlog.parse(result)
    require(not errors and [r.to_dict() for r in after] ==
            [r.to_dict() for r in records if r.start not in removed])
    return "".join(result).encode()


def enabled(path):
    lines = WRAPPER.read_text().splitlines()
    markers = [line for line in lines if line.startswith("Limpieza L2:")]
    return (markers == ["Limpieza L2: " + str(path)] and
            any(line.endswith("Nivel máximo 2 solo para limpieza. Nivel 1 para el resto.") for line in lines) and
            (HOME / ".boyscout/backlog.md").resolve(strict=True) == path)


def apply(request, approval, current):
    path = Path(request["path"])
    require(enabled(path))
    require(all(item["target"].split(" / ", 1)[0] == request["scope"]
                for item in request["items"].values()))
    require(path.is_absolute() and path.resolve(strict=True) == path and path.is_file())
    for field in ("review", "batch", "scope", "proposal", "snapshot", "result"):
        require(request[field].strip())
    require(request["action"] == "retirar" and request == current["request"] and
            approval["request"] == request and approval["owner"] == "Juan" and
            approval["message"].strip() and approval["explicit"] is True)
    STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    require(not STATE.is_symlink() and STATE.stat().st_uid == os.getuid()
            and STATE.stat().st_mode & 0o077 == 0)
    with path.open("rb") as source:
        fcntl.flock(source, fcntl.LOCK_EX | fcntl.LOCK_NB)
        original = source.read()
        info = os.fstat(source.fileno())
        require(info.st_nlink == 1 and info.st_uid == os.getuid() and
                digest(original) == request["snapshot"])
        result = plan(original, request["items"])
        require(digest(result) == request["result"])
        message = digest(approval["message"].encode())
        backup = STATE / (message + ".bak")
        def check():
            now = time.time()
            require(request["proposed"] < approval["approved"] <= current["checked"] <= now
                    < request["expires"])
            for item in request["items"].values():
                require(item["eligible"] is True and item["evidence"].strip()
                        and now < item["expires"])
            now_info = path.lstat()
            require((now_info.st_dev, now_info.st_ino, now_info.st_ctime_ns) ==
                    (info.st_dev, info.st_ino, info.st_ctime_ns) and path.read_bytes() == original and
                    enabled(path))
        check()
        exclusive(backup, original)
        require(backup.read_bytes() == original)
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
            tmp = Path(out.name)
            try:
                out.write(result)
                out.flush()
                os.fsync(out.fileno())
                require(tmp.read_bytes() == result)
                os.fchmod(out.fileno(), stat.S_IMODE(info.st_mode))
                exclusive(STATE / (digest(request["proposal"].encode()) + ".used"),
                          json.dumps({"message": message, "result": digest(result)}).encode())
                check()
                os.replace(tmp, path)
                require(path.read_bytes() == result)
            finally:
                tmp.unlink(missing_ok=True)
        return backup
