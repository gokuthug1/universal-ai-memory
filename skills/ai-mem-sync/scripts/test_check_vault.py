#!/usr/bin/env python3
"""Permanent tests for check_vault.py (rules, ledger, git-aware check), ledger_report.py, and preflight.py.

Builds a small synthetic vault fixture in a temp folder, commits it, then copies the
fixture per test and checks each rule fires (or stays quiet). Run:
  python test_check_vault.py
Exit code 0 = all tests passed.
"""

from __future__ import annotations

import importlib.util
import io
import shutil
import subprocess
import sys
import tempfile
from contextlib import redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


cv = load("ai_mem_check_vault", "check_vault.py")
lr = load("ai_mem_ledger_report", "ledger_report.py")
pf = load("ai_mem_preflight", "preflight.py")
doc = load("ai_mem_doctor", "ai_mem_doctor.py")
inst = load("ai_mem_install_skills", "install_skills.py")


def fm(typ: str) -> str:
    return (
        "---\n"
        f"type: {typ}\n"
        "created: 2026-12-29\n"
        "updated: 2026-12-29\n"
        "source: user-stated\n"
        "confidence: high\n"
        "status: active\n"
        "tags: []\n"
        "---\n\n"
    )


LEDGER_ENTRY = (
    "## 2026-12-29 12:00 — Testy (fixture agent) — Fixture task\n\n"
    "- Identity: name=Testy; maker=Fixture; model=fixture-1; app/harness=Test Harness\n"
    "- Identity source: system prompt\n"
    "- Session scope: Create and verify the fixture vault.\n"
    "- Files changed: `Memory Changelog.md`, `Experiences/Agent Ledger.md`.\n"
    "- Reasoning summary: Built the fixture with all required notes and one valid entry so every rule has a clean baseline to start from.\n"
    "- Outcome: success — `check_vault.py` exit 0 (0 broken links, 0 warnings).\n"
    "- Errors or risks I hit: none\n"
    "- What I could not verify: none\n"
    "- Self-assessment: 4/5 — the fixture is small but complete.\n"
)


def build_fixture(root: Path) -> None:
    files = {
        "AGENTS.md": fm("system") + "# AGENTS\n\nSee [[Agent Identity and Reasoning Protocol]] and [[Agent Ledger]].\n",
        "00 Start Here.md": fm("system") + "# 00 Start Here\n\nSee [[Agent Identity and Reasoning Protocol]] and [[Agent Ledger]].\n",
        "Memory Index.md": fm("index") + "# Memory Index\n\nDirectory: [[Project Index]] (`Projects/` — 1 Active Projects)\n\n"
        "- [[Agent Identity and Reasoning Protocol]]\n- [[Agent Ledger]]\n- [[Demo Note]]\n- [[Projects/Demo/Overview|Demo]]\n",
        "Memory Changelog.md": fm("changelog") + "# Memory Changelog\n\n## 2026-12-29\n\n- Created fixture vault with [[Demo Note]].\n",
        "Inbox.md": fm("inbox") + "# Inbox\n\n_Empty._\n",
        "Core Memory/Agent Identity and Reasoning Protocol.md": fm("core-memory") + "# Protocol\n\nRules live here. See [[Agent Ledger]].\n",
        "Experiences/Agent Ledger.md": fm("ledger") + "# Agent Ledger\n\nAppend entries at the end.\n\n---\n\n" + LEDGER_ENTRY,
        "Templates/Agent Session Record.md": fm("template") + "# Template\n\nCopy the block. See [[Agent Identity and Reasoning Protocol]].\n",
        "Templates/Empty Skeleton.md": (
            "---\ntype:\ncreated:\nupdated:\nsource:\nconfidence:\nstatus: active\ntags: []\n---\n\n# Skeleton\n\nBlanks are fine in templates.\n"
        ),
        "Projects/Project Index.md": fm("index") + "# Project Index\n\n## Active Projects (1)\n\n"
        "| Project | Entry |\n|---|---|\n| **Demo** | [[Projects/Demo/Overview|Overview]] |\n",
        "Projects/Demo/Overview.md": fm("project") + "# Demo — Overview\n\n[[Projects/Demo/Context|Context]]\n",
        "Projects/Demo/Context.md": fm("project-context") + "# Demo — Context\n\nContext.\n",
        "Projects/Demo/Decisions.md": fm("project-decisions") + "# Demo — Decisions\n\nDecisions.\n",
        "Projects/Demo/Tasks and Progress.md": fm("project-tasks") + "# Demo — Tasks\n\nDone.\n",
        "Knowledge/Knowledge Index.md": fm("index") + "# Knowledge Index\n\n- [[Demo Note]] — fixture note.\n",
        "Knowledge/Research/Demo Note.md": fm("research") + "# Demo Note\n\nPlain fixture note with a [[Agent Ledger]] link.\n",
    }
    for rel, content in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8", newline="\n")
    git = ["git", "-C", str(root), "-c", "user.email=test@example.com", "-c", "user.name=Fixture", "-c", "core.autocrlf=false"]
    subprocess.run(git[:3] + ["init", "-q"], check=True, capture_output=True)
    subprocess.run(git + ["add", "-A"], check=True, capture_output=True)
    subprocess.run(git + ["commit", "-q", "-m", "fixture"], check=True, capture_output=True)


