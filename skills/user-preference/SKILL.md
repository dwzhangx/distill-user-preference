---
name: user-preference
description: Distill the user's durable preferences and working-style habits from their accumulated Claude Code session history (~/.claude/projects). Use whenever the user wants to mine, distill, or summarize past sessions into a profile, seed or refresh a CLAUDE.md, or build a portable cross-tool preference profile — even if they don't say "skill" or "profile" explicitly (e.g. "what are my preferences from my history", "turn my sessions into a CLAUDE.md").
---

# Distill User Profile

## Overview
Mine the user's accumulated Claude Code session transcripts (`~/.claude/projects/*/*.jsonl`) into a structured, recurrence-validated profile of their durable preferences and working style. Output separates **conduct norms** (how the assistant should behave) from **workstyle** (tooling/workflow/conventions), and **global** (cross-project) from **project-scoped**. Only global goes into the portable profile; project stays as project context.

Validated empirically (10 sessions): plain preference extraction is the right mechanism. Cross-session recurrence is the priority signal.

## Procedure

1. **Locate sessions.** List `~/.claude/projects/*/*.jsonl`, excluding paths containing `/subagents/` or `/workflows/` (those are agent-to-agent, not human conversations). The biggest/most-recent are richest.

2. **Extract per session — fan out one fresh `general-purpose` subagent per session** (NOT fork: fresh context = no bias from the current conversation; fan-out = parallel across sessions). Give each subagent the **EXTRACTION prompt** below verbatim, filling `<SESSION_FILE>` / `<OUTPUT_FILE>`.
   - **Big sessions:** the extractor emits only human turns (not full agent text), so size ∝ turn count, not file length. But a session with hundreds of human turns can still overflow one Bash output (harness truncates → silent missed turns). If `meta.n_human_turns` is large (≳150), split into turn-range chunks: one subagent per chunk passing `--start S --limit L --context W`. Each chunk extracts only its `[TARGET]` range but also receives W read-only surrounding turns on each side (marked `[context]`) so boundary turns keep their local flow; pick W to fit the subagent's budget. TARGET ranges are disjoint and indices are absolute, so chunks merge cleanly and overlapping surrounding turns cause no duplicate extractions.

3. **Classify — ONE subagent, AFTER all extraction is done** (a separate step so the classifier never touches the extraction). Give it the **CLASSIFICATION prompt** below verbatim. It reads the extracted files and only adds a `type` label.

4. **Consolidate across sessions.** Semantically group similar preferences (wording differs per session). For each group record: **# sessions it spans (recurrence)**, **first/last seen (timeline)**, **models involved**. Dedup to a bounded set. Tune each rule's altitude: generalize enough to transfer across contexts, concrete enough to execute.

5. **Output the profile**, ranked by recurrence: Global · Conduct, Global · Workstyle, then Project-scoped (grouped by project). Each entry: the rule, seen-in-N-sessions, first/last seen, models.

6. **Human verifies.** Present the global profile for accept / reject / reword per item before treating it as final. Do not author-and-assume.

## Output format

Write the profile in this exact structure (drop empty sections; rank each list by `sessions` descending):

```markdown
# User profile — distilled from <N> sessions (<earliest date> .. <latest date>)

## Global · Conduct (how the assistant should behave)
- <rule, at the right altitude: general enough to transfer, concrete enough to act on>
  · sessions: <k>/<N> · seen: <first date>..<last date> · models: <model[, model]>
- ...

## Global · Workstyle (tooling / workflow / conventions / language)
- <rule>  · sessions: <k>/<N> · seen: <first>..<last> · models: <...>
- ...

## Project-scoped (NOT for the portable profile — per-project context only)
### <project name>
- <rule>  · sessions: <k> · seen: <first>..<last>
```

Only `## Global · Conduct` and `## Global · Workstyle` go into a portable CLAUDE.md / cross-tool profile. Keep Project-scoped separate.

