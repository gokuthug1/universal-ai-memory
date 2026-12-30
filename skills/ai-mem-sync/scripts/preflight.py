#!/usr/bin/env python3
"""AI-mem preflight: fast Scanner Rust scan + full check_vault rule set.

Used by the Git hooks and the ai-mem-sync skill. The rule set lives in
check_vault.py; Scanner is the fast first pass that cross-checks the Markdown
note count and the broken-link count, and prints its link count. Exit 1 on any
error, on a Scanner note-count or broken-link mismatch, or (with --strict) on
any warning.
"""

from __future__ import annotations

import os

import argparse
import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_VAULT = os.environ.get("AI_MEM_VAULT") or str(Path.home() / "AI-mem")
DEFAULT_SCANNER = ""


def load_check_vault():
    spec = importlib.util.spec_from_file_location("ai_mem_check_vault", HERE / "check_vault.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_scanner(exe: Path, vault: Path) -> dict | None:
    """Run `scanner scan` on a temp file; return its parsed JSON or None."""
    try:
        with tempfile.TemporaryDirectory(prefix="ai_mem_vl_") as tmp:
            out = Path(tmp) / "scan.json"
            res = subprocess.run(
                [str(exe), "scan", str(vault), "--threads", "4", "--out", str(out)],
                capture_output=True, text=True, timeout=120,
            )
            if res.returncode != 0 or not out.is_file():
                return None
            return json.loads(out.read_text(encoding="utf-8", errors="replace"))
    except (OSError, subprocess.SubprocessError, ValueError):
        return None


def compare_scanner(report: dict, data: dict) -> list[str]:
    """Return mismatch messages between a check_vault report and Scanner JSON."""
    stats = data.get("stats", {}) or {}
    mismatches: list[str] = []
    vl_broken = len(data.get("broken", []) or [])
    cv_broken = len(report["broken_links"])
    if vl_broken != cv_broken:
        mismatches.append(f"broken links: Scanner={vl_broken} check_vault={cv_broken}")
    vl_notes = stats.get("files")
    if vl_notes is not None and vl_notes != report["md_files"]:
        mismatches.append(f"Markdown notes: Scanner={vl_notes} check_vault={report['md_files']}")
    return mismatches


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the AI-mem fast Scanner scan and the full vault rule check.")
    parser.add_argument("vault", nargs="?", default=DEFAULT_VAULT, help="Path to AI-mem vault root")
    parser.add_argument("--strict", action="store_true", help="Treat warnings as failures")
    parser.add_argument("--no-scanner", action="store_true", help="Skip the Scanner fast pass")
    parser.add_argument("--check-push", action="store_true", help="Read git pre-push ref lines from stdin and verify pushed commits update Experiences/Agent Ledger.md")
    parser.add_argument("--scanner", default=DEFAULT_SCANNER, help="Path to the Scanner Rust executable")
    args = parser.parse_args()

    vault = Path(args.vault)
    if not vault.is_dir():
        print(f"ERROR: Vault directory not found: {vault}", file=sys.stderr)
        return 2

    cv = load_check_vault()
    report = cv.evaluate_vault(vault)
    if args.check_push:
        updates: list[tuple[str, str, str, str]] = []
        for raw_line in sys.stdin:
            parts = raw_line.lstrip("\ufeff").strip().split()
            if len(parts) == 4:
                updates.append((parts[0], parts[1], parts[2], parts[3]))
        if updates:
            report["warnings"].extend(cv.check_push_ledger(vault, updates))
    print(cv.format_report(report))

    failed = report["has_errors"]
    if args.strict and report["warnings"]:
        failed = True

    exe = Path(args.scanner) if args.scanner else None
    if args.no_scanner:
        print("- Scanner fast scan: skipped (--no-scanner)")
    elif exe is None or not exe.is_file():
        print(f"- Scanner fast scan: skipped (no optional scanner configured)")
    else:
        data = run_scanner(exe, vault)
        if data is None:
            print("- Scanner fast scan: FAILED to run (rule check above still applies)")
            failed = True
        else:
            stats = data.get("stats", {}) or {}
            vl_broken = len(data.get("broken", []) or [])
            vl_notes = stats.get("files")
            vl_links = stats.get("links")
            print(f"- Scanner fast scan (Rust): notes={vl_notes}, links={vl_links}, broken={vl_broken}")
            mismatches = compare_scanner(report, data)
            for msg in mismatches:
                print(f"  [MISMATCH] {msg}; investigate before publishing")
            if mismatches:
                failed = True

    print("- Preflight result: " + ("FAIL" if failed else "PASS"))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
