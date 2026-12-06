#!/usr/bin/env python3
"""Event-driven Owner Lens tally: no raw chat quotes; regex-checked for common PII/secrets.

Initialize ~/.owner-lens/owner-lens.md with your lens, then record coded observations
with opaque session IDs. Use status to see candidates and propose to preview a diff.
Applying it is a separate action. Both stages need two distinct qualifying sessions
unless explicitly forced; neither force option bypasses the SHA or 40-line guard.
"""
import argparse
import datetime
import difflib
import hashlib
import json
import os
import pathlib
import re
import sys
import tempfile

MAX_CANON_LINES = 40
MIN_DISTINCT_SESSIONS = 2

ALLOWED_DOMAINS = frozenset({
    "ops", "finance", "docs", "ui", "arch", "orchestration", "privacy", "comms", "release"
})
ALLOWED_MISS_CODES = frozenset({
    "authority_boundary",
    "unverified_primary_data",
    "stale_premise",
    "copied_example_blindly",
    "scope_creep_preserved_path",
    "second_source_of_truth",
    "ui_feel_or_hitbox",
    "missing_next_action",
    "hidden_verification_gap",
    "manual_ritual_bloat",
    "unchecked_recipient_link",
    "internal_noise_leaked",
    "release_lifecycle_gap",
    "false_positive_rule",
})
ALLOWED_ACTIONS = frozenset({"correction", "pivot", "false_positive", "no_effect"})
PROMOTION_ACTIONS = frozenset({"correction", "pivot"})

SESSION_RE = re.compile(r"^[A-Za-z0-9_.:-]{4,80}$")
PII_PATTERNS = [
    re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
    re.compile(r"(?:/(?:Users|home)/[^/\s]+|[A-Za-z]:\\Users\\[^\\\s]+)"),
    re.compile(r"\+?\d[\d\s\-()]{8,}\d"),
    re.compile(r"(?i)(sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9]{16,}|password\s*[:=])"),
]


def canon_path() -> pathlib.Path:
    return pathlib.Path(os.environ.get("OWNER_LENS_CANON", os.path.expanduser("~/.owner-lens/owner-lens.md")))


def state_dir() -> pathlib.Path:
    return pathlib.Path(os.environ.get("OWNER_LENS_STATE_DIR", os.path.expanduser("~/.owner-lens/state")))


def sha256_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_clean_text(text: str) -> None:
    if "\x00" in text:
        raise ValueError("NUL byte rejected")
    for pat in PII_PATTERNS:
        if pat.search(text):
            raise ValueError("Rejected potential PII/secret")


def load_events(path: pathlib.Path) -> list[dict]:
    if not path.exists():
        return []
    out = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        raw = raw.strip()
        if not raw:
            continue
        ev = json.loads(raw)
        if not (
            isinstance(ev, dict)
            and all(isinstance(ev.get(k), str) for k in ("date", "domain", "miss_code", "action", "session_id"))
            and ev["domain"] in ALLOWED_DOMAINS
            and ev["miss_code"] in ALLOWED_MISS_CODES
            and ev["action"] in ALLOWED_ACTIONS
            and SESSION_RE.fullmatch(ev["session_id"])
        ):
            raise ValueError("invalid event record")
        out.append(ev)
    return out


def load_resolved(path: pathlib.Path) -> dict[str, str]:
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not all(k in ALLOWED_MISS_CODES and isinstance(v, str) for k, v in data.items()):
        raise ValueError("invalid resolution record")
    return data


def _qualifying_sessions(events, resolved, actions):
    by_code: dict[str, set[str]] = {}
    for ev in events:
        if ev.get("action") not in actions:
            continue
        code = ev["miss_code"]
        since = resolved.get(code, "")
        if since and ev.get("date", "") <= since:
            continue
        by_code.setdefault(code, set()).add(ev["session_id"])
    return {
        code: sorted(sessions)
        for code, sessions in by_code.items()
        if len(sessions) >= MIN_DISTINCT_SESSIONS
    }


def compute_candidates(events: list[dict], resolved: dict[str, str]) -> dict[str, list[str]]:
    return _qualifying_sessions(events, resolved, PROMOTION_ACTIONS)


def compute_prune_candidates(events: list[dict], resolved: dict[str, str]) -> dict[str, list[str]]:
    return _qualifying_sessions(events, resolved, {"false_positive"})


