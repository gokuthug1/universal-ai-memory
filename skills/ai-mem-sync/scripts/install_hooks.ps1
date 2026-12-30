<#
.SYNOPSIS
  Install AI-mem pre-commit and pre-push Git hooks (PowerShell 5.1+ fallback).
#>
[CmdletBinding()]
param(
  [Parameter(Position = 0)]
  [string]$Vault = $(if ($env:AI_MEM_VAULT) { $env:AI_MEM_VAULT } else { Join-Path $HOME "AI-mem" })
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$Here = Split-Path -Parent $MyInvocation.MyCommand.Path
$gitDir = Join-Path $Vault ".git"
if (-not (Test-Path -LiteralPath $gitDir -PathType Container)) {
  [Console]::Error.WriteLine("ERROR: not a Git repository: $Vault")
  exit 2
}
$hooksDir = Join-Path $gitDir "hooks"
if (-not (Test-Path -LiteralPath $hooksDir -PathType Container)) {
  New-Item -ItemType Directory -Path $hooksDir -Force | Out-Null
}
foreach ($name in @("pre-commit", "pre-push")) {
  $src = Join-Path (Join-Path $Here "hooks") $name
  if (-not (Test-Path -LiteralPath $src -PathType Leaf)) {
    [Console]::Error.WriteLine("ERROR: hook source not found: $src")
    exit 2
  }
  $dst = Join-Path $hooksDir $name
  if (Test-Path -LiteralPath $dst -PathType Leaf) {
    $existing = [System.IO.File]::ReadAllText($dst, [System.Text.Encoding]::UTF8)
    if ($existing -notmatch "ai-mem hook") {
      $backup = "$dst.bak"
      Copy-Item -LiteralPath $dst -Destination $backup -Force
      [Console]::Error.WriteLine("WARNING: existing hook $dst is not an AI-mem hook; saved backup to $backup")
    }
  }
  Copy-Item -LiteralPath $src -Destination $dst -Force
  Write-Output "Installed hook: $dst"
}
Write-Output "AI-mem hooks active: commits and pushes now run preflight (Python or PowerShell fallback)."
