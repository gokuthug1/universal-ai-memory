# Contributing to Universal AI Memory Kit

Thanks for helping improve this starter kit!

## Ground Rules

1. **Zero personal data or secrets.** Never commit usernames, home paths, emails, API keys, tokens, cookies, drive IDs, or private project names.
2. **Keep `skills/ai-memory/SKILL.md` concise.** Put bulky schemas, layout tables, or error codes inside `skills/ai-memory/references/` (progressive disclosure).
3. **Maintain Python + PowerShell parity.** Any behavioral change to `check_vault.py`, `preflight.py`, `install_hooks.py`, `install_skills.py`, `ledger_report.py`, `ai_mem_doctor.py`, or `init_vault.py` should be mirrored in its `.ps1` counterpart (Windows PowerShell 5.1+ compatible, zero external modules).
4. **Use LF line endings** (enforced via `.gitattributes`; required for Git shell hooks).
5. **Skill naming (`agentskills.io` / `skills.sh`).** Most tools accept `grill-me+`, but if a registry enforces strict `[a-z0-9-]+`, pass `--skill` or open an issue before renaming globally so existing users aren't broken.

## Adding Support for a New AI Tool

1. Add the tool's real, verified global skill directory to:
   - `skills/ai-mem-sync/scripts/install_skills.py` (`iter_targets`)
   - `skills/ai-mem-sync/scripts/install_skills.ps1` (`Get-Targets`)
   - `README.md` (if widely used)
2. Always copy **real files** (never symlinks/junctions) so harnesses with symlink root guards load them cleanly.
3. Users installing to a non-standard folder today can already use `--target-dir` (Python) or `-TargetDir` (PowerShell) without editing the script.

## Running Checks Before Opening a PR

**Python (all platforms):**
```bash
python skills/ai-mem-sync/scripts/test_check_vault.py
python skills/ai-mem-sync/scripts/init_vault.py --vault /tmp/test-ai-mem --no-hooks
python skills/ai-mem-sync/scripts/preflight.py /tmp/test-ai-mem --strict
```

**PowerShell 5.1+ (Windows):**
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File skills\ai-mem-sync\scripts\test_check_vault.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File skills\ai-mem-sync\scripts\init_vault.ps1 -Vault "$env:TEMP\test-ai-mem" -NoHooks
powershell -NoProfile -ExecutionPolicy Bypass -File skills\ai-mem-sync\scripts\preflight.ps1 -Vault "$env:TEMP\test-ai-mem" -Strict
```

Please confirm there are zero personal strings or secrets in `git diff` before submitting your PR.
