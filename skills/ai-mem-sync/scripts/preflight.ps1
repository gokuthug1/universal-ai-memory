<#
.SYNOPSIS
  AI-mem preflight (PowerShell 5.1+ fallback): check_vault.ps1 + optional Scanner Rust scan.
#>
[CmdletBinding()]
param(
  [Parameter(Position = 0)]
  [string]$Vault = $(if ($env:AI_MEM_VAULT) { $env:AI_MEM_VAULT } else { Join-Path $HOME "AI-mem" }),
  [switch]$Strict,
  [switch]$NoScanner,
  [switch]$CheckPush,
  [string]$Scanner = ""
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$Here = Split-Path -Parent $MyInvocation.MyCommand.Path
$Checker = Join-Path $Here "check_vault.ps1"
if (-not (Test-Path -LiteralPath $Vault -PathType Container)) {
  [Console]::Error.WriteLine("ERROR: Vault directory not found: $Vault")
  exit 2
}

$checkArgs = @{ Vault = $Vault; Json = $true }
if ($Strict) { $checkArgs["Strict"] = $true }

$stdinText = ""
if ($CheckPush) {
  $stdinText = [Console]::In.ReadToEnd()
  $checkArgs["CheckPush"] = $true
}

$jsonRaw = if ($CheckPush) {
  $stdinText | & $Checker @checkArgs
} else {
  & $Checker @checkArgs
}
$cvExit = $LASTEXITCODE
$report = ($jsonRaw -join "`n") | ConvertFrom-Json

Write-Output "AI-Mem Vault Check: $($report.vault_root)"
Write-Output "- Total tracked files: $($report.files) ($($report.md_files) Markdown notes)"
Write-Output "- Broken wikilinks: $($report.broken_links.Count)"
foreach ($b in $report.broken_links) { Write-Output "  [BROKEN] $($b.Rel):$($b.Line) -> [[$($b.Target)]]" }
Write-Output "- Unindexed category files: $($report.unindexed.Count)"
foreach ($u in $report.unindexed) { Write-Output "  [UNINDEXED] $($u.Item) missing from $($u.Index)" }
Write-Output "- Unindexed project folders: $($report.unindexed_projects.Count)"
foreach ($u in $report.unindexed_projects) { Write-Output "  [UNINDEXED] $($u.Item) missing from $($u.Index)" }
Write-Output "- Missing critical files: $($report.missing_critical.Count)"
foreach ($mc in $report.missing_critical) { Write-Output "  [MISSING] $mc" }
Write-Output "- Secret scan hits: $($report.secret_hits.Count)"
foreach ($s in $report.secret_hits) { Write-Output "  [SECRET] $($s.Rel):$($s.Line) matched $($s.Label)" }
Write-Output "- Agent ledger: $($report.ledger_summary)"
Write-Output "- Warnings: $($report.warnings.Count)"
foreach ($w in $report.warnings) { Write-Output "  $w" }

$failed = [bool]($cvExit -ne 0)

if ($NoScanner) {
  Write-Output "- Scanner fast scan: skipped (-NoScanner)"
} elseif (-not $Scanner -or -not (Test-Path -LiteralPath $Scanner -PathType Leaf)) {
  Write-Output "- Scanner fast scan: skipped (no optional scanner configured)"
} else {
  $tmpOut = Join-Path ([System.IO.Path]::GetTempPath()) ("ai_mem_vl_" + [Guid]::NewGuid().ToString("N") + ".json")
  try {
    & $Scanner scan $Vault --threads 4 --out $tmpOut *> $null
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $tmpOut -PathType Leaf)) {
      Write-Output "- Scanner fast scan: FAILED to run (rule check above still applies)"
      $failed = $true
    } else {
      $vlData = [System.IO.File]::ReadAllText($tmpOut, [System.Text.Encoding]::UTF8) | ConvertFrom-Json
      $vlNotes = $vlData.stats.files
      $vlLinks = $vlData.stats.links
      $vlBroken = @($vlData.broken).Count
      Write-Output "- Scanner fast scan (Rust): notes=$vlNotes, links=$vlLinks, broken=$vlBroken"
      if ($vlBroken -ne $report.broken_links.Count) {
        Write-Output "  [MISMATCH] broken links: Scanner=$vlBroken check_vault=$($report.broken_links.Count); investigate before publishing"
        $failed = $true
      }
      if ($null -ne $vlNotes -and $vlNotes -ne $report.md_files) {
        Write-Output "  [MISMATCH] Markdown notes: Scanner=$vlNotes check_vault=$($report.md_files); investigate before publishing"
        $failed = $true
      }
    }
  } finally {
    if (Test-Path -LiteralPath $tmpOut) { Remove-Item -LiteralPath $tmpOut -Force -ErrorAction SilentlyContinue }
  }
}

Write-Output ("- Preflight result: " + $(if ($failed) { "FAIL" } else { "PASS" }))
if ($failed) { exit 1 }
exit 0
