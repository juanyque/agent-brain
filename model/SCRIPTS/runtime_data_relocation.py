"""Explicit offline relocation of runtime data roots. Bootstrap never calls this module."""

from __future__ import annotations

import argparse
import ctypes
from collections.abc import Callable
from dataclasses import dataclass
import hashlib
import os
import re
import shutil
from pathlib import Path
import stat
import subprocess
import sys
import tempfile

from runtime_inventory import Progress, metadata


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--allow-provenance-change", action="store_true",
                        help="Allow changed com.apple.provenance values only when present on both sides")
    parser.add_argument("--relocate-data", choices=tuple(LAYOUTS), help="Plan relocation of the runtime data root")
    parser.add_argument("--rollback-data", action="store_true", help="Plan repatriation of the current linked data")
    parser.add_argument("--data-home", type=Path, default=Path.home(), help="Home owning the runtime (default: current home)")
    parser.add_argument("--data-profile", type=Path, help="Override the runtime userData directory")
    parser.add_argument("--backup-dir", type=Path, help="New backup directory under a private parent outside the brain")
    parser.add_argument("--offline-reviewed", action="store_true", help="Confirm maintenance, sync/privacy and identity checks in the runbook")


def run(argv: list[str], *, input_data: bytes | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(argv, input=input_data, capture_output=True, check=False,
                          env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"})


def real_directory(path: Path) -> bool:
    return path.is_dir() and path.resolve() == path


def private(path: Path) -> bool:
    return real_directory(path) and path.stat().st_uid == os.getuid() and path.stat().st_mode & 0o077 == 0


def within(path: Path, parent: Path) -> bool:
    return path.is_relative_to(parent)


def occupied(path: Path) -> bool:
    return os.path.lexists(path)


def tree(path: Path):
    yield path
    if stat.S_ISDIR(path.lstat().st_mode):
        for child in sorted(path.iterdir()):
            yield from tree(child)


def digest(path: Path, expected, progress: Progress) -> bytes:
    sha = hashlib.sha256()
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as stream:
        if not os.path.samestat(expected, os.fstat(stream.fileno())):
            raise OSError("file replaced before hashing")
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            sha.update(chunk)
            progress.size += len(chunk)
    return sha.digest()


def xattrs(path: Path) -> tuple:
    # macOS xattr -s operates on the link itself. Keep values out of output.
    listing = run(["/usr/bin/xattr", "-s", str(path)])
    if listing.returncode:
        raise OSError("could not enumerate extended attributes")
    pairs = []
    for name in sorted(listing.stdout.decode().splitlines()):
        value = run(["/usr/bin/xattr", "-spx", name, str(path)])
        if value.returncode:
            raise OSError("could not read an extended attribute")
        pairs.append((name, hashlib.sha256(value.stdout).digest()))
    return tuple(pairs)


def inactive_sockets(profile: Path) -> dict:
    sockets = {}
    for path in tree(profile):
        st = path.lstat()
        if stat.S_ISREG(st.st_mode) or stat.S_ISDIR(st.st_mode) or stat.S_ISLNK(st.st_mode):
            continue
        relative = path.relative_to(profile)
        if (not stat.S_ISSOCK(st.st_mode) or st.st_uid != os.getuid()
                or not re.fullmatch(r"daemon/daemon-v[0-9]+\.sock", str(relative))):
            raise OSError("unsupported special file in profile")
        sockets[relative] = (st.st_dev, st.st_ino, st.st_ctime_ns)
    if sockets:
        opened = run(["/usr/sbin/lsof", "-nP", "-U", "-Fn"])
        if opened.returncode or opened.stderr or not opened.stdout:
            raise OSError("could not verify Unix socket inactivity")
        if any(os.fsencode(profile / name) in opened.stdout for name in sockets):
            raise OSError("active Orca daemon socket")
    return sockets


def read_acl(path: Path) -> tuple:
    acl = run(["/bin/ls", "-lde", str(path)])
    if acl.returncode:
        raise OSError("could not read an ACL")
    return tuple(acl.stdout.splitlines()[1:])


def inventory(root: Path, excluded: dict | None = None, *, number=0) -> dict:
    with Progress(number) as progress:
        return _scan(root, excluded, progress)


def _scan(root, excluded, progress):
    entries = {}
    for path in tree(root):
        st = path.lstat()
        if excluded and path.relative_to(root) in excluded:
            if not stat.S_ISSOCK(st.st_mode) or excluded[path.relative_to(root)] != (st.st_dev, st.st_ino, st.st_ctime_ns):
                raise OSError("profile socket changed during backup")
            progress.excluded += 1
            continue
        if stat.S_ISLNK(st.st_mode):
            content = os.readlink(path)
        elif stat.S_ISREG(st.st_mode):
            content = digest(path, st, progress)
        elif stat.S_ISDIR(st.st_mode):
            content = None
        else:
            raise OSError("unsupported special file in copy source")
        acl, attrs = metadata(path, read_acl, xattrs)
        current = path.lstat()
        if not os.path.samestat(st, current) or current.st_ctime_ns != st.st_ctime_ns:
            raise OSError("entry changed during inventory")
        progress.entries += 1
        progress.attrs += len(attrs)
        entries[path.relative_to(root)] = (
            st.st_mode, st.st_uid, st.st_gid, st.st_flags,
            None if stat.S_ISLNK(st.st_mode) else st.st_mtime_ns, content,
            acl, attrs,
        )
    return entries


def copy_metadata(src: Path, dst: Path) -> None:
    copyfile = ctypes.CDLL(None, use_errno=True).copyfile
    copyfile.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_void_p, ctypes.c_uint32]
    metadata = 0x7  # Darwin COPYFILE_ACL | COPYFILE_STAT | COPYFILE_XATTR
    nofollow = (1 << 18) | (1 << 19)
    if copyfile(os.fsencode(src), os.fsencode(dst), None, metadata | nofollow):
        raise OSError("profile metadata copy failed")


def copy_tree(src: Path, dst: Path, excluded: dict | None = None) -> None:
    if src.is_symlink():
        dst.symlink_to(os.readlink(src))
        copy_metadata(src, dst)
        return
    if not excluded:
        copied = run(["/usr/bin/ditto", "--rsrc", "--extattr", "--acl", str(src), str(dst)])
        if copied.returncode:
            raise OSError("copy failed; original and any partial copy retained")
        return

    # Only the profile and daemon/ need selective traversal. Restore directory
    # metadata after populating each directory so child creation cannot alter it.
    dst.mkdir(mode=0o700)
    for child in src.iterdir():
        if Path(child.name) in excluded:
            continue
        nested = {name.relative_to(child.name): identity for name, identity in excluded.items()
                  if name.parts[0] == child.name}
        if nested and not real_directory(child):
            raise OSError("profile daemon directory changed")
        copy_tree(child, dst / child.name, nested)
    copy_metadata(src, dst)
    st = src.stat()
    os.utime(dst, ns=(st.st_atime_ns, st.st_mtime_ns))


def verify_copy(before: dict, after: dict, allow_provenance: bool) -> int:
    if before == after:
        return 0
    failure = OSError("copy verification failed; original and any partial copy retained")
    if not allow_provenance or before.keys() != after.keys():
        raise failure
    changed = 0
    for path, entry in before.items():
        other = after[path]
        if entry == other:
            continue
        if entry[:-1] != other[:-1]:
            raise failure
        left, right = dict(entry[-1]), dict(other[-1])
        if left.keys() != right.keys():
            raise failure
        if {key for key in left if left[key] != right[key]} != {"com.apple.provenance"}:
            raise failure
        changed += 1
    return changed


def copy_verified(src: Path, dst: Path, excluded: dict | None = None, *,
                  allow_provenance: bool = False, first=1) -> tuple[dict, dict]:
    if occupied(dst):
        raise OSError("copy destination already exists")
    before = inventory(src, excluded, number=first)
    copy_tree(src, dst, excluded)
    after = inventory(dst, number=first + 1)
    changed = verify_copy(before, after, allow_provenance)
    if inventory(src, excluded, number=first + 2) != before:
        raise OSError("copy source changed during verification")
    print(f"verified {dst.name}: {len(after)} entries, {changed} changed com.apple.provenance values", flush=True)
    return before, after


def rename_exclusive(src: Path, dst: Path) -> None:
    # Darwin renamex_np(RENAME_EXCL) fails if the destination appeared after preflight.
    rename = ctypes.CDLL(None, use_errno=True).renamex_np
    rename.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint]
    rename.restype = ctypes.c_int
    if rename(os.fsencode(src), os.fsencode(dst), 4):
        code = ctypes.get_errno()
        raise OSError(code, os.strerror(code), str(dst))


