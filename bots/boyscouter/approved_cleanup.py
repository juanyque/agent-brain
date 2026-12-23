"""One-shot cleanup with strict authentication or explicit local Home trust."""
import ctypes
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import subprocess
import math
import sys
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


def settings(contents):
    lines = contents.splitlines()
    require(lines.count("## Ajustes locales") == 1)
    start = lines.index("## Ajustes locales")
    values = {}
    for i, line in enumerate(lines):
        for label in ("Limpieza L2", "Origen Boyscout", "Correcciones delegadas", "Confianza Home L2"):
            if line.strip().casefold().startswith(label.casefold()):
                require(i > start and line.startswith(label + ": ") and label not in values)
                value = line[len(label) + 2:]
                require(value and value == value.strip())
                if label != "Origen Boyscout":
                    require(value in ("sí", "no"))
                values[label] = value
    require(values.get("Confianza Home L2") != "sí" or values.get("Limpieza L2") == "sí")
    return values


def source(contents, *, cleanup=False):
    options = settings(contents)
    require(not cleanup or options.get("Limpieza L2") == "sí")
    canonical = Path(backlog.DEFAULT_FILE)
    raw = options.get("Origen Boyscout")
    route = Path(raw) if raw else canonical
    require(route.is_absolute() and ".." not in route.parts)
    target = route.resolve(strict=True)
    if raw:
        require(str(target) == raw and target != canonical.resolve(strict=False))
    # Fingerprint each actual link, including links reached through other links.
    links = []
    current = Path(route.anchor)
    parts = list(route.parts[1:])
    while parts:
        part = parts.pop(0)
        if part == "..":
            current = current.parent
            continue
        current /= part
        info = current.lstat()
        if stat.S_ISLNK(info.st_mode):
            require(len(links) < 40 and info.st_uid in (0, os.getuid()))
            dest = Path(os.readlink(current))
            links.append([str(current), info.st_dev, info.st_ino, info.st_ctime_ns, str(dest)])
            current = Path(dest.anchor) if dest.is_absolute() else current.parent
            parts = list(dest.parts[int(dest.is_absolute()):]) + parts
        elif parts:
            require(stat.S_ISDIR(info.st_mode) and info.st_uid in (0, os.getuid())
                    and (not info.st_mode & 0o022 or info.st_mode & stat.S_ISVTX))
    require(current == target and route.resolve(strict=True) == target)
    info = target.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid()
            and info.st_nlink == 1 and not info.st_mode & 0o022)
    return dict(path=str(target), route=str(route), links=links,
                identity=[info.st_dev, info.st_ino, info.st_ctime_ns])


def binding():
    require(not WRAPPER.is_symlink())
    contents = WRAPPER.read_text()
    common = Path(__file__).with_name("SOUL.common.md").resolve(strict=True)
    header = contents.split("## Ajustes locales")[0].splitlines()
    require(len(header) == 3 and header[0] == "<!-- orca-bot:boyscouter -->"
            and header[1].startswith("Lee y aplica ")
            and header[1].endswith(" antes de actuar. Si falla, detente.") and not header[2])
    ref = header[1].removeprefix("Lee y aplica ").removesuffix(" antes de actuar. Si falla, detente.")
    require(ref.startswith(("/", "~/")) and Path(ref).expanduser().resolve(strict=True) == common)
    origin = source(contents, cleanup=True)
    if settings(contents).get("Confianza Home L2") == "sí":
        origin["home"] = owner_home()
    return origin


def prepare(items):
    origin = binding()
    data = Path(origin["path"]).read_bytes()
    result = plan(data, items)
    require(binding() == origin)
    return dict(path=origin["path"], origin=origin, snapshot=digest(data), result=digest(result))


def owner_home(*, snapshot=False):
    """Check current chat and local bot membership without retaining previews."""
    cli = os.environ.get("ORCA_CLI_COMMAND") or "orca"
    def chats(*args):
        data = json.loads(subprocess.check_output(
            [cli, "bot", "chats", "--environment", "local", "--json", *args],
            stderr=subprocess.DEVNULL, timeout=10))
        rows = data.get("chats") if isinstance(data, dict) else data
        require(isinstance(rows, list) and all(isinstance(row, dict) for row in rows))
        return rows

    def owner(row):
        return row.get("homeOf") in ("owner", ["owner"])

    active = [row for row in chats() if row.get("self") is True]
    require(len(active) == 1 and owner(active[0]))
    chat = active[0].get("id")
    require(isinstance(chat, str) and chat.strip() == chat and chat)
    homes = [row for row in chats("--bot", "boyscouter") if owner(row)]
    require(len(homes) == 1 and homes[0].get("id") == chat)
    if snapshot:
        # Keep only a transient fingerprint. A changed summary requires a fresh review.
        return chat, digest(json.dumps(active[0], sort_keys=True).encode())
    return chat


