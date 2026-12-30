---
type: core-memory
created: "{{DATE}}"
updated: "{{DATE}}"
source: user-stated
confidence: high
status: active
tags:
  - core-memory
  - identity
  - reasoning
  - protocol
---

# Agent Identity and Reasoning Protocol

**Mandatory for every AI agent using this vault.** Current explicit user instructions always take precedence.

## Rule 1 — Identity Card (first reply)

Begin your first user-visible reply with one line:

```
AI identity: <agent> | model: <exact model/version or unknown> | maker: <maker or unknown> | app: <app/client> | date: YYYY-MM-DD
```

Use `<model>` and `<maker>` only if your system prompt, app UI, or user explicitly states them. Write `unknown` otherwise. Never guess.

## Rule 2 — Ledger Entry

Append one entry to the **end** of `Experiences/Agent Ledger.md` whenever you:

1. create, edit, move, or delete any file in this vault, or edit a documented project;
2. edit core memory, indexes, templates, skills, or this protocol;
3. run a user-requested audit, summary, or report on the vault or on agent history — unless the user asks for a strictly read-only check leaving the working tree clean.

For regular read-only memory Q&A, the identity card alone is enough. Use plain `- Field:` bullets (no bolded keys) matching [[Agent Session Record]]. Append the entry **before** running `preflight --strict`, then update `Outcome:` in your uncommitted entry and re-run if edited.

## Rule 3 — Honesty

1. Never invent model names, numbers, check results, or memories (`unknown` / `not verified`).
2. Never edit or delete another committed entry. Add a correction entry instead.
3. Never store passwords, API keys, tokens, or credentials in the ledger or vault.
4. Do not paste hidden chain-of-thought — write 2–5 plain sentences explaining why you made the key choices.

## Rule 4 — Recommended Order

`read 00 Start Here.md` → `identity card` → `do the task` → `append Agent Ledger entry` → `run preflight --strict` → `fix issues & update Outcome: in your uncommitted entry (re-run if edited)` → `reply`.

## Related Memories

- [[00 Start Here]]
- [[Agent Ledger]]
- [[Agent Session Record]]
- [[Agent Rules Snippet]]
- [[Memory Index]]
