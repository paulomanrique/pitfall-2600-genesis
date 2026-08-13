# Verification

This project has two verification layers:

- `make verify-baseline` runs on Linux/macOS hosts with `clang`, `make`,
  `python3`, and Pillow. It checks source-derived gameplay behavior without
  requiring the Mega Drive toolchain.
- `./build.ps1` runs the SGDK ROM build with SGDK 2.11. It uses `$env:GDK`
  or `-GdkPath`; defaults are `C:\SGDK` on Windows and `/opt/sgdk` elsewhere.

## Baseline Host Checks

Run from the repository root:

```sh
make verify-baseline
```

This performs:

- `test-lfsr`: compiles `tests/test_lfsr.c`, compares the C room LFSR
  sequence against `tools/lfsr_ref.py`, and verifies right, left, and
  underground triple-step traversal.
- `test-game`: compiles `tests/host_sim.c` against `src/game.c`,
  `src/room.c`, `src/sound.c`, and `src/gen/assets.c`. It currently performs
  35 frame-accurate gameplay checks covering boot freeze, timer cadence,
  run speed, jump profile, room transitions, hole falls, underground wall
  bounce, fire death/respawn, treasure pickup, log clearance, scorpion
  clearance, and crocodile jaw bounds.
- `validate-remaster`: runs the checked-in remaster pack validators for
  Harry, objects, props, and background skin.

Latest Ingrid verification:

```text
35 checks, 0 failures
baseline verification OK
```

## ROM Artifacts

Release/reference artifacts preserved on Ingrid:

```text
/home/pmanrique/Code/pitfall-2600-genesis/out/rom.bin
sha256: 9c2b0a9505f4f66bc57131759ba731fc642eb7d58dce8b34d5d3b4dacf79b74d

/home/pmanrique/Code/pitfall-2600-genesis/out/pitfall-2600-0.0.1.bin
sha256: 27b809c2f687b4a7fa174f3a78494097b4db41f5322c3a886ca25bc8369d04b7

/home/pmanrique/Code/pitfall-2600-genesis/releases/pitfall-2600-remastered-0.0.1.bin
sha256: 72e194a17a90903e0d6fedf4930e3def27599c1eb9aea0701aad22a68e1b1963
```

## SGDK Build

Windows build command:

```powershell
.\build.ps1 -GdkPath C:\SGDK
```

Linux/macOS build command, once SGDK is installed:

```sh
pwsh -NoProfile -ExecutionPolicy Bypass -File ./build.ps1 -GdkPath /opt/sgdk
```

The script fails fast if SGDK is missing instead of reporting a false
success. On Ingrid, the host verification currently passes but SGDK is not
installed under `/opt/sgdk`, so ROM rebuilds still rely on the transferred
artifact or a machine with SGDK installed.

Ingrid also has a Docker SGDK image installed. It can compile the project
with:

```sh
make build-rom-docker-experimental
```

That target runs:

```sh
docker run --rm --user "$(id -u):$(id -g)" \
  -v "$PWD:/src" ghcr.io/stephane-d/sgdk:latest
```

Latest Ingrid Docker SGDK build attempt:

```text
image: ghcr.io/stephane-d/sgdk:latest
image id: b0bb8a7171f8
out/rom.bin sha256: 6540002abeb46ac028fe89f4a3f7fadf1ce6fb3afbc718744eb36c3477d44ba2
```

This ROM is rejected for release: hidden MAME boots it into the emulator
`LINE 1111` exception screen. Treat the Docker target as a diagnostic until
the SGDK image/toolchain mismatch is resolved.

Latest Windows SGDK build with `C:\SGDK`:

```text
out/rom.bin sha256: 9c2b0a9505f4f66bc57131759ba731fc642eb7d58dce8b34d5d3b4dacf79b74d
```

The two SGDK toolchains currently produce different ROM bytes from the same
source. The Windows SGDK build is the release build; emulator smoke must be
run on that exact ROM.

## Emulator Smoke

Use RetroArch with Genesis Plus GX for automated runtime smoke:

```powershell
pwsh -NoProfile -ExecutionPolicy Bypass -File .\tools\run_retroarch_smoke.ps1
```

Latest hidden RetroArch smoke against the Windows SGDK `out/rom.bin`:

```text
rom sha256: 9c2b0a9505f4f66bc57131759ba731fc642eb7d58dce8b34d5d3b4dacf79b74d
core: C:\Games\Multi\RetroArch\cores\genesis_plus_gx_libretro.dll
frames: 600
exit: 0
snapshot: out\retroarch-smoke.png
snapshot sha256: 9ebcf7f630e47bc650adc77bbb2fb830f824f89b8f21f3b14419f2d403b13d01
```

The snapshot shows the Genesis ROM booted into the playable jungle screen
with HUD, Harry, ladder, wall, ground, and an object visible.

### MAME Diagnostic

On Windows, MAME must be run through the checked-in wrapper so the emulator
does not open a visible terminal window:

```powershell
pwsh -NoProfile -ExecutionPolicy Bypass -File .\tools\run_mame.ps1
```

To smoke a ROM copied from another machine, pass `-RomPath`:

```powershell
pwsh -NoProfile -ExecutionPolicy Bypass -File .\tools\run_mame.ps1 `
  -RomPath out\rom.ingrid-docker.bin
```

MAME is diagnostic only for this project. On this setup its Genesis driver
boots SGDK ROMs into emulator exception screens, so a MAME screenshot is not
accepted as release evidence:

```text
current Windows SGDK out/rom.bin:
  mame exit: 0
  snapshot: LINE 1111 EMULATOR exception

release pitfall-2600-0.0.1.bin:
  mame exit: 0
  snapshot: ADDRESS ERROR exception
```

Use Kega Fusion or another known-good Genesis emulator for visual/runtime
play checks when an interactive check is needed. Gameplay correctness is
covered by the host checks above.

## Known Verification Gap

`make validate-pc-assets` is intentionally separate from
`make verify-baseline`. As of this note, `tools/check_pc_assets.py` reports
geometry/mask mismatches in the full-color PC atlas. That does not invalidate
the Mega Drive baseline checks above, but the PC atlas should be fixed before
claiming the native PC/remaster asset pack is fully verified.
