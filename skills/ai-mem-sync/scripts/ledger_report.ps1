<#
.SYNOPSIS
  Summarize Experiences\Agent Ledger.md into a per-agent/model scorecard (PowerShell 5.1+ fallback).
#>
[CmdletBinding()]
param(
  [Parameter(Position = 0)]
  [string]$Path = $(if ($env:AI_MEM_VAULT) { Join-Path $env:AI_MEM_VAULT "Experiences\Agent Ledger.md" } else { Join-Path (Join-Path $HOME "AI-mem") "Experiences\Agent Ledger.md" }),
  [switch]$Json
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$UTF8 = New-Object System.Text.UTF8Encoding($false)
$EMDASH = [char]0x2014
$ELLIPSIS = [char]0x2026

if (Test-Path -LiteralPath $Path -PathType Container) {
  $Path = Join-Path $Path "Experiences\Agent Ledger.md"
}
if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) {
  [Console]::Error.WriteLine("ERROR: ledger not found: $Path")
  exit 2
}

function Clean-Cell([string]$Text, [int]$Width = 70) {
  $t = ([regex]::Replace($Text.Replace('|', '/'), "\s+", " ")).Trim()
  if ($t.Length -le $Width) { return $t }
  return $t.Substring(0, $Width - 1).TrimEnd() + $ELLIPSIS
}

function Get-Field([string]$Block, [string]$Name) {
  $m = [regex]::Match($Block, "(?m)^\s*-\s*" + [regex]::Escape($Name) + "(.*)$")
  if ($m.Success) { return $m.Groups[1].Value.Trim() }
  return ""
}

$content = [System.IO.File]::ReadAllText($Path, $UTF8)
$lines = [regex]::Split($content, "\r?\n")
$starts = New-Object System.Collections.Generic.List[hashtable]
$headRe = "^##\s+(\d{4}-\d{2}-\d{2})(?:[ T]\d{2}:\d{2})?\s*[$EMDASH-]\s+(.+?)\s*$"
for ($i = 0; $i -lt $lines.Count; $i++) {
  $m = [regex]::Match($lines[$i], $headRe)
  if ($m.Success) { $starts.Add(@{ Idx = $i; Date = $m.Groups[1].Value; Title = $m.Groups[2].Value.Trim() }) }
}

$entries = New-Object System.Collections.Generic.List[hashtable]
for ($pos = 0; $pos -lt $starts.Count; $pos++) {
  $st = $starts[$pos]
  $end = if ($pos + 1 -lt $starts.Count) { $starts[$pos + 1].Idx } else { $lines.Count }
  $block = if ($st.Idx + 1 -lt $end) { ($lines[($st.Idx + 1)..($end - 1)] -join "`n") } else { "" }
  $ident = Get-Field $block "Identity:"
  $attrs = @{}
  foreach ($part in $ident.Split(';')) {
    if ($part.Contains('=')) {
      $kv = $part.Split('=', 2)
      $attrs[$kv[0].Trim().ToLower()] = $kv[1].Trim()
    }
  }
  $outcome = Get-Field $block "Outcome:"
  $sm = [regex]::Match($outcome, "^(success|partial|failed)\b", "IgnoreCase")
  $status = if ($sm.Success) { $sm.Groups[1].Value.ToLower() } else { "unknown" }
  $scm = [regex]::Match((Get-Field $block "Self-assessment:"), "(\d)\s*/\s*5")
  $score = if ($scm.Success) { [int]$scm.Groups[1].Value } else { $null }
  $errorsText = Get-Field $block "Errors or risks I hit:"
  $limitsText = Get-Field $block "What I could not verify:"
  $sep = " $EMDASH "
  $task = if ($st.Title.Contains($sep)) { $st.Title.Substring($st.Title.IndexOf($sep) + $sep.Length) } else { $st.Title }
  $agentName = if ($attrs.ContainsKey("name")) { $attrs["name"] } else { $st.Title.Split($EMDASH)[0].Trim() }
  $entries.Add(@{
    date = $st.Date
    heading = $st.Title
    task = $task
    agent = $agentName
    maker = if ($attrs.ContainsKey("maker")) { $attrs["maker"] } else { "unknown" }
    model = if ($attrs.ContainsKey("model")) { $attrs["model"] } else { "unknown" }
    app = if ($attrs.ContainsKey("app/harness")) { $attrs["app/harness"] } else { "unknown" }
    status = $status
    score = $score
    errors_reported = ([bool]$errorsText -and -not ($errorsText -match "^none\b"))
    limits_reported = ([bool]$limitsText -and -not ($limitsText -match "^none\b"))
    outcome = $outcome
  })
}

