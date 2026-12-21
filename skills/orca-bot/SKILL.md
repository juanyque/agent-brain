---
name: orca-bot
description: Design, improve, diagnose and install reusable SOUL wrappers for locally hosted Orca bots into a connected brain, install this skill from agent-brain or a brain, and prepare supported Orca bot creation, editing and recovery workflows.
---

# Local Orca bots

Use the connected brain's WIP index to locate the local runbook. Establish the exact host and profile with Orca status and bot list, then compare the runtime PID, socket, bot ID and physical root. The host named **Mac local** is relative to the interface and connection. Treat the runtime's identity as authoritative.

## Operations

- For creation, have the owner confirm **Create bot** in the official UI of that runtime. The CLI's `orca bot create --offer` proposes a card from an existing bot chat. Keep its confirmation step.
- For existing bots, use Orca's settings and memory surface. Use `orca bot memory forget --bot NAME --fact TEXT` for forgetting a fact. Orca owns `AGENTS.md`, `CLAUDE.md` and `bot.json`. Keep owner-approved identity instructions in `SOUL.md`. A wrapper may reference common instructions, but verify that the chosen agent actually reads them.
- To manage the storage of registered local bots, use the explicit runtime manager command below. It relocates the **entire** root and keeps the existing runtime registration. A copied definition alone has no registry entry. Recovery into a new registry still needs a supported owner workflow and validation of the new ID. The catalog below handles definitions separately.
- Under granular Git exclusions, keep Orca-owned files, skill links and runtime journals ignored. Review authored SOUL, MEMORY, memory notes and skill files individually before staging them. Git exclusions leave external sync and backup behavior unchanged.
- Read the local WIP procedure before proposing an apply. Use an independent terminal, verify the host and the maintenance window, and obtain authorization for mutation. Keep the original and the verified backup until validation passes. Use the rollback action to repatriate current data, preserving writes made after the cutover.

```sh
python3 ~/.local/share/agent-brain/model/SCRIPTS/runtime_manager.py \
  --brain /path/to/connected-brain --relocate-data orca
```

## Install this skill

From the checkout use `model/SCRIPTS/skill_link.sh orca-bot ~/.agents`. From a connected brain use `<brain>/_COMMON/SCRIPTS/skill_link.sh orca-bot ~/.agents`, or pass an absolute brain-local skill directory if that brain supplies its own version. Choose the actual runtime home. The linker prints a plan by default. Review it before running again with `--apply`. Linking this skill does not register a bot.

## Create or improve through conversation

Start with the outcome the owner wants and a recent example. For improvements inspect the approved definition and ask what should change and what must remain. Reuse answers, ask only unresolved questions in small groups and fill [both templates](references/design.common.md). Walk through a useful result, a silent run and a failure. Present the proposed definition or minimal diff, permissions and acceptance checks. Wait for approval before changing anything. Keep credentials, private examples and personal paths out of shared templates.

## Catalog and local setup

Run from the resolved skill directory. Set BRAIN to the connected brain. Inspect the selected manifest and SETUP.common.md under the checkout's bots directory.

```sh
python3 scripts/catalog.py catalog
python3 scripts/catalog.py preview boyscouter
python3 scripts/catalog.py install boyscouter --brain "$BRAIN"
python3 scripts/catalog.py doctor boyscouter --brain "$BRAIN"
```

Use --bot SLUG for another local instance and --skills PATH for its actual skill home. Installation targets the phase 1B local layout. If absent, offer official creation as above and stop until accepted. Verify the registration with `orca bot list --json`, match ID, local profile and physical root. After explicit approval repeat install with `--apply --confirm-registered SLUG` only for an existing registered bot missing SOUL. This is owner attestation, metadata alone cannot prove registration. Existing independent or divergent definitions require manual comparison with preview. Preserve local instructions below the heading. Recheck paths after checkout moves.

For diagnosis compare doctor with the selected agent's actual skill access, `orca bot tools` and `orca bot connectors` using their help for targeting. Check memory and schedules in Orca. Test instruction loading in a private turn before enabling anything. For changes use settings or `orca bot set` for model/effort, review and approve each capability separately. Pause schedules before retirement, confirm retention and use the official UI for removal. Never simulate lifecycle operations by editing registry files or deleting directories.

## Portable references

In SOUL Markdown, resolve a leading `~/` against the bot runtime user's home before reading. Markdown does not expand paths. Use `Path(value).expanduser()` in Python or a quoted "$HOME/..." in a shell. Never evaluate Markdown as shell code. Prefer `~/.local/share/agent-brain` only when it resolves to this checkout, including through a symlink. Otherwise use the actual home-relative path or keep an external absolute path. Install and doctor accept legacy absolute references resolving to the same file. They never migrate existing text. For an authorized migration back up privately, change only the verified managed path and compare the local section byte for byte. Stop for removed markers, detached wrappers, missing targets or different files.
