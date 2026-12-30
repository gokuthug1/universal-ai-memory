#!/usr/bin/env python3
"""Read-only health and drift doctor for the entire AI-mem multi-agent setup.

Checks in one command:
  1. Vault integrity + Scanner fast pass (via check_vault.py / preflight.py)
  2. Git status for both ~/AI-mem and C:\\Users\\jb\\.gemini\\config\\skills
  3. Git hook installation & SHA-256 freshness (pre-commit, pre-push)
  4. Real-file ai-memory skill copy parity across all local AI tools (via install_skills.py)
  5. Global & vault instruction file drift (missing, stale phrases, trailing newline)
  6. Agent Ledger summary headline (via ledger_report.py)

Usage:
  python ai_mem_doctor.py [--strict] [--no-scanner] [--json]
Exit 0 if no FAIL items (and no WARN items under --strict); exit 1 otherwise.
"""

from __future__ import annotations

import os

import argparse
import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
HOME = Path.home()
DEFAULT_VAULT = Path(os.environ.get("AI_MEM_VAULT") or str(Path.home() / "AI-mem"))
DEFAULT_SKILLS_REPO = HERE.parent.parent
DEFAULT_SCANNER = Path("")

STALE_RULE_PHRASES = (
    "then append the ledger entry",
    "Fix every error and warning, then append",
    "if you only read memory and answered a question",
)
REQUIRED_RULE_MARKERS = ("AI identity:", "preflight.py", "- Field:")


