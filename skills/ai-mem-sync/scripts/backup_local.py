#!/usr/bin/env python3
"""Back up AI-mem (and optionally the skills repo) to a local drive, drive letter, external HDD/SSD, USB, or folder.

Creates inside <dest>/AI-mem-Backup (unless --no-subdir is passed):
  - AI-mem-YYYY-MM-DD-HHMMSS.bundle   (full Git history, verified via git bundle verify)
  - AI-mem-YYYY-MM-DD-HHMMSS.zip      (tracked files only, no .git/, verified via zipfile.testzip)
  - Memory Index.md                   (live index mirror)
  - backup-manifest-YYYY-MM-DD-HHMMSS.txt (commit SHA, sizes, SHA-256 hashes)
And with --include-skills:
  - my-skills-YYYY-MM-DD-HHMMSS.{bundle,zip}

Never deletes existing snapshots and warns if the vault has uncommitted edits
(Git bundle/archive snapshot committed HEAD).

Usage:
  python backup_local.py --list-drives
  python backup_local.py E:
  python backup_local.py E:\\Backups --include-skills
  python backup_local.py D: --dry-run
"""

from __future__ import annotations

import argparse
import ctypes
import datetime as dt
import hashlib
import os
import re
import shutil
import string
import subprocess
import sys
import zipfile
from pathlib import Path

DEFAULT_VAULT = os.environ.get("AI_MEM_VAULT") or str(Path.home() / "AI-mem")
DEFAULT_SKILLS = str(Path.home() / ".gemini" / "config" / "skills")
BACKUP_SUBDIR = "AI-mem-Backup"
MIN_FREE_BYTES = 50 * 1024 * 1024

