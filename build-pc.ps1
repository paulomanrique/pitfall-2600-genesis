# build-pc.ps1 — builds the native Windows SDL2 version.
# Usage:  .\build-pc.ps1
#         .\build-pc.ps1 -Defines TESTROOM_SEED=0x20,INFINITE_LIVES=1
#
# -Defines passes extra -D flags. Debug switches worth knowing:
#   TESTROOM_SEED=0x20  boot straight into the crocodile room
#   TESTROOM_SEED=0x16  tar pit + campfire
#   TESTROOM_SEED=0x1B  pond + rolling logs
#   INFINITE_LIVES=1    deaths do not consume lives
# They exist so a specific scene can be captured without pressing a key:
#   $env:SDL_VIDEODRIVER="dummy"
#   .\out\pitfall.exe --frames 400 --screenshot out\shot.bmp
# renders with no window at all.
param([string[]]$Defines = @())

$ErrorActionPreference = "Stop"
$repo = $PSScriptRoot
$outDir = Join-Path $repo "out"

$clang = Get-Command clang -ErrorAction SilentlyContinue
if (-not $clang) {
    throw "clang was not found on PATH. Install LLVM first (for Scoop: scoop install llvm)."
}

$sdlRoot = Join-Path $repo "third_party\sdl2\install"
$sdlInclude = Join-Path $sdlRoot "include\SDL2"
$sdlLib = Join-Path $sdlRoot "lib\SDL2-static.lib"
if (-not (Test-Path (Join-Path $sdlInclude "SDL.h")) -or
    -not (Test-Path -LiteralPath $sdlLib)) {
    throw "The local static SDL2 build is missing. Run '.\tools\build_sdl2_static.ps1' once, then retry. The import-only Scoop SDL2 package is deliberately not accepted."
}

$assets = Join-Path $repo "src\gen\assets.c"
if (-not (Test-Path -LiteralPath $assets)) {
    throw "src/gen/assets.c is missing. Generate the shared ROM assets first with '.\build.ps1'."
}

New-Item -ItemType Directory -Path $outDir -Force | Out-Null
$generatedDir = Join-Path $outDir "pc-gen"
$atlasExporter = Join-Path $repo "tools\export_pc_atlas.py"
& python $atlasExporter (Join-Path $repo "assets\pc") $generatedDir
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$sources = @(
    Get-ChildItem (Join-Path $repo "src") -Filter "*.c" -File |
        Where-Object { $_.Name -notin @("render.c", "hud.c") } |
        Select-Object -ExpandProperty FullName
    Get-ChildItem (Join-Path $repo "src\pc") -Filter "*.c" -File |
        Select-Object -ExpandProperty FullName
    $assets
    (Join-Path $generatedDir "atlas_pc_embedded.c")
)
$exe = Join-Path $outDir "pitfall.exe"
$defineArgs = @()
foreach ($d in $Defines) { $defineArgs += "-D$d" }
$args = @(
    "-std=c11", "-O2", "-DPC_BUILD",
    "-I$repo\src", "-I$repo\src\pc", "-I$generatedDir", "-I$sdlInclude",
    "-Wall", "-Wextra", "-Wno-unused-parameter",
    "-o", $exe
) + $defineArgs + $sources + @(
    $sdlLib,
    # SDL2's private Windows dependencies when linked statically.
    "-lwinmm", "-limm32", "-lversion", "-lsetupapi", "-lole32",
    "-loleaut32", "-lshell32", "-ladvapi32", "-lgdi32", "-luser32",
    "-luuid", "-ldxguid", "-ldinput8",
    # GUI subsystem: double-clicking opens only the game, no console window.
    # mainCRTStartup keeps plain main() as the entry point; main_pc.c
    # re-attaches to the parent console when run with arguments.
    "-Xlinker", "/SUBSYSTEM:WINDOWS", "-Xlinker", "/ENTRY:mainCRTStartup"
)

Write-Host "SDL2 static: $sdlRoot"
& $clang.Source @args
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

# Remove only the two legacy runtime companions. They are intentionally no
# longer build products and can otherwise hide an accidental dynamic link.
Remove-Item -LiteralPath (Join-Path $outDir "SDL2.dll") -Force -ErrorAction SilentlyContinue
Remove-Item -LiteralPath (Join-Path $outDir "atlas.argb") -Force -ErrorAction SilentlyContinue
$result = Get-Item -LiteralPath $exe
Write-Host ("OK -> out/pitfall.exe ({0} KB)" -f [math]::Round($result.Length / 1KB))
