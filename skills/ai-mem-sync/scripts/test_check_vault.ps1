<#
.SYNOPSIS
  PowerShell 5.1+ regression test suite for check_vault.ps1, preflight.ps1,
  ledger_report.ps1, install_skills.ps1, and ai_mem_doctor.ps1.
.DESCRIPTION
  Specifically guards against real Windows PowerShell 5.1 bugs:
    - Backtick escaping inside Strip-Code regexes
    - git.cmd stripping '^' from cat-file "${sha}^{commit}"
    - $PSScriptRoot empty inside param() default blocks
    - StrictMode .Count crash when 1-element array unrolls from if (...) { @(...) }
    - UTF-8 BOM prepended to piped stdin lines under --check-push / -CheckPush
  Exit 0 = all tests passed; exit 1 = failure.
#>
[CmdletBinding()]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$Here = Split-Path -Parent $MyInvocation.MyCommand.Path
$CheckVault = Join-Path $Here "check_vault.ps1"
$Preflight = Join-Path $Here "preflight.ps1"
$LedgerReport = Join-Path $Here "ledger_report.ps1"
$InstallSkills = Join-Path $Here "install_skills.ps1"
$UTF8 = New-Object System.Text.UTF8Encoding($false)
$BOM = [char]0xFEFF
$EMDASH = [char]0x2014

$Passed = 0
$Failed = 0

function Assert-Test([string]$Name, [bool]$Condition, [string]$Detail = "") {
  if ($Condition) {
    $script:Passed++
    Write-Output "PASS $Name"
  } else {
    $script:Failed++
    $msg = if ($Detail) { " ($Detail)" } else { "" }
    Write-Output "FAIL $Name$msg"
  }
}

