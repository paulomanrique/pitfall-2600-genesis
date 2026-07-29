# Pitfall! — Atari 2600 → Sega Mega Drive

A faithful conversion of **Pitfall!** (Activision, 1982) to the Sega Mega
Drive / Genesis, written in **C with SGDK 2.11** as a clean behavioral
reimplementation guided by Thomas Jentzsch's commented disassembly
(romhacking.net document 521).

> This repository contains **no original game data**. The disassembly is
> downloaded into `third_party/` (gitignored) at build time and parsed by
> `tools/gen_assets.py`, which generates the sprite/color/table data into
> `src/gen/` (also gitignored). Without that download the project does not
> build. The C sources implement the game's documented behavior; variable
> names follow the disassembly so every rule can be audited against it.

## Approach

- All game logic runs in original 2600 coordinates and frame counters:
  the bidirectional room LFSR (taps verified bit-exact against the
  disassembly, 255 rooms, 1 step on the surface / 3 underground), the
  32-entry jump curve, the liana's 8-bit phase-accumulator pendulum, BCD
  score/timer, the quicksand animation windows, the croco open/closed jaw
  bounds — all ported operation-for-operation.
- Only the renderer converts: **H40 320×224**, one 2600 pixel = 2×1 MD
  pixels (exact aspect), scanlines 1:1, content centered in 224 lines.
  Background bands are plane tiles (the 40 playfield pixels map exactly to
  the 40 tile columns); Harry/objects/liana/branches are hardware sprites.
  The liana is re-plotted per scanline each frame with the same
  accumulator walk the 2600 kernel runs.
- Sound: the original plays everything on one TIA channel with the 4-bit
  poly waveform. The SN76489's periodic noise has the same character and
  reaches the low dirge notes, so effects run on PSG periodic noise clocked
  by channel 2, stepping through the original frequency table every 4th
  frame.

## Building

Requires SGDK 2.11 at `C:\SGDK`, a JDK, and Python 3. Windows/PowerShell:

```powershell
.\build.ps1          # fetches the disassembly, generates assets, builds
                     # -> out/rom.bin
```

## Verification

- `tests/test_lfsr.c` (host): the 255-room sequence, forward, backward and
  the underground triple step, verified against `tools/lfsr_ref.py` (an
  instruction-level port of the LFSR routines).
- `tests/host_sim.c` (host): the full game logic compiled for the host with
  scripted input — boot freeze, run speed, jump profile vs the jump table,
  hole falls (−100 pts, underground landing), wall bounce, fire death and
  the falling respawn, treasure scores, timer cadence, croco jaw bounds.
  Build/run:
  ```
  clang -DHOST_TEST -Isrc -Itests -o tests/out/host_sim tests/host_sim.c \
        src/game.c src/room.c src/sound.c src/gen/assets.c
  ```
- Reference: `dasm pitfall.asm -f3` reproduces the original 4K ROM for
  side-by-side runs (RetroArch Stella core vs GPGX core, or Kega).
- Note: MAME's `genesis` driver falsely crashes SGDK ROMs on this setup and
  `-video none` produces black snapshots — use RetroArch/Kega instead.

## Layout

```
build.ps1        SGDK build + asset regeneration
tools/           fetch script, asset generator, LFSR reference, emu scripts
third_party/     (gitignored) disassembly, vcs.h, reference ROM
src/             game.h game.c room.c render.c hud.c sound.c main.c
src/gen/         (gitignored) generated assets
tests/           host LFSR test + frame-accurate logic simulation
docs/            deviations.md — every known difference vs the original
```

## Status

Playable and near-1:1: all scene types, hazards, treasures, underground,
liana, scorpion, wall, score/timer/lives, death/respawn, game start/end
freezes, PSG sound. See `docs/deviations.md` for the tracked differences.
Graphics/sound enhancement is a future phase, out of scope here.
