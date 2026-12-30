---
type: template
created:
updated:
source: user-stated
confidence: high
status: active
tags:
  - template
  - agent-ledger
  - identity
---

# Agent Session Record (Template)

Copy the block below to the **end** of `Experiences/Agent Ledger.md` and fill every line using plain `- Field:` bullets (no bolded keys). Use `unknown` — never a guess — when your model or maker is not disclosed.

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