## Subagent prompts (copy verbatim; fill the `<PLACEHOLDERS>`)

`<SKILL_DIR>` = the directory this SKILL.md lives in (the script is at `<SKILL_DIR>/scripts/extract_session.py`).

### EXTRACTION prompt (one per session, fresh general-purpose subagent)
```
Read a Claude Code session and extract the user's durable PREFERENCES and WORKING-STYLE
HABITS — communication style, response language, level of detail, tooling/convention
choices, workflow habits, etc.

Run:  python <SKILL_DIR>/scripts/extract_session.py "<SESSION_FILE>"
It prints session meta (timespan, models, branch) and the human turns, each with:
line, ts (timestamp), model (in effect), the preceding assistant message, and the user text.

Each turn is tagged [TARGET] or [context]. Extract preferences ONLY from [TARGET] turns;
[context] turns are read-only background for boundary turns (only present when the session
was chunked). If every turn is [TARGET] (un-chunked session), just use them all.

Go through the [TARGET] human turns. For each turn that reveals a durable preference or
working-style habit, record it in one line, with:
  - scope: "global" (applies across any project: communication/working style, language,
    general conventions) | "project" (specific to this project's tech/conventions)
  - ts: that turn's timestamp
  - model: that turn's model
Skip turns that are purely a one-off task instruction or a neutral question with no durable
preference behind them.

Write JSONL to <OUTPUT_FILE> (mkdir -p its dir first), one object per preference:
{"turn":i,"preference":"...","scope":"global|project","ts":"...","model":"...","user":"<first 50 chars of user text>"}

Return ONLY: session timespan + models used, N human turns, # preferences, and the list of
scope=global preferences. Concise.
```

### CLASSIFICATION prompt (one subagent, after all extraction)
```
Classify already-extracted user preferences. Do NOT re-read any session or re-extract —
only read the existing files and add a type label to each line.

Read every file in <EXTRACT_DIR>/*.jsonl (each line: {turn, preference, scope, ts, model, user}).
For each preference add a field "type":
  - "conduct"  — a norm about the ASSISTANT'S BEHAVIOR in the interaction: be concise,
    answer directly, verify before claiming, don't over-engineer, have a view, stay
    consistent, don't ramble.
  - "workstyle" — a neutral tooling / workflow / convention / language preference: reply
    in a given language, use project venv, brew/mise, git default branch main, fix bugs via
    TDD, plan-before-execute, ADR per decision, etc.
If genuinely both, pick the DOMINANT one. Judge by the wording of the preference itself.

Write <TYPED_DIR>/<same-filename>.jsonl (mkdir -p first) = same objects + "type".

Return ONLY: the split {global×conduct, global×workstyle, project×conduct, project×workstyle},
and the global preferences grouped by type (group similar wordings; note how many sessions
each spans).
```

## Principles (hard-won — do not skip)

- **Extraction prompt is purely positive:** "extract the user's durable preferences and working-style habits" — nothing else, no other lens.
- **Scope separation is load-bearing:** only `global` enters the portable profile; `project` rules (this-repo tech facts) stay as project context, never pollute the global profile.
- **Recurrence = priority.** A rule spanning many sessions is high-value even if calmly stated. The bounded profile keeps the most-recurring.
- **Collect timeline + model** (this script does): first/last-seen enables recency/decay and "emerging vs long-standing"; model-in-effect lets you correlate preferences/behavior with the model used.
- **Rule altitude:** too specific = not transferable ("python venv" → "don't pollute global env, prefer project isolation"); too abstract = not executable ("don't hide state" → "put state in visible, agreed locations, not ~/.local/share").

## Helper
`scripts/extract_session.py <session.jsonl>` — deterministic: emits session meta (timespan, models, branch) + human turns (line, ts, model, prev_assistant, text). Flags: `--json`, `--start/--limit` (turn range), `--context W` (surrounding read-only turns). Subagents call this; they only do the judgment.

