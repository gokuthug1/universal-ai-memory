---
type: system
created: "{{DATE}}"
updated: "{{DATE}}"
source: user-stated
confidence: high
status: active
tags:
  - system
  - rules
  - protocol
---

# 00 Start Here — Universal AI Memory Vault

This vault is a persistent, model-agnostic Markdown memory system shared across AI assistants and coding agents. Curate durable knowledge only — do not dump raw chat transcripts.

## Quick Navigation

- **Central Directory:** [[Memory Index]]
- **Identity & Reasoning Protocol (mandatory):** [[Agent Identity and Reasoning Protocol]]
- **Agent Ledger (append-only):** [[Agent Ledger]]
- **Capture Triage:** [[Inbox]]
- **Change History:** [[Memory Changelog]]
- **Workspace Rules:** `AGENTS.md`

## Step 0 — Agent Identity & Reasoning (Mandatory)

1. **Identity card — first reply:**
   `AI identity: <agent> | model: <exact model/version or unknown> | maker: <maker or unknown> | app: <app/client> | date: YYYY-MM-DD`
   Write `unknown` if your model or maker is not stated in your context or UI. Never guess.
2. **Ledger entry — required when you change anything (or run a vault/history audit):** Append one entry to the end of [[Agent Ledger]] using [[Agent Session Record]] (plain `- Field:` bullets, no bolded keys) **before** running the final vault check. Regular read-only memory Q&A only needs the identity card.
3. **Honesty:** Never invent memories, model names, numbers, or check results. Never edit or delete another committed entry. Never store secrets anywhere.

## Pre-Finish Checklist

- [ ] Identity card printed in the first reply.
- [ ] Every created/edited note has complete frontmatter (`type`, `created`, `updated`, `source`, `confidence`, `status`) and today's `updated` date.
- [ ] New notes are linked from the right index and at least one related note; `Active Projects (N)` counts match reality.
- [ ] Ledger entry appended to [[Agent Ledger]] (plain `- Field:` bullets) before running preflight — or skipped for regular read-only Q&A / zero-edit review.
- [ ] `preflight.{py,ps1}` with `--strict` / `-Strict` exits `0` (`0` errors, `0` warnings). Update `Outcome:` in your uncommitted entry and re-run if edited.

## Memory Retrieval Priorities

| Task | Entry Point |
|---|---|
| Understanding the user | [[Profile]], [[Preferences]], [[Communication Style]], [[Goals and Objectives]], [[Important Context]] |
| Agent identity, rules, audit trail | [[Agent Identity and Reasoning Protocol]], [[Agent Ledger]] |
| Continuing a project | [[Project Index]] |
| Technical / factual lookup | [[Knowledge Index]] |
| Past work / lessons | `Experiences/` (`Session Summaries/`, `Lessons Learned/`, `Past Events/`, [[Agent Ledger]]) |
| Recurring tasks / workflows | [[Procedure Index]] |
| Past decisions & rationale | [[Decision Index]] |
| People, orgs, tools | `Entities/` |

## Metadata Standard

Every non-template note requires:

```yaml
---
type: note
created: YYYY-MM-DD
updated: YYYY-MM-DD
source: agent-observed
confidence: high
status: active
tags: []
---
```

- **`type`:** `note`, `knowledge`, `technical-knowledge`, `research`, `entity`, `general-memory`, `project`, `project-context`, `project-decisions`, `project-tasks`, `project-reference`, `decision`, `lesson`, `lesson-learned`, `past-event`, `session`, `procedure`, `core-memory`, `index`, `changelog`, `inbox`, `system`, `ledger`, `template`
- **`source`:** `user-stated`, `agent-observed`, `research`, or `agent-inferred`
- **`confidence`:** `high`, `medium`, or `low`
- **`status`:** `active`, `archived`, `superseded`, or `draft`
- **`created`, `updated`:** `YYYY-MM-DD`, never in the future, `updated >= created`.

Templates in `Templates/` carry all 6 keys with values left blank for the author.
