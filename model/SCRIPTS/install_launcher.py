"""Install the checkout's launcher without replacing any unrelated command."""
import argparse
import os
import shutil
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = parser.parse_args()
    source = Path(__file__).resolve().with_name("brain")
    directory = Path(os.environ.get("BRAIN_BIN_DIR", Path.home() / ".local/bin"))
    if not directory.is_absolute():
        sys.exit("BRAIN_BIN_DIR must be absolute")
    link = directory / "brain"
    scripts = source.parents[2] / "skills/brain/scripts"
    if not source.is_file() or not os.access(source, os.X_OK | os.R_OK):
        sys.exit(f"Missing or non-executable launcher: {source}. Reinstall agent-brain.")
    for name in ("find_home", "session_open", "session_close"):
        script = scripts / f"{name}.py"
        if not script.is_file() or not os.access(script, os.R_OK):
            sys.exit(f"Missing or unreadable {script}. Reinstall agent-brain.")
    present = link.is_symlink() and link.resolve() == source
    if not present and os.path.lexists(link):
        sys.exit(f"Refusing to replace existing {link}")
    found = shutil.which("brain")
    if found and Path(found).resolve() != source:
        sys.exit(f"Conflicting brain command: {found}")
    if directory.resolve() not in [Path(p).resolve() for p in os.get_exec_path() if p and os.path.isabs(p)]:
        sys.exit("Select an existing absolute PATH directory with BRAIN_BIN_DIR and reinstall.")
    if not present and not args.check:
        print(f"LINK {link} -> {source}")
        if args.apply:
            directory.mkdir(mode=0o755, parents=True, exist_ok=True)
            link.symlink_to(source)
    if args.check or args.apply:
        found = shutil.which("brain")
        if not link.is_symlink() or link.resolve(strict=True) != source or not found or Path(found).resolve() != source:
            sys.exit("Broken brain command. Reinstall via bootstrap-zero.sh --launcher-only --apply")
        print(f"OK brain: {link} -> {source}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError) as error:
        sys.exit(f"Brain launcher installation failed: {error}")
