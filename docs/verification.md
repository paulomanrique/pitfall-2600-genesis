# Verification

This document records reproducible checks for the combined Original / Enhanced /
Remaster ROM. Generated outputs under `out/` are intentionally not committed.

## Combined-ROM evidence — 2026-08-23

- SGDK Docker build completed without compiler warnings.
- `out/rom.bin`: 262,144 bytes; SHA-256
  `c921ef2194d26a4cf4f30545c9b84fb6833e53a844d165bbda9941f8c52e3ddf`.
- ELF size: 143,360 bytes text, 76 bytes data and 17,779 bytes BSS.
- Generated pack: 1,199 tiles. Original's largest runtime scratch allocation
  brings the maximum to 1,267 tiles, below plane A's tile-1536 name-table
  boundary. `tools/gen_assets.py` enforces this limit.
- RetroArch 1.22.2 with Genesis Plus GX rendered the 320x224 title at frame 60.
- MAME's `genesis` driver navigated and confirmed all menu paths, then read the
  selected byte from emulated RAM: Original=0, Enhanced=1, Remaster=2.
- Original's renderer and HUD match tag `v0.0.1`; the renderer's only source
  change is chunking the shared tile-pack DMA so the larger transfer is not
  truncated.
- The source asset generator completed and every remaster art-pack validator
  passed.
- The LFSR C trace matched the instruction-level Python reference.
- The host gameplay simulator completed 35 checks with zero failures.

## Build

The supported Windows build remains:

```powershell
.\build.ps1
```

The Linux verification build used the pinned SGDK container:

```sh
python3 tools/gen_assets.py
docker run --rm --user "$(id -u):$(id -g)" \
  -v "$PWD:/src" -w /src ghcr.io/stephane-d/sgdk:latest clean
docker run --rm --user "$(id -u):$(id -g)" \
  -v "$PWD:/src" -w /src ghcr.io/stephane-d/sgdk:latest
```

## Host gates

```sh
mkdir -p tests/out
clang -DLFSR_ONLY -Isrc -Itests -o tests/out/test_lfsr tests/test_lfsr.c
./tests/out/test_lfsr > tests/out/lfsr_c.txt
python3 tools/lfsr_ref.py > tests/out/lfsr_ref.txt
cmp tests/out/lfsr_c.txt tests/out/lfsr_ref.txt

clang -DHOST_TEST -Isrc -Itests -o tests/out/host_sim \
  tests/host_sim.c src/game.c src/room.c src/sound.c src/gen/assets.c
./tests/out/host_sim
```

Expected host-simulator result: `35 checks, 0 failures`.

Validate the target-owned art packs with:

```sh
python3 remaster/harry/check.py
python3 remaster/bgskin/check.py
python3 remaster/props/check.py
python3 remaster/objects/check.py
```

## Title-menu gate

`tools/mame_menu.lua` resolves `joyState` and `gameEdition` from SGDK's symbol
file. It sends real title-menu input and verifies the chosen byte after the game
renderer starts. Run one edition with:

```sh
menu_tmp=$(mktemp -d)
PITFALL_EDITION=enhanced \
PITFALL_SYMBOL_FILE=out/symbol.txt \
PITFALL_RESULT_FILE="$menu_tmp/result.txt" \
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy \
mame genesis -cart out/rom.bin -video soft -sound none -nothrottle \
  -skip_gameinfo -autoboot_script tools/mame_menu.lua \
  -cfg_directory "$menu_tmp/cfg" -nvram_directory "$menu_tmp/nvram"
cat "$menu_tmp/result.txt"
```

Repeat with `PITFALL_EDITION=original` and `PITFALL_EDITION=remaster`.
The expected results are:

```text
PASS original edition=0
PASS enhanced edition=1
PASS remaster edition=2
```

The title framebuffer smoke uses the native Genesis Plus GX core:

```sh
retroarch -L /home/pmanrique/.config/retroarch/cores/genesis_plus_gx_libretro.so \
  --max-frames=60 --max-frames-ss \
  --max-frames-ss-path=out/title-final.png out/rom.bin
```
