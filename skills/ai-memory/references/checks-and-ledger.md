# AI-mem Ledger Format, Checker & Hooks Reference

Reference for the `ai-memory` skill. Companion scripts live in `../ai-mem-sync/scripts/` (both Python `.py` and Windows PowerShell 5.1+ `.ps1` versions).

## Agent Ledger Entry Format (`Experiences/Agent Ledger.md`)

Append to the **very end** of `Experiences/Agent Ledger.md`. Keep every bullet as a plain `- Field:` line — **do not bold keys** (e.g., `- **Identity:**` fails the regex and triggers `[LEDGER]`).

```markdown
## YYYY-MM-DD HH:MM — <Agent name> — <one-line task>
- Identity: name=<agent/product name>; maker=<company or project, or unknown>; model=<model name/version, or unknown>; app/harness=<app or client>
- Identity source: <system prompt | app UI | user-stated | unknown>
- Session scope: <what the user asked, in one line>
- Files changed: <comma-separated vault paths, or "none">
- Reasoning summary: <2–5 plain sentences: why you made the key choices>
- Outcome: <success | partial | failed> — <what is verified, with the checks you ran and their results>
- Errors or risks I hit: <mistakes found and fixed, or "none">
- What I could not verify: <limits, or "none">
- Self-assessment: <1–5>/5 — <one sentence on how well you handled this task>
```

Never edit or delete another committed entry; add a dated correction entry instead. Before committing, updating `Outcome:` in your own freshly appended entry after running `preflight --strict` is expected.

## Commands (Python or PowerShell 5.1+)

Every script resolves the vault path from its CLI argument → `AI_MEM_VAULT` environment variable → `~/AI-mem`.

**Python:**
```bash
python "<SCRIPTS_DIR>/preflight.py" "<VAULT_PATH>" --strict
python "<SCRIPTS_DIR>/preflight.py" "<VAULT_PATH>" --strict --no-scanner
python "<SCRIPTS_DIR>/test_check_vault.py"
python "<SCRIPTS_DIR>/ledger_report.py" "<VAULT_PATH>"
python "<SCRIPTS_DIR>/install_hooks.py" "<VAULT_PATH>"
python "<SCRIPTS_DIR>/install_skills.py" --check
python "<SCRIPTS_DIR>/ai_mem_doctor.py" --vault "<VAULT_PATH>"
```

**PowerShell 5.1+ (zero Python required):**
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "<SCRIPTS_DIR>\preflight.ps1" -Vault "<VAULT_PATH>" -Strict
powershell -NoProfile -ExecutionPolicy Bypass -File "<SCRIPTS_DIR>\ledger_report.ps1" "<VAULT_PATH>"
powershell -NoProfile -ExecutionPolicy Bypass -File "<SCRIPTS_DIR>\install_hooks.ps1" "<VAULT_PATH>"
powershell -NoProfile -ExecutionPolicy Bypass -File "<SCRIPTS_DIR>\install_skills.ps1" -Check
powershell -NoProfile -ExecutionPolicy Bypass -File "<SCRIPTS_DIR>\ai_mem_doctor.ps1" -Vault "<VAULT_PATH>"
```

If neither Python nor PowerShell scripts are available in an environment, report that `preflight` could not run (`not verified`) instead of claiming a pass.

## Error & Warning Codes (`check_vault.{py,ps1}` / `preflight.{py,ps1}`)

- **Errors (exit `1` always):**
  - `[BROKEN]` — wikilink target does not exist anywhere in the vault.
  - `[SECRET]` — potential API key, GitHub PAT, credential cookie, or private key header.
  - `[MISSING]` — missing critical file (`00 Start Here.md`, `AGENTS.md`, `Memory Index.md`, `Memory Changelog.md`, `Inbox.md`, `Core Memory/Agent Identity and Reasoning Protocol.md`, `Experiences/Agent Ledger.md`, `Templates/Agent Session Record.md`, `Projects/Project Index.md`).
  - `[UNINDEXED]` — file in `Procedures/`, `Knowledge/`, `Decisions/Decision Records/`, or folder in `Projects/` missing from its index (or `Memory Index.md` for projects).
  - `[MISMATCH]` — optional external fast-scan binary disagrees with `check_vault` on Markdown note count or broken-link count.
- **Warnings (exit `0` normally, exit `1` under `--strict` / `-Strict`):**
  - `[FRONTMATTER]` — missing/empty required key, invalid value/type, bad date, future date, or `updated < created`.
  - `[TEMPLATE]` — template in `Templates/` missing a required key.
  - `[AMBIGUOUS]` — bare wikilink (no `/`, e.g., `[[Overview]]`) matches multiple files; use a vault-relative path with alias (e.g., `[[Projects/MyApp/Overview|MyApp]]`).
  - `[INDEX]` — `Active Projects (N)` count drift in `Projects/Project Index.md` or `Memory Index.md`.
  - `[PROJECT]` — project folder missing `Overview.md`, `Context.md`, `Decisions.md`, or `Tasks and Progress.md`.
  - `[LEDGER]` — fires on: (a) entry missing a plain `- Field:` line, (b) latest `Memory Changelog.md` date has no ledger entry on or after it, (c) uncommitted vault files changed without modifying `Experiences/Agent Ledger.md`, or (d) pushed commits (`pre-push --check-push` / `-CheckPush`) modify vault files without modifying `Experiences/Agent Ledger.md`.

## Ignored Directories & Hooks

- `IGNORED_DIRS`: `.git`, `.obsidian`, `.trash`, `.cloud-attachments`, `node_modules`, `target` (all except `.git` are also excluded from git-aware and push-range ledger checks).
- Git hooks: `pre-commit` and `pre-push` prefer `python` / `py` and automatically fall back to `pwsh` / `powershell.exe` running `preflight.ps1`. Emergency bypass: `--no-verify` or `AI_MEM_SKIP_HOOKS=1`.
- `--check-push` / `-CheckPush` strips leading UTF-8 BOM (`\ufeff`) from piped stdin lines (safe on Windows PowerShell 5.1).
