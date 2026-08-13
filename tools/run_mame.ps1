# Headless MAME smoke run (hidden window; MAME must not be called directly
# for unattended checks on Windows -- see sibling repos).
param(
  [string]$lua = "tools\mame_smoke.lua",
  [string]$RomPath = "out\rom.bin"
)
$repo = Split-Path $PSScriptRoot
Set-Location $repo
New-Item -ItemType Directory -Force out\snap | Out-Null
$resolvedRom = Resolve-Path -LiteralPath $RomPath -ErrorAction Stop
$mameArgs = @(
  "genesis", "-cart", $resolvedRom.Path,
  "-video", "none", "-sound", "none", "-nothrottle",
  "-seconds_to_run", "60",
  "-snapshot_directory", (Join-Path $repo "out\snap"),
  "-autoboot_script", (Join-Path $repo $lua)
)
$p = Start-Process -FilePath "C:\games\multi\mame\mame.exe" -ArgumentList $mameArgs `
  -WorkingDirectory "C:\games\multi\mame" -WindowStyle Hidden -PassThru `
  -RedirectStandardOutput "$repo\out\mame.stdout.log" `
  -RedirectStandardError "$repo\out\mame.stderr.log" -Wait
Write-Host "MAME exit: $($p.ExitCode)"
Get-ChildItem "$repo\out\snap" -Recurse -Filter *.png | Select-Object FullName
exit $p.ExitCode
