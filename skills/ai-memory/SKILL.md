---
name: ai-memory
description: >-
  Read, search, create, update, organize, and maintain persistent cross-session
  memories in the user's Markdown/Obsidian AI Memory Vault ($AI_MEM_VAULT or
  ~/AI-mem). Also enforces the mandatory identity card, append-only Agent
  Ledger, and preflight check.
---

# AI Memory Vault (`<VAULT_PATH>`)

Use your configured AI Memory Vault (resolve CLI arg → `AI_MEM_VAULT` env var → `~/AI-mem`) as the single shared external memory vault. Never create a duplicate vault or secondary memory database.

- For full folder layout, metadata schema, allowed `type` values, and note-creation guides, read [references/vault-layout-and-metadata.md](./references/vault-layout-and-metadata.md).
- For the exact ledger format, checker error/warning codes, hooks, and cross-app commands, read [references/checks-and-ledger.md](./references/checks-and-ledger.md).

---

## 0. Mandatory Startup, Identity & Ledger Workflow

Full protocol: `Core Memory/Agent Identity and Reasoning Protocol.md`.

1. **Identity card (first reply):** Start your first user-visible reply with one line:
   `AI identity: <agent> | model: <exact model/version or unknown> | maker: <maker or unknown> | app: <app/client> | date: YYYY-MM-DD`
   State `<model>`/`<maker>` only from your system prompt, app UI, or user — never guess (`unknown` otherwise).
2. **When a ledger entry is required:** Append one entry to the **end** of `Experiences/Agent Ledger.md` (template: `Templates/Agent Session Record.md`) whenever you:
   - create, edit, move, or delete any file in the vault, or change a project the vault documents;
   - edit core memory, indexes, templates, skills, or the protocol;
   - run a user-requested audit, summary, or report on the vault or on agent history — unless the user asks for a strictly read-only check leaving the working tree clean (in which case skip the write and state why).
   For regular read-only memory Q&A, the identity card alone is enough.
3. **Exact order (avoids `--strict` deadlock with the git-aware `[LEDGER]` check):**
   `read 00 Start Here.md (+ Protocol)` → `identity card` → `do the task` → `append Agent Ledger entry (plain "- Field:" bullets, no bolded keys)` → `run preflight --strict` → `fix errors/warnings & update Outcome: in your uncommitted entry (re-run if edited)` → `reply`
4. **Honesty:** Never invent memories, model names, numbers, or check results (`unknown` / `not verified`). Never edit or delete another committed entry. Never store secrets anywhere in the vault or ledger. If blocked or out of room, still append an entry with `Outcome: partial` or `failed`.
5. **Preflight command (Python, or PowerShell fallback if Python is unavailable):**
   ```powershell
   # Python
   python "<SCRIPTS_DIR>/preflight.py" "<VAULT_PATH>" --strict
   # PowerShell 5.1+ (no Python required)
   powershell -NoProfile -ExecutionPolicy Bypass -File "<SCRIPTS_DIR>\preflight.ps1" -Vault "<VAULT_PATH>" -Strict
   ```
   *(If `ai-mem-sync` is installed beside this skill, `<SCRIPTS_DIR>` is `../ai-mem-sync/scripts`.)*

---

## 1. Selective Retrieval & Search

Do not load the entire vault into context:
1. Read `<VAULT_PATH>/00 Start Here.md` and `<VAULT_PATH>/Memory Index.md`.
2. Open only the relevant category index (`Projects/Project Index.md`, `Knowledge/Knowledge Index.md`, `Procedures/Procedure Index.md`, `Decisions/Decision Index.md`) or target notes, then follow `[[wikilinks]]`.
3. Before creating a note or asking the user to repeat documented facts, search the vault:
   - `rg -n "<term>" "<VAULT_PATH>"`
   - PowerShell fallback: `Get-ChildItem -LiteralPath "<VAULT_PATH>" -Recurse -Filter "*.md" | Select-String -Pattern "<term>"`
   - POSIX fallback: `grep -rn "<term>" "<VAULT_PATH>" --include="*.md"`
4. If a fact is not in the vault, say so plainly rather than guessing. Current explicit user instructions always override stored memories.

---

## 2. Core Write, Link & Maintenance Rules

- **Curate, don't dump:** Save only durable knowledge (preferences, project state, reusable workflows, discoveries, decisions). Stage uncertain quick captures in `Inbox.md` under `Unprocessed Captures`.
- **Update in place:** Edit existing notes instead of duplicating them; refresh `updated: YYYY-MM-DD` (`updated >= created`, never a future date).
- **Frontmatter (all 6 required on non-template notes):** `type`, `created`, `updated`, `source`, `confidence`, `status` (plus `tags: []`). Read the matching template in `Templates/` first; templates keep values blank. Full `type` list: [references/vault-layout-and-metadata.md](./references/vault-layout-and-metadata.md).
- **Historical logs are immutable:** Never rewrite historical entries in `Experiences/Session Summaries/`, `Memory Changelog.md`, or committed `Experiences/Agent Ledger.md` entries; add a dated correction line or new entry instead.
- **Wikilinks:** Markdown notes use `[[Note Name]]`; non-Markdown files include their extension (e.g., `[[notes.txt]]`). Repeated project filenames (`Overview`, `Context`, `Decisions`, `Tasks and Progress`) **must** use vault-relative paths with aliases: `[[Projects/MyApp/Overview|MyApp]]` (bare `[[Overview]]` triggers `[AMBIGUOUS]`).
- **Keep indexes, counts & changelog synced:** Register new/moved/archived notes in the right category index and `Memory Index.md`. Update `Active Projects (N)` in `Projects/Project Index.md` and `— N Active Projects` in `Memory Index.md` when adding/removing a project folder. Add changelog entries at the **top** of `Memory Changelog.md` under `## YYYY-MM-DD` (opposite of `Experiences/Agent Ledger.md`, which appends at the **end**).
- **Archiving & forget requests:** Check incoming links before moving stale notes to `Archive/Outdated Memories/` or completed projects to `Archive/Completed Projects/`, update `status` (`archived`/`superseded`) and links, and log in `Memory Changelog.md`. Honor user requests to correct or forget information immediately.
- **Git & backup boundary:** Do **not** commit, push, or upload backups unless requested. Use `/ai-mem-sync` (`../ai-mem-sync/SKILL.md`) when the user asks to sync or back up.
