---
name: ai-mem-refresh
description: >-
  Run a gated refresh and "peak" quality audit across the user's AI Memory Vault
  ($AI_MEM_VAULT or ~/AI-mem), installed AI tools, shared skills, and scripts
  (checking native interop, staleness, drift, and whether scripts need real
  upgrades or are already at peak). Always executes two pre-gates before
  editing: (1) ask current-scope vs. full PC-wide scan, and (2) present a
  dry-run audit report and wait for approval.
---

# `ai-mem-refresh` — Gated Vault, Tool & Script Peak Refresh

Keep your AI Memory Vault (CLI arg → `AI_MEM_VAULT` → `~/AI-mem`), installed AI tools, shared skills, and companion scripts working together seamlessly — **without** unnecessary churn or unapproved edits.

> **Definition of "peak":** Every script works together natively and flawlessly (Python + PowerShell 5.1+ parity, single source of truth, passing regression tests, zero drift, clean error handling), so **no further changes, updates, or improvements are genuinely necessary**. If something is already at peak, say so explicitly and leave it untouched.

---

## Pre-Gate 1 — Ask Scan Scope *(Mandatory, Before Scanning)*

Before scanning directories or running deep audits, ask the user (using your harness's question-picker tool when available, otherwise plain numbered choices):

1. **(Recommended) Current tracked scope** — Audit the vault, canonical skills folder (plus synced tool copies/rule files), and already-documented project folders.
2. **Full PC-wide scan** — Also scan user project directories, dotfiles, and `PATH` CLIs to find undocumented projects, newly installed AI tools, orphaned skills, or outdated notes.

**Safety boundary (both modes):** Never read `.env`, credential/token files, browser profiles, private keys, or unrelated personal files. Read-only discovery only during the scan.

---

## Pre-Gate 2 — Dry-Run Audit & Approval *(Mandatory, Before Editing)*

Run the read-only baseline first (Python, or PowerShell 5.1+ fallback when Python is unavailable):
```bash
# Python
python "<SCRIPTS_DIR>/ai_mem_doctor.py" --vault "<VAULT_PATH>"
python "<SCRIPTS_DIR>/test_check_vault.py"
```
```powershell
# PowerShell 5.1+ (Windows, no Python required)
powershell -NoProfile -ExecutionPolicy Bypass -File "<SCRIPTS_DIR>\ai_mem_doctor.ps1" -Vault "<VAULT_PATH>"
powershell -NoProfile -ExecutionPolicy Bypass -File "<SCRIPTS_DIR>\test_check_vault.ps1"
```

Inspect:
- **Native script interop:** Do `check_vault`, `preflight`, `install_hooks`, `install_skills`, `ledger_report`, `ai_mem_doctor`, `init_vault`, and Git hooks share one rule authority and interoperate cleanly across `.py`, `.ps1`, and `sh` (BOM safety, exit codes, JSON schemas, line endings)?
- **Peak assessment:** Classify each script, skill, and rule file honestly as:
  - **Fix needed** (real bug, broken interop, drift, failing test, stale path/claim)
  - **Meaningful improvement** (clear reliability, parity, coverage, or ergonomics gain)
  - **Already at peak — leave alone** (no real change warranted)
- **Vault accuracy:** Stale project versions, finished "pending" items, archive candidates, count drift, unindexed notes, missing/stale cross-app rules, and (in PC-wide mode) newly discovered tools/projects worth documenting.
- **Git status:** Report uncommitted/unpushed changes across tracked repos (do **not** commit/push/backup automatically).

Present a concise **Dry-Run Audit Report** grouped by those three labels, then **stop and ask for approval** on which items to apply (and whether to run `/ai-mem-sync` afterward).

---

## Main Refresh *(Only After Explicit Approval)*

1. **Apply approved upgrades completely:** Update the full necessary file(s) — keep `.py` and `.ps1` counterparts aligned, avoid half-baked patches, and leave components already marked at peak untouched.
2. **Sync skills & hooks (if changed):** Run `install_skills.{py,ps1}` and `install_hooks.{py,ps1}`.
3. **Update vault records (if vault changed):** Refresh modified notes' `updated: YYYY-MM-DD`, update indexes/`Active Projects (N)` counts, add a dated bullet at the **top** of `Memory Changelog.md`, and append an entry (plain `- Field:` bullets, no bolded keys) to the **end** of `Experiences/Agent Ledger.md` **before** running the final `preflight --strict`.
4. **Re-verify everything changed:** Re-run `test_check_vault.py`, `test_check_vault.ps1`, `install_skills.{py,ps1} --check`, `preflight.{py,ps1} --strict`, and `ai_mem_doctor.{py,ps1}`. Update `Outcome:` in your uncommitted ledger entry (and re-run `preflight --strict` if edited).
5. **Close cleanly:** Run `/ai-mem-sync` only if approved. Report clearly what reached peak, what changed, what was verified, and any remaining limits.
