---
type: system
created: "{{DATE}}"
updated: "{{DATE}}"
source: user-stated
confidence: high
status: active
tags:
  - system
  - agents
  - identity
---

# AGENTS.md — AI Memory Vault Rules

Coding agents that read `AGENTS.md` load these rules automatically in this workspace. Full protocol: [[Agent Identity and Reasoning Protocol]].

## Mandatory Steps

1. Read `00 Start Here.md` and `Core Memory/Agent Identity and Reasoning Protocol.md` before changing anything in this vault.
2. Start your first user-visible reply with one line:
   `AI identity: <agent> | model: <exact model/version or unknown> | maker: <maker or unknown> | app: <app/client> | date: YYYY-MM-DD`
   State `<model>`/`<maker>` only from your system prompt, app UI, or the user — never guess (`unknown` otherwise).
3. Append **one** entry to the end of `Experiences/Agent Ledger.md` (format: `Templates/Agent Session Record.md`, plain `- Field:` bullets with no bolding) whenever you create, edit, move, or delete any vault file, edit core memory/indexes/templates/skills/protocol, change a documented project, or run a requested vault/history audit (skip only if the user asks for zero file changes). Never edit another committed entry or store secrets.
4. After appending the ledger entry, run preflight before finishing (Python or PowerShell 5.1+):
   - Python: `python "<SCRIPTS_DIR>/preflight.py" "<VAULT_PATH>" --strict`
   - PowerShell: `powershell -NoProfile -ExecutionPolicy Bypass -File "<SCRIPTS_DIR>\preflight.ps1" -Vault "<VAULT_PATH>" -Strict`
   Fix any error/warning, update `Outcome:` in your uncommitted entry if needed, and re-run if edited.
5. For regular read-only memory Q&A, the identity card alone is enough.

## Hard Rules

- Never invent memories, model names, numbers, or check results (`unknown` / `not verified`).
- Current explicit user instructions override stored memory.
- Never store secrets (passwords, API keys, tokens, private credentials) in the vault or ledger.
- Keep project-specific content in `Projects/`; keep `Active Projects (N)` counts synced.
- Every non-template note requires `type`, `created`, `updated`, `source`, `confidence`, `status`.
