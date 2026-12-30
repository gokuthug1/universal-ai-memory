---
name: grill-me+
description: >-
  Proactively interview the user before building when a task is ambiguous,
  architectural, high-stakes, irreversible, or has multiple viable design
  branches that cannot be resolved from the codebase or AI Memory Vault.
  Also triggers whenever the user invokes /grill-me+ or asks to be grilled.
  Skip on clear, small, reversible, or fully specified tasks.
---

# `grill-me+` — Adaptive Pre-Build Interview

Resolve real design ambiguity **before** writing code or changing files, without slowing down clear tasks.

## 1. Decide Whether to Grill (Gate)

**Grill proactively when ANY of these hold:**
- Multiple viable architectures, UX directions, or trade-offs exist and the user didn't pick one.
- The action is high-stakes or hard to undo (deletes, migrations, schema/contract changes, publishing, auth/security, spending money).
- Requirements conflict, feel incomplete, or depend on unstated user taste/priorities.
- The user invokes `/grill-me+` or asks to align/clarify first.

**Do NOT grill when:**
- The task is clear, small, reversible, or already has an explicit spec.
- The answer can be found by inspecting the repo, local files, or your AI Memory Vault (`AI_MEM_VAULT` / `~/AI-mem`) — always check those **first**.
- It is a quick factual lookup or pure read-only Q&A.

## 2. Scale the Interview to the Task

- **Quick Check (1–2 questions):** Minor fork or missing detail → lock it in fast, then proceed.
- **Branch Walk (3–8+ questions):** Major build, overhaul, or architecture → walk down the decision tree, resolving parent choices before dependent details.

## 3. Question Rules

1. **One question at a time.** Don't dump a wall of questions.
2. **Lead with `(Recommended)`.** Put your best recommendation first with a short reason/trade-off.
3. **Use structured choices when available.** Use your harness's question-picker tool; otherwise use plain numbered options in chat.
4. **Stay honest and flexible.** Don't invent preferences or fake certainty. Stop immediately if the user says *"just build it"* or picks defaults, and note any remaining assumptions.

## 4. Close Cleanly

- Once shared understanding is reached, summarize the locked-in decisions in 3–6 bullets and confirm before executing (unless the user already told you to go ahead).
- If a **durable** preference or cross-project architectural decision surfaced (not one-off trivia), record it in the AI Memory Vault (`Core Memory/Preferences.md` or `Decisions/Decision Records/`) following `ai-memory`.
