# Universal AI Memory Kit (`SKILL.md`)

A blank, privacy-clean, model-agnostic **persistent memory system** for AI coding agents and assistants — built on the open [agentskills.io](https://agentskills.io) `SKILL.md` standard and Obsidian-compatible Markdown.

It works across **Antigravity / Gemini CLI, Claude Code, OpenAI Codex, OpenCode, Oh My Pi (`omp`), Hermes Agent, Cursor, Windsurf, Copilot**, and plain chat apps — and ships with **both Python (`.py`) and zero-dependency Windows PowerShell 5.1+ (`.ps1`) scripts** so it runs even when Python is not installed.

## What's Inside

- **`skills/ai-memory/`** — Slim progressive-disclosure skill (`SKILL.md` + `references/`) enforcing:
  - One-line AI identity card (`AI identity: <agent> | model: <exact or unknown> | maker: <maker or unknown> | app: <app> | date: YYYY-MM-DD`)
  - Append-only **Agent Ledger** (`Experiences/Agent Ledger.md`) with honest outcomes, errors, limits, and self-assessment
  - Unified write order (append ledger entry **before** running `preflight --strict` so git-aware gates never deadlock)
  - Selective retrieval, YAML frontmatter standard, disambiguated wikilinks, and immutable historical logs
- **`skills/ai-mem-sync/`** — Integrity checker, preflight gate, Git hooks (`pre-commit` + `pre-push` with `--check-push` / `-CheckPush` and automatic Python → PowerShell fallback), Agent Ledger scorecard, cross-tool skill installer, ecosystem drift doctor, local drive/USB backup (`backup_local.{py,ps1}`), and vault initializer — in **both `.py` and `.ps1`**.
- **`skills/ai-mem-refresh/`** — Gated vault, tool, and script "peak" refresh skill (Pre-Gate 1: ask current scope vs. full PC-wide scan; Pre-Gate 2: dry-run audit report and wait for approval before changing anything).
- **`skills/grill-me+/`** — Adaptive pre-build interview skill that proactively asks clarifying questions only when a task is ambiguous, architectural, high-stakes, or hard to undo (and skips clear/small/reversible tasks).
- **`vault-template/`** — A completely blank starter Obsidian vault ready to initialize.

## Quick Start

### 1. Initialize your blank vault

**With PowerShell (Windows, no Python needed):**
```powershell
.\skills\ai-mem-sync\scripts\init_vault.ps1 -Vault "$HOME\AI-mem"
```

**With Python (Windows / macOS / Linux):**
```bash
python skills/ai-mem-sync/scripts/init_vault.py --vault "$HOME/AI-mem"
```

Set `AI_MEM_VAULT` to your vault path if you don't use the default `~/AI-mem` (every script checks CLI argument → `AI_MEM_VAULT` → `~/AI-mem`).

### 2. Install the skills into your AI tools

**Via [`skills.sh`](https://skills.sh) (once published on GitHub):**
```bash
npx skills add <your-github-username>/universal-ai-memory
```

**Or locally with real file copies (recommended — avoids symlink issues on Windows/Hermes):**
```powershell
# PowerShell (no Python needed)
.\skills\ai-mem-sync\scripts\install_skills.ps1
.\skills\ai-mem-sync\scripts\install_skills.ps1 -Check

# Python
python skills/ai-mem-sync/scripts/install_skills.py
python skills/ai-mem-sync/scripts/install_skills.py --check
```

### 3. Verify your vault & Git hooks

```powershell
# PowerShell (no Python needed)
.\skills\ai-mem-sync\scripts\preflight.ps1 -Vault "$HOME\AI-mem" -Strict
.\skills\ai-mem-sync\scripts\ledger_report.ps1 "$HOME\AI-mem"
.\skills\ai-mem-sync\scripts\ai_mem_doctor.ps1 -Vault "$HOME\AI-mem"

# Python
python skills/ai-mem-sync/scripts/preflight.py "$HOME/AI-mem" --strict
python skills/ai-mem-sync/scripts/ledger_report.py "$HOME/AI-mem"
python skills/ai-mem-sync/scripts/ai_mem_doctor.py --vault "$HOME/AI-mem"
```

### Local Drive / USB / External HDD Backup

```powershell
# PowerShell (no Python needed)
.\skills\ai-mem-sync\scripts\backup_local.ps1 -ListDrives
.\skills\ai-mem-sync\scripts\backup_local.ps1 E: -IncludeSkills

# Python (Windows / macOS / Linux)
python skills/ai-mem-sync/scripts/backup_local.py --list-drives
python skills/ai-mem-sync/scripts/backup_local.py E: --include-skills
```

### 4. Wire up global instruction files (optional)

Copy the block from `vault-template/Templates/Agent Rules Snippet.md` into your tool's global rule file (for example `~/.gemini/AGENTS.md`, `~/.codex/AGENTS.md`, `~/.claude/CLAUDE.md`, `~/.config/opencode/AGENTS.md`, `~/.agents/AGENTS.md`, or Hermes `SOUL.md`), replacing `<VAULT_PATH>` with your vault path.

## Publishing to GitHub & Skill Registries

1. Create a public GitHub repository and push this folder as-is (confirm zero personal data first).
2. The `skills/<name>/SKILL.md` layout works out of the box with:
   - **`skills.sh`** (`npx skills add <owner>/<repo>`)
   - **`askill.sh`** (`askill add gh:<owner>/<repo>@ai-memory`)
   - **`AgenticSkills.io`** / **[agentskills.io](https://agentskills.io)** specification directories
3. **Note on `grill-me+`:** Some strict registries validate skill names against `[a-z0-9-]+` only. If a registry rejects the `+`, rename `skills/grill-me+` to `skills/grill-me-plus` and update `name:` inside `SKILL.md` and `SHARED_SKILLS` in `install_skills.{py,ps1}`.

## Security & Privacy

- Never store passwords, API keys, tokens, cookies, or private credentials in the vault or `Experiences/Agent Ledger.md`.
- `check_vault.{py,ps1}` scans for common token/key patterns (`[SECRET]`), but automated regexes never catch everything — review before committing or publishing.
- Emergency hook bypass: `git commit --no-verify` or `AI_MEM_SKIP_HOOKS=1` (use only in emergencies).

## License

MIT — see [LICENSE](LICENSE).
