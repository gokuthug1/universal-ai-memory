<#
.SYNOPSIS
  Initialize a blank AI Memory Vault from vault-template\ (PowerShell 5.1+, no Python required).
#>
[CmdletBinding()]
param(
  [string]$Vault = $(if ($env:AI_MEM_VAULT) { $env:AI_MEM_VAULT } else { Join-Path $HOME "AI-mem" }),
  [switch]$NoGit,
  [switch]$NoHooks
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$UTF8 = New-Object System.Text.UTF8Encoding($false)
$Here = Split-Path -Parent $MyInvocation.MyCommand.Path
$TemplateDir = [System.IO.Path]::GetFullPath((Join-Path $Here "..\..\..\vault-template"))

if (-not (Test-Path -LiteralPath $TemplateDir -PathType Container)) {
  [Console]::Error.WriteLine("ERROR: vault-template not found at $TemplateDir")
  exit 2
}

$target = [System.IO.Path]::GetFullPath($Vault)
if ((Test-Path -LiteralPath $target) -and @(Get-ChildItem -LiteralPath $target -Force).Count -gt 0) {
  [Console]::Error.WriteLine("ERROR: target directory is not empty: $target")
  exit 2
}

$today = (Get-Date).ToString("yyyy-MM-dd")
New-Item -ItemType Directory -Path $target -Force | Out-Null
$prefixLen = $TemplateDir.TrimEnd('\', '/').Length + 1
$count = 0

foreach ($item in (Get-ChildItem -LiteralPath $TemplateDir -Recurse -Force)) {
  $rel = $item.FullName.Substring($prefixLen)
  $dst = Join-Path $target $rel
  if ($item.PSIsContainer) {
    if (-not (Test-Path -LiteralPath $dst)) { New-Item -ItemType Directory -Path $dst -Force | Out-Null }
    continue
  }
  $parent = Split-Path -Parent $dst
  if (-not (Test-Path -LiteralPath $parent)) { New-Item -ItemType Directory -Path $parent -Force | Out-Null }
  if ($item.Extension.ToLower() -eq ".md") {
    $txt = [System.IO.File]::ReadAllText($item.FullName, $UTF8).Replace("{{DATE}}", $today)
    [System.IO.File]::WriteAllText($dst, $txt, $UTF8)
  } else {
    Copy-Item -LiteralPath $item.FullName -Destination $dst -Force
  }
  $count++
}

Write-Output "Initialized blank AI Memory Vault at $target ($count files, date=$today)."

if (-not $NoGit -and (Get-Command git -ErrorAction SilentlyContinue)) {
  & git -C $target init -b main | Out-Null
  if (-not $NoHooks) {
    & (Join-Path $Here "install_hooks.ps1") -Vault $target
  }
  & git -C $target add -A | Out-Null
  Write-Output "Git initialized and files staged. Make your first commit with: git -C `"$target`" commit -m `"Initialize AI Memory Vault`""
}
