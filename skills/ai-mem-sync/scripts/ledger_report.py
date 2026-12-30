#!/usr/bin/env python3
"""Summarize Experiences/Agent Ledger.md into a per-agent/model scorecard.

Usage:
  python ledger_report.py ["~/AI-mem" | path\\to\\Agent Ledger.md] [--json]

Uses the ledger format rules from check_vault.py so there is one source of truth.
Self-scores are the agent's own 1-5 rating; read them together with the Outcome,
Errors, and Limits columns.
"""

from __future__ import annotations

import os

import argparse
import importlib.util
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_LEDGER = str(Path(os.environ.get("AI_MEM_VAULT") or (Path.home() / "AI-mem")) / "Experiences" / "Agent Ledger.md")


def load_check_vault():
    spec = importlib.util.spec_from_file_location("ai_mem_check_vault", HERE / "check_vault.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def clean_cell(text: str, width: int = 70) -> str:
    text = re.sub(r"\s+", " ", text.replace("|", "/")).strip()
    return text if len(text) <= width else text[: width - 1].rstrip() + "…"


def parse_entries(content: str) -> list[dict]:
    cv = load_check_vault()
    lines = content.splitlines()
    starts: list[tuple[int, str, str]] = []
    for idx, line in enumerate(lines):
        match = cv.LEDGER_LINE_RE.match(line)
        if match:
            starts.append((idx, match.group(1), match.group(2)))
    entries: list[dict] = []
    for pos, (idx, date_str, title) in enumerate(starts):
        end = starts[pos + 1][0] if pos + 1 < len(starts) else len(lines)
        block = "\n".join(lines[idx + 1:end])

        def field(name: str) -> str:
            m = re.search(r"^\s*-\s*" + re.escape(name) + r"(.*)$", block, re.MULTILINE)
            return m.group(1).strip() if m else ""

        identity = field("Identity:")
        attrs: dict[str, str] = {}
        for part in identity.split(";"):
            if "=" in part:
                k, v = part.split("=", 1)
                attrs[k.strip().lower()] = v.strip()
        outcome_text = field("Outcome:")
        status_match = re.match(r"^(success|partial|failed)\b", outcome_text, re.IGNORECASE)
        status = status_match.group(1).lower() if status_match else "unknown"
        score_match = re.search(r"(\d)\s*/\s*5", field("Self-assessment:"))
        score = int(score_match.group(1)) if score_match else None
        errors_text = field("Errors or risks I hit:")
        limits_text = field("What I could not verify:")
        errors_reported = bool(errors_text) and not re.match(r"^none\b", errors_text, re.IGNORECASE)
        limits_reported = bool(limits_text) and not re.match(r"^none\b", limits_text, re.IGNORECASE)
        heading = title.strip()
        task = heading.split(" — ", 1)[1] if " — " in heading else heading
        entries.append({
            "date": date_str,
            "heading": heading,
            "task": task,
            "agent": attrs.get("name", title.split("—")[0].strip()),
            "maker": attrs.get("maker", "unknown"),
            "model": attrs.get("model", "unknown"),
            "app": attrs.get("app/harness", "unknown"),
            "status": status,
            "score": score,
            "errors_reported": errors_reported,
            "limits_reported": limits_reported,
            "files_changed": field("Files changed:"),
            "outcome": outcome_text,
            "errors": errors_text,
            "limits": limits_text,
            "reasoning": field("Reasoning summary:"),
        })
    return entries


def group_entries(entries: list[dict]) -> list[dict]:
    groups: dict[tuple[str, str, str, str], dict] = {}
    for e in entries:
        key = (e["agent"], e["model"], e["maker"], e["app"])
        g = groups.setdefault(key, {
            "agent": e["agent"], "model": e["model"], "maker": e["maker"], "app": e["app"],
            "entries": 0, "success": 0, "partial": 0, "failed": 0, "unknown_outcome": 0,
            "errors_reported": 0, "limits_reported": 0, "scores": [], "latest": e["date"],
        })
        g["entries"] += 1
        if e["status"] in ("success", "partial", "failed"):
            g[e["status"]] += 1
        else:
            g["unknown_outcome"] += 1
        g["errors_reported"] += int(e["errors_reported"])
        g["limits_reported"] += int(e["limits_reported"])
        if e["score"] is not None:
            g["scores"].append(e["score"])
        g["latest"] = max(g["latest"], e["date"])
    result = []
    for g in groups.values():
        scores = g.pop("scores")
        g["avg_score"] = round(sum(scores) / len(scores), 2) if scores else None
        result.append(g)
    result.sort(key=lambda g: (-g["entries"], g["agent"].lower(), g["model"].lower()))
    return result


def render_markdown(entries: list[dict], groups: list[dict], ledger: Path) -> str:
    latest = max((e["date"] for e in entries), default="none")
    out: list[str] = []
    out.append("# Agent Ledger Scorecard")
    out.append("")
    out.append(f"- Ledger: `{ledger}`")
    out.append(f"- Entries: {len(entries)}; latest entry: {latest}")
    out.append("")
    out.append("## By agent and model")
    out.append("")
    out.append("| Agent | Model | Maker | App / harness | Entries | Success | Partial | Failed | Errors reported | Avg self-score | Latest |")
    out.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for g in groups:
        avg = f"{g['avg_score']}/5" if g["avg_score"] is not None else "—"
        out.append(
            f"| {clean_cell(g['agent'], 30)} | {clean_cell(g['model'], 46)} | {clean_cell(g['maker'], 20)} | "
            f"{clean_cell(g['app'], 80)} | {g['entries']} | {g['success']} | {g['partial']} | {g['failed']} | "
            f"{g['errors_reported']} | {avg} | {g['latest']} |"
        )
    out.append("")
    out.append("## Entries")
    out.append("")
    out.append("| Date | Agent | Model | Task | Outcome | Self-score | Errors | Limits |")
    out.append("|---|---|---|---|---|---|---|---|")
    for e in entries:
        outcome_body = e["outcome"]
        if re.match(r"^(success|partial|failed)\b", outcome_body, re.IGNORECASE):
            outcome_cell = clean_cell(outcome_body, 60)
        else:
            outcome_cell = clean_cell(e["status"] + ("" if not outcome_body else f" — {outcome_body}"), 60)
        out.append(
            f"| {e['date']} | {clean_cell(e['agent'], 24)} | {clean_cell(e['model'], 38)} | {clean_cell(e['task'], 44)} | "
            f"{outcome_cell} | {str(e['score']) + '/5' if e['score'] is not None else '—'} | "
            f"{'yes' if e['errors_reported'] else 'no'} | {'yes' if e['limits_reported'] else 'no'} |"
        )
    out.append("")
    out.append("## How to read it")
    out.append("")
    out.append("- `Errors reported` means the agent wrote about a mistake or risk it hit, not that the task failed.")
    out.append("- `Model: unknown` means the app did not tell the agent its model name; compare those rows by App / harness.")
    out.append("- Self-scores are the agent's own 1–5 rating. Compare them with the Outcome text, Errors, and Limits columns.")
    out.append("- Only entries with verified outcomes should count as evidence of capability.")
    return "\n".join(out)


def resolve_ledger(value: str) -> Path:
    path = Path(value)
    if path.is_dir():
        return path / "Experiences" / "Agent Ledger.md"
    return path


def main() -> int:
    parser = argparse.ArgumentParser(description="Summarize Agent Ledger.md into an agent/model scorecard.")
    parser.add_argument("path", nargs="?", default=DEFAULT_LEDGER, help="Vault folder or path to Agent Ledger.md")
    parser.add_argument("--json", action="store_true", help="Print JSON instead of Markdown")
    args = parser.parse_args()
    ledger = resolve_ledger(args.path)
    if not ledger.is_file():
        print(f"ERROR: ledger not found: {ledger}", file=sys.stderr)
        return 2
    entries = parse_entries(ledger.read_text(encoding="utf-8", errors="replace"))
    groups = group_entries(entries)
    if args.json:
        print(json.dumps({"ledger": str(ledger), "entries": entries, "groups": groups}, indent=2, ensure_ascii=False))
    else:
        print(render_markdown(entries, groups, ledger))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
