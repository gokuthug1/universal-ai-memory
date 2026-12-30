#!/usr/bin/env python3
"""Install the AI-mem pre-commit and pre-push hooks into a vault clone (.git/hooks)."""

from __future__ import annotations

import os

import argparse
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
HOOKS = ["pre-commit", "pre-push"]


def install(vault: Path) -> int:
    git_dir = vault / ".git"
    if not git_dir.is_dir():
        print(f"ERROR: not a Git repository: {vault}", file=sys.stderr)
        return 2
    hooks_dir = git_dir / "hooks"
    hooks_dir.mkdir(exist_ok=True)
    for name in HOOKS:
        src = HERE / "hooks" / name
        if not src.is_file():
            print(f"ERROR: hook source not found: {src}", file=sys.stderr)
            return 2
        dst = hooks_dir / name
        if dst.exists() and "ai-mem hook" not in dst.read_text(encoding="utf-8", errors="replace"):
            backup = dst.with_name(dst.name + ".bak")
            shutil.copyfile(dst, backup)
            print(f"WARNING: existing hook {dst} is not an AI-mem hook; saved a backup to {backup} before replacing", file=sys.stderr)
        shutil.copyfile(src, dst)
        try:
            dst.chmod(0o755)
        except OSError:
            pass
        print(f"Installed hook: {dst}")
    print("AI-mem hooks active: commits and pushes now run preflight.py --strict.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Install AI-mem Git hooks (pre-commit, pre-push).")
    parser.add_argument("vault", nargs="?", default=os.environ.get("AI_MEM_VAULT") or str(Path.home() / "AI-mem"), help="Path to the vault Git repository")
    args = parser.parse_args()
    return install(Path(args.vault))


if __name__ == "__main__":
    raise SystemExit(main())
