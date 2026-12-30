<#
.SYNOPSIS
  Back up AI-mem (and optionally the skills repo) to a local drive, drive letter, external HDD/SSD, USB, or folder (PowerShell 5.1+, no Python required).
.EXAMPLE
  .\backup_local.ps1 -ListDrives
  .\backup_local.ps1 E:
  .\backup_local.ps1 D:\Backups -IncludeSkills
  .\backup_local.ps1 F: -DryRun
#>
[CmdletBinding()]
param(
  [Parameter(Position = 0)]
  [string]$Dest = "",
  [switch]$ListDrives,
  [string]$Vault = $(if ($env:AI_MEM_VAULT) { $env:AI_MEM_VAULT } else { Join-Path $HOME "AI-mem" }),
  [switch]$IncludeSkills,
  [string]$SkillsDir = "",
  [switch]$NoSubdir,
  [switch]$DryRun
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$BackupSubdir = "AI-mem-Backup"
$MinFreeBytes = 50MB
$UTF8 = New-Object System.Text.UTF8Encoding($false)
$DriveTypeNames = @{ 0 = "Unknown"; 1 = "NoRootDir"; 2 = "Removable"; 3 = "Fixed"; 4 = "Network"; 5 = "CDROM"; 6 = "RAMDisk" }

if (-not $SkillsDir) {
  $SkillsDir = Join-Path $HOME ".gemini\config\skills"
}

function Invoke-GitSafe([string]$Repo, [string[]]$GitArgs) {
  $prev = $ErrorActionPreference
  $ErrorActionPreference = "Continue"
  try {
    $out = (& git -C $Repo @GitArgs 2>&1 | Out-String).Trim()
    return @{ Code = $LASTEXITCODE; Out = $out }
  } finally {
    $ErrorActionPreference = $prev
  }
}

if ($ListDrives) {
  $disks = @(Get-CimInstance Win32_LogicalDisk | Where-Object { $_.DriveType -notin @(0, 1) } | Sort-Object DeviceID)
  if ($disks.Count -eq 0) {
    Write-Output "No drives found."
    exit 0
  }
  Write-Output ("{0,-10} {1,-11} {2,-22} {3,8} {4,9}" -f "Path", "Type", "Label", "Free GB", "Total GB")
  Write-Output ("-" * 64)
  foreach ($d in $disks) {
    $dtype = if ($DriveTypeNames.ContainsKey([int]$d.DriveType)) { $DriveTypeNames[[int]$d.DriveType] } else { "Unknown" }
    $label = if ($d.VolumeName) { $d.VolumeName } else { "" }
    if ($label.Length -gt 22) { $label = $label.Substring(0, 22) }
    $free = if ($null -ne $d.FreeSpace) { "{0:N1}" -f ($d.FreeSpace / 1GB) } else { "n/a" }
    $total = if ($null -ne $d.Size) { "{0:N1}" -f ($d.Size / 1GB) } else { "n/a" }
    Write-Output ("{0,-10} {1,-11} {2,-22} {3,8} {4,9}" -f ($d.DeviceID + "\"), $dtype, $label, $free, $total)
  }
  exit 0
}

if (-not $Dest) {
  [Console]::Error.WriteLine("ERROR: Provide a destination drive/path (e.g., E: or D:\Backups) or pass -ListDrives.")
  exit 2
}

if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
  [Console]::Error.WriteLine("ERROR: git is required on PATH.")
  exit 2
}

$s = $Dest.Trim().Trim('"')
if ($s -match "^[A-Za-z]:?$") {
  $target = "$($s.Substring(0, 1).ToUpper()):\"
} else {
  $target = $s
}
if (-not $NoSubdir) {
  $leaf = Split-Path -Leaf ($target.TrimEnd('\', '/'))
  if (-not $leaf -or $leaf.ToLower() -ne $BackupSubdir.ToLower()) {
    $target = Join-Path $target $BackupSubdir
  }
}

$probe = $target
while ($probe -and -not (Test-Path -LiteralPath $probe)) {
  $parent = Split-Path -Parent $probe
  if ($parent -eq $probe) { break }
  $probe = $parent
}
if (-not $probe -or -not (Test-Path -LiteralPath $probe)) {
  [Console]::Error.WriteLine("ERROR: Destination drive/root does not exist: $target")
  exit 2
}

$driveRoot = [System.IO.Path]::GetPathRoot($probe)
try {
  $di = New-Object System.IO.DriveInfo($driveRoot)
  if ($di.IsReady -and $di.AvailableFreeSpace -lt $MinFreeBytes) {
    [Console]::Error.WriteLine(("ERROR: Low free space on {0}: {1:N1} MB free (< 50 MB)." -f $driveRoot, ($di.AvailableFreeSpace / 1MB)))
    exit 2
  }
} catch {
  Write-Output "WARNING: Could not read free space on $driveRoot"
}

$stamp = (Get-Date).ToString("yyyy-MM-dd-HHmmss")
Write-Output "Destination: $target"

if (-not $DryRun) {
  if (-not (Test-Path -LiteralPath $target)) {
    New-Item -ItemType Directory -Path $target -Force | Out-Null
  }
  $writeTest = Join-Path $target ".write_test_$stamp"
  try {
    [System.IO.File]::WriteAllText($writeTest, "ok", $UTF8)
    Remove-Item -LiteralPath $writeTest -Force
  } catch {
    [Console]::Error.WriteLine("ERROR: Destination is not writable ($target): $($_.Exception.Message)")
    exit 2
  }
}

Add-Type -AssemblyName System.IO.Compression.FileSystem
$records = New-Object System.Collections.Generic.List[string]

function Backup-Repo([string]$RepoPath, [string]$Prefix) {
  if (-not (Test-Path -LiteralPath (Join-Path $RepoPath ".git"))) {
    throw "Not a Git repository: $RepoPath"
  }
  $headRes = Invoke-GitSafe $RepoPath @("rev-parse", "HEAD")
  if ($headRes.Code -ne 0) { throw "No commits found in $RepoPath" }
  $sha = $headRes.Out
  $statRes = Invoke-GitSafe $RepoPath @("status", "--porcelain")
  if ($statRes.Out) {
    Write-Output "WARNING: $RepoPath has uncommitted changes; bundle/zip snapshots committed HEAD ($($sha.Substring(0, 7)))."
  }
  $bundlePath = Join-Path $target "$Prefix-$stamp.bundle"
  $zipPath = Join-Path $target "$Prefix-$stamp.zip"
  if ($DryRun) {
    Write-Output "[DRY-RUN] $RepoPath @ $($sha.Substring(0, 7)) -> $bundlePath"
    Write-Output "[DRY-RUN] $RepoPath @ $($sha.Substring(0, 7)) -> $zipPath"
    return
  }
  $bRes = Invoke-GitSafe $RepoPath @("bundle", "create", $bundlePath, "--all")
  if ($bRes.Code -ne 0) { throw "git bundle create failed for ${RepoPath}: $($bRes.Out)" }
  $vRes = Invoke-GitSafe $RepoPath @("bundle", "verify", $bundlePath)
  if ($vRes.Code -ne 0) { throw "git bundle verify failed for ${bundlePath}: $($vRes.Out)" }

  $zRes = Invoke-GitSafe $RepoPath @("archive", "--format=zip", "-o", $zipPath, "HEAD")
  if ($zRes.Code -ne 0) { throw "git archive failed for ${RepoPath}: $($zRes.Out)" }
  $zf = [System.IO.Compression.ZipFile]::OpenRead($zipPath)
  $entryCount = $zf.Entries.Count
  $zf.Dispose()

  $bSize = (Get-Item -LiteralPath $bundlePath).Length
  $bHash = (Get-FileHash -LiteralPath $bundlePath -Algorithm SHA256).Hash.ToLower()
  $zSize = (Get-Item -LiteralPath $zipPath).Length
  $zHash = (Get-FileHash -LiteralPath $zipPath -Algorithm SHA256).Hash.ToLower()
  $records.Add("$Prefix-$stamp.bundle | $bSize B | SHA-256: $bHash | head: $sha | git bundle verify OK")
  $records.Add("$Prefix-$stamp.zip | $zSize B | SHA-256: $zHash | head: $sha | zip OK ($entryCount entries, no .git)")
  Write-Output ("OK   {0} ({1:N0} B, SHA-256 {2}...)" -f "$Prefix-$stamp.bundle", $bSize, $bHash.Substring(0, 16))
  Write-Output ("OK   {0} ({1:N0} B, {2} entries, SHA-256 {3}...)" -f "$Prefix-$stamp.zip", $zSize, $entryCount, $zHash.Substring(0, 16))
}

Backup-Repo $Vault "AI-mem"
if ($IncludeSkills) {
  Backup-Repo $SkillsDir "my-skills"
}

$indexSrc = Join-Path $Vault "Memory Index.md"
if (Test-Path -LiteralPath $indexSrc -PathType Leaf) {
  $indexDst = Join-Path $target "Memory Index.md"
  if ($DryRun) {
    Write-Output "[DRY-RUN] $indexSrc -> $indexDst"
  } else {
    Copy-Item -LiteralPath $indexSrc -Destination $indexDst -Force
    $iSize = (Get-Item -LiteralPath $indexDst).Length
    $iHash = (Get-FileHash -LiteralPath $indexDst -Algorithm SHA256).Hash.ToLower()
    $records.Add("Memory Index.md | $iSize B | SHA-256: $iHash | head: working-copy | live index mirror")
    Write-Output ("OK   Memory Index.md ({0:N0} B, SHA-256 {1}...)" -f $iSize, $iHash.Substring(0, 16))
  }
}

if (-not $DryRun) {
  $manifest = Join-Path $target "backup-manifest-$stamp.txt"
  $header = @("AI-Mem Local Backup Manifest ($stamp)", "Destination: $target", "")
  [System.IO.File]::WriteAllText($manifest, (($header + $records.ToArray()) -join "`n") + "`n", $UTF8)
  Write-Output "OK   backup-manifest-$stamp.txt"
  Write-Output "Backup complete (existing snapshots preserved)."
} else {
  Write-Output "Dry-run complete (no files written)."
}
