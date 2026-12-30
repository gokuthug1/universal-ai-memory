#!/usr/bin/env python3
"""Verify ~/AI-mem integrity (single rule set for the vault).

Errors (exit 1): broken wikilinks, unindexed category/project notes, secret hits,
missing critical files.
Warnings (exit 0 unless --strict): frontmatter, template, ledger (including the
git-aware "vault changed without a ledger update" check), and index-count issues.
"""

from __future__ import annotations

import os

import argparse
import datetime as dt
import re
import subprocess
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# Config: edit rules here only. This file is the vault's integrity authority.
# ---------------------------------------------------------------------------
IGNORED_DIRS = {".git", ".obsidian", ".trash", ".cloud-attachments", "node_modules", "target"}
GIT_IGNORED_PREFIXES = tuple(f"{name}/" for name in sorted(IGNORED_DIRS) if name != ".git")  # ignored dirs that do not need a ledger entry

FENCED_CODE_RE = re.compile(r"```.*?```", re.DOTALL)
INLINE_CODE_RE = re.compile(r"`[^`\n]+`")
WIKILINK_RE = re.compile(r"\[\[([^\[\]]+)\]\]")

SECRET_PATTERNS = (
    ("OpenAI/API sk- token", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b")),
    ("GitHub PAT", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("Roblox cookie", re.compile(r"_\|WARNING:-DO-NOT-SHARE-THIS\.")),
    ("Private key header", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
)

INDEX_COVERAGE_SPECS = [
    ("Procedures/Procedure Index.md", ["Procedures/Instructions", "Procedures/Workflows", "Procedures/Troubleshooting"]),
    ("Knowledge/Knowledge Index.md", ["Knowledge/Concepts", "Knowledge/Research", "Knowledge/Technical Knowledge", "Knowledge/General Information"]),
    ("Decisions/Decision Index.md", ["Decisions/Decision Records"]),
]

CRITICAL_FILES = [
    "00 Start Here.md",
    "AGENTS.md",
    "Memory Index.md",
    "Memory Changelog.md",
    "Inbox.md",
    "Core Memory/Agent Identity and Reasoning Protocol.md",
    "Experiences/Agent Ledger.md",
    "Templates/Agent Session Record.md",
    "Projects/Project Index.md",
]

PROJECT_CORE_FILES = ["Overview.md", "Context.md", "Decisions.md", "Tasks and Progress.md"]

REQUIRED_FM_FIELDS = ["type", "created", "updated", "source", "confidence", "status"]
ALLOWED_VALUES = {
    "source": {"user-stated", "agent-observed", "research", "agent-inferred"},
    "confidence": {"high", "medium", "low"},
    "status": {"active", "archived", "superseded", "draft"},
}
ALLOWED_TYPES = {
    "note", "knowledge", "technical-knowledge", "research", "entity", "general-memory",
    "project", "project-context", "project-decisions", "project-tasks", "project-reference",
    "decision", "lesson", "lesson-learned", "past-event", "session", "procedure",
    "core-memory", "index", "changelog", "inbox", "system", "ledger", "template",
}

LEDGER_REL = "Experiences/Agent Ledger.md"
LEDGER_LINE_RE = re.compile(r"^##\s+(\d{4}-\d{2}-\d{2})(?:[ T]\d{2}:\d{2})?\s*[—-]\s+(.+?)\s*$")
LEDGER_FIELDS = [
    "Identity:",
    "Identity source:",
    "Session scope:",
    "Files changed:",
    "Reasoning summary:",
    "Outcome:",
    "Errors or risks I hit:",
    "What I could not verify:",
    "Self-assessment:",
]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def iter_vault_files(vault_root: Path) -> list[Path]:
    files: list[Path] = []
    for path in vault_root.rglob("*"):
        if not path.is_file():
            continue
        rel_parts = path.relative_to(vault_root).parts
        if any(part in IGNORED_DIRS for part in rel_parts):
            continue
        files.append(path)
    return sorted(files)


def build_lookup(vault_root: Path, files: list[Path]) -> tuple[set[str], dict[str, list[str]]]:
    rel_paths: set[str] = set()
    by_name: dict[str, list[str]] = {}
    for path in files:
        rel = path.relative_to(vault_root).as_posix()
        rel_paths.add(rel)
        if rel.endswith(".md"):
            rel_paths.add(rel[:-3])
        by_name.setdefault(path.name, []).append(rel)
        if path.suffix == ".md":
            by_name.setdefault(path.stem, []).append(rel)
    return rel_paths, by_name


def resolve_target(raw_target: str, rel_paths: set[str], by_name: dict[str, list[str]]) -> bool:
    target = raw_target.split("|", 1)[0].split("#", 1)[0].strip()
    if not target:
        return True
    if target in rel_paths or target in by_name:
        return True
    if f"{target}.md" in rel_paths or f"{target}.md" in by_name:
        return True
    return False


def is_ambiguous_target(raw_target: str, rel_paths: set[str], by_name: dict[str, list[str]]) -> list[str] | None:
    """Return sorted matching paths when a bare wikilink matches multiple files."""
    target = raw_target.split("|", 1)[0].split("#", 1)[0].strip()
    if not target or "/" in target:
        return None
    if target in rel_paths or f"{target}.md" in rel_paths:
        return None
    matches = by_name.get(target)
    if matches and len(matches) > 1:
        return sorted(matches)
    return None


def strip_code(text: str) -> str:
    text = FENCED_CODE_RE.sub("", text)
    return INLINE_CODE_RE.sub("", text)


def split_frontmatter(content: str) -> tuple[dict[str, str] | None, str | None]:
    """Return (fields, problem). fields is None when no valid frontmatter exists."""
    lines = content.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, "missing frontmatter"
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            fields: dict[str, str] = {}
            for line in lines[1:idx]:
                match = re.match(r"^([A-Za-z_][A-Za-z0-9_-]*):\s*(.*)$", line)
                if match:
                    key, value = match.group(1), match.group(2).strip()
                    if value.startswith("[") and value.endswith("]"):
                        value = value[1:-1].strip()
                    fields[key] = value.strip("'\"")
            return fields, None
    return None, "frontmatter has no closing ---"


def parse_date(value: str) -> dt.date | None:
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return None
    try:
        return dt.date.fromisoformat(value)
    except ValueError:
        return None


def check_frontmatter(rel: str, content: str, is_template: bool, today: dt.date) -> list[str]:
    problems: list[str] = []
    tag = "[TEMPLATE]" if is_template else "[FRONTMATTER]"
    fields, problem = split_frontmatter(content)
    if fields is None:
        return [f"{tag} {rel}: {problem}"]
    for key in REQUIRED_FM_FIELDS:
        if key not in fields:
            problems.append(f"{tag} {rel}: missing field '{key}'")
        elif not fields[key] and not is_template:
            problems.append(f"{tag} {rel}: empty field '{key}'")
    if is_template:
        return problems
    for key, allowed in ALLOWED_VALUES.items():
        value = fields.get(key, "")
        if value and value not in allowed:
            problems.append(f"{tag} {rel}: {key}='{value}' is not one of {sorted(allowed)}")
    type_value = fields.get("type", "")
    if type_value and type_value not in ALLOWED_TYPES:
        problems.append(f"{tag} {rel}: type='{type_value}' is not in the documented type list")
    dates: dict[str, dt.date] = {}
    for key in ("created", "updated"):
        value = fields.get(key, "")
        if not value:
            continue
        parsed = parse_date(value)
        if parsed is None:
            problems.append(f"{tag} {rel}: {key}='{value}' is not a valid YYYY-MM-DD date")
        else:
            dates[key] = parsed
            if parsed > today:
                problems.append(f"{tag} {rel}: {key}={value} is in the future")
    if "created" in dates and "updated" in dates and dates["updated"] < dates["created"]:
        problems.append(f"{tag} {rel}: updated {dates['updated']} is earlier than created {dates['created']}")
    return problems


def check_ledger(content: str, changelog_text: str) -> tuple[list[str], str, str | None]:
    """Return (problems, summary, latest_ledger_date)."""
    problems: list[str] = []
    lines = content.splitlines()
    starts: list[tuple[int, str, str]] = []
    for idx, line in enumerate(lines):
        match = LEDGER_LINE_RE.match(line)
        if match:
            starts.append((idx, match.group(1), match.group(2)))
    entries: list[tuple[str, str, str]] = []
    for pos, (idx, date_str, title) in enumerate(starts):
        end = starts[pos + 1][0] if pos + 1 < len(starts) else len(lines)
        block = "\n".join(lines[idx + 1:end])
        entries.append((date_str, title, block))
        for field in LEDGER_FIELDS:
            if not re.search(r"^\s*-\s*" + re.escape(field), block, re.MULTILINE):
                problems.append(f"[LEDGER] entry '{date_str} — {title.strip()}' is missing line '{field}'")
    changelog_dates = re.findall(r"^##\s+(\d{4}-\d{2}-\d{2})\s*$", changelog_text, re.MULTILINE)
    latest_changelog = max(changelog_dates) if changelog_dates else None
    latest_ledger = max((e[0] for e in entries), default=None)
    if latest_changelog and (latest_ledger is None or latest_ledger < latest_changelog):
        problems.append(
            f"[LEDGER] no agent ledger entry for the latest changelog date {latest_changelog} "
            f"(latest entry: {latest_ledger or 'none'})"
        )
    models = []
    for _, _, block in entries:
        match = re.search(r"^\s*-\s*Identity:.*?model=([^;]+)", block, re.MULTILINE)
        models.append(match.group(1).strip() if match else "unknown")
    summary = f"{len(entries)} entr{'y' if len(entries) == 1 else 'ies'}, latest {latest_ledger or 'none'}"
    if models:
        summary += "; models: " + ", ".join(models[-3:])
    return problems, summary, latest_ledger


def git_changed_files(vault_root: Path) -> list[str] | None:
    """Vault files with uncommitted changes (staged, unstaged, or untracked), or None outside git."""
    try:
        res = subprocess.run(
            ["git", "-C", str(vault_root), "status", "--porcelain", "-z", "--untracked-files=all"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if res.returncode != 0:
        return None
    changed: list[str] = []
    parts = res.stdout.split("\0")
    idx = 0
    while idx < len(parts):
        entry = parts[idx]
        idx += 1
        if len(entry) < 4:
            continue
        status, path = entry[:2], entry[3:]
        if "R" in status or "C" in status:
            idx += 1  # skip the original path of a rename/copy
        if any(path.startswith(prefix) for prefix in GIT_IGNORED_PREFIXES):
            continue
        changed.append(path)
    return changed


def _git_changed_for_commit(vault_root: Path, sha: str) -> list[str]:
    res = subprocess.run(
        ["git", "-C", str(vault_root), "diff-tree", "--root", "-r", "--no-commit-id", "--name-only", "-z", sha],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20,
    )
    if res.returncode != 0:
        return []
    return [p for p in res.stdout.split("\0") if p]


def check_push_ledger(vault_root: Path, updates: list[tuple[str, str, str, str]]) -> list[str]:
    """Warn if any pushed commit range modifies vault files without updating Experiences/Agent Ledger.md."""
    zero = "0" * 40
    warnings: list[str] = []
    for local_ref, local_sha, _remote_ref, remote_sha in updates:
        if not local_sha or local_sha == zero:
            continue
        changed_set: set[str] = set()
        used_diff = False
        if remote_sha and remote_sha != zero:
            probe = subprocess.run(
                ["git", "-C", str(vault_root), "cat-file", "-e", f"{remote_sha}^{{commit}}"],
                capture_output=True, text=True, timeout=20,
            )
            if probe.returncode == 0:
                res = subprocess.run(
                    ["git", "-C", str(vault_root), "diff", "--name-only", "-z", f"{remote_sha}..{local_sha}"],
                    capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20,
                )
                if res.returncode == 0:
                    changed_set.update(p for p in res.stdout.split("\0") if p)
                    used_diff = True
        if not used_diff:
            rev = subprocess.run(
                ["git", "-C", str(vault_root), "rev-list", local_sha, "--not", "--remotes"],
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20,
            )
            if rev.returncode == 0:
                for sha in rev.stdout.splitlines():
                    sha = sha.strip()
                    if sha:
                        changed_set.update(_git_changed_for_commit(vault_root, sha))
        changed = sorted(p for p in changed_set if not any(p.startswith(prefix) for prefix in GIT_IGNORED_PREFIXES))
        if changed and LEDGER_REL not in changed:
            warnings.append(
                f"[LEDGER] pushed commits on {local_ref} modify vault files without updating {LEDGER_REL} "
                f"(changed: {', '.join(reduced_changes(changed))})"
            )
    return warnings


def reduced_changes(changed: list[str], limit: int = 3) -> list[str]:
    shown = changed[:limit]
    if len(changed) > limit:
        shown.append(f"+{len(changed) - limit} more")
    return shown


# ---------------------------------------------------------------------------
# Evaluation
# ---------------------------------------------------------------------------
def evaluate_vault(vault_root: Path) -> dict:
    files = iter_vault_files(vault_root)
    rel_paths, by_name = build_lookup(vault_root, files)
    md_files = [p for p in files if p.suffix.lower() == ".md"]
    today = dt.date.today()

    broken_links: list[tuple[str, int, str]] = []
    secret_hits: list[tuple[str, int, str]] = []
    warnings: list[str] = []

    for md_path in md_files:
        rel = md_path.relative_to(vault_root).as_posix()
        content = md_path.read_text(encoding="utf-8", errors="replace")

        for line_no, line in enumerate(content.splitlines(), start=1):
            for label, pattern in SECRET_PATTERNS:
                if pattern.search(line):
                    secret_hits.append((rel, line_no, label))

        cleaned = strip_code(content)
        for line_no, line in enumerate(cleaned.splitlines(), start=1):
            for match in WIKILINK_RE.finditer(line):
                target = match.group(1)
                if not resolve_target(target, rel_paths, by_name):
                    broken_links.append((rel, line_no, target))
                else:
                    ambig = is_ambiguous_target(target, rel_paths, by_name)
                    if ambig:
                        bare = target.split("|", 1)[0].split("#", 1)[0].strip()
                        warnings.append(
                            f"[AMBIGUOUS] {rel}:{line_no} -> [[{bare}]] matches {len(ambig)} files "
                            "(use a vault-relative path with alias)"
                        )

        warnings.extend(check_frontmatter(rel, content, rel.startswith("Templates/"), today))

    missing_critical = [rel for rel in CRITICAL_FILES if not (vault_root / rel).is_file()]

    unindexed: list[tuple[str, str]] = []
    for index_rel, subdirs in INDEX_COVERAGE_SPECS:
        index_path = vault_root / index_rel
        if not index_path.is_file():
            continue
        index_text = index_path.read_text(encoding="utf-8", errors="replace")
        for subdir in subdirs:
            dir_path = vault_root / subdir
            if not dir_path.is_dir():
                continue
            for item in sorted(dir_path.iterdir()):
                if not item.is_file() or item.name.startswith("."):
                    continue
                item_rel = item.relative_to(vault_root).as_posix()
                candidates = [item.name, item_rel]
                if item.suffix == ".md":
                    candidates.extend([item.stem, item_rel[:-3]])
                if not any(f"[[{cand}" in index_text for cand in candidates):
                    unindexed.append((index_rel, item_rel))

    # Project folders: core files, and presence in Project Index + Memory Index.
    unindexed_projects: list[tuple[str, str]] = []
    projects_dir = vault_root / "Projects"
    project_index_path = projects_dir / "Project Index.md"
    project_index_text = project_index_path.read_text(encoding="utf-8", errors="replace") if project_index_path.is_file() else ""
    memory_index_path = vault_root / "Memory Index.md"
    memory_index_text = memory_index_path.read_text(encoding="utf-8", errors="replace") if memory_index_path.is_file() else ""
    project_folders = sorted((d for d in projects_dir.iterdir() if d.is_dir()), key=lambda d: d.name.lower()) if projects_dir.is_dir() else []
    for folder in project_folders:
        name = folder.name
        link_path = f"Projects/{name}/Overview"
        for index_rel, index_text in (("Projects/Project Index.md", project_index_text), ("Memory Index.md", memory_index_text)):
            if link_path not in index_text:
                unindexed_projects.append((index_rel, f"Projects/{name}"))
        for core_name in PROJECT_CORE_FILES:
            if not (folder / core_name).is_file():
                warnings.append(f"[PROJECT] Projects/{name} is missing {core_name}")
    if project_index_text:
        match = re.search(r"##\s+Active Projects\s*\((\d+)\)", project_index_text)
        if match and int(match.group(1)) != len(project_folders):
            warnings.append(
                f"[INDEX] Projects/Project Index.md says {match.group(1)} active projects, found {len(project_folders)} folders"
            )
    if memory_index_text:
        match = re.search(r"(\d+)\s+Active Projects", memory_index_text)
        if match and int(match.group(1)) != len(project_folders):
            warnings.append(
                f"[INDEX] Memory Index.md says {match.group(1)} active projects, found {len(project_folders)} folders"
            )

    # Agent ledger vs changelog, plus a git-aware "vault changed without a ledger update" check.
    ledger_summary = "not found"
    ledger_path = vault_root / LEDGER_REL
    if ledger_path.is_file():
        changelog_path = vault_root / "Memory Changelog.md"
        changelog_text = changelog_path.read_text(encoding="utf-8", errors="replace") if changelog_path.is_file() else ""
        ledger_problems, ledger_summary, _ = check_ledger(
            ledger_path.read_text(encoding="utf-8", errors="replace"), changelog_text
        )
        warnings.extend(ledger_problems)
        changed = git_changed_files(vault_root)
        if changed and LEDGER_REL not in changed:
            warnings.append(
                "[LEDGER] vault files have uncommitted changes, but Experiences/Agent Ledger.md is not updated "
                f"(append a ledger entry for this session; changed: {', '.join(reduced_changes(changed))})"
            )

    has_errors = bool(broken_links or secret_hits or unindexed or unindexed_projects or missing_critical)
    return {
        "vault_root": str(vault_root),
        "files": len(files),
        "md_files": len(md_files),
        "broken_links": broken_links,
        "unindexed": unindexed,
        "unindexed_projects": unindexed_projects,
        "missing_critical": missing_critical,
        "secret_hits": secret_hits,
        "ledger_summary": ledger_summary,
        "warnings": warnings,
        "has_errors": has_errors,
    }


def format_report(report: dict) -> str:
    lines: list[str] = []
    lines.append(f"AI-Mem Vault Check: {report['vault_root']}")
    lines.append(f"- Total tracked files: {report['files']} ({report['md_files']} Markdown notes)")
    broken = report["broken_links"]
    lines.append(f"- Broken wikilinks: {len(broken)}")
    for rel, line_no, target in broken:
        lines.append(f"  [BROKEN] {rel}:{line_no} -> [[{target}]]")

    unindexed = report["unindexed"]
    lines.append(f"- Unindexed category files: {len(unindexed)}")
    for index_rel, item_rel in unindexed:
        lines.append(f"  [UNINDEXED] {item_rel} missing from {index_rel}")

    unindexed_projects = report["unindexed_projects"]
    lines.append(f"- Unindexed project folders: {len(unindexed_projects)}")
    for index_rel, item_rel in unindexed_projects:
        lines.append(f"  [UNINDEXED] {item_rel} missing from {index_rel}")

    missing_critical = report["missing_critical"]
    lines.append(f"- Missing critical files: {len(missing_critical)}")
    for rel in missing_critical:
        lines.append(f"  [MISSING] {rel}")

    secret_hits = report["secret_hits"]
    lines.append(f"- Secret scan hits: {len(secret_hits)}")
    for rel, line_no, label in secret_hits:
        lines.append(f"  [SECRET] {rel}:{line_no} matched {label}")

    lines.append(f"- Agent ledger: {report['ledger_summary']}")
    warnings = report["warnings"]
    lines.append(f"- Warnings: {len(warnings)}")
    for warning in warnings:
        lines.append(f"  {warning}")
    return "\n".join(lines)


def check_vault(vault_root: Path, strict: bool = False) -> int:
    if not vault_root.is_dir():
        print(f"ERROR: Vault directory not found: {vault_root}", file=sys.stderr)
        return 2
    report = evaluate_vault(vault_root)
    print(format_report(report))
    failed = report["has_errors"] or (strict and bool(report["warnings"]))
    return 1 if failed else 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify AI-mem wikilinks, frontmatter, ledger, indexes, and secret hygiene.")
    parser.add_argument("vault", nargs="?", default=os.environ.get("AI_MEM_VAULT") or str(Path.home() / "AI-mem"), help="Path to AI-mem vault root")
    parser.add_argument("--strict", action="store_true", help="Exit 1 when there are warnings as well as errors")
    args = parser.parse_args()
    return check_vault(Path(args.vault), strict=args.strict)


if __name__ == "__main__":
    raise SystemExit(main())