# Orca controls these paths. Probe them for each bot even when currently absent.
ORCA_GENERATED = ("AGENTS.md", "CLAUDE.md", "bot.json", ".agents/skills", ".claude/skills", "memory/journal/")


def orca_reviewable(path: Path, relative: Path, copy_root: Path) -> bool:
    if path.is_symlink() or not path.is_file() or len(relative.parts) < 2:
        return False
    bot, area, *parts = relative.parts
    if len(relative.parts) == 2:
        return area in {"SOUL.md", "MEMORY.md"}
    if any(part.startswith(".") for part in parts):
        return False
    if area == "memory":
        return parts[0] != "journal" and relative.suffix.lower() == ".md"
    if area == "skills" and len(parts) >= 2:
        marker = copy_root / bot / "skills" / parts[0] / "SKILL.md"
        return marker.is_file() and not marker.is_symlink()
    return False


def orca_git_paths(copy_root: Path) -> tuple[set[str], set[str]]:
    """Return projected paths requiring ignores and existing reviewable files."""
    required: set[str] = set()
    reviewable: set[str] = set()
    bots = {path.name for path in copy_root.iterdir()
            if stat.S_ISDIR(path.lstat().st_mode) and (path / "bot.json").is_file()
            and not (path / "bot.json").is_symlink()}
    for path in tree(copy_root):
        relative = path.relative_to(copy_root)
        if not relative.parts:
            continue
        if path.name.casefold() in {".git", ".gitignore", ".gitattributes", ".gitmodules"}:
            raise OSError("Git control files inside the source prevent granular exclusion verification")
        if not path.is_symlink() and path.is_dir():
            if len(relative.parts) == 1 and path.name in bots:
                required.update(f"{relative}/{item}" for item in ORCA_GENERATED)
            continue
        if relative.parts[0] in bots and orca_reviewable(path, relative, copy_root):
            reviewable.add(str(relative))
        else:
            required.add(str(relative))
    return required, reviewable


