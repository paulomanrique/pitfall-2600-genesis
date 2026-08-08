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

$sdlRoots = @()
if ($env:SDL2_DIR) { $sdlRoots += $env:SDL2_DIR }
$scoopSdl = Join-Path $HOME "scoop\apps\sdl2\current"
if (Test-Path -LiteralPath $scoopSdl) { $sdlRoots += $scoopSdl }
if ($env:VCPKG_ROOT) {
    $sdlRoots += Join-Path $env:VCPKG_ROOT "installed\x64-windows"
}
$sdlRoots += Get-ChildItem "C:\SDL2-*" -Directory -ErrorAction SilentlyContinue |
             Select-Object -ExpandProperty FullName

$sdlInclude = $null
$sdlLibDir = $null
$sdlDll = $null
foreach ($root in $sdlRoots | Select-Object -Unique) {
    $includeCandidates = @(
        (Join-Path $root "include\SDL2"),
        (Join-Path $root "include")
    )
    $libCandidates = @(
        (Join-Path $root "lib\x64"),
        (Join-Path $root "lib")
    )
    $dllCandidates = @(
        (Join-Path $root "lib\x64\SDL2.dll"),
        (Join-Path $root "lib\SDL2.dll"),
        (Join-Path $root "bin\SDL2.dll")
    )
    $inc = $includeCandidates | Where-Object { Test-Path (Join-Path $_ "SDL.h") } |
           Select-Object -First 1
    $lib = $libCandidates | Where-Object { Test-Path (Join-Path $_ "SDL2.lib") } |
           Select-Object -First 1
    $dll = $dllCandidates | Where-Object { Test-Path -LiteralPath $_ } |
           Select-Object -First 1
    if ($inc -and $lib -and $dll) {
        $sdlInclude = $inc
        $sdlLibDir = $lib
        $sdlDll = $dll
        break
    }
}

if (-not $sdlInclude) {
    throw "SDL2 development files were not found. Install them with 'scoop bucket add extras; scoop install sdl2', or set SDL2_DIR to an SDL2 development package root."
}

$assets = Join-Path $repo "src\gen\assets.c"
if (-not (Test-Path -LiteralPath $assets)) {
    throw "src/gen/assets.c is missing. Generate the shared ROM assets first with '.\build.ps1'."
}

New-Item -ItemType Directory -Path $outDir -Force | Out-Null
$atlasExporter = Join-Path $repo "tools\export_pc_atlas.py"
& python $atlasExporter (Join-Path $repo "assets\pc") $outDir
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$sources = @(
    Get-ChildItem (Join-Path $repo "src") -Filter "*.c" -File |
        Where-Object { $_.Name -notin @("render.c", "hud.c") } |
        Select-Object -ExpandProperty FullName
    Get-ChildItem (Join-Path $repo "src\pc") -Filter "*.c" -File |
        Select-Object -ExpandProperty FullName
    $assets
)
$exe = Join-Path $outDir "pitfall.exe"
$defineArgs = @()
foreach ($d in $Defines) { $defineArgs += "-D$d" }
$args = @(
    "-std=c11", "-O2", "-DPC_BUILD",
    "-I$repo\src", "-I$repo\src\pc", "-I$outDir", "-I$sdlInclude",
    "-Wall", "-Wextra", "-Wno-unused-parameter",
    "-o", $exe
) + $defineArgs + $sources + @(
    "-L$sdlLibDir", "-lSDL2",
    # GUI subsystem: double-clicking opens only the game, no console window.
    # mainCRTStartup keeps plain main() as the entry point; main_pc.c
    # re-attaches to the parent console when run with arguments.
    "-Xlinker", "/SUBSYSTEM:WINDOWS", "-Xlinker", "/ENTRY:mainCRTStartup"
)

Write-Host "SDL2: $($sdlRoots | Where-Object { $sdlInclude.StartsWith($_) } | Select-Object -First 1)"
& $clang.Source @args
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Copy-Item -LiteralPath $sdlDll -Destination (Join-Path $outDir "SDL2.dll") -Force
$result = Get-Item -LiteralPath $exe
Write-Host ("OK -> out/pitfall.exe ({0} KB)" -f [math]::Round($result.Length / 1KB))
