<#
.SYNOPSIS
  Read-only health and drift doctor for the AI-mem multi-agent setup (PowerShell 5.1+ fallback).
#>
[CmdletBinding()]
param(
  [string]$Vault = $(if ($env:AI_MEM_VAULT) { $env:AI_MEM_VAULT } else { Join-Path $HOME "AI-mem" }),
  [string]$SkillsRoot = "",
  [string]$Scanner = "",
  [switch]$NoScanner,
  [switch]$Strict,
  [switch]$Json
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$Here = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not $SkillsRoot) { $SkillsRoot = [System.IO.Path]::GetFullPath((Join-Path $Here "..\..")) }
$checks = New-Object System.Collections.Generic.List[hashtable]

function Add-Check([string]$Name, [string]$Status, [string]$Detail) {
  $checks.Add(@{ name = $Name; status = $Status; detail = $Detail })
}

function Get-GitSummary([string]$Repo) {
  if (-not (Test-Path -LiteralPath (Join-Path $Repo ".git"))) {
    return @{ status = "FAIL"; detail = "not a Git repository" }
  }
  $git = Get-Command git -ErrorAction SilentlyContinue
  if (-not $git) { return @{ status = "FAIL"; detail = "git not found" } }
  $sha = (& $git.Source -C $Repo rev-parse --short HEAD 2>$null | Out-String).Trim()
  $stat = @(& $git.Source -C $Repo status -sb 2>$null)
  if ($LASTEXITCODE -ne 0 -or $stat.Count -eq 0) {
    return @{ status = "FAIL"; detail = "git status failed" }
  }
  $branch = $stat[0].TrimStart('#', ' ')
  $dirty = [Math]::Max(0, $stat.Count - 1)
  $status = if ($dirty -gt 0) { "WARN" } else { "PASS" }
  return @{ status = $status; detail = "$branch @ $sha, $dirty uncommitted change(s)" }
}

if (-not (Test-Path -LiteralPath $Vault -PathType Container)) {
  [Console]::Error.WriteLine("ERROR: Vault directory not found: $Vault")
  exit 2
}

$cvJson = (& (Join-Path $Here "check_vault.ps1") -Vault $Vault -Json) -join "`n"
$report = $cvJson | ConvertFrom-Json
if ($report.has_errors) {
  $unidx = $report.unindexed.Count + $report.unindexed_projects.Count
  Add-Check "vault:rules" "FAIL" "broken=$($report.broken_links.Count), unindexed=$unidx, missing=$($report.missing_critical.Count), secrets=$($report.secret_hits.Count)"
} elseif ($report.warnings.Count -gt 0) {
  Add-Check "vault:rules" "WARN" "$($report.md_files) notes, $($report.warnings.Count) warning(s): $($report.warnings[0])"
} else {
  Add-Check "vault:rules" "PASS" "$($report.files) files ($($report.md_files) notes), 0 errors, 0 warnings"
}

if ($NoScanner) {
  Add-Check "vault:scanner" "WARN" "skipped (-NoScanner)"
} elseif (-not $Scanner -or -not (Test-Path -LiteralPath $Scanner -PathType Leaf)) {
  Add-Check "vault:scanner" "WARN" "skipped (no optional scanner configured)"
} else {
  $tmpOut = Join-Path ([System.IO.Path]::GetTempPath()) ("ai_mem_vl_" + [Guid]::NewGuid().ToString("N") + ".json")
  try {
    & $Scanner scan $Vault --threads 4 --out $tmpOut *> $null
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $tmpOut -PathType Leaf)) {
      Add-Check "vault:scanner" "FAIL" "scanner failed to run"
    } else {
      $vl = [System.IO.File]::ReadAllText($tmpOut, [System.Text.Encoding]::UTF8) | ConvertFrom-Json
      $vlBroken = @($vl.broken).Count
      if ($vlBroken -ne $report.broken_links.Count -or $vl.stats.files -ne $report.md_files) {
        Add-Check "vault:scanner" "FAIL" "mismatch: Scanner=($($vl.stats.files),$vlBroken) vs checker=($($report.md_files),$($report.broken_links.Count))"
      } else {
        Add-Check "vault:scanner" "PASS" "notes=$($vl.stats.files), links=$($vl.stats.links), broken=$vlBroken"
      }
    }
  } finally {
    if (Test-Path -LiteralPath $tmpOut) { Remove-Item -LiteralPath $tmpOut -Force -ErrorAction SilentlyContinue }
  }
}

$vg = Get-GitSummary $Vault
$sg = Get-GitSummary $SkillsRoot
Add-Check "git:ai-mem" $vg.status $vg.detail
Add-Check "git:skills" $sg.status $sg.detail