def home_order(request):
    """Exact response shown with the frozen proposal in private Home."""
    def encode(value):
        return json.dumps(value, ensure_ascii=False, sort_keys=True,
                          separators=(",", ":"), allow_nan=False)
    return "RETIRAR " + encode(request["proposal"]) + " " + encode(sorted(request["items"])) + " " + digest(encode(request).encode())


def verify_home(request, approval, turn):
    # The Home agent attests the live envelope, never parse it out of message text.
    require(isinstance(turn, dict) and set(turn) == {
        "chat", "kind", "private", "latest", "revoked", "id", "time", "text"})
    require(turn["kind"] == "direct" and turn["private"] is True
            and turn["latest"] is True and turn["revoked"] is False)
    chat, fingerprint = owner_home(snapshot=True)
    require(turn["chat"] == request["origin"]["home"] == chat)
    require(isinstance(turn["id"], str) and turn["id"].strip() == turn["id"]
            and turn["id"] and turn["id"] == approval["message"])
    require(type(turn["time"]) in (int, float) and math.isfinite(turn["time"])
            and turn["time"] == approval["approved"] > request["proposed"] > 0)
    require(turn["text"] == home_order(request))
    return fingerprint


def authenticate(instance, approval):
    # The host supplies a trusted adapter, never a payload field or display name.
    require(instance is not None)
    owner = instance.owner_id()
    require(isinstance(owner, str) and owner.strip() == owner and owner)
    require(approval["owner"] == owner and
            instance.private_owner_message(approval["message"], approval["approved"], approval["request"]) == owner)


def exchange(candidate, path):
    libc = ctypes.CDLL(None, use_errno=True)
    names = os.fsencode(candidate), os.fsencode(path)
    if sys.platform == "darwin":
        status = libc.renamex_np(*names, 2)  # RENAME_SWAP
    elif sys.platform.startswith("linux"):
        status = libc.renameat2(-100, names[0], -100, names[1], 2)  # AT_FDCWD, RENAME_EXCHANGE
    else:
        raise ValueError("Atomic exchange unavailable")
    if status:
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error))


def verify_file(path, expected, data):
    require(os.path.samestat(path.lstat(), expected))
    with path.open("rb") as stream:
        actual = os.fstat(stream.fileno())
        require(os.path.samestat(actual, expected) and actual.st_nlink == 1
                and actual.st_mode == expected.st_mode and actual.st_uid == expected.st_uid
                and stream.read() == data and os.path.samestat(path.lstat(), actual))


def apply(request, approval, current, *, instance=None, home_turn=None):
    first_summary = None
    def authorize():
        nonlocal first_summary
        if "home" in request["origin"]:
            require(instance is None and settings(WRAPPER.read_text()).get("Confianza Home L2") == "sí")
            summary = verify_home(request, approval, home_turn)
            require(first_summary is None or summary == first_summary)
            first_summary = summary
        else:
            require(home_turn is None)
            authenticate(instance, approval)
    authorize()
    path = Path(request["path"])
    require(binding() == request["origin"] and str(path) == request["origin"]["path"])
    require(all(item["target"].split(" / ", 1)[0] == request["scope"]
                for item in request["items"].values()))
    require(path.is_absolute() and path.resolve(strict=True) == path and path.is_file())
    for field in ("review", "batch", "scope", "proposal", "snapshot", "result"):
        require(request[field].strip())
    require(request["action"] == "retirar" and request == current["request"] and
            approval["request"] == request and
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
                    binding() == request["origin"])
            authorize()
        check()
        exclusive(backup, original)
        require(backup.read_bytes() == original)
        # Keep both inodes reachable even after a late write via an old descriptor.
        displaced = STATE / (message + ".swap")
        require(STATE.stat().st_dev == info.st_dev)
        exclusive(displaced, result)
        with displaced.open("rb") as candidate:
            fcntl.flock(candidate, fcntl.LOCK_EX | fcntl.LOCK_NB)
            os.fchmod(candidate.fileno(), stat.S_IMODE(info.st_mode))
            staged = os.fstat(candidate.fileno())
            verify_file(displaced, staged, result)
            exclusive(STATE / (digest(request["proposal"].encode()) + ".used"),
                      json.dumps({"message": message, "result": digest(result)}).encode())
            check()
            require(time.time() < min(request["expires"], *(item["expires"] for item in request["items"].values())))
            exchange(displaced, path)
            # Never swap back blindly. A third writer may already own the path.
            verify_file(displaced, info, original)
            after = binding()
            require(all(after[k] == request["origin"][k] for k in ("path", "route", "links")))
            verify_file(path, staged, result)
        return backup