def warning_text(report: dict) -> str:
    return "\n".join(report["warnings"])


def has_warning(report: dict, needle: str) -> bool:
    return any(needle in w for w in report["warnings"])


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="ai_mem_tests_"))
    base = tmp / "base"
    base.mkdir()
    build_fixture(base)
    results: list[tuple[bool, str]] = []

    def case(name: str, mutate) -> tuple[dict, Path]:
        root = tmp / name
        shutil.copytree(base, root)
        mutate(root)
        return cv.evaluate_vault(root), root

    def check(label: str, ok: bool) -> None:
        results.append((ok, label))
        print(("PASS " if ok else "FAIL ") + label)

    try:
        # 1. Clean fixture.
        report, _ = case("clean", lambda r: None)
        check("clean fixture: no errors, no warnings", not report["has_errors"] and not report["warnings"])

        # 2. Frontmatter missing field / empty field.
        def drop_status(r):
            p = r / "Knowledge/Research/Demo Note.md"
            p.write_text(p.read_text(encoding="utf-8").replace("status: active\n", "", 1), encoding="utf-8", newline="\n")
        report, _ = case("fm_missing", drop_status)
        check("missing frontmatter field warns", has_warning(report, "[FRONTMATTER] Knowledge/Research/Demo Note.md: missing field 'status'"))

        def empty_type(r):
            p = r / "Knowledge/Research/Demo Note.md"
            p.write_text(p.read_text(encoding="utf-8").replace("type: research\n", "type:\n", 1), encoding="utf-8", newline="\n")
        report, _ = case("fm_empty", empty_type)
        check("empty frontmatter field warns", has_warning(report, "empty field 'type'"))

        def future_date(r):
            p = r / "Knowledge/Research/Demo Note.md"
            p.write_text(p.read_text(encoding="utf-8").replace("updated: 2026-12-29", "updated: 2999-01-01", 1), encoding="utf-8", newline="\n")
        report, _ = case("fm_future", future_date)
        check("future date warns", has_warning(report, "is in the future"))

        # 3. Template missing a key.
        def drop_template_key(r):
            p = r / "Templates/Agent Session Record.md"
            p.write_text(p.read_text(encoding="utf-8").replace("confidence: high\n", "", 1), encoding="utf-8", newline="\n")
        report, _ = case("tpl_missing", drop_template_key)
        check("template missing key warns with [TEMPLATE]", has_warning(report, "[TEMPLATE] Templates/Agent Session Record.md: missing field 'confidence'"))
        report, _ = case("tpl_blank", lambda r: None)
        check("template blank values are allowed", not has_warning(report, "Templates/Empty Skeleton.md"))

        # 4. Index counts.
        def bad_count(r):
            p = r / "Projects/Project Index.md"
            p.write_text(p.read_text(encoding="utf-8").replace("## Active Projects (1)", "## Active Projects (2)"), encoding="utf-8", newline="\n")
        report, _ = case("count_drift", bad_count)
        check("project count drift warns", has_warning(report, "[INDEX] Projects/Project Index.md says 2 active projects, found 1 folders"))

        def bad_memory_count(r):
            p = r / "Memory Index.md"
            p.write_text(p.read_text(encoding="utf-8").replace("1 Active Projects", "7 Active Projects"), encoding="utf-8", newline="\n")
        report, _ = case("count_drift_memory", bad_memory_count)
        check("memory index count drift warns", has_warning(report, "[INDEX] Memory Index.md says 7 active projects, found 1 folders"))

        # 5. Ledger checks.
        def wrong_ledger_date(r):
            p = r / "Experiences/Agent Ledger.md"
            p.write_text(p.read_text(encoding="utf-8").replace("## 2026-12-29 12:00", "## 2026-12-28 12:00"), encoding="utf-8", newline="\n")
        report, _ = case("ledger_date", wrong_ledger_date)
        check("stale ledger date warns", has_warning(report, "[LEDGER] no agent ledger entry for the latest changelog date 2026-12-29"))

        def missing_ledger_line(r):
            p = r / "Experiences/Agent Ledger.md"
            text = p.read_text(encoding="utf-8")
            text = "\n".join(line for line in text.splitlines() if not line.startswith("- Reasoning summary:")) + "\n"
            p.write_text(text, encoding="utf-8", newline="\n")
        report, _ = case("ledger_line", missing_ledger_line)
        check("ledger missing line warns", has_warning(report, "is missing line 'Reasoning summary:'"))

        # 6. Git-aware ledger rule.
        def note_only_change(r):
            p = r / "Knowledge/Research/Demo Note.md"
            p.write_text(p.read_text(encoding="utf-8") + "\nExtra line without a ledger update.\n", encoding="utf-8", newline="\n")
        report, root = case("git_ledger_missing", note_only_change)
        check("uncommitted vault change without ledger update warns", has_warning(report, "[LEDGER] vault files have uncommitted changes"))
        check("git-aware warning is not an error", not report["has_errors"])

        def note_and_ledger_change(r):
            p = r / "Knowledge/Research/Demo Note.md"
            p.write_text(p.read_text(encoding="utf-8") + "\nExtra line with a ledger update.\n", encoding="utf-8", newline="\n")
            for name in ("00 AAA1.md", "00 AAA2.md", "00 AAA3.md", "00 AAA4.md"):
                (r / name).write_text(fm("note") + f"# {name}\n", encoding="utf-8", newline="\n")
            lp = r / "Experiences/Agent Ledger.md"
            lp.write_text(lp.read_text(encoding="utf-8") + "\n", encoding="utf-8", newline="\n")
        report, _ = case("git_ledger_ok", note_and_ledger_change)
        check("ledger update clears the git-aware warning even with 4 earlier-sorting changes", not has_warning(report, "[LEDGER] vault files have uncommitted changes"))

        # 7. Unindexed category note (error).
        def extra_note(r):
            p = r / "Knowledge/Research/Extra.md"
            p.write_text(fm("research") + "# Extra\n\nUnindexed.\n", encoding="utf-8", newline="\n")
        report, _ = case("unindexed_note", extra_note)
        check("unindexed category note is an error", report["has_errors"] and any(
            idx == "Knowledge/Knowledge Index.md" and item == "Knowledge/Research/Extra.md" for idx, item in report["unindexed"]
        ))

        # 8. Unindexed project folder (error + count/project warnings).
        def extra_project(r):
            d = r / "Projects/Extra"
            d.mkdir()
            for name, typ in (("Overview", "project"), ("Context", "project-context"), ("Decisions", "project-decisions"), ("Tasks and Progress", "project-tasks")):
                (d / f"{name}.md").write_text(fm(typ) + f"# Extra — {name}\n", encoding="utf-8", newline="\n")
        report, _ = case("unindexed_project", extra_project)
        check("unindexed project folder is an error", report["has_errors"] and ("Projects/Project Index.md", "Projects/Extra") in report["unindexed_projects"])
        check("unindexed project also warns on count", has_warning(report, "[INDEX] Projects/Project Index.md says 1 active projects, found 2 folders"))

        # 9. Broken link (error).
        def broken_link(r):
            p = r / "Knowledge/Research/Demo Note.md"
            p.write_text(p.read_text(encoding="utf-8") + "\nSee [[No Such Note]].\n", encoding="utf-8", newline="\n")
        report, _ = case("broken_link", broken_link)
        check("broken wikilink is an error", report["has_errors"] and any(t == "No Such Note" for _, _, t in report["broken_links"]))

        # 10. Secret hit (error).
        def secret(r):
            p = r / "Knowledge/Research/Demo Note.md"
            p.write_text(p.read_text(encoding="utf-8") + "\nToken: sk-" + ("a" * 24) + "\n", encoding="utf-8", newline="\n")
        report, _ = case("secret", secret)
        check("secret pattern is an error", report["has_errors"] and any(label == "OpenAI/API sk- token" for _, _, label in report["secret_hits"]))

        # 11. Missing critical file (error).
        report, _ = case("missing_critical", lambda r: (r / "Inbox.md").unlink())
        check("missing critical file is an error", report["has_errors"] and "Inbox.md" in report["missing_critical"])

        # 12. Exit codes and strict mode.
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc_clean = cv.check_vault(base, strict=True)
        case("strict_warn", drop_status)
        loose_root = tmp / "strict_warn"
        with redirect_stdout(io.StringIO()):
            rc_warn_loose = cv.check_vault(loose_root, strict=False)
            rc_warn_strict = cv.check_vault(loose_root, strict=True)
        err_root = tmp / "broken_link"
        with redirect_stdout(io.StringIO()):
            rc_error = cv.check_vault(err_root, strict=False)
        check("exit codes: clean 0, warning 0 (strict 1), error 1", (rc_clean, rc_warn_loose, rc_warn_strict, rc_error) == (0, 0, 1, 1))

        # 13. Cookie regex matches real cookie text and not plain prose.
        cookie = next(p for label, p in cv.SECRET_PATTERNS if label == "Roblox cookie")
        check("cookie regex", bool(cookie.search("_|WARNING:-DO-NOT-SHARE-THIS.1|abc")) and not cookie.search("WARNING:-DO-NOT-SHARE-THIS"))

        # 14. Ledger scorecard parses entries and groups by agent/model.
        entries = lr.parse_entries((base / "Experiences/Agent Ledger.md").read_text(encoding="utf-8"))
        groups = lr.group_entries(entries)
        check("ledger report parses one entry", len(entries) == 1 and entries[0]["model"] == "fixture-1" and entries[0]["status"] == "success" and entries[0]["score"] == 4)
        check("ledger report groups by agent/model/app", len(groups) == 1 and groups[0]["entries"] == 1 and groups[0]["avg_score"] == 4.0)
        md = lr.render_markdown(entries, groups, base / "Experiences/Agent Ledger.md")
        check("ledger report markdown has table rows", "| Testy |" in md and "## By agent and model" in md and "4/5" in md)

        # 15. Preflight Scanner gate: note-count and broken-link mismatches fail.
        report = cv.evaluate_vault(base)
        ok_data = {"stats": {"files": report["md_files"], "links": 10}, "broken": []}
        notes_bad = {"stats": {"files": report["md_files"] + 1, "links": 10}, "broken": []}
        broken_bad = {"stats": {"files": report["md_files"], "links": 10}, "broken": [["a.md", 1, "X"]]}
        check("preflight accepts matching Scanner counts", pf.compare_scanner(report, ok_data) == [])
        check("preflight flags Scanner note-count mismatch", any("Markdown notes" in m for m in pf.compare_scanner(report, notes_bad)))
        check("preflight flags Scanner broken-link mismatch", any("broken links" in m for m in pf.compare_scanner(report, broken_bad)))
        orig_argv, orig_stdout, orig_run = sys.argv, sys.stdout, pf.run_scanner
        rc_notes = rc_ok = rc_broken = -1
        notes_out = broken_out = ""
        try:
            sys.argv = ["preflight.py", str(base), "--scanner", str(Path(sys.executable))]
            pf.run_scanner = lambda exe, vault: notes_bad
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc_notes = pf.main()
            notes_out = buf.getvalue()
            pf.run_scanner = lambda exe, vault: ok_data
            with redirect_stdout(io.StringIO()):
                rc_ok = pf.main()
            pf.run_scanner = lambda exe, vault: broken_bad
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc_broken = pf.main()
            broken_out = buf.getvalue()
        finally:
            pf.run_scanner = orig_run
            sys.argv = orig_argv
        check("preflight exits 1 on note mismatch, 0 on match, 1 on broken mismatch",
              (rc_notes, rc_ok, rc_broken) == (1, 0, 1)
              and "[MISMATCH]" in notes_out and "[MISMATCH]" in broken_out)

        # 16. Ambiguous bare wikilink warning vs. disambiguated link.
        def add_other_project(r):
            d = r / "Projects/Other"
            d.mkdir()
            for name, typ in (("Overview", "project"), ("Context", "project-context"), ("Decisions", "project-decisions"), ("Tasks and Progress", "project-tasks")):
                (d / f"{name}.md").write_text(fm(typ) + f"# Other — {name}\n", encoding="utf-8", newline="\n")
            pi = r / "Projects/Project Index.md"
            pi.write_text(pi.read_text(encoding="utf-8").replace("## Active Projects (1)", "## Active Projects (2)") + "\n| **Other** | [[Projects/Other/Overview|Overview]] |\n", encoding="utf-8", newline="\n")
            mi = r / "Memory Index.md"
            mi.write_text(mi.read_text(encoding="utf-8").replace("1 Active Projects", "2 Active Projects") + "\n- [[Projects/Other/Overview|Other]]\n", encoding="utf-8", newline="\n")

        def add_ambiguous(r):
            add_other_project(r)
            p = r / "Knowledge/Research/Demo Note.md"
            p.write_text(p.read_text(encoding="utf-8") + "\nSee [[Overview]] and [[Projects/Demo/Overview|Demo]].\n", encoding="utf-8", newline="\n")
        report, _ = case("ambiguous_link", add_ambiguous)
        ambig_warns = [w for w in report["warnings"] if "[AMBIGUOUS]" in w]
        check("bare ambiguous wikilink warns with [AMBIGUOUS] (not an error)",
              len(ambig_warns) == 1 and "[[Overview]]" in ambig_warns[0] and not report["has_errors"])

        def only_disambiguated(r):
            add_other_project(r)
            p = r / "Knowledge/Research/Demo Note.md"
            p.write_text(p.read_text(encoding="utf-8") + "\nSee [[Projects/Demo/Overview|Demo]].\n", encoding="utf-8", newline="\n")
        report, _ = case("disambiguated_link", only_disambiguated)
        check("disambiguated wikilink does not trigger [AMBIGUOUS]",
              not any("[AMBIGUOUS]" in w for w in report["warnings"]))

        # 17. Push ledger check inspects committed ranges even on a clean working tree.
        def git_out(root: Path, *args: str) -> str:
            return subprocess.run(
                ["git", "-C", str(root), "-c", "user.email=test@example.com", "-c", "user.name=Fixture", *args],
                check=True, capture_output=True, text=True,
            ).stdout.strip()

        push_bad = tmp / "push_bad"
        shutil.copytree(base, push_bad)
        base_sha = git_out(push_bad, "rev-parse", "HEAD")
        note = push_bad / "Knowledge/Research/Demo Note.md"
        note.write_text(note.read_text(encoding="utf-8") + "\nCommitted without ledger.\n", encoding="utf-8", newline="\n")
        git_out(push_bad, "add", "-A")
        git_out(push_bad, "commit", "-q", "-m", "no ledger")
        head_bad = git_out(push_bad, "rev-parse", "HEAD")
        push_warns = cv.check_push_ledger(push_bad, [("refs/heads/main", head_bad, "refs/heads/main", base_sha)])
        check("push ledger check warns when pushed range skips Agent Ledger",
              len(push_warns) == 1 and "pushed commits on refs/heads/main" in push_warns[0])

        push_ok = tmp / "push_ok"
        shutil.copytree(push_bad, push_ok)
        lp = push_ok / "Experiences/Agent Ledger.md"
        lp.write_text(lp.read_text(encoding="utf-8") + "\n", encoding="utf-8", newline="\n")
        git_out(push_ok, "add", "-A")
        git_out(push_ok, "commit", "-q", "-m", "add ledger")
        head_ok = git_out(push_ok, "rev-parse", "HEAD")
        ok_warns = cv.check_push_ledger(push_ok, [
            ("refs/heads/main", head_ok, "refs/heads/main", base_sha),
            ("refs/heads/deleted", "0" * 40, "refs/heads/deleted", base_sha),
        ])
        check("push ledger check passes when range updates Agent Ledger and skips deletes", ok_warns == [])

        # 18. preflight --check-push strips UTF-8 BOM from PowerShell 5.1 stdin pipes.
        orig_stdin, orig_argv, orig_run = sys.stdin, sys.argv, pf.run_scanner
        bom_out = ""
        bom_rc = -1
        try:
            sys.stdin = io.StringIO(f"\ufeffrefs/heads/main {head_bad} refs/heads/main {base_sha}\n")
            sys.argv = ["preflight.py", str(push_bad), "--strict", "--check-push", "--no-scanner"]
            buf = io.StringIO()
            with redirect_stdout(buf):
                bom_rc = pf.main()
            bom_out = buf.getvalue()
        finally:
            sys.stdin = orig_stdin
            sys.argv = orig_argv
            pf.run_scanner = orig_run
        check("preflight --check-push strips UTF-8 BOM from stdin",
              bom_rc == 1 and "pushed commits on refs/heads/main " in bom_out and "\ufeff" not in bom_out)

        # 19. ledger_report preserves full 54-char App / harness strings without truncation.
        long_app = "Example Desktop Agent on Windows 11 (Git Bash)"
        long_entry = LEDGER_ENTRY.replace("Test Harness", long_app)
        long_md = lr.render_markdown(lr.parse_entries(long_entry), lr.group_entries(lr.parse_entries(long_entry)), base / "Experiences/Agent Ledger.md")
        check("ledger_report widens App / harness column (no truncation)", long_app in long_md)

        # 20. install_skills registers both ai-memory and grill-me+ across all 5 tools.
        check("install_skills tracks ai-memory and grill-me+ across supported targets",
              "ai-memory" in inst.SHARED_SKILLS and "grill-me+" in inst.SHARED_SKILLS
              and len(inst.iter_targets("ai-memory")) >= 5 and len(inst.iter_targets("grill-me+")) >= 5)

        # 21. ai_mem_doctor negative-case tests (rules, hooks, skills).
        rule_dir = tmp / "doctor_rules"
        rule_dir.mkdir()
        good_rule = rule_dir / "good.md"
        good_rule.write_text("AI identity: test\npreflight.py --strict\n- Field:\n", encoding="utf-8", newline="\n")
        stale_rule = rule_dir / "stale.md"
        stale_rule.write_text("AI identity: test\npreflight.py\n- Field:\nthen append the ledger entry\n", encoding="utf-8", newline="\n")
        missing_marker = rule_dir / "nomarker.md"
        missing_marker.write_text("preflight.py\n", encoding="utf-8", newline="\n")
        no_nl = rule_dir / "nonl.md"
        no_nl.write_text("AI identity: test\npreflight.py\n- Field:", encoding="utf-8", newline="\n")
        rule_res = {r["name"]: r for r in doc.check_rule_files(base, [
            ("good", good_rule),
            ("missing", rule_dir / "absent.md"),
            ("stale", stale_rule),
            ("nomarker", missing_marker),
            ("nonl", no_nl),
        ])}
        check("doctor rule check: pass on valid, fail on missing, warn on stale/marker/newline",
              rule_res["rule:good"]["status"] == "PASS"
              and rule_res["rule:missing"]["status"] == "FAIL"
              and rule_res["rule:stale"]["status"] == "WARN" and "stale phrase" in rule_res["rule:stale"]["detail"]
              and rule_res["rule:nomarker"]["status"] == "WARN" and "missing marker" in rule_res["rule:nomarker"]["detail"]
              and rule_res["rule:nonl"]["status"] == "WARN" and "trailing newline" in rule_res["rule:nonl"]["detail"])

        hook_src = tmp / "hook_src"
        hook_src.mkdir()
        (hook_src / "pre-commit").write_text("#!/bin/sh\necho ok\n", encoding="utf-8", newline="\n")
        (hook_src / "pre-push").write_text("#!/bin/sh\necho ok\n", encoding="utf-8", newline="\n")
        hook_vault = tmp / "hook_vault"
        (hook_vault / ".git" / "hooks").mkdir(parents=True)
        (hook_vault / ".git" / "hooks" / "pre-commit").write_text("#!/bin/sh\necho stale\n", encoding="utf-8", newline="\n")
        hook_res = {r["name"]: r for r in doc.check_hooks(hook_vault, hook_src)}
        check("doctor hook check flags stale and missing hooks",
              hook_res["hook:pre-commit"]["status"] == "FAIL" and "out of sync" in hook_res["hook:pre-commit"]["detail"]
              and hook_res["hook:pre-push"]["status"] == "FAIL" and "not installed" in hook_res["hook:pre-push"]["detail"])

        sk_src = tmp / "sk_src"
        (sk_src / "demo-skill").mkdir(parents=True)
        (sk_src / "demo-skill" / "SKILL.md").write_text("---\nname: demo-skill\n---\nbody\n", encoding="utf-8", newline="\n")
        sk_ok_root = tmp / "sk_ok"
        sk_ok = sk_ok_root / "skills" / "demo-skill"
        sk_ok.mkdir(parents=True)
        (sk_ok / "SKILL.md").write_text("---\nname: demo-skill\n---\nbody\n", encoding="utf-8", newline="\n")
        sk_drift_root = tmp / "sk_drift"
        sk_drift = sk_drift_root / "skills" / "demo-skill"
        sk_drift.mkdir(parents=True)
        (sk_drift / "SKILL.md").write_text("---\nname: demo-skill\n---\nchanged\n", encoding="utf-8", newline="\n")
        (sk_drift / "EXTRA.md").write_text("stale\n", encoding="utf-8", newline="\n")
        sk_res = {r["name"]: r for r in doc.check_skills(
            sk_src,
            skill_names=["demo-skill"],
            targets_by_skill={"demo-skill": [("ok-tool", sk_ok), ("drift-tool", sk_drift)]},
        )}
        check("doctor skill check passes synced copy and fails modified+extra copy",
              sk_res["skill:demo-skill:ok-tool"]["status"] == "PASS"
              and sk_res["skill:demo-skill:drift-tool"]["status"] == "FAIL"
              and "modified=['SKILL.md']" in sk_res["skill:demo-skill:drift-tool"]["detail"]
              and "extra=['EXTRA.md']" in sk_res["skill:demo-skill:drift-tool"]["detail"])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    passed = sum(1 for ok, _ in results if ok)
    failed = len(results) - passed
    print(f"\n{passed}/{len(results)} tests passed" + (f" — {failed} FAILED" if failed else ""))
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
