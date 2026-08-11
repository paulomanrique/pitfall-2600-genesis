# Native Windows build

The PC build uses the same C game sources and generated `src/gen/assets.c`
as the Mega Drive ROM. `src/pc` supplies the small SGDK API subset on SDL2.
The result is one self-contained `out/pitfall.exe`: SDL2 and the compressed
full-color atlas are linked into it, so there is no `SDL2.dll` or
`atlas.argb` to distribute.

## Prerequisites

Install LLVM/clang and Visual Studio 2022 Build Tools with the C++ and CMake
components. Scoop can provide LLVM:

```powershell
scoop install llvm
```

The Scoop SDL2 package contains an import library, not the static library this
build requires. Build SDL2 2.32.10 from its official source once instead:

```powershell
.\tools\build_sdl2_static.ps1
```

That script reuses Scoop's SHA-256-matching source archive when available, or
downloads the official release, verifies SHA-256
`12b2dc2eb8f2836100a7916b5d394a0c82f1f7e32693f95f98305403af242f08`,
then installs headers and `SDL2-static.lib` under the gitignored
`third_party/sdl2/install` directory. It does not install software or alter
system settings. To rebuild it cleanly:

```powershell
.\tools\build_sdl2_static.ps1 -Clean
```

The exact configure and build performed by the script are equivalent to:

```powershell
$cmake = "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin\cmake.exe"
& $cmake -S third_party\sdl2\src\SDL2-2.32.10 -B third_party\sdl2\build -A x64 `
    -DSDL_SHARED=OFF -DSDL_STATIC=ON -DSDL_TESTS=OFF `
    -DSDL_FORCE_STATIC_VCRT=ON `
    -DCMAKE_INSTALL_PREFIX=third_party\sdl2\install
& $cmake --build third_party\sdl2\build --config Release --target install
```

## Build and run

Generate the shared assets with the ROM build if `src/gen/assets.c` is not
already present, then build the executable:

```powershell
.\build.ps1
.\build-pc.ps1
.\out\pitfall.exe
```

`build-pc.ps1` compiles every `src/*.c` file, every `src/pc/*.c` file, and
`src/gen/assets.c` with `-DPC_BUILD`. On every build it also runs
`tools/export_pc_atlas.py`, which converts the canonical `assets/pc/atlas.png`
to ARGB8888, zlib-compresses it, and generates a const C array under
`out/pc-gen`. The public-domain/MIT `sinfl` implementation vendored in
`src/pc/sinfl.h` expands that array into memory during startup. Editing the
PNG or JSON therefore still needs only one normal `build-pc.ps1` invocation.

Keyboard controls:

- Arrow keys: move/climb
- Z, X, C: Mega Drive A, B, C (any of these jumps)
- Enter: Start/reset
- Escape or closing the window: quit

Gamepad (SDL2 GameController / XInput on Windows; Xbox, DualShock/DualSense,
and other pads with a mapping):

- D-pad **or** left analog stick: move/climb (digital; stick dead zone ≈ 8000
  of 32767 so a resting stick does not creep)
- Jump on any face button (A/B/X/Y), shoulder (LB/RB), trigger past half
  travel (LT/RT), or stick click (L3/R3)
- Start or Back/Select: Start/reset
- Guide button is ignored

Keyboard and gamepad are OR-ed: either can drive the game. Hot-plug is
supported — a pad connected while the game is running starts working; unplug
does not crash or leave a direction stuck. If several pads are connected, the
first one that opened wins.

For a terminal-only input check (no need to watch the window), pass
`--input-debug`; the decoded button state is printed to stderr about once per
second:

```powershell
$env:SDL_VIDEODRIVER = "dummy"
.\out\pitfall.exe --frames 180 --input-debug
```

The default window is 4x the native 320x224 output with nearest-neighbour
scaling. Pass `--scale 3` to use a 960x672 window.

## Pixel-exact screenshots

The PC wrapper can save its unscaled 320x224 framebuffer and quit, which is
useful for emulator comparisons:

```powershell
.\out\pitfall.exe --frames 2 --screenshot out\pc-start.bmp
```

This captures pixels before SDL window scaling, so a comparison does not
include interpolation or desktop compositor differences.

To test the deliverable without allowing a neighboring file to satisfy a
hidden dependency, copy only the executable to a fresh directory and use the
dummy video driver:

```powershell
$test = Join-Path $env:TEMP "pitfall-standalone-test"
New-Item -ItemType Directory -Path $test -Force | Out-Null
Copy-Item out\pitfall.exe $test
Push-Location $test
$env:SDL_VIDEODRIVER = "dummy"
.\pitfall.exe --frames 120 --screenshot t.bmp
Pop-Location
```
