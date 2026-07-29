# Downloads the Pitfall! commented disassembly (Thomas Jentzsch v0.9) used as
# the behavioral source of truth and as build-time asset source.
# Origin: romhacking.net document 521 (blocks automated fetch, hence a mirror).
param(
    [string]$url = "https://raw.githubusercontent.com/johnidm/asm-atari-2600/master/pitfall.asm"
)
$dest = Join-Path (Split-Path $PSScriptRoot) "third_party\pitfall.asm"
New-Item -ItemType Directory -Force (Split-Path $dest) | Out-Null
Write-Host "Fetching $url"
Invoke-WebRequest -Uri $url -OutFile $dest
if (-not (Test-Path $dest)) { Write-Error "download failed"; exit 1 }
$lines = (Get-Content $dest | Measure-Object -Line).Lines
Write-Host "OK -> $dest ($lines lines)"
exit 0
