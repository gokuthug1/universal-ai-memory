#!/usr/bin/env python3
"""Initialize a blank AI Memory Vault from vault-template/.

Usage:
  python init_vault.py [--vault PATH] [--no-git] [--no-hooks]
"""

from __future__ import annotations

import argparse
import datetime as dt
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEMPLATE_DIR = HERE.parent.parent.parent / "vault-template"


def main() -> int:
    parser = argparse.ArgumentParser(description="Initialize a blank AI Memory Vault.")
    parser.add_argument("--vault", default=None, help="Target vault path (default: $AI_MEM_VAULT or ~/AI-mem)")
    parser.add_argument("--no-git", action="store_true", help="Skip git init")
    parser.add_argument("--no-hooks", action="store_true", help="Skip installing Git pre-commit/pre-push hooks")
    args = parser.parse_args()

    if not TEMPLATE_DIR.is_dir():
        print(f"ERROR: vault-template not found at {TEMPLATE_DIR}", file=sys.stderr)
        return 2

    target_raw = args.vault or __import__("os").environ.get("AI_MEM_VAULT") or str(Path.home() / "AI-mem")
    target = Path(target_raw).expanduser().resolve()
    if target.exists() and any(target.iterdir()):
        print(f"ERROR: target directory is not empty: {target}", file=sys.stderr)
        return 2

    today = dt.date.today().isoformat()
    target.mkdir(parents=True, exist_ok=True)
    count = 0
    for src in sorted(TEMPLATE_DIR.rglob("*")):
        rel = src.relative_to(TEMPLATE_DIR)
        dst = target / rel
        if src.is_dir():
            dst.mkdir(parents=True, exist_ok=True)
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.suffix.lower() == ".md":
            text = src.read_text(encoding="utf-8")
            dst.write_text(text.replace("{{DATE}}", today), encoding="utf-8", newline="\n")
        else:
            shutil.copyfile(src, dst)
        count += 1
    print(f"Initialized blank AI Memory Vault at {target} ({count} files, date={today}).")

    if not args.no_git and shutil.which("git"):
        subprocess.run(["git", "-C", str(target), "init", "-b", "main"], check=True)
        if not args.no_hooks:
            subprocess.run([sys.executable, str(HERE / "install_hooks.py"), str(target)], check=True)
        subprocess.run(["git", "-C", str(target), "add", "-A"], check=True)
        print("Git initialized and files staged. Review and make your first commit with: git commit -m \"Initialize AI Memory Vault\"")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
