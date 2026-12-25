# runtime_manager.py

## Purpose

All runtime wiring for a brain. `home_setup.py` handles brain structure only.

## What it does

1. **Discovery** — detects local runtimes (`~/.claude/`, `~/.config/opencode/`, `~/.codex/`, `~/.gemini/antigravity-cli/`) and brain-side config (`_AGENTS/<RT>/`).
2. **Decision matrix** per mapped file or directory:

   | Brain `_AGENTS/<RT>/` | Local `~/.<RT>/` | Action |
   |---|---|---|
   | yes | no | **Direction B** — implant via `runtime_install.sh` |
   | no | yes | **Direction A** — ingest local → brain, then implant |
   | yes | yes (unmanaged) | **Conflict** — quarantine local → `INBOX/_RUNTIME/<RT>/`, implant brain |
   | yes | yes (symlinked) | **OK** — already wired |
   | no | no | Skip |

3. **Old-layout migration** — detects external symlinks pointing into the brain, moves targets to `_AGENTS/`, rewrites symlinks. Its implementation helpers live in `runtime_manager_migration.py` so the main manager remains focused on runtime orchestration.
4. **Skill link** — symlinks each runtime's user skill location to `agent-brain/skills/brain`. Codex and OpenCode share `~/.agents/skills/brain`; Antigravity CLI uses `~/.gemini/antigravity-cli/skills/brain`.

## Usage

```bash
python3 runtime_manager.py --brain <path> [--common <model_path>] [--apply] [--runtime claude] [--runtime-home ~/.foo]
```

## Direction A (ingest)

When the local runtime has config but the brain doesn't:
1. Copy local config files → `_AGENTS/<RT>/` (using the mapping table).
   If a local entry is a symlink, copy its resolved contents so the brain stores
   a regular file or directory; remove only the local symlink and leave its
   external target untouched.
2. `git add` the new files in the brain only with explicit user authorization for the Git operation.
3. Remove local originals.
4. Create symlinks local → brain (Direction B).

## Conflict handling

When both sides have unmanaged config:
1. Copy local config → `INBOX/_RUNTIME/<RT>/` (quarantine).
2. Stage the quarantine as part of the deterministic safety snapshot workflow.
3. Implant brain version (Direction B).
4. Post-process: agent offers an interactive merge per the brain skill's runtime-merge reference.

## Runtime configs

| Runtime | Local config dir | Skill destination | `_AGENTS/` mappings |
|---|---|---|---|
| claude | `~/.claude/` | `~/.claude/skills/brain` | `CLAUDE.runtime.claude.md→CLAUDE.md`, `settings.json`, `memory` |
| opencode | `~/.config/opencode/` | `~/.agents/skills/brain` | `AGENTS.runtime.opencode.md→AGENTS.md`, `opencode.json`, `oh-my-openagent.json` |
| agents | `~/.agents/` | `~/.agents/skills/brain` | `AGENTS.runtime.agents.md→AGENTS.md` |
| codex | `~/.codex/` | `~/.agents/skills/brain` | `AGENTS.runtime.codex.md→AGENTS.md`, `config.toml` |
| omo | `~/.omo/` | — (no skills; config-only) | `omo.jsonc` |
| antigravity | `~/.gemini/antigravity-cli/` | `~/.gemini/antigravity-cli/skills/brain` | Skill-only; no config mappings |

The catalog does not define a `gemini` runtime or install into the legacy `~/.gemini/skills/` path.

If `_AGENTS/SHARED/memory/` exists, Codex also receives a read-only discovery link at
`~/.agents/brain-memory`. The installer does not replace or relocate Codex's native,
generated `~/.codex/memories/` state.

## Explicit runtime data relocation

Use `--brain PATH --relocate-data orca` to plan moving the complete local
`~/.orca/bots` directory to `_AGENTS/ORCA/bots` and replacing the source
with a directory link. The existing userData registry stays in service. This
macOS operation exits before the regular wiring and bootstrap paths. Its default
mode reads metadata and prints blockers without making copies or writing logs.

Apply from an independent terminal with Orca and all writers stopped and the
brain destination kept private, ignored and outside unapproved sync. Verify
recovery and data protection in your local runbook. Pass `--offline-reviewed`,
`--backup-dir NEW_PRIVATE_PATH`, and `--apply` only after a clean plan.
The destination parent must already exist. The cold backup includes the
profile and must stay private. Use `--data-home` and `--data-profile` only
when explicitly targeting a different runtime home or profile.

The profile stays in place. Allow time for four inventory passes over it,
including per-entry ACL and extended attribute checks. The plan lists inactive,
user-owned Unix sockets matching `daemon/daemon-v[0-9]+.sock` in the profile.
The backup records these exclusions in `excluded-sockets.txt`. Active sockets
and other special files block the operation.

Each inventory reports its phase and pass on stderr every five seconds and at
completion or failure. Counters show completed entries, file bytes hashed,
extended attributes, excluded sockets, elapsed seconds and average entries/s.
These lines contain no paths. Passes 1–9 check data backup, profile backup and
staging (source, copy, source again). Passes 10–11 recheck data and profile.
Pass 12 checks published data. Copy time between inventories is separate.

Darwin reads extended attributes and probes ACLs without following links.
Present ACLs retain the ordered, inherited entries from ls. Unsupported APIs
use the command-line readers. Read errors and observed entry replacements
abort verification. These checks do not replace offline operation or prevent
concurrent changes to ancestors.

By default all extended attributes must match. If macOS regenerates
`com.apple.provenance`, review the mismatch before opting into
`--allow-provenance-change` on the plan and apply with a fresh backup path.
This permits only value changes where the attribute exists on both sides.
The tool reports counts and still verifies the original against its initial
inventory. Keep the retained source available for managed rollback.

The source is retained as `~/.orca/.bots.pre-relocation`. Rollback uses the
same subcommand with `--rollback-data` and a different backup directory. It
copies the **current** linked tree back to a real source directory, leaving
the destination and profile available. If either copy was written separately,
reconcile the two trees before applying. After a partial failure retain the
stage, destination, lock and copies, and verify the source state offline before
retrying. Restart and check runtime identity, associations and automation state
from the same profile.

### Git policy for Orca data

The full exclusion of the destination still requires an empty destination index.
For granular exclusions, Git checks the projected paths of each bot before
copying and again before publication. Exclude runtime-owned `AGENTS.md`,
`CLAUDE.md`, `bot.json`, `.agents/skills`, `.claude/skills` and
`memory/journal/`. The checks include paths Orca may create later. Other
existing paths need an exclusion or a recognized authored layout. Visible
unknown paths, indexed operational or unknown paths, and nested Git control
files in granular mode block the move.

Regular `SOUL.md`, `MEMORY.md`, authored Markdown under `memory/` outside
the runtime journal, and regular assets of explicit skill packages with
`SKILL.md` can stay reviewable. This checks paths and types. Review their
contents and privacy before staging anything in Git. Ignore rules have no
effect on backup or sync software. The verified migration stage stays outside
Git and uses the destination filesystem for the exclusive rename.
