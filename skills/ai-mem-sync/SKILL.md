---
name: ai-mem-sync
description: >-
  Audit an AI Memory Vault ($AI_MEM_VAULT or ~/AI-mem) for broken or ambiguous
  wikilinks, missing or invalid frontmatter, Agent Ledger compliance, unindexed
  notes/projects, count drift, and secret hygiene, then commit/push to Git (and
  optional cloud backup) when requested.
---

# AI-Mem Sync & Backup

Maintain link integrity, index parity, secret hygiene, and remote backups for your AI Memory Vault (CLI arg → `AI_MEM_VAULT` env var → `~/AI-mem`).

## 1. Run Vault Integrity & Secret Check

Append your session's `Experiences/Agent Ledger.md` entry (plain `- Field:` bullets, no bolded keys) **before** running preflight so the git-aware `[LEDGER]` check validates everything in one pass.

**Python:**
```bash
python "<SCRIPTS_DIR>/preflight.py" "<VAULT_PATH>" --strict
```

**PowerShell 5.1+ (no Python required):**
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "<SCRIPTS_DIR>\preflight.ps1" -Vault "<VAULT_PATH>" -Strict
```

- **Errors (exit `1`):** `[BROKEN]`, `[SECRET]`, `[MISSING]`, `[UNINDEXED]`.
- **Warnings (exit `1` under `--strict` / `-Strict`):** `[FRONTMATTER]`, `[TEMPLATE]`, `[AMBIGUOUS]`, `[LEDGER]` (missing field, stale changelog date, uncommitted changes without ledger update, or pushed commits without ledger update), `[INDEX]`, `[PROJECT]`.
- **Git hooks:** `install_hooks.py` / `install_hooks.ps1` install `pre-commit` and `pre-push` (auto-falling back from Python to PowerShell when Python is missing). Emergency bypass: `--no-verify` or `AI_MEM_SKIP_HOOKS=1`.
- **Shared skill installer & doctor:** `install_skills.{py,ps1}` (`--check` / `-Check`) syncs/verifies `ai-memory`, `ai-mem-refresh`, and `grill-me+`; `ai_mem_doctor.{py,ps1}` checks vault rules, Git status, hooks, skill copies, rule files, and ledger summary.
- **Ledger scorecard:** `ledger_report.{py,ps1}` prints per-agent/model tables (`--json` / `-Json` for raw data).
- **Regression tests (Python):** `python "<SCRIPTS_DIR>/test_check_vault.py"`.

## 2. Inspect Changes & Update Changelog

```bash
git -C "<VAULT_PATH>" status -sb
```

- Keep volatile `.obsidian/workspace*.json` and OS temp files in `.gitignore`.
- Refresh `updated: YYYY-MM-DD` on modified notes and add a `## YYYY-MM-DD` bullet at the **top** of `Memory Changelog.md`.

## 3. Commit & Push to Git (Only When Requested)

```bash
git -C "<VAULT_PATH>" add -A
git -C "<VAULT_PATH>" commit -m "<concise summary of vault updates>"
git -C "<VAULT_PATH>" push origin main
```

## 4. Optional Off-Machine Archive / Cloud Backup

To create clean archives without `.git/`:

```bash
git -C "<VAULT_PATH>" bundle create "<temp>/AI-mem-YYYY-MM-DD.bundle" --all
git -C "<VAULT_PATH>" archive --format=zip -o "<temp>/AI-mem-YYYY-MM-DD.zip" HEAD
```

Upload those files to your chosen cloud storage only when the user asks and is signed into the intended account.

## Validation

- `preflight.{py,ps1}` with `--strict` / `-Strict` exits `0` (`0` errors, `0` warnings).
- `git -C "<VAULT_PATH>" status -sb` shows clean `main...origin/main` after a requested sync.
