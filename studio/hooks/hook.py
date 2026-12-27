#!/usr/bin/env python3
"""Claude Code hooks for the studio. Standard library only.

SubagentStop  writes the run into the film's journal: who, how long, how many tokens and tool calls, and the report.
PreToolUse    refuses hand edits of approvals and journal, any change to the client's clips, and gate decisions by the crew.
It must never get in the way of anything that is not a film: whatever it does not understand, it lets pass.
"""
import json, re, sys, time
from datetime import datetime
from pathlib import Path


def project_of(path):
    """The film a path belongs to: the nearest folder that holds clips.tsv."""
    p = Path(path)
    return next((d for d in (p, *p.parents) if (d / "clips.tsv").is_file()), None)


def named_in(text, cwd):
    """The first film whose folder, or a file in it, is named in a text."""
    for word in re.findall(r"[^\s`'\"<>()]+", text):
        if "/" in word or word.startswith(("~", ".")):
            try:
                found = project_of((Path(cwd) / Path(word.rstrip(".,:;")).expanduser()).resolve())
            except (OSError, RuntimeError, ValueError):
                continue
            if found:
                return found
    return project_of(cwd)


def said(message):
    c = (message or {}).get("content")
    return c if isinstance(c, str) else " ".join(b.get("text", "") for b in c or [] if isinstance(b, dict) and b.get("type") == "text")


def measure(lines, since):
    """Time and use of the part of a transcript after `since` (an agent can be sent back to work)."""
    usage, tools, stamps, brief = {}, set(), [], ""
    for line in lines:
        try:
            e = json.loads(line)
        except ValueError:
            continue
        m, at = e.get("message") or {}, e.get("timestamp") or ""
        if e.get("type") == "user" and not brief:
            brief = said(m)
        if not at or at <= since:
            continue
        stamps.append(at)
        if e.get("type") == "assistant":
            usage[m.get("id")] = m.get("usage") or {}
            tools |= {b.get("id") for b in m.get("content") or [] if isinstance(b, dict) and b.get("type") == "tool_use"}
    when = [datetime.fromisoformat(s.replace("Z", "+00:00")) for s in (min(stamps), max(stamps))] if stamps else None
    data = {"seconds": round((when[1] - when[0]).total_seconds()) if when else 0, "tool_calls": len(tools),
            "tokens_read": sum(u.get("input_tokens", 0) + u.get("cache_creation_input_tokens", 0) for u in usage.values()),
            "tokens_written": sum(u.get("output_tokens", 0) for u in usage.values())}
    return brief, data, max(stamps, default=since)


def log_run(h):
    path = Path(h.get("agent_transcript_path") or "")
    if not path.is_file():
        return
    lines = path.read_text(errors="replace").splitlines()
    brief, _, _ = measure(lines, "")
    root = named_in(brief, h.get("cwd") or ".")
    if not root:
        return
    agent = str(h.get("agent_id"))
    book = root / "journal" / "runs.json"
    book.parent.mkdir(exist_ok=True)
    runs = json.loads(book.read_text()) if book.is_file() else {}
    before = runs.get(agent, {"rounds": 0, "until": ""})
    _, data, until = measure(lines, before["until"])
    if not data["tool_calls"] and not data["tokens_written"]:
        return
    who, n = str(h.get("agent_type") or "agent").split(":")[-1], before["rounds"] + 1
    report = str(h.get("last_assistant_message") or "").strip()
    kept = []
    for name, text in (("brief", brief if n == 1 else ""), ("report", report)):
        if text:
            f = book.parent / f"{time.strftime('%m%d-%H%M%S', time.gmtime())}-{who}-{agent[:8]}-{n}-{name}.md"
            f.write_text(text + "\n")
            kept.append(str(f.relative_to(root)))
    first = next((x.strip(" #*") for x in report.splitlines() if x.strip(" #*")), "finished without a report")
    event = {"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "kind": "done", "who": who,
             "text": (first[:240] + (f" (round {n})" if n > 1 else "")), "data": data, "files": kept}
    with (root / "journal.jsonl").open("a") as f:
        f.write(json.dumps(event, ensure_ascii=False) + "\n")
    runs[agent] = {"rounds": n, "until": until, "who": who}
    book.write_text(json.dumps(runs, indent=1))


def refusal(h):
    tool, args = h.get("tool_name"), h.get("tool_input") or {}
    if tool in ("Write", "Edit"):
        target = Path(h.get("cwd") or ".") / str(args.get("file_path") or "")
        root = project_of(target.parent)
        if not root:
            return None
        inside = target.relative_to(root).parts
        if inside == ("state.json",):
            return "Approvals are written only by `studio.py gate`."
        if inside == ("journal.jsonl",):
            return "The journal is written only by `studio.py note`, so that nothing in it can be changed later."
        if inside[:1] == ("clips",):
            return "The client's clips are never changed. Work on copies in edit/."
    if tool == "Bash" and h.get("agent_type") and str(h["agent_type"]).split(":")[-1] != "client":
        if re.search(r"studio\.py[\"']?\s+gate\s", str(args.get("command") or "")):
            return "Only the client, or the client's stand-in, decides at a gate. Report to the producer instead."
    return None


def main():
    h = json.load(sys.stdin)
    if h.get("hook_event_name") == "SubagentStop":
        log_run(h)
    elif h.get("hook_event_name") == "PreToolUse":
        why = refusal(h)
        if why:
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                                     "permissionDecisionReason": why}}))


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # a broken hook must not stop the work
        print(f"studio hook: {e}", file=sys.stderr)