def cmd_record(args: argparse.Namespace) -> int:
    if args.domain not in ALLOWED_DOMAINS:
        print(f"ERROR: invalid domain '{args.domain}'", file=sys.stderr)
        return 2
    if args.miss not in ALLOWED_MISS_CODES:
        print(f"ERROR: invalid miss_code '{args.miss}'", file=sys.stderr)
        return 2
    if args.action not in ALLOWED_ACTIONS:
        print(f"ERROR: invalid action '{args.action}'", file=sys.stderr)
        return 2
    if not SESSION_RE.fullmatch(args.session):
        print("ERROR: invalid opaque session_id", file=sys.stderr)
        return 2

    check_clean_text(args.session)

    sdir = state_dir()
    sdir.mkdir(parents=True, exist_ok=True)
    ev_path = sdir / "events.jsonl"
    res_path = sdir / "resolved.json"

    events = load_events(ev_path)
    # Deduplicate (session_id, miss_code, action) so copies/compactions count as 1 observation.
    already = any(
        e["session_id"] == args.session and e["miss_code"] == args.miss and e["action"] == args.action
        for e in events
    )
    if not already:
        entry = {
            "date": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="microseconds"),
            "session_id": args.session,
            "domain": args.domain,
            "miss_code": args.miss,
            "action": args.action,
        }
        with ev_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, separators=(",", ":")) + "\n")
        events.append(entry)

    resolved = load_resolved(res_path)
    candidates = compute_candidates(events, resolved)
    prune_candidates = compute_prune_candidates(events, resolved)
    if args.action in PROMOTION_ACTIONS and args.miss in candidates:
        print(json.dumps({
            "status": "CANDIDATE_READY",
            "miss_code": args.miss,
            "distinct_sessions": candidates[args.miss],
            "count": len(candidates[args.miss]),
            "canon_sha256": sha256_file(canon_path()) if canon_path().exists() else "",
        }, ensure_ascii=False))
    elif args.action == "false_positive" and args.miss in prune_candidates:
        print(json.dumps({
            "status": "PRUNE_CANDIDATE_READY",
            "miss_code": args.miss,
            "distinct_sessions": prune_candidates[args.miss],
            "count": len(prune_candidates[args.miss]),
            "canon_sha256": sha256_file(canon_path()) if canon_path().exists() else "",
        }, ensure_ascii=False))
    else:
        print(json.dumps({"status": "SILENT", "deduped": already}, ensure_ascii=False))
    return 0


def cmd_status(_args: argparse.Namespace) -> int:
    cpath = canon_path()
    sdir = state_dir()
    lines = cpath.read_text(encoding="utf-8").splitlines() if cpath.exists() else []
    events = load_events(sdir / "events.jsonl")
    resolved = load_resolved(sdir / "resolved.json")
    candidates = compute_candidates(events, resolved)
    prune_candidates = compute_prune_candidates(events, resolved)
    pending = (sdir / "pending.json").exists()
    print(json.dumps({
        "canon_path": str(cpath),
        "canon_lines": len(lines),
        "max_lines": MAX_CANON_LINES,
        "canon_sha256": sha256_file(cpath) if cpath.exists() else "",
        "events_count": len(events),
        "candidates": candidates,
        "prune_candidates": prune_candidates,
        "has_pending_proposal": pending,
    }, ensure_ascii=False, indent=2))
    return 0


