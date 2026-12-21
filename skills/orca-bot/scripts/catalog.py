"""Plan local SOUL wrappers without creating Orca identities."""
import argparse
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[3]


def reference(path):
    home = Path.home()
    stable = home / ".local/share/agent-brain"
    if path.is_relative_to(ROOT) and stable.resolve() == ROOT:
        path = stable / path.relative_to(ROOT)
    for base in (home, home.resolve()):
        if path.is_relative_to(base):
            return "~/" + path.relative_to(base).as_posix()
    return str(path)


def catalog():
    result = {}
    for path in sorted((ROOT / "bots").glob("*/manifest.json")):
        data = json.loads(path.read_text())
        name = path.parent.name
        if data["name"] != name or data["autonomy"] not in range(4):
            raise ValueError("Invalid manifest")
        for file in ["SOUL.common.md", "SETUP.common.md",
                     *(r["file"] for r in data["responsibilities"])]:
            if Path(file).name != file or not (path.parent / file).is_file():
                raise ValueError("Missing or invalid template file")
        result[name] = data
    return result


def run(args):
    items = catalog()
    if args.action == "catalog":
        print(json.dumps(items, ensure_ascii=False, indent=2))
        return 0
    name = args.name
    if name not in items:
        raise ValueError("Unknown template")
    bot = args.bot or name
    if not re.fullmatch("[a-z0-9][a-z0-9_-]*", bot):
        raise ValueError("Invalid bot name")
    data = items[name]
    common = ROOT / "bots" / name / "SOUL.common.md"
    header = (f'{data["mission"]}\n\n<!-- orca-bot:{name} -->\n'
              f'Lee y aplica {reference(common)} antes de actuar. Si falla, detente. '
              f'Nivel máximo {data["autonomy"]}.\n\n## Ajustes locales\n')
    wrapper = header + "Solo revisión manual en ámbito expresamente autorizado.\n"
    if args.action == "preview":
        print(wrapper, end="")
        return 0
    if not args.brain or (args.brain / "_COMMON").resolve() != ROOT / "model":
        raise ValueError("Expected connected brain for this checkout")
    base = args.brain.resolve() / "_AGENTS/ORCA/bots"
    folder = base / bot
    print(args.action, reference(folder), "template", name)
    if folder.resolve() != folder:
        raise ValueError("Unexpected symlink")
    if not folder.exists():
        print("Official creation required. No directory created.")
        return 2 if args.apply or args.action == "doctor" else 0
    marker = folder / "bot.json"
    if marker.is_symlink() or not marker.is_file():
        raise ValueError("Missing Orca metadata")
    soul = folder / "SOUL.md"
    if soul.is_symlink():
        raise ValueError("Preserving linked definition")
    if soul.exists():
        # Only the managed path may vary. Never reconnect a detached wrapper.
        prefix, suffix = header.split(reference(common), 1)
        contents = soul.read_text()
        if name == "boyscouter" and "Nivel máximo 2 solo para limpieza. Nivel 1 para el resto." in contents.split("## Ajustes locales")[0]:
            scope = args.brain.resolve() / "BACKLOG/boyscout-backlog.md"
            if (contents.splitlines().count(f"Limpieza L2: {scope}") != 1
                    or not (common.parent / "approved_cleanup.py").is_file()
                    or not (common.parent / "approved-cleanup.common.md").is_file()):
                raise ValueError("Invalid local cleanup scope")
            suffix = suffix.replace("Nivel máximo 1.", "Nivel máximo 2 solo para limpieza. Nivel 1 para el resto.")
        target, separator, _ = contents.removeprefix(prefix).partition(suffix)
        if (not contents.startswith(prefix) or not separator
                or not target.startswith(("/", "~/")) or "\n" in target
                or Path(target).expanduser().resolve(strict=True) != common.resolve(strict=True)):
            raise ValueError("Preserving independent or divergent definition. Review preview.")
        print("Wrapper present. Local settings preserved.")
    elif args.action == "doctor":
        raise ValueError("Missing wrapper")
    elif not args.apply:
        print("Would create SOUL.md after owner verifies registration")
    else:
        if args.confirm_registered != bot or (Path.home() / ".orca/bots").resolve() != base:
            raise ValueError("Verify local runtime path and confirm registered bot name")
        with soul.open("x") as stream:
            stream.write(wrapper)
        print("Created wrapper")
    if args.action == "doctor":
        for skill in data["skills"]:
            if not (args.skills / skill / "SKILL.md").is_file():
                raise ValueError(f"Missing skill: {skill}")
        print("Static checks only. Verify registration, permissions and instruction loading in Orca.")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["catalog", "preview", "install", "doctor"])
    parser.add_argument("name", nargs="?")
    parser.add_argument("--brain", type=lambda value: Path(value).expanduser())
    parser.add_argument("--bot")
    parser.add_argument("--skills", type=lambda value: Path(value).expanduser(), default=Path.home() / ".agents/skills")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--confirm-registered")
    try:
        sys.exit(run(parser.parse_args()))
    except (ValueError, KeyError, OSError, TypeError) as error:
        sys.exit(str(error))