function Write-Utf8([string]$Path, [string]$Content) {
  $dir = Split-Path -Parent $Path
  if (-not (Test-Path -LiteralPath $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }
  [System.IO.File]::WriteAllText($Path, $Content, $UTF8)
}

function New-Fm([string]$Type) {
  return "---`ntype: $Type`ncreated: 2026-12-29`nupdated: 2026-12-29`nsource: user-stated`nconfidence: high`nstatus: active`ntags: []`n---`n`n"
}

$LedgerEntry = @"
## 2026-12-29 12:00 $EMDASH Testy (fixture) $EMDASH Fixture task
- Identity: name=Testy; maker=Fixture; model=fixture-1; app/harness=Example Desktop Agent on Windows 11 (Git Bash)
- Identity source: system prompt
- Session scope: Build and verify the fixture vault.
- Files changed: Memory Changelog.md, Experiences/Agent Ledger.md.
- Reasoning summary: Built a clean minimal vault to test PowerShell 5.1 edge cases reliably.
- Outcome: success $EMDASH check_vault.ps1 exit 0.
- Errors or risks I hit: none
- What I could not verify: none
- Self-assessment: 4/5 $EMDASH compact valid fixture.
"@

function Invoke-Git([string]$Root, [string[]]$GitArgs) {
  $prev = $ErrorActionPreference
  $ErrorActionPreference = "Continue"
  try {
    $out = (& git -C $Root -c user.email=t@example.com -c user.name=T -c core.autocrlf=false @GitArgs 2>&1 | Out-String).Trim()
    if ($LASTEXITCODE -ne 0) {
      throw "git failed ($LASTEXITCODE): $($GitArgs -join ' ') -> $out"
    }
    return $out
  } finally {
    $ErrorActionPreference = $prev
  }
}

function New-FixtureVault([string]$Root) {
  Write-Utf8 (Join-Path $Root "AGENTS.md") ((New-Fm "system") + "# AGENTS`n`nSee [[Agent Identity and Reasoning Protocol]] and [[Agent Ledger]].`n")
  Write-Utf8 (Join-Path $Root "00 Start Here.md") ((New-Fm "system") + "# 00 Start Here`n`nCode sample: ``[[Not A Real Link]]```n`n``````markdown`n[[Also Ignored]]`n```````n`nSee [[Agent Identity and Reasoning Protocol]] and [[Agent Ledger]].`n")
  Write-Utf8 (Join-Path $Root "Memory Index.md") ((New-Fm "index") + "# Memory Index`n`nDirectory: [[Project Index]] (``Projects/`` $EMDASH 1 Active Projects)`n`n- [[Agent Identity and Reasoning Protocol]]`n- [[Agent Ledger]]`n- [[Demo Note]]`n- [[Projects/Demo/Overview|Demo]]`n")
  Write-Utf8 (Join-Path $Root "Memory Changelog.md") ((New-Fm "changelog") + "# Memory Changelog`n`n## 2026-12-29`n`n- Created fixture with [[Demo Note]].`n")
  Write-Utf8 (Join-Path $Root "Inbox.md") ((New-Fm "inbox") + "# Inbox`n`n_Empty._`n")
  Write-Utf8 (Join-Path $Root "Core Memory\Agent Identity and Reasoning Protocol.md") ((New-Fm "core-memory") + "# Protocol`n`nSee [[Agent Ledger]].`n")
  Write-Utf8 (Join-Path $Root "Experiences\Agent Ledger.md") ((New-Fm "ledger") + "# Agent Ledger`n`n---`n`n$LedgerEntry`n")
  Write-Utf8 (Join-Path $Root "Templates\Agent Session Record.md") ((New-Fm "template") + "# Template`n")
  Write-Utf8 (Join-Path $Root "Templates\Blank.md") "---`ntype:`ncreated:`nupdated:`nsource:`nconfidence:`nstatus: active`ntags: []`n---`n`n# Blank`n"
  Write-Utf8 (Join-Path $Root "Projects\Project Index.md") ((New-Fm "index") + "# Project Index`n`n## Active Projects (1)`n`n| Project | Entry |`n|---|---|`n| Demo | [[Projects/Demo/Overview|Overview]] |`n")
  Write-Utf8 (Join-Path $Root "Projects\Demo\Overview.md") ((New-Fm "project") + "# Demo Overview`n")
  Write-Utf8 (Join-Path $Root "Projects\Demo\Context.md") ((New-Fm "project-context") + "# Demo Context`n")
  Write-Utf8 (Join-Path $Root "Projects\Demo\Decisions.md") ((New-Fm "project-decisions") + "# Demo Decisions`n")
  Write-Utf8 (Join-Path $Root "Projects\Demo\Tasks and Progress.md") ((New-Fm "project-tasks") + "# Demo Tasks`n")
  Write-Utf8 (Join-Path $Root "Knowledge\Knowledge Index.md") ((New-Fm "index") + "# Knowledge Index`n`n- [[Demo Note]]`n")
  Write-Utf8 (Join-Path $Root "Knowledge\Research\Demo Note.md") ((New-Fm "research") + "# Demo Note`n`nSee [[Agent Ledger]].`n")
  Write-Utf8 (Join-Path $Root "Knowledge\Concepts\.gitkeep") ""

  Invoke-Git $Root @("init", "-q", "-b", "main") | Out-Null
  Invoke-Git $Root @("add", "-A") | Out-Null
  Invoke-Git $Root @("commit", "-q", "-m", "fixture") | Out-Null
}

function Copy-Fixture([string]$Base, [string]$Dest) {
  Copy-Item -LiteralPath $Base -Destination $Dest -Recurse -Force
}

$Tmp = Join-Path ([System.IO.Path]::GetTempPath()) ("ai_mem_ps1_tests_" + [Guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $Tmp -Force | Out-Null

try {
  $Base = Join-Path $Tmp "base"
  New-FixtureVault $Base

  # 1. Clean vault passes strict (and Strip-Code ignores inline/fenced backtick links + .gitkeep ignored)
  $outClean = & powershell -NoProfile -ExecutionPolicy Bypass -File $CheckVault -Vault $Base -Strict 2>&1
  $rcClean = $LASTEXITCODE
  Assert-Test "clean fixture passes strict (Strip-Code + dotfile skip)" ($rcClean -eq 0 -and ($outClean -join "`n") -match "Warnings: 0") "rc=$rcClean"

  # 2. Exactly ONE uncommitted vault change (StrictMode 1-element array unrolling regression!)
  $OneDirty = Join-Path $Tmp "one_dirty"
  Copy-Fixture $Base $OneDirty
  Add-Content -LiteralPath (Join-Path $OneDirty "Inbox.md") -Value "`nOne line.`n"
  $outOne = (& powershell -NoProfile -ExecutionPolicy Bypass -File $CheckVault -Vault $OneDirty -Strict 2>&1) -join "`n"
  $rcOne = $LASTEXITCODE
  Assert-Test "single uncommitted file warns [LEDGER] without StrictMode crash" ($rcOne -eq 1 -and $outOne -match "\[LEDGER\] vault files have uncommitted changes" -and $outOne -notmatch "PropertyNotFoundException") "rc=$rcOne out=$outOne"

  # 3. Broken wikilink is an error
  $Broken = Join-Path $Tmp "broken"
  Copy-Fixture $Base $Broken
  Add-Content -LiteralPath (Join-Path $Broken "Inbox.md") -Value "`nSee [[Does Not Exist]].`n"
  $outBroken = (& powershell -NoProfile -ExecutionPolicy Bypass -File $CheckVault -Vault $Broken 2>&1) -join "`n"
  $rcBroken = $LASTEXITCODE
  Assert-Test "broken wikilink exits 1 with [BROKEN]" ($rcBroken -eq 1 -and $outBroken -match "\[BROKEN\].*Does Not Exist") "rc=$rcBroken"

  # 4. Ambiguous bare wikilink warns [AMBIGUOUS]
  $Ambig = Join-Path $Tmp "ambig"
  Copy-Fixture $Base $Ambig
  $otherDir = Join-Path $Ambig "Projects\Other"
  Write-Utf8 (Join-Path $otherDir "Overview.md") ((New-Fm "project") + "# Other Overview`n")
  Write-Utf8 (Join-Path $otherDir "Context.md") ((New-Fm "project-context") + "# Other Context`n")
  Write-Utf8 (Join-Path $otherDir "Decisions.md") ((New-Fm "project-decisions") + "# Other Decisions`n")
  Write-Utf8 (Join-Path $otherDir "Tasks and Progress.md") ((New-Fm "project-tasks") + "# Other Tasks`n")
  $pi = (Get-Content -Raw -LiteralPath (Join-Path $Ambig "Projects\Project Index.md")).Replace("## Active Projects (1)", "## Active Projects (2)") + "`n| Other | [[Projects/Other/Overview|Overview]] |`n"
  Write-Utf8 (Join-Path $Ambig "Projects\Project Index.md") $pi
  $mi = (Get-Content -Raw -LiteralPath (Join-Path $Ambig "Memory Index.md")).Replace("1 Active Projects", "2 Active Projects") + "`n- [[Projects/Other/Overview|Other]]`n"
  Write-Utf8 (Join-Path $Ambig "Memory Index.md") $mi
  Add-Content -LiteralPath (Join-Path $Ambig "Knowledge\Research\Demo Note.md") -Value "`nSee [[Overview]].`n"
  $outAmbig = (& powershell -NoProfile -ExecutionPolicy Bypass -File $CheckVault -Vault $Ambig -Strict 2>&1) -join "`n"
  $rcAmbig = $LASTEXITCODE
  Assert-Test "ambiguous bare wikilink warns [AMBIGUOUS]" ($rcAmbig -eq 1 -and $outAmbig -match "\[AMBIGUOUS\].*\[\[Overview\]\]") "rc=$rcAmbig"

  # 5. Missing frontmatter field warns under -Strict, exits 0 without -Strict
  $FmBad = Join-Path $Tmp "fm_bad"
  Copy-Fixture $Base $FmBad
  $notePath = Join-Path $FmBad "Knowledge\Research\Demo Note.md"
  Write-Utf8 $notePath ((Get-Content -Raw -LiteralPath $notePath).Replace("status: active`n", ""))
  $null = & powershell -NoProfile -ExecutionPolicy Bypass -File $CheckVault -Vault $FmBad 2>&1
  $rcLoose = $LASTEXITCODE
  $outStrict = (& powershell -NoProfile -ExecutionPolicy Bypass -File $CheckVault -Vault $FmBad -Strict 2>&1) -join "`n"
  $rcStrict = $LASTEXITCODE
  Assert-Test "missing frontmatter exits 0 loose, 1 strict" ($rcLoose -eq 0 -and $rcStrict -eq 1 -and $outStrict -match "missing field 'status'") "loose=$rcLoose strict=$rcStrict"

  # 6. CheckPush handles git.cmd (no caret bug) + strips PowerShell UTF-8 BOM
  $PushBad = Join-Path $Tmp "push_bad"
  Copy-Fixture $Base $PushBad
  $baseSha = Invoke-Git $PushBad @("rev-parse", "HEAD")
  Add-Content -LiteralPath (Join-Path $PushBad "Knowledge\Research\Demo Note.md") -Value "`nCommitted without ledger.`n"
  Invoke-Git $PushBad @("add", "-A") | Out-Null
  Invoke-Git $PushBad @("commit", "-q", "-m", "no ledger") | Out-Null
  $headBad = Invoke-Git $PushBad @("rev-parse", "HEAD")
  $bomLine = "${BOM}refs/heads/main $headBad refs/heads/main $baseSha"
  $prevOutEnc = [Console]::OutputEncoding
  $prevPipeEnc = $OutputEncoding
  [Console]::OutputEncoding = $UTF8
  $OutputEncoding = $UTF8
  $prevEap = $ErrorActionPreference; $ErrorActionPreference = "Continue"
  try {
    $outPushBad = ($bomLine | & powershell -NoProfile -ExecutionPolicy Bypass -File $CheckVault -Vault $PushBad -Strict -CheckPush 2>&1) -join "`n"
    $rcPushBad = $LASTEXITCODE
  } finally {
    $ErrorActionPreference = $prevEap
    $OutputEncoding = $prevPipeEnc
    [Console]::OutputEncoding = $prevOutEnc
  }
  Assert-Test "CheckPush strips UTF-8 BOM and warns without caret error" ($rcPushBad -eq 1 -and $outPushBad -match "pushed commits on refs/heads/main " -and $outPushBad -notmatch "Not a valid object name" -and $outPushBad -notmatch "$BOM" -and $outPushBad -notmatch "\?refs/") "rc=$rcPushBad out=$outPushBad"

  # 7. CheckPush passes when commit range updates Agent Ledger
  $PushOk = Join-Path $Tmp "push_ok"
  Copy-Fixture $PushBad $PushOk
  Add-Content -LiteralPath (Join-Path $PushOk "Experiences\Agent Ledger.md") -Value "`n"
  Invoke-Git $PushOk @("add", "-A") | Out-Null
  Invoke-Git $PushOk @("commit", "-q", "-m", "add ledger") | Out-Null
  $headOk = Invoke-Git $PushOk @("rev-parse", "HEAD")
  $okLine = "refs/heads/main $headOk refs/heads/main $baseSha"
  $outPushOk = ($okLine | & powershell -NoProfile -ExecutionPolicy Bypass -File $CheckVault -Vault $PushOk -Strict -CheckPush 2>&1) -join "`n"
  $rcPushOk = $LASTEXITCODE
  Assert-Test "CheckPush passes when range updates Agent Ledger" ($rcPushOk -eq 0 -and $outPushOk -match "Warnings: 0") "rc=$rcPushOk out=$outPushOk"

  # 8. preflight.ps1 runs cleanly without optional scanner
  $pfParams = @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", $Preflight, "-Vault", $Base, "-Strict", "-NoScanner")
  $outPf = (& powershell @pfParams 2>&1) -join "`n"
  $rcPf = $LASTEXITCODE
  Assert-Test "preflight.ps1 passes clean fixture strict" ($rcPf -eq 0 -and $outPf -match "Preflight result: PASS") "rc=$rcPf out=$outPf"

  # 9. ledger_report.ps1 does not truncate long App / harness strings
  $outLr = (& powershell -NoProfile -ExecutionPolicy Bypass -File $LedgerReport $Base 2>&1) -join "`n"
  $rcLr = $LASTEXITCODE
  Assert-Test "ledger_report.ps1 keeps full App / harness name" ($rcLr -eq 0 -and $outLr -match "Example Desktop Agent on Windows 11 \(Git Bash\)") "rc=$rcLr"

  # 10. install_skills.ps1 works without empty $PSScriptRoot crash in param()
  $outIs = (& powershell -NoProfile -ExecutionPolicy Bypass -File $InstallSkills -DryRun 2>&1) -join "`n"
  $rcIs = $LASTEXITCODE
  Assert-Test "install_skills.ps1 -DryRun exits 0 with no PSScriptRoot error" ($rcIs -eq 0 -and $outIs -match "Canonical \[ai-memory\]" -and $outIs -notmatch "EmptyStringNotAllowed") "rc=$rcIs out=$outIs"
} finally {
  if (Test-Path -LiteralPath $Tmp) { Remove-Item -LiteralPath $Tmp -Recurse -Force -ErrorAction SilentlyContinue }
}

$Total = $Passed + $Failed
Write-Output ""
$suffix = if ($Failed -gt 0) { " $EMDASH $Failed FAILED" } else { "" }
Write-Output "$Passed/$Total PowerShell tests passed$suffix"
if ($Failed -gt 0) { exit 1 }
exit 0
