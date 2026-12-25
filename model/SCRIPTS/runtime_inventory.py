"""Darwin metadata fast path for offline relocation."""
import ctypes as c
import errno
import hashlib
import os
import sys
import threading
import time


def _darwin():
    if sys.platform != "darwin":
        return None
    lib = c.CDLL(None, use_errno=True)
    try:
        lib.acl_get_link_np.argtypes = [c.c_char_p, c.c_int]
        lib.acl_get_link_np.restype = c.c_void_p
        lib.acl_free.argtypes = [c.c_void_p]
        lib.listxattr.argtypes = [c.c_char_p, c.c_void_p, c.c_size_t, c.c_int]
        lib.getxattr.argtypes = [c.c_char_p, c.c_char_p, c.c_void_p, c.c_size_t, c.c_uint32, c.c_int]
        lib.listxattr.restype = lib.getxattr.restype = c.c_ssize_t
    except AttributeError:
        return None
    return lib


LIB = _darwin()
NOFOLLOW = 1
ACL_TYPE_EXTENDED = 0x100


def _read(call):
    size = call(None, 0)
    if size < 0:
        raise OSError(c.get_errno(), "metadata query failed")
    buf = c.create_string_buffer(size)
    actual = call(buf, size)
    if actual < 0:
        raise OSError(c.get_errno(), "metadata read failed")
    if actual != size:
        raise OSError("metadata changed during read")
    return buf.raw


def _attributes(path):
    names = _read(lambda buf, n: LIB.listxattr(path, buf, n, NOFOLLOW))
    if names and not names.endswith(b"\0"):
        raise OSError("malformed extended attribute list")
    pairs = []
    for name in sorted(names.split(b"\0")[:-1]):
        key = name.decode()
        if key.splitlines() != [key]:
            raise OSError("invalid extended attribute name")
        value = _read(lambda buf, n: LIB.getxattr(path, name, buf, n, 0, NOFOLLOW))
        # Match /usr/bin/xattr -spx: 16 uppercase bytes per line, trailing space.
        sha = hashlib.sha256()
        for start in range(0, len(value), 16):
            sha.update(value[start:start + 16].hex(" ").upper().encode() + b" \n")
        pairs.append((key, sha.digest()))
    return tuple(pairs)


def metadata(path, read_acl, read_attrs):
    raw = os.fsencode(path)
    if LIB is None or raw.splitlines() != [raw]:
        return read_acl(path), read_attrs(path)
    acl = LIB.acl_get_link_np(raw, ACL_TYPE_EXTENDED)
    if acl:
        LIB.acl_free(acl)
        # Keep the existing ordered ACE representation, including inherited flags.
        rows = read_acl(path)
    elif c.get_errno() == errno.ENOENT:
        path.lstat()  # Darwin reports ENOENT for both absent ACL and missing path.
        rows = ()
    elif c.get_errno() == errno.ENOTSUP:
        rows = read_acl(path)
    else:
        raise OSError(c.get_errno(), "ACL query failed")
    try:
        return rows, _attributes(raw)
    except OSError as exc:
        if exc.errno != errno.ENOTSUP:
            raise
        return rows, read_attrs(path)


PHASES = (("manual",) + ("data-backup",) * 3 + ("profile-backup",) * 3
          + ("stage",) * 3 + ("prepublish",) * 2 + ("published",))
INTERVAL = 5


class Progress:
    """One heartbeat per scan, including while a single large file is read."""

    def __init__(self, number):
        self.number = number
        self.phase = PHASES[number]
        self.entries = self.size = self.attrs = self.excluded = 0
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self._heartbeat, daemon=True)

    def _emit(self, status):
        elapsed = time.monotonic() - self.start
        rate = self.entries / elapsed if elapsed else 0
        try:
            print(f"inventory phase={self.phase} pass={self.number} status={status} "
                  f"entries={self.entries} bytes={self.size} attrs={self.attrs} "
                  f"excluded={self.excluded} elapsed_s={elapsed:.2f} entries_s={rate:.2f}",
                  file=sys.stderr, flush=True)
        except (OSError, ValueError):
            pass  # A closed diagnostics stream must not interrupt recovery.

    def _heartbeat(self):
        while not self.stop.wait(INTERVAL):
            self._emit("running")

    def __enter__(self):
        self.start = time.monotonic()
        self.thread.start()
        return self

    def __exit__(self, kind, value, traceback):
        self.stop.set()
        self.thread.join()
        self._emit("failed" if kind else "done")