def git_at(path: Path) -> list[str]:
    # Inspect the actual worktree and index, independent of the calling terminal.
    return ["/usr/bin/env", "-u", "GIT_DIR", "-u", "GIT_WORK_TREE", "-u", "GIT_INDEX_FILE",
            "-u", "GIT_COMMON_DIR", "LC_ALL=C", "/usr/bin/git", "-C", str(path)]


def check_git(brain: Path, layout: RuntimeLayout, copy_root: Path) -> tuple[str | None, str | None]:
    dest = layout.destination
    prefix = git_at(brain)
    repo = run([*prefix, "rev-parse", "--show-toplevel"])
    if repo.returncode or Path(os.fsdecode(repo.stdout).strip()) != brain:
        return None, "Cannot verify the brain Git root and destination exclusions"
    target = str(dest.relative_to(brain))
    tracked = run([*prefix, "ls-files", "-z", "--", f":(icase,literal){target}"])
    if tracked.returncode:
        return None, "Cannot read the destination Git index"
    indexed = {os.fsdecode(p) for p in tracked.stdout.split(b"\0") if p}
    full = run([*prefix, "check-ignore", "-q", "--no-index", "--", target + "/"])
    if full.returncode == 0:
        if indexed:
            return None, "The fully excluded destination contains tracked paths"
        return "full", None
    if full.returncode != 1 or not real_directory(copy_root):
        return None, "Cannot verify exclusions for the projected data root"
    required, reviewable = layout.git_paths(copy_root)
    if indexed - {f"{target}/{path}" for path in reviewable}:
        return None, "Operational or unknown destination paths are tracked"
    if not required:
        return "granular", None
    projected = {f"{target}/{path}" for path in required}
    payload = b"".join(os.fsencode(path) + b"\0" for path in sorted(projected))
    ignored = run([*prefix, "check-ignore", "--no-index", "--stdin", "-z"], input_data=payload)
    if ignored.returncode not in {0, 1}:
        return None, "Cannot verify granular Git exclusions"
    # Git may normalize trailing slash on directory probes.
    found = {os.fsdecode(path).rstrip("/") for path in ignored.stdout.split(b"\0") if path}
    missing = {path.rstrip("/") for path in projected} - found
    if missing:
        return None, f"{len(missing)} generated or unknown destination paths are not excluded by Git"
    return "granular", None


