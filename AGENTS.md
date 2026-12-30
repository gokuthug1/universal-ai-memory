# AGENTS.md

This repository is a blank, model-agnostic **AI Memory Vault** starter kit (`SKILL.md` standard).

- Keep all files strictly generic: never commit personal names, emails, secrets, tokens, API keys, or machine-specific paths.
- Keep `skills/ai-memory/SKILL.md` concise; put detailed schemas and checker documentation inside `skills/ai-memory/references/`.
- Keep Python (`.py`) and PowerShell 5.1+ (`.ps1`) scripts functionally aligned so users can run checks with or without Python installed.
- Before finishing any edit to the scripts or `vault-template/`, run `python skills/ai-mem-sync/scripts/test_check_vault.py` and test `preflight.ps1 -Strict` on a freshly initialized temporary vault.