$groupMap = @{}
foreach ($e in $entries) {
  $key = "$($e.agent)|$($e.model)|$($e.maker)|$($e.app)"
  if (-not $groupMap.ContainsKey($key)) {
    $groupMap[$key] = @{
      agent = $e.agent; model = $e.model; maker = $e.maker; app = $e.app
      entries = 0; success = 0; partial = 0; failed = 0; errors_reported = 0; latest = $e.date
      scores = New-Object System.Collections.Generic.List[int]
    }
  }
  $g = $groupMap[$key]
  $g.entries++
  if ($e.status -eq "success") { $g.success++ }
  elseif ($e.status -eq "partial") { $g.partial++ }
  elseif ($e.status -eq "failed") { $g.failed++ }
  if ($e.errors_reported) { $g.errors_reported++ }
  if ($null -ne $e.score) { $g.scores.Add($e.score) }
  if ($e.date -gt $g.latest) { $g.latest = $e.date }
}

$groups = @($groupMap.Values | Sort-Object @{ Expression = { -$_.entries } }, @{ Expression = { $_.agent.ToLower() } })
foreach ($g in $groups) {
  if ($g.scores.Count -gt 0) {
    $sum = 0; foreach ($s in $g.scores) { $sum += $s }
    $g["avg_score"] = [Math]::Round($sum / $g.scores.Count, 2)
  } else {
    $g["avg_score"] = $null
  }
  $g.Remove("scores") | Out-Null
}

if ($Json) {
  Write-Output (@{ ledger = $Path; entries = @($entries); groups = $groups } | ConvertTo-Json -Depth 5)
  exit 0
}

$latest = if ($entries.Count -gt 0) { ($entries | ForEach-Object { $_.date } | Sort-Object | Select-Object -Last 1) } else { "none" }
Write-Output "# Agent Ledger Scorecard"
Write-Output ""
Write-Output "- Ledger: ``$Path``"
Write-Output "- Entries: $($entries.Count); latest entry: $latest"
Write-Output ""
Write-Output "## By agent and model"
Write-Output ""
Write-Output "| Agent | Model | Maker | App / harness | Entries | Success | Partial | Failed | Errors reported | Avg self-score | Latest |"
Write-Output "|---|---|---|---|---|---|---|---|---|---|---|"
foreach ($g in $groups) {
  $avg = if ($null -ne $g.avg_score) { "$($g.avg_score)/5" } else { "$EMDASH" }
  Write-Output "| $(Clean-Cell $g.agent 30) | $(Clean-Cell $g.model 46) | $(Clean-Cell $g.maker 20) | $(Clean-Cell $g.app 80) | $($g.entries) | $($g.success) | $($g.partial) | $($g.failed) | $($g.errors_reported) | $avg | $($g.latest) |"
}
Write-Output ""
Write-Output "## Entries"
Write-Output ""
Write-Output "| Date | Agent | Model | Task | Outcome | Self-score | Errors | Limits |"
Write-Output "|---|---|---|---|---|---|---|---|"
foreach ($e in $entries) {
  $sc = if ($null -ne $e.score) { "$($e.score)/5" } else { "$EMDASH" }
  $err = if ($e.errors_reported) { "yes" } else { "no" }
  $lim = if ($e.limits_reported) { "yes" } else { "no" }
  Write-Output "| $($e.date) | $(Clean-Cell $e.agent 24) | $(Clean-Cell $e.model 38) | $(Clean-Cell $e.task 44) | $(Clean-Cell $e.outcome 60) | $sc | $err | $lim |"
}