def writers(profile: Path, roots: tuple[Path, ...]) -> str | None:
    listing = run(["/bin/ps", "-axo", "comm="])
    if listing.returncode:
        return "Could not enumerate Orca processes"
    for line in listing.stdout.decode(errors="replace").splitlines():
        if "/Orca.app/Contents/" in line or "terminal-host-" in line and "/orca/" in line.lower() or Path(line.strip()).name == "orcad":
            return "Orca processes are active; close Orca and its terminal hosts from an independent terminal"
    if occupied(profile / "orcad.lock") or occupied(profile / "SingletonLock"):
        return "The profile still has an instance lock; resolve it through the runtime"
    for root in (profile, *roots):
        if not root.is_dir():
            continue
        opened = run(["/usr/sbin/lsof", "-nP", "-Fpf", "+D", str(root)])
        if opened.stdout or opened.stderr or opened.returncode != 1:
            return "Open descriptors, working directories, or an incomplete lsof check"
    return None


@dataclass(frozen=True)
class RuntimeLayout:
    source: Path
    destination: Path
    profile: Path
    writer_check: Callable[[Path, tuple[Path, ...]], str | None]
    git_paths: Callable[[Path], tuple[set[str], set[str]]]


def orca_layout(home: Path, brain: Path, profile: Path | None) -> RuntimeLayout:
    profile = profile or home / "Library" / "Application Support" / "orca"
    return RuntimeLayout(home / ".orca" / "bots", brain / "_AGENTS" / "ORCA" / "bots",
                         profile.expanduser().absolute(), writers, orca_git_paths)


LAYOUTS = {"orca": orca_layout}


def relocation_stage_parent(layout: RuntimeLayout, backup_parent: Path) -> Path | None:
    device = layout.destination.parent.stat().st_dev
    for parent in (backup_parent, layout.source.parent):
        if not real_directory(parent) or parent.stat().st_dev != device:
            continue
        repo = run([*git_at(parent), "rev-parse", "--show-toplevel"])
        if repo.returncode == 128 and b"not a git repository" in repo.stderr:
            return parent
    return None


