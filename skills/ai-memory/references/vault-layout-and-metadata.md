# AI-mem Vault Layout, Metadata & Note Creation

Reference for the `ai-memory` skill (`<VAULT_PATH>`, defaulting to `AI_MEM_VAULT` or `~/AI-mem`). Keep rules aligned with `00 Start Here.md` and `check_vault.{py,ps1}`.

## Directory Map

- `00 Start Here.md` — Mandatory rules, Step 0 identity rules, pre-finish checklist, retrieval priorities, metadata standard.
- `AGENTS.md` — Vault-root short rule file auto-loaded by coding agents that read `AGENTS.md`.
- `Memory Index.md` — Central navigation directory across all categories, active projects, indexes, and templates.
- `Inbox.md` — Temporary staging area (`Unprocessed Captures`) for items awaiting triage.
- `Memory Changelog.md` — Chronological log (newest `## YYYY-MM-DD` at the **top**).
- `Core Memory/` — Stable user profile, preferences, goals, communication style, important context, and `Agent Identity and Reasoning Protocol.md`.
- `Projects/` — `Project Index.md` plus one folder per active project (`Overview.md`, `Context.md`, `Decisions.md`, `Tasks and Progress.md`, optional `References/`). Keep project-specific details out of `Core Memory/`.
- `Knowledge/` — `Knowledge Index.md`, `Concepts/`, `Research/`, `Technical Knowledge/`, and `General Information/`.
- `Experiences/` — `Agent Ledger.md` (append-only, newest at the **end**), `Session Summaries/`, `Lessons Learned/`, and `Past Events/`.
- `Procedures/` — `Procedure Index.md`, `Workflows/`, `Instructions/`, and `Troubleshooting/`.
- `Decisions/` — `Decision Index.md` and `Decision Records/`.
- `Entities/` — `People/`, `Organizations/`, and `Tools and Services/`.
- `Archive/` — `Outdated Memories/` and `Completed Projects/`.
- `Templates/` — `General Memory.md`, `Session Summary.md`, `Project.md`, `Decision Record.md`, `Research Note.md`, `Procedure.md`, `Lesson Learned.md`, `Agent Session Record.md`, `Agent Rules Snippet.md`.

## Retrieval Priorities

| Task | Entry Point |
|---|---|
| Agent identity, rules, audit trail | `Core Memory/Agent Identity and Reasoning Protocol.md`, `Experiences/Agent Ledger.md` |
| Understanding the user | `Core Memory/` (`Profile.md`, `Preferences.md`, `Communication Style.md`, `Goals and Objectives.md`, `Important Context.md`) |
| Continuing a project | `Projects/Project Index.md` → `Projects/<Project Name>/` |
| Technical / factual lookup | `Knowledge/Knowledge Index.md` |
| Past work / lessons | `Experiences/` (`Session Summaries/`, `Lessons Learned/`, `Past Events/`, `Agent Ledger.md`) |
| Recurring tasks / runbooks | `Procedures/Procedure Index.md` |
| Past decisions & rationale | `Decisions/Decision Index.md` |
| People, orgs, tools | `Entities/` |

## Frontmatter Standard

Every non-template `.md` note requires all 6 fields (plus `tags: []` recommended):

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

- **`type`** (24 allowed values): `note`, `knowledge`, `technical-knowledge`, `research`, `entity`, `general-memory`, `project`, `project-context`, `project-decisions`, `project-tasks`, `project-reference`, `decision`, `lesson`, `lesson-learned`, `past-event`, `session`, `procedure`, `core-memory`, `index`, `changelog`, `inbox`, `system`, `ledger`, `template`.
- **`created`, `updated`:** `YYYY-MM-DD`, never in the future, `updated >= created`. Refresh `updated` on every edit.
- **`source`:** `user-stated`, `agent-observed`, `research`, or `agent-inferred` (never present inferences as facts).
- **`confidence`:** `high`, `medium`, or `low`.
- **`status`:** `active`, `archived`, `superseded`, or `draft`.
- **`Templates/`:** Skeletons must include all 6 required keys; empty values are allowed only inside `Templates/`.

## Creating Notes by Category

- **Session Summaries (`Experiences/Session Summaries/`):** Template `Templates/Session Summary.md`, named `YYYY-MM-DD - Topic Summary.md`. Only create when the session produced durable work, discoveries, or state changes.
- **Lessons Learned (`Experiences/Lessons Learned/`):** Template `Templates/Lesson Learned.md` — non-obvious bugs, root causes, what worked/failed, and how to reuse the lesson.
- **Decision Records (`Decisions/Decision Records/`):** Template `Templates/Decision Record.md` — decision, context, reasoning, alternatives, consequences, `status`. Register in `Decisions/Decision Index.md` (and project `Decisions.md` if project-scoped).
- **Procedures (`Procedures/Workflows/`, `Instructions/`, `Troubleshooting/`):** Template `Templates/Procedure.md` — prerequisites, exact steps, expected outcome, common problems. Register in `Procedures/Procedure Index.md`.
- **Knowledge (`Knowledge/Research/`, `Technical Knowledge/`, `Concepts/`, `General Information/`):** Template `Templates/Research Note.md` or `Templates/General Memory.md` — cite verified sources/dates. Register in `Knowledge/Knowledge Index.md`.
- **Entities (`Entities/People/`, `Organizations/`, `Tools and Services/`):** Template `Templates/General Memory.md` — concise factual profile, no secrets or unneeded PII.
- **Projects (`Projects/<Project Name>/`):** Template `Templates/Project.md` for `Overview.md`, plus `Context.md`, `Decisions.md`, `Tasks and Progress.md`. Register in `Projects/Project Index.md` and `Memory Index.md` and update `Active Projects (N)` in both.
- **Inbox Triage (`Inbox.md`):** Move processed captures into their proper folder/note, link them from the right index, clear them from `Unprocessed Captures`, and note meaningful additions in `Memory Changelog.md`.
