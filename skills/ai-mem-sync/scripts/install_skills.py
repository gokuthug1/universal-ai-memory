#!/usr/bin/env python3
"""Sync or verify shared canonical skills across installed AI tools on this PC.

Copies real files (never symlinks/junctions) so tools with symlink root guards
(such as Hermes Agent) and Node/Bun glob walkers load the skills reliably.

Usage:
  python install_skills.py                  # Copy all shared skills to every target
  python install_skills.py --skill grill-me+ # Sync only one registered skill
  python install_skills.py --dry-run        # Show planned changes without writing
  python install_skills.py --check          # Verify every copy matches canonical (exit 1 on drift)
"""

from __future__ import annotations

import argparse
import hashlib
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
HOME = Path.home()
SKILLS_ROOT = HERE.parent.parent
CANONICAL = SKILLS_ROOT / "ai-memory"

# Registered cross-tool skills: skill folder name -> Hermes category folder.
SHARED_SKILLS: dict[str, str] = {
    "ai-memory": "note-taking",
    "ai-mem-refresh": "productivity",
    "grill-me+": "productivity",
}


def iter_targets(skill_name: str, home: Path = HOME) -> list[tuple[str, Path]]:
    """Return (tool_label, destination_path) pairs for a registered shared skill."""
    hermes_cat = SHARED_SKILLS.get(skill_name, "productivity")
    return [
        ("Antigravity / Gemini CLI", home / ".gemini" / "config" / "skills" / skill_name),
        ("Claude Code", home / ".claude" / "skills" / skill_name),
        ("OpenAI Codex Desktop", home / ".codex" / "skills" / skill_name),
        ("Shared Cross-Harness (~/.agents)", home / ".agents" / "skills" / skill_name),
        ("OpenCode", home / ".config" / "opencode" / "skills" / skill_name),
        ("Oh My Pi (omp)", home / ".omp" / "agent" / "skills" / skill_name),
        ("Hermes Agent (Windows)", home / "AppData" / "Local" / "hermes" / "skills" / hermes_cat / skill_name),
        ("Hermes Agent (POSIX)", home / ".hermes" / "skills" / hermes_cat / skill_name),
    ]


TARGETS: list[tuple[str, Path]] = iter_targets("ai-memory")

SKIP_NAMES = {"__pycache__", ".git", ".DS_Store"}


def tree_manifest(root: Path) -> dict[str, str]:
    """Return {posix_rel_path: sha256_hex} for all files under root."""
    if not root.is_dir():
        return {}
    out: dict[str, str] = {}
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(root)
        if any(part in SKIP_NAMES for part in rel.parts) or path.suffix == ".pyc":
            continue
        out[rel.as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    return out


def sync_target(src: Path, dst: Path, src_manifest: dict[str, str], dry_run: bool) -> list[str]:
    changes: list[str] = []
    dst_manifest = tree_manifest(dst)
    for rel, digest in src_manifest.items():
        if dst_manifest.get(rel) != digest:
            action = "update" if rel in dst_manifest else "create"
            changes.append(f"  [{action}] {dst / rel}")
            if not dry_run:
                target_file = dst / rel
                target_file.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src / rel, target_file)
    for rel in sorted(set(dst_manifest) - set(src_manifest)):
        changes.append(f"  [remove] {dst / rel}")
        if not dry_run:
            (dst / rel).unlink(missing_ok=True)
    if not dry_run and dst.is_dir():
        for folder in sorted((p for p in dst.rglob("*") if p.is_dir()), reverse=True):
            if not any(folder.iterdir()):
                folder.rmdir()
    return changes


def main() -> int:
    parser = argparse.ArgumentParser(description="Install or verify shared skills across local AI tools.")
    parser.add_argument("--skills-root", default=str(SKILLS_ROOT), help="Canonical skills root directory")
    parser.add_argument("--skill", action="append", choices=sorted(SHARED_SKILLS), help="Sync only the named skill (repeatable)")
    parser.add_argument("--target-dir", action="append", default=None, help="Install selected skill(s) into an extra custom skills root (repeatable)")
    parser.add_argument("--check", action="store_true", help="Exit 1 if any target differs from canonical")
    parser.add_argument("--dry-run", action="store_true", help="Preview changes without modifying files")
    args = parser.parse_args()

    skills_root = Path(args.skills_root)
    selected = args.skill if args.skill else list(SHARED_SKILLS)

    drift = False
    for skill_name in selected:
        src = skills_root / skill_name
        if not (src / "SKILL.md").is_file():
            print(f"ERROR: canonical SKILL.md not found in {src}", file=sys.stderr)
            return 2

        src_manifest = tree_manifest(src)
        print(f"Canonical [{skill_name}]: {src} ({len(src_manifest)} file(s))")

        targets = list(iter_targets(skill_name))
        if args.target_dir:
            for custom in args.target_dir:
                targets.append((f"Custom ({custom})", Path(custom).expanduser() / skill_name))

        for label, dst in targets:
            is_custom = label.startswith("Custom (")
            parent_probe = dst.parent if is_custom else dst.parent.parent
            if not is_custom and not parent_probe.exists():
                print(f"- SKIP {label}: tool root not found ({parent_probe})")
                continue
            if args.check:
                dst_manifest = tree_manifest(dst)
                if dst_manifest == src_manifest:
                    print(f"- OK   {label}: {dst} ({len(dst_manifest)} file(s))")
                else:
                    drift = True
                    missing = sorted(set(src_manifest) - set(dst_manifest))
                    extra = sorted(set(dst_manifest) - set(src_manifest))
                    modified = sorted(k for k in set(src_manifest) & set(dst_manifest) if src_manifest[k] != dst_manifest[k])
                    print(f"- DRIFT {label}: {dst} (missing={missing}, modified={modified}, extra={extra})")
            else:
                changes = sync_target(src, dst, src_manifest, args.dry_run)
                verb = "WOULD SYNC" if args.dry_run else "SYNCED"
                status = f"{verb} ({len(changes)} change(s))" if changes else "UP-TO-DATE"
                print(f"- {status} {label}: {dst}")
                for line in changes:
                    print(line)

    return 1 if drift else 0


if __name__ == "__main__":
    raise SystemExit(main())