DRIVE_TYPES = {
    0: "Unknown",
    1: "NoRootDir",
    2: "Removable",
    3: "Fixed",
    4: "Network",
    5: "CDROM",
    6: "RAMDisk",
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def list_drives() -> list[dict]:
    drives: list[dict] = []
    if os.name == "nt":
        k32 = ctypes.windll.kernel32
        mask = k32.GetLogicalDrives()
        for idx, letter in enumerate(string.ascii_uppercase):
            if not (mask & (1 << idx)):
                continue
            root = f"{letter}:\\"
            dtype = int(k32.GetDriveTypeW(root))
            if dtype in (0, 1):
                continue
            label_buf = ctypes.create_unicode_buffer(261)
            ok = k32.GetVolumeInformationW(root, label_buf, len(label_buf), None, None, None, None, 0)
            label = label_buf.value if ok else ""
            try:
                usage = shutil.disk_usage(root)
                total_gb = round(usage.total / (1024 ** 3), 1)
                free_gb = round(usage.free / (1024 ** 3), 1)
            except OSError:
                total_gb = free_gb = None
            drives.append({
                "path": root,
                "type": DRIVE_TYPES.get(dtype, "Unknown"),
                "label": label,
                "total_gb": total_gb,
                "free_gb": free_gb,
            })
    else:
        for base in (Path("/Volumes"), Path("/media"), Path("/mnt")):
            if not base.is_dir():
                continue
            for child in sorted(base.iterdir()):
                if not child.is_dir():
                    continue
                try:
                    usage = shutil.disk_usage(child)
                    drives.append({
                        "path": str(child),
                        "type": "Mount",
                        "label": child.name,
                        "total_gb": round(usage.total / (1024 ** 3), 1),
                        "free_gb": round(usage.free / (1024 ** 3), 1),
                    })
                except OSError:
                    continue
    return drives


def normalize_destination(raw_dest: str, no_subdir: bool = False) -> Path:
    s = raw_dest.strip().strip('"')
    # Support bare Windows drive letters like "E" or "E:" or "e:/"
    if os.name == "nt" and re.fullmatch(r"[A-Za-z]:?", s):
        dest = Path(f"{s[0].upper()}:\\")
    else:
        dest = Path(s).expanduser()
    if not no_subdir and dest.name.lower() != BACKUP_SUBDIR.lower():
        dest = dest / BACKUP_SUBDIR
    return dest


def git_run(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
    )


def backup_repo(repo: Path, prefix: str, stamp: str, dest: Path, dry_run: bool) -> list[dict]:
    if not (repo / ".git").exists():
        raise RuntimeError(f"Not a Git repository: {repo}")
    head_res = git_run(repo, "rev-parse", "HEAD")
    if head_res.returncode != 0:
        raise RuntimeError(f"No commits found in {repo}: {head_res.stderr.strip()}")
    head_sha = head_res.stdout.strip()
    dirty = git_run(repo, "status", "--porcelain").stdout.strip()
    if dirty:
        print(f"WARNING: {repo} has uncommitted changes; bundle/zip snapshots committed HEAD ({head_sha[:7]}).")

    bundle_path = dest / f"{prefix}-{stamp}.bundle"
    zip_path = dest / f"{prefix}-{stamp}.zip"
    if dry_run:
        print(f"[DRY-RUN] {repo} @ {head_sha[:7]} -> {bundle_path}")
        print(f"[DRY-RUN] {repo} @ {head_sha[:7]} -> {zip_path}")
        return []

    b_res = git_run(repo, "bundle", "create", str(bundle_path), "--all")
    if b_res.returncode != 0:
        raise RuntimeError(f"git bundle create failed for {repo}: {b_res.stderr.strip()}")
    v_res = git_run(repo, "bundle", "verify", str(bundle_path))
    if v_res.returncode != 0:
        raise RuntimeError(f"git bundle verify failed for {bundle_path}: {v_res.stderr.strip()}")

    z_res = git_run(repo, "archive", "--format=zip", "-o", str(zip_path), "HEAD")
    if z_res.returncode != 0:
        raise RuntimeError(f"git archive failed for {repo}: {z_res.stderr.strip()}")
    with zipfile.ZipFile(zip_path, "r") as zf:
        bad = zf.testzip()
        if bad is not None:
            raise RuntimeError(f"ZIP integrity check failed on {zip_path}: bad member {bad}")
        entries = len(zf.namelist())

    records = [
        {"name": bundle_path.name, "repo": str(repo), "head": head_sha, "size": bundle_path.stat().st_size, "sha256": sha256_file(bundle_path), "detail": "git bundle verify OK"},
        {"name": zip_path.name, "repo": str(repo), "head": head_sha, "size": zip_path.stat().st_size, "sha256": sha256_file(zip_path), "detail": f"zip OK ({entries} entries, no .git)"},
    ]
    print(f"OK   {bundle_path.name} ({records[0]['size']:,} B, SHA-256 {records[0]['sha256'][:16]}…)")
    print(f"OK   {zip_path.name} ({records[1]['size']:,} B, {entries} entries, SHA-256 {records[1]['sha256'][:16]}…)")
    return records


def main() -> int:
    parser = argparse.ArgumentParser(description="Back up AI-mem (and optionally skills) to a local drive, USB, HDD, or folder.")
    parser.add_argument("dest", nargs="?", help="Destination drive letter (e.g., E:), folder path, or UNC path")
    parser.add_argument("--list-drives", action="store_true", help="List available local/removable/network drives and exit")
    parser.add_argument("--vault", default=DEFAULT_VAULT, help="Path to AI-mem vault repository")
    parser.add_argument("--include-skills", action="store_true", help="Also back up the canonical skills repository")
    parser.add_argument("--skills-dir", default=DEFAULT_SKILLS, help="Path to skills repository (used with --include-skills)")
    parser.add_argument("--no-subdir", action="store_true", help="Write backup files directly into dest instead of dest/AI-mem-Backup")
    parser.add_argument("--dry-run", action="store_true", help="Preview target paths without writing files")
    args = parser.parse_args()

    if args.list_drives:
        drives = list_drives()
        if not drives:
            print("No drives or mount points found.")
            return 0
        print(f"{'Path':<18} {'Type':<11} {'Label':<22} {'Free GB':>8} {'Total GB':>9}")
        print("-" * 72)
        for d in drives:
            free = f"{d['free_gb']:.1f}" if d["free_gb"] is not None else "n/a"
            total = f"{d['total_gb']:.1f}" if d["total_gb"] is not None else "n/a"
            print(f"{d['path']:<18} {d['type']:<11} {d['label'][:22]:<22} {free:>8} {total:>9}")
        return 0

    if not args.dest:
        parser.error("Provide a destination drive/path (e.g., E: or D:\\Backups) or pass --list-drives.")

    if not shutil.which("git"):
        print("ERROR: git is required on PATH.", file=sys.stderr)
        return 2

    vault = Path(args.vault).expanduser().resolve()
    dest = normalize_destination(args.dest, no_subdir=args.no_subdir)

    probe = dest
    while not probe.exists() and probe != probe.parent:
        probe = probe.parent
    if not probe.exists():
        print(f"ERROR: Destination drive/root does not exist: {dest}", file=sys.stderr)
        return 2

    try:
        usage = shutil.disk_usage(probe)
        if usage.free < MIN_FREE_BYTES:
            print(f"ERROR: Low free space on {probe}: {usage.free / (1024 ** 2):.1f} MB free (< 50 MB).", file=sys.stderr)
            return 2
    except OSError as exc:
        print(f"WARNING: Could not read free space on {probe}: {exc}")

    stamp = dt.datetime.now().strftime("%Y-%m-%d-%H%M%S")
    print(f"Destination: {dest}")
    if not args.dry_run:
        dest.mkdir(parents=True, exist_ok=True)
        write_test = dest / f".write_test_{stamp}"
        try:
            write_test.write_text("ok", encoding="utf-8")
            write_test.unlink()
        except OSError as exc:
            print(f"ERROR: Destination is not writable ({dest}): {exc}", file=sys.stderr)
            return 2

    records: list[dict] = []
    try:
        records.extend(backup_repo(vault, "AI-mem", stamp, dest, args.dry_run))
        if args.include_skills:
            skills_dir = Path(args.skills_dir).expanduser().resolve()
            records.extend(backup_repo(skills_dir, "my-skills", stamp, dest, args.dry_run))
    except RuntimeError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    index_src = vault / "Memory Index.md"
    if index_src.is_file():
        index_dst = dest / "Memory Index.md"
        if args.dry_run:
            print(f"[DRY-RUN] {index_src} -> {index_dst}")
        else:
            shutil.copyfile(index_src, index_dst)
            records.append({"name": index_dst.name, "repo": str(vault), "head": "working-copy", "size": index_dst.stat().st_size, "sha256": sha256_file(index_dst), "detail": "live index mirror"})
            print(f"OK   {index_dst.name} ({records[-1]['size']:,} B, SHA-256 {records[-1]['sha256'][:16]}…)")

    if not args.dry_run:
        manifest = dest / f"backup-manifest-{stamp}.txt"
        lines = [
            f"AI-Mem Local Backup Manifest ({stamp})",
            f"Destination: {dest}",
            "",
        ]
        for r in records:
            lines.append(f"{r['name']} | {r['size']} B | SHA-256: {r['sha256']} | head: {r['head']} | {r['detail']}")
        manifest.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
        print(f"OK   {manifest.name}")
        print("Backup complete (existing snapshots preserved).")
    else:
        print("Dry-run complete (no files written).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
