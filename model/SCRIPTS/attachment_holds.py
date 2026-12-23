"""Cooperative, host-local subtree reservations for attachment writers and audits."""
from __future__ import annotations

import fcntl
import hashlib
import os
import stat
import unicodedata
from contextlib import ExitStack, contextmanager
from pathlib import Path


class BusyTree(OSError):
    pass


def key(path: Path) -> tuple[str, ...]:
    return tuple(unicodedata.normalize("NFC", part).casefold() for part in path.parts)


def overlaps(a: Path, b: Path) -> bool:
    left, right = key(a), key(b)
    length = min(len(left), len(right))
    return left[:length] == right[:length]


def _lock(stack, folder, token, exclusive):
    # Keep the inode stable. An empty file is never evidence of a live owner.
    name = hashlib.sha256(os.fsencode(token)).hexdigest()
    fd = os.open(folder / name, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    stack.callback(os.close, fd)
    info = os.fstat(fd)
    if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_nlink != 1:
        raise BusyTree("unsafe coordination file")
    try:
        fcntl.flock(fd, (fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH) | fcntl.LOCK_NB)
    except BlockingIOError as exc:
        raise BusyTree("active attachment or reference producer overlaps this operation") from exc


@contextmanager
def reserve(root: Path, paths=(), *, audit=False, references=False):
    """Lock exact subtrees exclusively and prefixes shared, never waiting on peers.

    Reference writers share a separate barrier with one another. Audits take
    it exclusively because their Markdown index covers the entire brain.
    """
    root = root.resolve(strict=True)
    identity = root.stat()
    namespace = f"{identity.st_dev}:{identity.st_ino}:"
    folder = Path("/tmp") / f"agent-brain-locks-{os.getuid()}"
    folder.mkdir(mode=0o700, exist_ok=True)
    info = folder.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise BusyTree("unsafe coordination directory")
    claims = {}
    for path in paths:
        relative = path.resolve(strict=False).relative_to(root)
        parts = key(relative)
        for i in range(len(parts) + 1):
            token = namespace + "path/" + "/".join(parts[:i])
            claims[token] = claims.get(token, False) or i == len(parts)
    if references or audit:
        claims[namespace + "references"] = audit
    with ExitStack() as stack:
        for token, exclusive in sorted(claims.items()):
            _lock(stack, folder, token, exclusive)
        yield