def blockers(args, brain: Path, layout: RuntimeLayout, retained: Path) -> list[str]:
    src, dest, profile = layout.source, layout.destination, layout.profile
    issues = []
    if not real_directory(brain) or not real_directory(src.parent) or not real_directory(profile):
        issues.append("Brain, runtime parent and profile must be physical directories")
    if (any(within(profile, p) or within(p, profile) for p in (src.parent, brain))
            or within(src, brain) or within(brain, src.parent)):
        issues.append("Runtime profile, data root and brain must occupy distinct trees")
    if not private(dest.parent):
        issues.append("Destination parent must exist, be physical and private to the current user")
    if args.rollback_data:
        if not src.is_symlink() or os.readlink(src) != str(dest) or not real_directory(dest):
            issues.append("Rollback requires the exact managed link and a physical destination")
        if not real_directory(retained):
            issues.append("Rollback requires the retained original directory")
    elif not real_directory(src) or occupied(dest) or occupied(retained):
        issues.append("Migration requires the physical source and absent destination and retained paths")
    if occupied(src.parent / f".{src.name}.relocation-lock"):
        issues.append("A prior or concurrent relocation lock exists")
    copy_root = dest if args.rollback_data else src
    policy, reason = check_git(brain, layout, copy_root)
    if reason:
        issues.append(reason)
    else:
        print(f"git policy: {policy} verified")
    if real_directory(copy_root):
        try:
            for path in tree(copy_root):
                mode = path.lstat().st_mode
                if stat.S_ISLNK(mode):
                    linked = path.resolve(strict=True)
                    if not within(linked, copy_root):
                        issues.append("A link resolves outside the data root")
                        break
                    raw = Path(os.readlink(path))
                    logical = src / path.relative_to(copy_root)
                    if not within(Path(os.path.normpath(raw if raw.is_absolute() else logical.parent / raw)), src):
                        issues.append("A link would change meaning through the relocated root")
                        break
                elif not (stat.S_ISDIR(mode) or stat.S_ISREG(mode) and path.stat().st_nlink == 1):
                    issues.append("Data root contains a special file or hardlink")
                    break
        except (OSError, RuntimeError):
            issues.append("Data root could not be fully enumerated or a link is broken")
    reason = layout.writer_check(profile, (src, dest, retained))
    if reason:
        issues.append(reason)
    elif real_directory(profile):
        for name in inactive_sockets(profile):
            print(f"excluded inactive profile socket: {name}")
    if not args.offline_reviewed:
        issues.append("Operator review of maintenance, configuration, sync/privacy and identity is pending")
    if args.backup_dir is None:
        issues.append("Choose a new backup directory under a private parent outside the brain")
    else:
        backup = args.backup_dir.expanduser().absolute()
        if (occupied(backup) or not private(backup.parent)
                or ".." in backup.parts or any(within(backup, p) for p in (brain, src.parent, profile))):
            issues.append("Backup path must be absent under a physical private parent outside all managed trees")
        elif not args.rollback_data and dest.parent.is_dir() and relocation_stage_parent(layout, backup.parent) is None:
            issues.append("Private staging needs a parent outside Git on the destination filesystem")
    return issues


def check_space(requests: list[tuple[Path, Path]]) -> None:
    needed = {}
    for src, parent in requests:
        device = parent.stat().st_dev
        size = sum(max(st.st_size, st.st_blocks * 512, 4096) for st in (p.lstat() for p in tree(src)))
        needed[device] = (parent, needed.get(device, (parent, 0))[1] + size)
    if any(shutil.disk_usage(parent).free < size for parent, size in needed.values()):
        raise OSError("insufficient space for cold backup and staging copies")


def verify_published_tree(root: Path, expected: dict) -> None:
    if inventory(root, number=12) != expected:
        raise OSError("published tree verification failed")
    for path in tree(root):
        if path.is_symlink() and not within(path.resolve(strict=True), root):
            raise OSError("published link escapes the data root")


