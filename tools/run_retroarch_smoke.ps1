# Hidden RetroArch smoke run using Genesis Plus GX.
param(
  [string]$RomPath = "out\rom.bin",
  [int]$Frames = 600,
  [string]$ScreenshotPath = "out\retroarch-smoke.png",
  [string]$RetroArchPath = "C:\Games\Multi\RetroArch\retroarch.exe",
  [string]$CorePath = "C:\Games\Multi\RetroArch\cores\genesis_plus_gx_libretro.dll"
)

$ErrorActionPreference = "Stop"
$repo = Split-Path $PSScriptRoot
Set-Location $repo

$resolvedRom = Resolve-Path -LiteralPath $RomPath -ErrorAction Stop
$resolvedRetroArch = Resolve-Path -LiteralPath $RetroArchPath -ErrorAction Stop
$resolvedCore = Resolve-Path -LiteralPath $CorePath -ErrorAction Stop
$shot = if ([IO.Path]::IsPathRooted($ScreenshotPath)) {
  $ScreenshotPath
} else {
  Join-Path $repo $ScreenshotPath
}
$shotParent = Split-Path -Parent $shot
if ($shotParent) {
  New-Item -ItemType Directory -Force $shotParent | Out-Null
}

$stdout = Join-Path $repo "out\retroarch.stdout.log"
$stderr = Join-Path $repo "out\retroarch.stderr.log"
$args = @(
  "-L", $resolvedCore.Path,
  $resolvedRom.Path,
  "--max-frames=$Frames",
  "--max-frames-ss",
  "--max-frames-ss-path=$shot",
  "-v"
)

$p = Start-Process -FilePath $resolvedRetroArch.Path -ArgumentList $args `
  -WorkingDirectory (Split-Path -Parent $resolvedRetroArch.Path) `
  -WindowStyle Hidden -PassThru `
  -RedirectStandardOutput $stdout `
  -RedirectStandardError $stderr -Wait

Write-Host "RetroArch exit: $($p.ExitCode)"
if (Test-Path -LiteralPath $shot) {
  Get-FileHash -LiteralPath $shot -Algorithm SHA256 | Format-List
} else {
  Write-Error "RetroArch did not create screenshot: $shot"
  exit 1
}
exit $p.ExitCode
