<#
.SYNOPSIS
  Verify ~/AI-mem integrity (PowerShell 5.1+ fallback when Python is not installed).
.DESCRIPTION
  Mirrors check_vault.py rules: broken/ambiguous wikilinks, unindexed category/project
  notes, secret patterns, missing critical files, frontmatter/template checks, project
  counts, and Agent Ledger compliance (fields, changelog date, git-aware uncommitted
  changes, and --check-push / -CheckPush commit ranges).
  Exit 0 = pass (or warnings without -Strict); exit 1 = error (or warning with -Strict); exit 2 = missing vault.
#>
[CmdletBinding()]
param(
  [Parameter(Position = 0)]
  [string]$Vault = $(if ($env:AI_MEM_VAULT) { $env:AI_MEM_VAULT } else { Join-Path $HOME "AI-mem" }),
  [switch]$Strict,
  [switch]$CheckPush,
  [switch]$Json
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$UTF8 = New-Object System.Text.UTF8Encoding($false)
$BOM = [char]0xFEFF
$EMDASH = [char]0x2014

$IgnoredDirs = @(".git", ".obsidian", ".trash", ".cloud-attachments", "node_modules", "target")
$GitIgnoredPrefixes = @($IgnoredDirs | Where-Object { $_ -ne ".git" } | Sort-Object | ForEach-Object { "$_/" })

$SecretPatterns = @(
  @{ Label = "OpenAI/API sk- token"; Regex = "\bsk-[A-Za-z0-9_-]{20,}\b" },
  @{ Label = "GitHub PAT"; Regex = "\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b" },
  @{ Label = "Google API key"; Regex = "\bAIza[0-9A-Za-z_-]{35}\b" },
  @{ Label = "Roblox cookie"; Regex = "_\|WARNING:-DO-NOT-SHARE-THIS\." },
  @{ Label = "Private key header"; Regex = "-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----" }
)

$IndexCoverageSpecs = @(
  @{ Index = "Procedures/Procedure Index.md"; Subdirs = @("Procedures/Instructions", "Procedures/Workflows", "Procedures/Troubleshooting") },
  @{ Index = "Knowledge/Knowledge Index.md"; Subdirs = @("Knowledge/Concepts", "Knowledge/Research", "Knowledge/Technical Knowledge", "Knowledge/General Information") },
  @{ Index = "Decisions/Decision Index.md"; Subdirs = @("Decisions/Decision Records") }
)

$CriticalFiles = @(
  "00 Start Here.md",
  "AGENTS.md",
  "Memory Index.md",
  "Memory Changelog.md",
  "Inbox.md",
  "Core Memory/Agent Identity and Reasoning Protocol.md",
  "Experiences/Agent Ledger.md",
  "Templates/Agent Session Record.md",
  "Projects/Project Index.md"
)

$ProjectCoreFiles = @("Overview.md", "Context.md", "Decisions.md", "Tasks and Progress.md")
$RequiredFmFields = @("type", "created", "updated", "source", "confidence", "status")
$AllowedValues = @{
  "source" = @("user-stated", "agent-observed", "research", "agent-inferred")
  "confidence" = @("high", "medium", "low")
  "status" = @("active", "archived", "superseded", "draft")
}
$AllowedTypes = @(
  "note", "knowledge", "technical-knowledge", "research", "entity", "general-memory",
  "project", "project-context", "project-decisions", "project-tasks", "project-reference",
  "decision", "lesson", "lesson-learned", "past-event", "session", "procedure",
  "core-memory", "index", "changelog", "inbox", "system", "ledger", "template"
)

$LedgerRel = "Experiences/Agent Ledger.md"
$LedgerHeadingRegex = "^##\s+(\d{4}-\d{2}-\d{2})(?:[ T]\d{2}:\d{2})?\s*[$EMDASH-]\s+(.+?)\s*$"
$LedgerFields = @(
  "Identity:",
  "Identity source:",
  "Session scope:",
  "Files changed:",
  "Reasoning summary:",
  "Outcome:",
  "Errors or risks I hit:",
  "What I could not verify:",
  "Self-assessment:"
)

function Get-RelPosix([string]$Root, [string]$FullPath) {
  $r = $Root.TrimEnd('\', '/')
  if ($FullPath.StartsWith($r, [System.StringComparison]::OrdinalIgnoreCase)) {
    return $FullPath.Substring($r.Length).TrimStart('\', '/').Replace('\', '/')
  }
  return $FullPath.Replace('\', '/')
}

function Is-IgnoredRel([string]$Rel) {
  $parts = $Rel.Split('/')
  foreach ($part in $parts) {
    if ($IgnoredDirs -contains $part) { return $true }
  }
  return $false
}

function Read-TextUtf8([string]$Path) {
  return [System.IO.File]::ReadAllText($Path, $UTF8)
}

function Split-Lines([string]$Text) {
  if ($null -eq $Text -or $Text.Length -eq 0) { return @() }
  return [regex]::Split($Text, "\r?\n")
}

function Strip-Code([string]$Text) {
  $bt = [char]0x60
  $fence = "$bt$bt$bt"
  $t = [regex]::Replace($Text, "(?s)$fence.*?$fence", "")
  return [regex]::Replace($t, "$bt[^$bt\r\n]+$bt", "")
}

function Test-IsoDate([string]$Value) {
  if ($Value -notmatch "^\d{4}-\d{2}-\d{2}$") { return $null }
  try {
    return [datetime]::ParseExact($Value, "yyyy-MM-dd", [System.Globalization.CultureInfo]::InvariantCulture).Date
  } catch {
    return $null
  }
}

function Split-Frontmatter([string]$Content) {
  $lines = Split-Lines $Content
  if ($lines.Count -eq 0 -or $lines[0].Trim() -ne "---") {
    return @{ Fields = $null; Problem = "missing frontmatter" }
  }
  for ($i = 1; $i -lt $lines.Count; $i++) {
    if ($lines[$i].Trim() -eq "---") {
      $fields = @{}
      for ($j = 1; $j -lt $i; $j++) {
        $m = [regex]::Match($lines[$j], "^([A-Za-z_][A-Za-z0-9_-]*):\s*(.*)$")
        if ($m.Success) {
          $key = $m.Groups[1].Value
          $val = $m.Groups[2].Value.Trim()
          if ($val.StartsWith("[") -and $val.EndsWith("]")) {
            $val = $val.Substring(1, $val.Length - 2).Trim()
          }
          $fields[$key] = $val.Trim("'", '"')
        }
      }
      return @{ Fields = $fields; Problem = $null }
    }
  }
  return @{ Fields = $null; Problem = "frontmatter has no closing ---" }
}

function Check-Frontmatter([string]$Rel, [string]$Content, [bool]$IsTemplate, [datetime]$Today) {
  $problems = New-Object System.Collections.Generic.List[string]
  $tag = if ($IsTemplate) { "[TEMPLATE]" } else { "[FRONTMATTER]" }
  $parsed = Split-Frontmatter $Content
  if ($null -eq $parsed.Fields) {
    $problems.Add("$tag ${Rel}: $($parsed.Problem)")
    return $problems
  }
  $fields = $parsed.Fields
  foreach ($key in $RequiredFmFields) {
    if (-not $fields.ContainsKey($key)) {
      $problems.Add("$tag ${Rel}: missing field '$key'")
    } elseif (-not $fields[$key] -and -not $IsTemplate) {
      $problems.Add("$tag ${Rel}: empty field '$key'")
    }
  }
  if ($IsTemplate) { return $problems }

  foreach ($key in $AllowedValues.Keys) {
    if ($fields.ContainsKey($key) -and $fields[$key]) {
      $val = $fields[$key]
      if ($AllowedValues[$key] -notcontains $val) {
        $joined = ($AllowedValues[$key] | Sort-Object | ForEach-Object { "'$_'" }) -join ", "
        $problems.Add("$tag ${Rel}: $key='$val' is not one of [$joined]")
      }
    }
  }
  if ($fields.ContainsKey("type") -and $fields["type"]) {
    $tval = $fields["type"]
    if ($AllowedTypes -notcontains $tval) {
      $problems.Add("$tag ${Rel}: type='$tval' is not in the documented type list")
    }
  }
  $dates = @{}
  foreach ($key in @("created", "updated")) {
    if (-not $fields.ContainsKey($key) -or -not $fields[$key]) { continue }
    $val = $fields[$key]
    $dt = Test-IsoDate $val
    if ($null -eq $dt) {
      $problems.Add("$tag ${Rel}: $key='$val' is not a valid YYYY-MM-DD date")
    } else {
      $dates[$key] = $dt
      if ($dt -gt $Today) {
        $problems.Add("$tag ${Rel}: $key=$val is in the future")
      }
    }
  }
  if ($dates.ContainsKey("created") -and $dates.ContainsKey("updated") -and $dates["updated"] -lt $dates["created"]) {
    $u = $dates["updated"].ToString("yyyy-MM-dd")
    $c = $dates["created"].ToString("yyyy-MM-dd")
    $problems.Add("$tag ${Rel}: updated $u is earlier than created $c")
  }
  return $problems
}

function Reduce-Changes([string[]]$Changed, [int]$Limit = 3) {
  if ($Changed.Count -le $Limit) { return $Changed }
  $shown = @($Changed[0..($Limit - 1)])
  $shown += "+$($Changed.Count - $Limit) more"
  return $shown
}

function Get-GitChangedFiles([string]$VaultRoot) {
  $git = Get-Command git -ErrorAction SilentlyContinue
  if (-not $git) { return $null }
  $psi = New-Object System.Diagnostics.ProcessStartInfo
  $psi.FileName = $git.Source
  $psi.Arguments = "-C `"$VaultRoot`" status --porcelain -z --untracked-files=all"
  $psi.RedirectStandardOutput = $true
  $psi.RedirectStandardError = $true
  $psi.UseShellExecute = $false
  $psi.StandardOutputEncoding = $UTF8
  $p = [System.Diagnostics.Process]::Start($psi)
  $stdout = $p.StandardOutput.ReadToEnd()
  $p.WaitForExit()
  if ($p.ExitCode -ne 0) { return $null }

  $changed = New-Object System.Collections.Generic.List[string]
  $parts = $stdout.Split([char]0)
  $idx = 0
  while ($idx -lt $parts.Count) {
    $entry = $parts[$idx]
    $idx++
    if ($entry.Length -lt 4) { continue }
    $st = $entry.Substring(0, 2)
    $path = $entry.Substring(3)
    if ($st.Contains("R") -or $st.Contains("C")) { $idx++ }
    $skip = $false
    foreach ($pref in $GitIgnoredPrefixes) {
      if ($path.StartsWith($pref)) { $skip = $true; break }
    }
    if (-not $skip) { $changed.Add($path) }
  }
  return ,$changed.ToArray()
}

function Invoke-GitNullList([string]$VaultRoot, [string]$GitArgs) {
  $git = Get-Command git -ErrorAction SilentlyContinue
  if (-not $git) { return @{ Code = 1; Items = @() } }
  $psi = New-Object System.Diagnostics.ProcessStartInfo
  $psi.FileName = $git.Source
  $psi.Arguments = "-C `"$VaultRoot`" $GitArgs"
  $psi.RedirectStandardOutput = $true
  $psi.RedirectStandardError = $true
  $psi.UseShellExecute = $false
  $psi.StandardOutputEncoding = $UTF8
  $p = [System.Diagnostics.Process]::Start($psi)
  $stdout = $p.StandardOutput.ReadToEnd()
  $p.WaitForExit()
  if ($p.ExitCode -ne 0) { return @{ Code = $p.ExitCode; Items = @() } }
  $items = @($stdout.Split([char]0) | Where-Object { $_ -ne "" })
  return @{ Code = 0; Items = $items }
}

function Check-PushLedger([string]$VaultRoot, [array]$Updates) {
  $zero = "0" * 40
  $warns = New-Object System.Collections.Generic.List[string]
  foreach ($u in $Updates) {
    $localRef = $u.LocalRef
    $localSha = $u.LocalSha
    $remoteSha = $u.RemoteSha
    if (-not $localSha -or $localSha -eq $zero) { continue }
    $changedSet = New-Object "System.Collections.Generic.HashSet[string]"
    $usedDiff = $false
    if ($remoteSha -and $remoteSha -ne $zero) {
      $prevEap = $ErrorActionPreference
      $ErrorActionPreference = "Continue"
      $objType = (& git -C $VaultRoot cat-file -t $remoteSha 2>$null | Out-String).Trim()
      $catExit = $LASTEXITCODE
      $ErrorActionPreference = $prevEap
      if ($catExit -eq 0 -and $objType -eq "commit") {
        $diff = Invoke-GitNullList $VaultRoot "diff --name-only -z $remoteSha..$localSha"
        if ($diff.Code -eq 0) {
          foreach ($item in $diff.Items) { [void]$changedSet.Add($item) }
          $usedDiff = $true
        }
      }
    }
    if (-not $usedDiff) {
      $prevEap = $ErrorActionPreference
      $ErrorActionPreference = "Continue"
      $revs = @(& git -C $VaultRoot rev-list $localSha --not --remotes 2>$null)
      $revExit = $LASTEXITCODE
      $ErrorActionPreference = $prevEap
      if ($revExit -eq 0 -and $revs.Count -gt 0) {
        foreach ($sha in $revs) {
          $s = "$sha".Trim()
          if ($s) {
            $dt = Invoke-GitNullList $VaultRoot "diff-tree --root -r --no-commit-id --name-only -z $s"
            foreach ($item in $dt.Items) { [void]$changedSet.Add($item) }
          }
        }
      }
    }
    $filtered = @($changedSet | Sort-Object | Where-Object {
      $item = $_
      $ign = $false
      foreach ($pref in $GitIgnoredPrefixes) {
        if ($item.StartsWith($pref)) { $ign = $true; break }
      }
      -not $ign
    })
    if ($filtered.Count -gt 0 -and -not ($filtered -contains $LedgerRel)) {
      $summary = (Reduce-Changes $filtered) -join ", "
      $warns.Add("[LEDGER] pushed commits on $localRef modify vault files without updating $LedgerRel (changed: $summary)")
    }
  }
  return $warns
}

function Check-Ledger([string]$Content, [string]$ChangelogText) {
  $problems = New-Object System.Collections.Generic.List[string]
  $lines = Split-Lines $Content
  $starts = New-Object System.Collections.Generic.List[hashtable]
  for ($i = 0; $i -lt $lines.Count; $i++) {
    $m = [regex]::Match($lines[$i], $LedgerHeadingRegex)
    if ($m.Success) {
      $starts.Add(@{ Idx = $i; Date = $m.Groups[1].Value; Title = $m.Groups[2].Value.Trim() })
    }
  }
  $models = New-Object System.Collections.Generic.List[string]
  $latestLedger = $null
  for ($pos = 0; $pos -lt $starts.Count; $pos++) {
    $st = $starts[$pos]
    $end = if ($pos + 1 -lt $starts.Count) { $starts[$pos + 1].Idx } else { $lines.Count }
    $blockLines = if ($st.Idx + 1 -lt $end) { $lines[($st.Idx + 1)..($end - 1)] } else { @() }
    $block = $blockLines -join "`n"
    foreach ($field in $LedgerFields) {
      $pat = "(?m)^\s*-\s*" + [regex]::Escape($field)
      if ($block -notmatch $pat) {
        $problems.Add("[LEDGER] entry '$($st.Date) $EMDASH $($st.Title)' is missing line '$field'")
      }
    }
    if ($null -eq $latestLedger -or $st.Date -gt $latestLedger) { $latestLedger = $st.Date }
    $mm = [regex]::Match($block, "(?m)^\s*-\s*Identity:.*?model=([^;]+)")
    if ($mm.Success) { $models.Add($mm.Groups[1].Value.Trim()) } else { $models.Add("unknown") }
  }

  $clMatches = [regex]::Matches($ChangelogText, "(?m)^##\s+(\d{4}-\d{2}-\d{2})\s*$")
  $latestCl = $null
  foreach ($cm in $clMatches) {
    $d = $cm.Groups[1].Value
    if ($null -eq $latestCl -or $d -gt $latestCl) { $latestCl = $d }
  }
  if ($latestCl -and ($null -eq $latestLedger -or $latestLedger -lt $latestCl)) {
    $shown = if ($latestLedger) { $latestLedger } else { "none" }
    $problems.Add("[LEDGER] no agent ledger entry for the latest changelog date $latestCl (latest entry: $shown)")
  }
  $noun = if ($starts.Count -eq 1) { "entry" } else { "entries" }
  $shownLatest = if ($latestLedger) { $latestLedger } else { "none" }
  $summary = "$($starts.Count) $noun, latest $shownLatest"
  if ($models.Count -gt 0) {
    $tailStart = [Math]::Max(0, $models.Count - 3)
    $tail = @($models[$tailStart..($models.Count - 1)])
    $summary += "; models: " + ($tail -join ", ")
  }
  return @{ Problems = $problems; Summary = $summary }
}

if (-not (Test-Path -LiteralPath $Vault -PathType Container)) {
  [Console]::Error.WriteLine("ERROR: Vault directory not found: $Vault")
  exit 2
}

$vaultRoot = (Resolve-Path -LiteralPath $Vault).ProviderPath
$allFiles = New-Object System.Collections.Generic.List[hashtable]
foreach ($item in (Get-ChildItem -LiteralPath $vaultRoot -Recurse -File -Force)) {
  $rel = Get-RelPosix $vaultRoot $item.FullName
  if (Is-IgnoredRel $rel) { continue }
  $allFiles.Add(@{ Path = $item.FullName; Rel = $rel; Name = $item.Name; Ext = $item.Extension; Base = $item.BaseName })
}

$relPaths = New-Object "System.Collections.Generic.HashSet[string]"
$byName = @{}
foreach ($f in $allFiles) {
  [void]$relPaths.Add($f.Rel)
  if ($f.Rel.EndsWith(".md")) { [void]$relPaths.Add($f.Rel.Substring(0, $f.Rel.Length - 3)) }
  if (-not $byName.ContainsKey($f.Name)) { $byName[$f.Name] = New-Object System.Collections.Generic.List[string] }
  $byName[$f.Name].Add($f.Rel)
  if ($f.Ext -eq ".md") {
    if (-not $byName.ContainsKey($f.Base)) { $byName[$f.Base] = New-Object System.Collections.Generic.List[string] }
    $byName[$f.Base].Add($f.Rel)
  }
}

$mdFiles = @($allFiles | Where-Object { $_.Ext.ToLower() -eq ".md" } | Sort-Object { $_.Rel })
$today = (Get-Date).Date

$brokenLinks = New-Object System.Collections.Generic.List[hashtable]
$secretHits = New-Object System.Collections.Generic.List[hashtable]
$warnings = New-Object System.Collections.Generic.List[string]

foreach ($mf in $mdFiles) {
  $content = Read-TextUtf8 $mf.Path
  $rawLines = Split-Lines $content
  for ($ln = 0; $ln -lt $rawLines.Count; $ln++) {
    foreach ($sp in $SecretPatterns) {
      if ([regex]::IsMatch($rawLines[$ln], $sp.Regex)) {
        $secretHits.Add(@{ Rel = $mf.Rel; Line = ($ln + 1); Label = $sp.Label })
      }
    }
  }
  $cleaned = Strip-Code $content
  $cleanLines = Split-Lines $cleaned
  for ($ln = 0; $ln -lt $cleanLines.Count; $ln++) {
    foreach ($m in [regex]::Matches($cleanLines[$ln], "\[\[([^\[\]]+)\]\]")) {
      $rawTarget = $m.Groups[1].Value
      $target = $rawTarget.Split('|')[0].Split('#')[0].Trim()
      if (-not $target) { continue }
      $resolved = $relPaths.Contains($target) -or $byName.ContainsKey($target) -or $relPaths.Contains("$target.md") -or $byName.ContainsKey("$target.md")
      if (-not $resolved) {
        $brokenLinks.Add(@{ Rel = $mf.Rel; Line = ($ln + 1); Target = $rawTarget })
      } elseif (-not $target.Contains("/") -and -not $relPaths.Contains($target) -and -not $relPaths.Contains("$target.md")) {
        if ($byName.ContainsKey($target) -and $byName[$target].Count -gt 1) {
          $warnings.Add("[AMBIGUOUS] $($mf.Rel):$($ln + 1) -> [[$target]] matches $($byName[$target].Count) files (use a vault-relative path with alias)")
        }
      }
    }
  }
  $fmProbs = Check-Frontmatter $mf.Rel $content ($mf.Rel.StartsWith("Templates/")) $today
  foreach ($wp in $fmProbs) { $warnings.Add($wp) }
}

$missingCritical = New-Object System.Collections.Generic.List[string]
foreach ($crit in $CriticalFiles) {
  $p = Join-Path $vaultRoot ($crit.Replace('/', '\'))
  if (-not (Test-Path -LiteralPath $p -PathType Leaf)) { $missingCritical.Add($crit) }
}

$unindexed = New-Object System.Collections.Generic.List[hashtable]
foreach ($spec in $IndexCoverageSpecs) {
  $idxPath = Join-Path $vaultRoot ($spec.Index.Replace('/', '\'))
  if (-not (Test-Path -LiteralPath $idxPath -PathType Leaf)) { continue }
  $idxText = Read-TextUtf8 $idxPath
  foreach ($sub in $spec.Subdirs) {
    $subPath = Join-Path $vaultRoot ($sub.Replace('/', '\'))
    if (-not (Test-Path -LiteralPath $subPath -PathType Container)) { continue }
    foreach ($it in (Get-ChildItem -LiteralPath $subPath -File | Sort-Object Name)) {
      if ($it.Name.StartsWith(".")) { continue }
      $itRel = Get-RelPosix $vaultRoot $it.FullName
      $cands = @($it.Name, $itRel)
      if ($it.Extension -eq ".md") { $cands += $it.BaseName; $cands += $itRel.Substring(0, $itRel.Length - 3) }
      $found = $false
      foreach ($c in $cands) {
        if ($idxText.Contains("[[$c")) { $found = $true; break }
      }
      if (-not $found) { $unindexed.Add(@{ Index = $spec.Index; Item = $itRel }) }
    }
  }
}

$unindexedProjects = New-Object System.Collections.Generic.List[hashtable]
$projectsDir = Join-Path $vaultRoot "Projects"
$piPath = Join-Path $projectsDir "Project Index.md"
$piText = if (Test-Path -LiteralPath $piPath -PathType Leaf) { Read-TextUtf8 $piPath } else { "" }
$miPath = Join-Path $vaultRoot "Memory Index.md"
$miText = if (Test-Path -LiteralPath $miPath -PathType Leaf) { Read-TextUtf8 $miPath } else { "" }
$projectFolders = @(if (Test-Path -LiteralPath $projectsDir -PathType Container) {
  Get-ChildItem -LiteralPath $projectsDir -Directory | Sort-Object { $_.Name.ToLower() }
})

foreach ($folder in $projectFolders) {
  $name = $folder.Name
  $linkPath = "Projects/$name/Overview"
  if (-not $piText.Contains($linkPath)) { $unindexedProjects.Add(@{ Index = "Projects/Project Index.md"; Item = "Projects/$name" }) }
  if (-not $miText.Contains($linkPath)) { $unindexedProjects.Add(@{ Index = "Memory Index.md"; Item = "Projects/$name" }) }
  foreach ($core in $ProjectCoreFiles) {
    if (-not (Test-Path -LiteralPath (Join-Path $folder.FullName $core) -PathType Leaf)) {
      $warnings.Add("[PROJECT] Projects/$name is missing $core")
    }
  }
}
if ($piText) {
  $m = [regex]::Match($piText, "##\s+Active Projects\s*\((\d+)\)")
  if ($m.Success -and [int]$m.Groups[1].Value -ne $projectFolders.Count) {
    $warnings.Add("[INDEX] Projects/Project Index.md says $($m.Groups[1].Value) active projects, found $($projectFolders.Count) folders")
  }
}
if ($miText) {
  $m = [regex]::Match($miText, "(\d+)\s+Active Projects")
  if ($m.Success -and [int]$m.Groups[1].Value -ne $projectFolders.Count) {
    $warnings.Add("[INDEX] Memory Index.md says $($m.Groups[1].Value) active projects, found $($projectFolders.Count) folders")
  }
}

$ledgerSummary = "not found"
$ledgerPath = Join-Path $vaultRoot ($LedgerRel.Replace('/', '\'))
if (Test-Path -LiteralPath $ledgerPath -PathType Leaf) {
  $clPath = Join-Path $vaultRoot "Memory Changelog.md"
  $clText = if (Test-Path -LiteralPath $clPath -PathType Leaf) { Read-TextUtf8 $clPath } else { "" }
  $lres = Check-Ledger (Read-TextUtf8 $ledgerPath) $clText
  $ledgerSummary = $lres.Summary
  foreach ($lp in $lres.Problems) { $warnings.Add($lp) }
  $changedRaw = Get-GitChangedFiles $vaultRoot
  $changed = if ($null -ne $changedRaw) { @($changedRaw) } else { $null }
  if ($null -ne $changed -and $changed.Count -gt 0 -and -not ($changed -contains $LedgerRel)) {
    $shown = (Reduce-Changes $changed) -join ", "
    $warnings.Add("[LEDGER] vault files have uncommitted changes, but $LedgerRel is not updated (append a ledger entry for this session; changed: $shown)")
  }
}

if ($CheckPush) {
  $updates = New-Object System.Collections.Generic.List[hashtable]
  while ($null -ne ($rawLine = [Console]::In.ReadLine())) {
    $cleanLine = $rawLine.TrimStart($BOM).Trim()
    if (-not $cleanLine) { continue }
    $parts = $cleanLine -split "\s+"
    if ($parts.Count -eq 4) {
      $updates.Add(@{ LocalRef = $parts[0]; LocalSha = $parts[1]; RemoteRef = $parts[2]; RemoteSha = $parts[3] })
    }
  }
  if ($updates.Count -gt 0) {
    foreach ($pw in (Check-PushLedger $vaultRoot $updates.ToArray())) { $warnings.Add($pw) }
  }
}

$hasErrors = ($brokenLinks.Count -gt 0 -or $secretHits.Count -gt 0 -or $unindexed.Count -gt 0 -or $unindexedProjects.Count -gt 0 -or $missingCritical.Count -gt 0)

if ($Json) {
  $obj = @{
    vault_root = $vaultRoot
    files = $allFiles.Count
    md_files = $mdFiles.Count
    broken_links = @($brokenLinks)
    unindexed = @($unindexed)
    unindexed_projects = @($unindexedProjects)
    missing_critical = @($missingCritical)
    secret_hits = @($secretHits)
    ledger_summary = $ledgerSummary
    warnings = @($warnings)
    has_errors = $hasErrors
  }
  Write-Output ($obj | ConvertTo-Json -Depth 5)
} else {
  Write-Output "AI-Mem Vault Check: $vaultRoot"
  Write-Output "- Total tracked files: $($allFiles.Count) ($($mdFiles.Count) Markdown notes)"
  Write-Output "- Broken wikilinks: $($brokenLinks.Count)"
  foreach ($b in $brokenLinks) { Write-Output "  [BROKEN] $($b.Rel):$($b.Line) -> [[$($b.Target)]]" }
  Write-Output "- Unindexed category files: $($unindexed.Count)"
  foreach ($u in $unindexed) { Write-Output "  [UNINDEXED] $($u.Item) missing from $($u.Index)" }
  Write-Output "- Unindexed project folders: $($unindexedProjects.Count)"
  foreach ($u in $unindexedProjects) { Write-Output "  [UNINDEXED] $($u.Item) missing from $($u.Index)" }
  Write-Output "- Missing critical files: $($missingCritical.Count)"
  foreach ($mc in $missingCritical) { Write-Output "  [MISSING] $mc" }
  Write-Output "- Secret scan hits: $($secretHits.Count)"
  foreach ($s in $secretHits) { Write-Output "  [SECRET] $($s.Rel):$($s.Line) matched $($s.Label)" }
  Write-Output "- Agent ledger: $ledgerSummary"
  Write-Output "- Warnings: $($warnings.Count)"
  foreach ($w in $warnings) { Write-Output "  $w" }
}

if ($hasErrors -or ($Strict -and $warnings.Count -gt 0)) { exit 1 }
exit 0
