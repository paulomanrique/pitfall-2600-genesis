# Native Windows build

The PC build uses the same C game sources and generated `src/gen/assets.c`
as the Mega Drive ROM. `src/pc` supplies the small SGDK API subset on SDL2;
audio calls are intentionally silent in this phase.

## Prerequisites

Install LLVM/clang and the SDL2 development package with Scoop:

```powershell
scoop install llvm
scoop bucket add extras
scoop install sdl2
```

The verified SDL installation was SDL2 2.32.10 at
`C:\Users\pmanr\scoop\apps\sdl2\current`. The package contains `SDL.h`,
`SDL2.lib`, and `SDL2.dll`; all three are required.

The build script discovers that Scoop location automatically. It also accepts
an official SDL2 Visual C++ development archive or a vcpkg installation. For
an official archive, extract it and point `SDL2_DIR` at its root before
building:

```powershell
$env:SDL2_DIR = "C:\SDK\SDL2-2.32.10"
```

For vcpkg, install the x64 package and make `VCPKG_ROOT` available:

```powershell
vcpkg install sdl2:x64-windows
$env:VCPKG_ROOT = "C:\path\to\vcpkg"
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
`src/gen/assets.c` with `-DPC_BUILD`. It writes `out/pitfall.exe` and copies
the matching `SDL2.dll` beside it.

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