def cmd_propose(args: argparse.Namespace) -> int:
    cpath = canon_path()
    if not cpath.exists():
        print("ERROR: canonical owner-lens.md missing", file=sys.stderr)
        return 1
    if args.miss not in ALLOWED_MISS_CODES:
        print(f"ERROR: invalid miss_code '{args.miss}'", file=sys.stderr)
        return 2
    sdir = state_dir()
    events = load_events(sdir / "events.jsonl")
    resolved = load_resolved(sdir / "resolved.json")
    candidates = compute_candidates(events, resolved)
    prune_candidates = compute_prune_candidates(events, resolved)
    operation = "replace" if args.replace_line else "append"
    if operation == "append":
        eligible = args.miss in candidates
    else:
        eligible = (args.miss in candidates) or (args.miss in prune_candidates)
    if not eligible and not getattr(args, "force", False):
        print(
            f"ERROR: miss_code '{args.miss}' has not reached {MIN_DISTINCT_SESSIONS} distinct qualifying sessions "
            f"for {operation} (use --force to override explicitly)",
            file=sys.stderr,
        )
        return 2
    base_sha = sha256_file(cpath)
    if args.base_sha and args.base_sha != base_sha:
        print(f"ERROR: base SHA mismatch (expected {args.base_sha}, actual {base_sha})", file=sys.stderr)
        return 1
    new_line = args.new_line.strip()
    if not new_line.startswith("- ") or len(new_line.splitlines()) != 1 or len(new_line) > 260:
        print("ERROR: new-line must be a single '- ...' bullet <= 260 chars", file=sys.stderr)
        return 2
    try:
        check_clean_text(new_line)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    old_lines = cpath.read_text(encoding="utf-8").splitlines()
    new_lines = list(old_lines)
    if args.replace_line:
        if args.replace_line not in new_lines:
            print("ERROR: replace-line not found in canonical file", file=sys.stderr)
            return 1
        idx = new_lines.index(args.replace_line)
        new_lines[idx] = new_line
    else:
        new_lines.append(new_line)

    if len(new_lines) > MAX_CANON_LINES:
        print(f"ERROR: resulting file has {len(new_lines)} lines (limit {MAX_CANON_LINES}); use --replace-line", file=sys.stderr)
        return 2

    diff_text = "".join(difflib.unified_diff(
        [l + "\n" for l in old_lines],
        [l + "\n" for l in new_lines],
        fromfile="owner-lens.md (current)",
        tofile="owner-lens.md (proposed)",
    ))
    sdir.mkdir(parents=True, exist_ok=True)
    (sdir / "pending.diff").write_text(diff_text, encoding="utf-8")
    (sdir / "pending.json").write_text(json.dumps({
        "base_sha256": base_sha,
        "miss_code": args.miss,
        "operation": operation,
        "new_content": "\n".join(new_lines) + "\n",
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(diff_text, end="")
    return 0


def cmd_apply(args: argparse.Namespace) -> int:
    cpath = canon_path()
    sdir = state_dir()
    pjson = sdir / "pending.json"
    if not pjson.exists():
        print("ERROR: no pending proposal", file=sys.stderr)
        return 1
    proposal = json.loads(pjson.read_text(encoding="utf-8"))
    if not isinstance(proposal, dict) or not all(isinstance(proposal.get(k), str)
                                                 for k in ("miss_code", "base_sha256", "new_content")):
        raise ValueError("invalid pending proposal")
    miss_code = proposal["miss_code"]
    if miss_code not in ALLOWED_MISS_CODES:
        raise ValueError("invalid pending miss_code")
    operation = proposal.get("operation", "append")
    if operation not in {"append", "replace"}:
        raise ValueError("invalid pending operation")
    events = load_events(sdir / "events.jsonl")
    resolved = load_resolved(sdir / "resolved.json")
    candidates = compute_candidates(events, resolved)
    prune_candidates = compute_prune_candidates(events, resolved)
    if operation == "append":
        eligible = miss_code in candidates
    else:
        eligible = (miss_code in candidates) or (miss_code in prune_candidates)
    if not eligible and not getattr(args, "force", False):
        print(
            f"ERROR: miss_code '{miss_code}' does not meet the {MIN_DISTINCT_SESSIONS}-session gate "
            f"for {operation} (use apply --force to override explicitly)",
            file=sys.stderr,
        )
        return 2
    current_sha = sha256_file(cpath)
    if current_sha != proposal["base_sha256"] or (args.base_sha and args.base_sha != current_sha):
        print("ERROR: base SHA mismatch; regenerate proposal", file=sys.stderr)
        return 1
    content = proposal["new_content"]
    lines = content.splitlines()
    if len(lines) > MAX_CANON_LINES:
        print(f"ERROR: exceeds {MAX_CANON_LINES} lines", file=sys.stderr)
        return 2
    try:
        check_clean_text(content)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    with tempfile.NamedTemporaryFile(dir=cpath.parent, mode="w", encoding="utf-8", delete=False) as stream:
        tmp = pathlib.Path(stream.name)
        try:
            stream.write(content)
            stream.close()
            tmp.replace(cpath)
        finally:
            tmp.unlink(missing_ok=True)

    res_path = sdir / "resolved.json"
    resolved = load_resolved(res_path)
    resolved[proposal["miss_code"]] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="microseconds")
    res_path.write_text(json.dumps(resolved, ensure_ascii=False, indent=2), encoding="utf-8")

    pjson.unlink(missing_ok=True)
    (sdir / "pending.diff").unlink(missing_ok=True)
    print(json.dumps({"status": "APPLIED", "new_sha256": sha256_file(cpath), "lines": len(lines)}))
    return 0


def cmd_reject(_args: argparse.Namespace) -> int:
    sdir = state_dir()
    (sdir / "pending.json").unlink(missing_ok=True)
    (sdir / "pending.diff").unlink(missing_ok=True)
    cpath = canon_path()
    print(json.dumps({"status": "REJECTED", "canon_sha256": sha256_file(cpath) if cpath.exists() else ""}))
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description="Owner Lens tally & safe diff applier")
    sub = p.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("record")
    r.add_argument("--session", required=True)
    r.add_argument("--domain", required=True)
    r.add_argument("--miss", required=True)
    r.add_argument("--action", default="correction")
    r.set_defaults(func=cmd_record)

    s = sub.add_parser("status")
    s.set_defaults(func=cmd_status)

    pr = sub.add_parser("propose")
    pr.add_argument("--miss", required=True)
    pr.add_argument("--new-line", required=True)
    pr.add_argument("--replace-line", default=None)
    pr.add_argument("--base-sha", default=None)
    pr.add_argument("--force", action="store_true")
    pr.set_defaults(func=cmd_propose)

    ap = sub.add_parser("apply")
    ap.add_argument("--base-sha", default=None)
    ap.add_argument("--force", action="store_true")
    ap.set_defaults(func=cmd_apply)

    rj = sub.add_parser("reject")
    rj.set_defaults(func=cmd_reject)

    args = p.parse_args()
    try:
        return args.func(args)
    except (OSError, ValueError) as exc:
        p.exit(2, f"ERROR: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
