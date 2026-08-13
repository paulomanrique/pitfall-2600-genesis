# Verification

This project has two verification layers:

- `make verify-baseline` runs on Linux/macOS hosts with `clang`, `make`,
  `python3`, and Pillow. It checks source-derived gameplay behavior without
  requiring the Mega Drive toolchain.
- `./build.ps1` runs the SGDK ROM build on Windows with SGDK 2.11 at
  `C:\SGDK`.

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

Current transferred artifacts on Ingrid:

```text
/home/pmanrique/Code/pitfall-2600-genesis/out/rom.bin
sha256: 9c2b0a9505f4f66bc57131759ba731fc642eb7d58dce8b34d5d3b4dacf79b74d

/home/pmanrique/Code/pitfall-2600-genesis/out/pitfall-2600-0.0.1.bin
sha256: 27b809c2f687b4a7fa174f3a78494097b4db41f5322c3a886ca25bc8369d04b7
```

## Known Verification Gap

`make validate-pc-assets` is intentionally separate from
`make verify-baseline`. As of this note, `tools/check_pc_assets.py` reports
geometry/mask mismatches in the full-color PC atlas. That does not invalidate
the Mega Drive baseline checks above, but the PC atlas should be fixed before
claiming the native PC/remaster asset pack is fully verified.
