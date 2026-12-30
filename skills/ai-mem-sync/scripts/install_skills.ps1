<#
.SYNOPSIS
  Sync or verify shared canonical skills across installed AI tools (PowerShell 5.1+ fallback).
#>
[CmdletBinding()]
param(
  [string]$SkillsRoot = "",
  [string[]]$Skill = @("ai-memory", "ai-mem-refresh", "grill-me+"),
  [string[]]$TargetDir = @(),
  [switch]$Check,
  [switch]$DryRun
)

Set-StrictMode -Version Latest
$Here = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not $SkillsRoot) { $SkillsRoot = [System.IO.Path]::GetFullPath((Join-Path $Here "..\..")) }
$ErrorActionPreference = "Stop"

$HermesCats = @{
  "ai-memory" = "note-taking"
  "ai-mem-refresh" = "productivity"
  "grill-me+" = "productivity"
}

function Get-TreeManifest([string]$Root) {
  $map = @{}
  if (-not (Test-Path -LiteralPath $Root -PathType Container)) { return $map }
  $prefixLen = $Root.TrimEnd('\', '/').Length + 1
  foreach ($f in (Get-ChildItem -LiteralPath $Root -Recurse -File -Force | Sort-Object FullName)) {
    $rel = $f.FullName.Substring($prefixLen).Replace('\', '/')
    if ($rel -match "(^|/)(__pycache__|\.git|\.DS_Store)(/|$)" -or $f.Extension -eq ".pyc") { continue }
    $map[$rel] = (Get-FileHash -LiteralPath $f.FullName -Algorithm SHA256).Hash.ToLower()
  }
  return $map
}

function Get-Targets([string]$Name) {
  $cat = if ($HermesCats.ContainsKey($Name)) { $HermesCats[$Name] } else { "productivity" }
  return @(
    @{ Label = "Antigravity / Gemini CLI"; Path = Join-Path $HOME ".gemini\config\skills\$Name" },
    @{ Label = "Claude Code"; Path = Join-Path $HOME ".claude\skills\$Name" },
    @{ Label = "OpenAI Codex Desktop"; Path = Join-Path $HOME ".codex\skills\$Name" },
    @{ Label = "Shared Cross-Harness (~/.agents)"; Path = Join-Path $HOME ".agents\skills\$Name" },
    @{ Label = "OpenCode"; Path = Join-Path $HOME ".config\opencode\skills\$Name" },
    @{ Label = "Oh My Pi (omp)"; Path = Join-Path $HOME ".omp\agent\skills\$Name" },
    @{ Label = "Hermes Agent"; Path = Join-Path $HOME "AppData\Local\hermes\skills\$cat\$Name" }
  )
}

$drift = $false
foreach ($name in $Skill) {
  $src = Join-Path $SkillsRoot $name
  if (-not (Test-Path -LiteralPath (Join-Path $src "SKILL.md") -PathType Leaf)) {
    [Console]::Error.WriteLine("ERROR: canonical SKILL.md not found in $src")
    exit 2
  }
  $srcMan = Get-TreeManifest $src
  Write-Output "Canonical [$name]: $src ($($srcMan.Count) file(s))"
  $targets = @(Get-Targets $name)
  foreach ($custom in $TargetDir) {
    if ($custom) {
      $targets += @{ Label = "Custom ($custom)"; Path = (Join-Path $custom $name); IsCustom = $true }
    }
  }
  foreach ($t in $targets) {
    $dst = $t.Path
    $isCustom = ($t.ContainsKey("IsCustom") -and $t.IsCustom)
    if (-not $isCustom) {
      $parentProbe = Split-Path -Parent (Split-Path -Parent $dst)
      if (-not (Test-Path -LiteralPath $parentProbe)) {
        Write-Output "- SKIP $($t.Label): tool root not found ($parentProbe)"
        continue
      }
    }
    $dstMan = Get-TreeManifest $dst
    if ($Check) {
      $missing = @($srcMan.Keys | Where-Object { -not $dstMan.ContainsKey($_) } | Sort-Object)
      $extra = @($dstMan.Keys | Where-Object { -not $srcMan.ContainsKey($_) } | Sort-Object)
      $modified = @($srcMan.Keys | Where-Object { $dstMan.ContainsKey($_) -and $srcMan[$_] -ne $dstMan[$_] } | Sort-Object)
      if ($missing.Count -eq 0 -and $extra.Count -eq 0 -and $modified.Count -eq 0) {
        Write-Output "- OK   $($t.Label): $dst ($($dstMan.Count) file(s))"
      } else {
        $drift = $true
        Write-Output "- DRIFT $($t.Label): $dst (missing=[$($missing -join ', ')], modified=[$($modified -join ', ')], extra=[$($extra -join ', ')])"
      }
    } else {
      $changes = New-Object System.Collections.Generic.List[string]
      foreach ($rel in ($srcMan.Keys | Sort-Object)) {
        if (-not $dstMan.ContainsKey($rel) -or $dstMan[$rel] -ne $srcMan[$rel]) {
          $action = if ($dstMan.ContainsKey($rel)) { "update" } else { "create" }
          $targetFile = Join-Path $dst ($rel.Replace('/', '\'))
          $changes.Add("  [$action] $targetFile")
          if (-not $DryRun) {
            $tdir = Split-Path -Parent $targetFile
            if (-not (Test-Path -LiteralPath $tdir)) { New-Item -ItemType Directory -Path $tdir -Force | Out-Null }
            Copy-Item -LiteralPath (Join-Path $src ($rel.Replace('/', '\'))) -Destination $targetFile -Force
          }
        }
      }
      foreach ($rel in ($dstMan.Keys | Where-Object { -not $srcMan.ContainsKey($_) } | Sort-Object)) {
        $targetFile = Join-Path $dst ($rel.Replace('/', '\'))
        $changes.Add("  [remove] $targetFile")
        if (-not $DryRun -and (Test-Path -LiteralPath $targetFile)) { Remove-Item -LiteralPath $targetFile -Force }
      }
      $verb = if ($DryRun) { "WOULD SYNC" } else { "SYNCED" }
      $status = if ($changes.Count -gt 0) { "$verb ($($changes.Count) change(s))" } else { "UP-TO-DATE" }
      Write-Output "- $status $($t.Label): $dst"
      foreach ($c in $changes) { Write-Output $c }
    }
  }
}
if ($drift) { exit 1 }
exit 0