def apply_relocation(args, brain: Path, layout: RuntimeLayout, retained: Path) -> None:
    src, dest, profile = layout.source, layout.destination, layout.profile
    backup = args.backup_dir.expanduser().absolute()
    lock = src.parent / f".{src.name}.relocation-lock"
    lock.mkdir(mode=0o700)
    try:
        # The lock coordinates migrators. The maintenance window still excludes outside writers.
        if layout.writer_check(profile, (src, dest, retained)):
            raise OSError("runtime became active before copying")
        copy_root = dest if args.rollback_data else src
        stage_parent = src.parent if args.rollback_data else relocation_stage_parent(layout, backup.parent)
        if stage_parent is None:
            raise OSError("private staging is unavailable")
        check_space([(profile, backup.parent), (copy_root, backup.parent), (copy_root, stage_parent)])
        backup.mkdir(mode=0o700)
        allow = getattr(args, "allow_provenance_change", False)
        initial, saved = copy_verified(copy_root, backup / "data", allow_provenance=allow)
        sockets = inactive_sockets(profile)
        if sockets:
            (backup / "excluded-sockets.txt").write_text("".join(f"{name}\n" for name in sockets))
        profile_before, _ = copy_verified(profile, backup / "profile", sockets, allow_provenance=allow, first=4)
        stage = Path(tempfile.mkdtemp(prefix=f".{src.name}.stage-", dir=stage_parent))
        print(f"staging: {stage}", flush=True)
        staged_from, staged = copy_verified(backup / "data", stage / "data", allow_provenance=allow, first=7)
        if staged_from != saved:
            raise OSError("staging verification failed")
        if (inventory(copy_root, number=10) != initial or inventory(profile, sockets, number=11) != profile_before
                or inactive_sockets(profile) != sockets or layout.writer_check(profile, (src, dest, retained))):
            raise OSError("runtime state or writer set changed during preparation")
        _, reason = check_git(brain, layout, stage / "data")
        if reason:
            raise OSError(reason)
        if args.rollback_data:
            parked = lock / "link"
            rename_exclusive(src, parked)
            try:
                rename_exclusive(stage / "data", src)
                try:
                    verify_published_tree(src, staged)
                except (OSError, RuntimeError):
                    rename_exclusive(src, stage / "data")
                    raise
            except (OSError, RuntimeError):
                rename_exclusive(parked, src)
                raise
            parked.unlink()
        else:
            # Publish a verified copy, keep the old directory, then expose the new one.
            rename_exclusive(stage / "data", dest)
            try:
                rename_exclusive(src, retained)
            except OSError:
                raise OSError("verified destination published; source unchanged or retained; use runbook recovery") from None
            try:
                src.symlink_to(dest, target_is_directory=True)
            except OSError:
                rename_exclusive(retained, src)
                raise
            try:
                if src.resolve(strict=True) != dest:
                    raise OSError("linked root verification failed")
                verify_published_tree(dest, staged)
            except (OSError, RuntimeError):
                src.unlink()
                rename_exclusive(retained, src)
                raise
        stage.rmdir()
    finally:
        if not any(lock.iterdir()):
            lock.rmdir()


def relocate(args: argparse.Namespace) -> int:
    if sys.platform != "darwin":
        print("BLOCK: runtime data relocation currently requires macOS")
        return 2
    brain = Path(args.brain).expanduser().absolute()
    home = args.data_home.expanduser().absolute()
    layout = LAYOUTS[args.relocate_data](home, brain, args.data_profile)
    src, dest, profile = layout.source, layout.destination, layout.profile
    retained = src.with_name(f".{src.name}.pre-relocation")
    print(f"mode: {'apply' if args.apply else 'dry-run'}")
    print(f"action: {'rollback' if args.rollback_data else 'relocate'}")
    print(f"source: {src}\ndestination: {dest}\nprofile: {profile}\nretained: {retained}")
    print(f"backup: {args.backup_dir or '(operator selects)'}")
    print("plan: verify cold copies of data and profile; publish a verified staging copy; preserve the current registry")
    print("switch: repatriate current linked data and retain destination" if args.rollback_data else "switch: retain original source and put a directory symlink at its former path")
    try:
        issues = blockers(args, brain, layout, retained)
        for issue in issues:
            print(f"BLOCK: {issue}")
        if issues:
            return 2
        if args.apply:
            apply_relocation(args, brain, layout, retained)
            print("Switch complete; perform the runtime validation in the runbook")
        return 0
    except (OSError, RuntimeError) as exc:
        # Keep accidental private filenames and tool output out of reports.
        print(f"BLOCK: {exc if isinstance(exc, OSError) and exc.errno is None else 'filesystem operation failed; use runbook recovery'}")
        return 2