def load_module(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git_summary(repo: Path) -> dict:
    if not (repo / ".git").exists():
        return {"is_repo": False, "status": "FAIL", "detail": "not a Git repository"}
    try:
        head = subprocess.run(
            ["git", "-C", str(repo), "rev-parse", "--short", "HEAD"],
            capture_output=True, text=True, timeout=10,
        )
        stat = subprocess.run(
            ["git", "-C", str(repo), "status", "-sb"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=10,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return {"is_repo": True, "status": "FAIL", "detail": f"git error: {exc}"}
    if stat.returncode != 0:
        return {"is_repo": True, "status": "FAIL", "detail": stat.stderr.strip() or "git status failed"}
    lines = stat.stdout.splitlines()
    branch_line = lines[0].removeprefix("## ").strip() if lines else "unknown"
    dirty = len(lines) - 1
    sha = head.stdout.strip() if head.returncode == 0 else "no-head"
    status = "WARN" if dirty > 0 else "PASS"
    detail = f"{branch_line} @ {sha}, {dirty} uncommitted change(s)"
    return {"is_repo": True, "status": status, "branch": branch_line, "head": sha, "dirty": dirty, "detail": detail}


def check_hooks(vault: Path, hooks_src_dir: Path | None = None) -> list[dict]:
    src_dir = hooks_src_dir if hooks_src_dir is not None else (HERE / "hooks")
    results: list[dict] = []
    for name in ("pre-commit", "pre-push"):
        canonical = src_dir / name
        installed = vault / ".git" / "hooks" / name
        if not canonical.is_file():
            results.append({"name": f"hook:{name}", "status": "FAIL", "detail": f"missing canonical hook {canonical}"})
        elif not installed.is_file():
            results.append({"name": f"hook:{name}", "status": "FAIL", "detail": f"not installed at {installed} (run install_hooks.py)"})
        elif sha256_file(canonical) != sha256_file(installed):
            results.append({"name": f"hook:{name}", "status": "FAIL", "detail": "out of sync with canonical (run install_hooks.py)"})
        else:
            results.append({"name": f"hook:{name}", "status": "PASS", "detail": "installed and matches canonical"})
    return results


def check_skills(
    skills_repo: Path,
    skill_names: list[str] | None = None,
    targets_by_skill: dict[str, list[tuple[str, Path]]] | None = None,
) -> list[dict]:
    inst = load_module("ai_mem_install_skills", "install_skills.py")
    names = skill_names if skill_names is not None else list(inst.SHARED_SKILLS)
    results: list[dict] = []
    for skill_name in names:
        src = skills_repo / skill_name
        if not (src / "SKILL.md").is_file():
            results.append({"name": f"skill:{skill_name}:canonical", "status": "FAIL", "detail": f"missing {src / 'SKILL.md'}"})
            continue
        src_manifest = inst.tree_manifest(src)
        results.append({"name": f"skill:{skill_name}:canonical", "status": "PASS", "detail": f"{src} ({len(src_manifest)} file(s))"})
        targets = targets_by_skill[skill_name] if (targets_by_skill and skill_name in targets_by_skill) else inst.iter_targets(skill_name)
        for label, dst in targets:
            if not dst.parent.parent.exists():
                results.append({"name": f"skill:{skill_name}:{label}", "status": "WARN", "detail": f"tool root missing ({dst.parent.parent})"})
                continue
            dst_manifest = inst.tree_manifest(dst)
            if dst_manifest == src_manifest:
                results.append({"name": f"skill:{skill_name}:{label}", "status": "PASS", "detail": f"in sync ({len(dst_manifest)} file(s))"})
            else:
                missing = sorted(set(src_manifest) - set(dst_manifest))
                extra = sorted(set(dst_manifest) - set(src_manifest))
                modified = sorted(k for k in set(src_manifest) & set(dst_manifest) if src_manifest[k] != dst_manifest[k])
                results.append({
                    "name": f"skill:{skill_name}:{label}",
                    "status": "FAIL",
                    "detail": f"drift (missing={missing}, modified={modified}, extra={extra}); run install_skills.py",
                })
    return results


def check_rule_files(vault: Path, rule_files: list[tuple[str, Path]] | None = None) -> list[dict]:
    files = rule_files if rule_files is not None else [
        ("vault AGENTS.md", vault / "AGENTS.md"),
        ("Antigravity/Gemini", HOME / ".gemini" / "AGENTS.md"),
        ("Codex", HOME / ".codex" / "AGENTS.md"),
        ("OpenCode", HOME / ".config" / "opencode" / "AGENTS.md"),
        ("Oh My Pi (~/.agents)", HOME / ".agents" / "AGENTS.md"),
        ("Hermes SOUL.md", HOME / "AppData" / "Local" / "hermes" / "SOUL.md"),
    ]
    results: list[dict] = []
    for label, path in files:
        if not path.is_file():
            results.append({"name": f"rule:{label}", "status": "FAIL", "detail": f"missing {path}"})
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        issues: list[str] = []
        for marker in REQUIRED_RULE_MARKERS:
            if marker not in text:
                issues.append(f"missing marker '{marker}'")
        lower = text.lower()
        for phrase in STALE_RULE_PHRASES:
            if phrase.lower() in lower:
                issues.append(f"stale phrase '{phrase}'")
        if not text.endswith("\n"):
            issues.append("missing trailing newline")
        if issues:
            results.append({"name": f"rule:{label}", "status": "WARN", "detail": "; ".join(issues)})
        else:
            results.append({"name": f"rule:{label}", "status": "PASS", "detail": "current, unified rules present"})
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="Check health and drift across the AI-mem multi-agent setup.")
    parser.add_argument("--vault", default=str(DEFAULT_VAULT), help="Path to AI-mem vault root")
    parser.add_argument("--skills", default=str(DEFAULT_SKILLS_REPO), help="Path to canonical skills repository")
    parser.add_argument("--scanner", default=str(DEFAULT_SCANNER), help="Path to Scanner Rust executable")
    parser.add_argument("--no-scanner", action="store_true", help="Skip the Scanner fast pass")
    parser.add_argument("--strict", action="store_true", help="Exit 1 on WARN as well as FAIL")
    parser.add_argument("--json", action="store_true", help="Output structured JSON")
    args = parser.parse_args()

    vault = Path(args.vault)
    skills_repo = Path(args.skills)
    scanner = Path(args.scanner)
    checks: list[dict] = []

    cv = load_module("ai_mem_check_vault", "check_vault.py")
    pf = load_module("ai_mem_preflight", "preflight.py")
    lr = load_module("ai_mem_ledger_report", "ledger_report.py")

    if not vault.is_dir():
        print(f"ERROR: Vault directory not found: {vault}", file=sys.stderr)
        return 2

    # 1. Vault rules + Scanner fast pass
    report = cv.evaluate_vault(vault)
    if report["has_errors"]:
        checks.append({"name": "vault:rules", "status": "FAIL", "detail": f"broken={len(report['broken_links'])}, unindexed={len(report['unindexed'])+len(report['unindexed_projects'])}, missing={len(report['missing_critical'])}, secrets={len(report['secret_hits'])}"})
    elif report["warnings"]:
        checks.append({"name": "vault:rules", "status": "WARN", "detail": f"{report['md_files']} notes, {len(report['warnings'])} warning(s): {report['warnings'][0]}"})
    else:
        checks.append({"name": "vault:rules", "status": "PASS", "detail": f"{report['files']} files ({report['md_files']} notes), 0 errors, 0 warnings"})

    if args.no_scanner:
        checks.append({"name": "vault:scanner", "status": "WARN", "detail": "skipped (--no-scanner)"})
    elif not str(args.scanner).strip() or not scanner.is_file():
        checks.append({"name": "vault:scanner", "status": "WARN", "detail": "skipped (no optional scanner configured)"})
    else:
        data = pf.run_scanner(scanner, vault)
        if data is None:
            checks.append({"name": "vault:scanner", "status": "FAIL", "detail": "scanner failed to run"})
        else:
            mismatches = pf.compare_scanner(report, data)
            stats = data.get("stats", {}) or {}
            if mismatches:
                checks.append({"name": "vault:scanner", "status": "FAIL", "detail": "; ".join(mismatches)})
            else:
                checks.append({"name": "vault:scanner", "status": "PASS", "detail": f"notes={stats.get('files')}, links={stats.get('links')}, broken={len(data.get('broken', []) or [])}"})

    # 2. Git repos
    v_git = git_summary(vault)
    s_git = git_summary(skills_repo)
    checks.append({"name": "git:ai-mem", "status": v_git["status"], "detail": v_git["detail"]})
    checks.append({"name": "git:skills", "status": s_git["status"], "detail": s_git["detail"]})

    # 3. Hooks
    checks.extend(check_hooks(vault))

    # 4. Skills copies
    checks.extend(check_skills(skills_repo))

    # 5. Global & vault rules
    checks.extend(check_rule_files(vault))

    # 6. Ledger headline
    ledger_path = vault / "Experiences" / "Agent Ledger.md"
    if ledger_path.is_file():
        entries = lr.parse_entries(ledger_path.read_text(encoding="utf-8", errors="replace"))
        groups = lr.group_entries(entries)
        unknown_models = sum(1 for e in entries if e["model"].lower().startswith("unknown"))
        latest = max((e["date"] for e in entries), default="none")
        checks.append({
            "name": "ledger:summary",
            "status": "PASS",
            "detail": f"{len(entries)} entries across {len(groups)} agent/model profile(s), latest {latest}, model-unknown={unknown_models}",
        })
    else:
        checks.append({"name": "ledger:summary", "status": "FAIL", "detail": "Experiences/Agent Ledger.md missing"})

    fails = sum(1 for c in checks if c["status"] == "FAIL")
    warns = sum(1 for c in checks if c["status"] == "WARN")
    passes = sum(1 for c in checks if c["status"] == "PASS")
    exit_code = 1 if (fails > 0 or (args.strict and warns > 0)) else 0

    if args.json:
        print(json.dumps({"passes": passes, "warnings": warns, "failures": fails, "exit_code": exit_code, "checks": checks}, indent=2))
    else:
        print(f"AI-Mem Doctor — {passes} PASS, {warns} WARN, {fails} FAIL")
        print("-" * 72)
        for c in checks:
            print(f"[{c['status']:<4}] {c['name']:<48} {c['detail']}")
        print("-" * 72)
        verdict = "HEALTHY" if fails == 0 and warns == 0 else ("OK WITH WARNINGS" if fails == 0 else "ISSUES FOUND")
        print(f"Verdict: {verdict}")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
