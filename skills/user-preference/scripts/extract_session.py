#!/usr/bin/env python3
"""Deterministic extractor for one Claude Code session transcript.

Emits the human turns (each with the preceding assistant message, its timestamp,
and the model in effect) plus a session-level metadata header (timespan,
duration, models used, git branch, cwd). The LLM/subagent then does ONLY the
judgment part (preference extraction + classification) on this output.

Usage:
    python extract_session.py <session.jsonl>                    # human-readable for a subagent
    python extract_session.py <session.jsonl> --json             # JSON {meta, turns}
    python extract_session.py <session.jsonl> --start 100 --limit 100 --context 5
        # turns [100,200) are marked [TARGET], plus 5 surrounding turns on each side
        # marked [context] (read-only, for boundary context). Chunk TARGET ranges are
        # disjoint, so overlapping surrounding turns cause no duplicate extractions.

meta.n_human_turns is ALWAYS the full count (so the orchestrator can decide whether
to chunk); --start/--limit slice the TARGET turns; --context W adds W read-only
surrounding turns on each side. Turn indices are absolute. Every emitted turn is
tagged role=TARGET or role=context.
"""
import json, os, sys


def scrub(s):
    return s.encode("utf-8", "replace").decode("utf-8") if isinstance(s, str) else s


SKIP = ("<", "Caveat:", "This session is being continued", "[Request interrupted")


def parse(path):
    turns, last_assistant, last_model = [], "", None
    first_ts = last_ts = None
    model_counts = {}
    git_branch = cwd = version = None
    with open(path, encoding="utf-8") as f:
        for ln, raw in enumerate(f, 1):
            raw = raw.strip()
            if not raw:
                continue
            try:
                e = json.loads(raw)
            except json.JSONDecodeError:
                continue
            ts = e.get("timestamp")
            if ts:
                first_ts = first_ts or ts
                last_ts = ts
            git_branch = e.get("gitBranch") or git_branch
            cwd = e.get("cwd") or cwd
            version = e.get("version") or version
            typ = e.get("type")
            c = (e.get("message") or {}).get("content")
            if typ == "assistant":
                m = (e.get("message") or {}).get("model")
                if m:
                    last_model = m
                    model_counts[m] = model_counts.get(m, 0) + 1
                if isinstance(c, list):
                    t = " ".join(b.get("text", "") for b in c
                                 if isinstance(b, dict) and b.get("type") == "text").strip()
                else:
                    t = c.strip() if isinstance(c, str) else ""
                if t:
                    last_assistant = t
            elif typ == "user" and isinstance(c, str):
                s = c.strip()
                if s and not s.startswith(SKIP):
                    turns.append({"line": ln, "ts": ts, "model": last_model,
                                  "prev_assistant": scrub(last_assistant), "text": scrub(s)})
    meta = {"path": path, "first_ts": first_ts, "last_ts": last_ts,
            "n_human_turns": len(turns), "models": model_counts,
            "git_branch": git_branch, "cwd": cwd, "version": version}
    return meta, turns


def main():
    if len(sys.argv) < 2:
        print(__doc__); sys.exit(1)
    path = sys.argv[1]

    def _arg(name, default=None):
        return int(sys.argv[sys.argv.index(name) + 1]) if name in sys.argv else default

    start = _arg("--start", 0)
    limit = _arg("--limit", None)
    ctx_w = _arg("--context", 0)
    meta, turns = parse(path)
    n = len(turns)
    t_end = (start + limit) if limit is not None else n          # TARGET = [start, t_end)
    e_start = max(0, start - ctx_w)                              # also emit surrounding turns
    e_end = min(n, t_end + ctx_w)

    def role(j):
        return "TARGET" if start <= j < t_end else "context"

    if "--json" in sys.argv:
        print(json.dumps({"meta": meta, "target": [start, t_end], "context_w": ctx_w,
                          "turns": [dict(turn=j, role=role(j), **turns[j]) for j in range(e_start, e_end)]},
                         ensure_ascii=False))
        return
    print(f"# SESSION META: {json.dumps(meta, ensure_ascii=False)}")
    print(f"# span {meta['first_ts']} → {meta['last_ts']} | models {meta['models']} | "
          f"branch {meta['git_branch']} | {meta['n_human_turns']} human turns "
          f"| TARGET {start}..{t_end - 1} | ±{ctx_w} surrounding\n")
    print("# Extract preferences ONLY from [TARGET] turns. [context] turns are read-only background.\n")
    for j in range(e_start, e_end):
        t = turns[j]
        print(f"=== turn {j} [{role(j)}] | line {t['line']} | {t['ts']} | model={t['model']} ===")
        pa = t["prev_assistant"] or "(none)"
        print("PREV_ASSISTANT:", pa[:600])
        print("USER:", t["text"])


if __name__ == "__main__":
    main()