foreach ($name in @("pre-commit", "pre-push")) {
  $can = Join-Path (Join-Path $Here "hooks") $name
  $ins = Join-Path (Join-Path (Join-Path $Vault ".git") "hooks") $name
  if (-not (Test-Path -LiteralPath $can -PathType Leaf)) {
    Add-Check "hook:$name" "FAIL" "missing canonical hook $can"
  } elseif (-not (Test-Path -LiteralPath $ins -PathType Leaf)) {
    Add-Check "hook:$name" "FAIL" "not installed at $ins (run install_hooks.ps1)"
  } elseif ((Get-FileHash -LiteralPath $can -Algorithm SHA256).Hash -ne (Get-FileHash -LiteralPath $ins -Algorithm SHA256).Hash) {
    Add-Check "hook:$name" "FAIL" "out of sync with canonical (run install_hooks.ps1)"
  } else {
    Add-Check "hook:$name" "PASS" "installed and matches canonical"
  }
}

$skLines = @(& (Join-Path $Here "install_skills.ps1") -SkillsRoot $SkillsRoot -Check)
$curSkill = ""
foreach ($line in $skLines) {
  if ($line -match "^Canonical \[([^\]]+)\]:\s*(.+)$") {
    $curSkill = $Matches[1]
    Add-Check "skill:${curSkill}:canonical" "PASS" $Matches[2]
  } elseif ($line -match "^-\s+(OK|DRIFT|SKIP)\s+([^:]+):\s*(.+)$") {
    $st = switch ($Matches[1]) { "OK" { "PASS" } "DRIFT" { "FAIL" } default { "WARN" } }
    Add-Check "skill:${curSkill}:$($Matches[2].Trim())" $st $Matches[3]
  }
}

$Stale = @("then append the ledger entry", "Fix every error and warning, then append", "if you only read memory and answered a question")
$Markers = @("AI identity:", "preflight.py", "- Field:")
$RuleFiles = @(
  @{ Label = "vault AGENTS.md"; Path = Join-Path $Vault "AGENTS.md" },
  @{ Label = "Antigravity/Gemini"; Path = Join-Path $HOME ".gemini\AGENTS.md" },
  @{ Label = "Codex"; Path = Join-Path $HOME ".codex\AGENTS.md" },
  @{ Label = "OpenCode"; Path = Join-Path $HOME ".config\opencode\AGENTS.md" },
  @{ Label = "Oh My Pi (~/.agents)"; Path = Join-Path $HOME ".agents\AGENTS.md" },
  @{ Label = "Hermes SOUL.md"; Path = Join-Path $HOME "AppData\Local\hermes\SOUL.md" }
)
foreach ($rf in $RuleFiles) {
  if (-not (Test-Path -LiteralPath $rf.Path -PathType Leaf)) {
    Add-Check "rule:$($rf.Label)" "FAIL" "missing $($rf.Path)"
    continue
  }
  $txt = [System.IO.File]::ReadAllText($rf.Path, [System.Text.Encoding]::UTF8)
  $issues = New-Object System.Collections.Generic.List[string]
  foreach ($mk in $Markers) {
    if (-not $txt.Contains($mk)) { $issues.Add("missing marker '$mk'") }
  }
  $low = $txt.ToLower()
  foreach ($ph in $Stale) {
    if ($low.Contains($ph.ToLower())) { $issues.Add("stale phrase '$ph'") }
  }
  if (-not $txt.EndsWith("`n")) { $issues.Add("missing trailing newline") }
  if ($issues.Count -gt 0) { Add-Check "rule:$($rf.Label)" "WARN" ($issues -join "; ") }
  else { Add-Check "rule:$($rf.Label)" "PASS" "current, unified rules present" }
}

Add-Check "ledger:summary" "PASS" $report.ledger_summary

$passes = @($checks | Where-Object { $_.status -eq "PASS" }).Count
$warns = @($checks | Where-Object { $_.status -eq "WARN" }).Count
$fails = @($checks | Where-Object { $_.status -eq "FAIL" }).Count
$exitCode = if ($fails -gt 0 -or ($Strict -and $warns -gt 0)) { 1 } else { 0 }

if ($Json) {
  Write-Output (@{ passes = $passes; warnings = $warns; failures = $fails; exit_code = $exitCode; checks = @($checks) } | ConvertTo-Json -Depth 4)
} else {
  Write-Output "AI-Mem Doctor (PowerShell) -- $passes PASS, $warns WARN, $fails FAIL"
  Write-Output ("-" * 72)
  foreach ($c in $checks) {
    Write-Output ("[{0,-4}] {1,-48} {2}" -f $c.status, $c.name, $c.detail)
  }
  Write-Output ("-" * 72)
  $verdict = if ($fails -eq 0 -and $warns -eq 0) { "HEALTHY" } elseif ($fails -eq 0) { "OK WITH WARNINGS" } else { "ISSUES FOUND" }
  Write-Output "Verdict: $verdict"
}
exit $exitCode
