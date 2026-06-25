# DistillUserPreference

A Claude Code skill that distills a **portable user-preference profile** from your accumulated
Claude Code session history (`~/.claude/projects/*.jsonl`) — across all projects.

It extracts your durable preferences and working-style habits, separates **global** (cross-project)
from **project-scoped**, splits **conduct** (how the assistant should behave) from **workstyle**
(tooling / workflow / conventions), and ranks by **cross-session recurrence**. The result is a
profile you can drop into a `CLAUDE.md` or carry across tools.

## Layout

```
DistillUserPreference/
└── skills/
    └── user-preference/
        ├── SKILL.md                 # the skill (procedure + verbatim subagent prompts + output template)
        └── scripts/
            └── extract_session.py   # deterministic extractor: human turns + timestamp + model + session meta
```

## Install

### Via `npx skills` (recommended)

This is a standard [agent-skills](https://github.com/vercel-labs/skills) repo — install straight from GitHub, no npm publish needed:

```bash
npx skills add dwzhangx/distill-user-preference --skill user-preference -g   # global (all projects)
npx skills add dwzhangx/distill-user-preference --list                       # list skills in this repo
```

### Manual

```bash
cp -r skills/user-preference ~/.claude/skills/
```

Then invoke it in Claude Code (e.g. *"distill my preferences from my history"* / `/user-preference`).

## How it works

1. List your sessions (excluding sub-agent/workflow transcripts).
2. Fan out one fresh subagent per session — each runs `extract_session.py` and extracts durable
   preferences from the human turns (purely positive extraction; big sessions are chunked with a
   read-only surrounding-turns window so nothing is missed).
3. A separate pass classifies each preference as `conduct` vs `workstyle`.
4. Consolidate across sessions by recurrence; keep the most-recurring; only `global` enters the
   portable profile.
5. You review (accept / reject / reword) before it's final.

See `skills/user-preference/SKILL.md` for the full procedure, the verbatim subagent prompts, and
the exact output template.

## License

MIT — see `LICENSE`.
