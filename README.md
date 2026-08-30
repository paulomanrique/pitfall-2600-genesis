# Pitfall! — Atari 2600 → Sega Mega Drive

A conversion of **Pitfall!** (Activision, 1982) to the Sega Mega Drive /
Genesis, written in **C with SGDK 2.11** as a clean behavioral
reimplementation guided by **Thomas Jentzsch's commented disassembly**
([romhacking.net document 521](https://www.romhacking.net/documents/521/)).

The current `main` build contains all three presentations in **one ROM**.
The title menu selects them with Up/Down and A or Start:

| edition | presentation |
|---|---|
| **Original** | source-derived graphics, palette, HUD, copyright strip and 192-line layout from the 1:1 port |
| **Enhanced** | Original graphics and palette in the expanded 224-line renderer, with the floating HUD and optimized liana path |
| **Remaster** | Enhanced layout plus the 16-bit art packs, props, object skins and parallax backdrop |

All three editions use the same gameplay, collision, room, timing and sound
code. The standalone 1:1 history remains available at tag
**[`v0.0.1`](../../releases/tag/v0.0.1)**.

> No original game data is committed here. The disassembly is downloaded
> into `third_party/` (gitignored) at build time and parsed by
> `tools/gen_assets.py`, which generates sprite/color/table data into
> `src/gen/` (also gitignored). The C sources implement the game's
> documented behavior; variable names follow the disassembly so every
> rule can be audited against it.

## How the port works

**All game logic runs in original 2600 coordinates and frame counters.**
The bidirectional room LFSR (taps verified bit-exact, 255 rooms, one step
on the surface and three underground), the 32-entry jump curve, the
liana's 8-bit phase-accumulator pendulum, BCD score/timer, the quicksand
animation windows and the crocodile jaw bounds are all ported
operation-for-operation. Constants come from cycle counting and table
tracing in the disassembly, never from eyeballing screenshots.

**Only presentation changes between editions.** All editions use H40
320×224 and map one 2600 pixel to 2×1 Mega Drive pixels horizontally.
Original keeps the source-faithful vertical layout. Enhanced and Remaster
map the logical 2600 lines through the expanded vertical LUT. Background
bands are plane tiles — the 40 playfield pixels map exactly onto the 40 tile
columns — while Harry, objects, the liana and branches are hardware sprites.

Details worth knowing if you read the code:

- **Collision is pixel-exact, not AABB.** `pat_hit()` ANDs the actual
  sprite pattern rows from the disassembly, so a jump clears a log by the
  same pixel it does on the 2600. Visual art never affects collision:
  gameplay always uses the original masks.
- **TIA register semantics are reproduced in the frame pipeline**
  (prep → latch collisions → render → post-kernel → vblank logic).
  Collisions are latched where the kernel would latch them and consumed
  in the next section; respawn clears the latch (the original's `CXCLR`).
- **Playfield priority tricks are reproduced with plane/sprite priority
  bits**: the ground bands are high priority so they swallow Harry as he
  sinks into water/tar, and he rides above them while on the surface.
- **The liana** is a per-scanline accumulator walk, as in the kernel. It
  is drawn with pre-baked slope-segment sprites (14 variants) plus one
  dynamically plotted tail tile — the naive "re-plot every scanline into
  dynamic tiles" version cost ~40% of a frame on the 68000.
- **Sound**: the original plays everything on one TIA channel with a
  4-bit poly waveform. Effects run on SN76489 periodic noise clocked by
  channel 2, stepping the original frequency table every 4th frame; the
  log-graze rattle uses white noise, which is what `AUDC=7` actually is.
- **Enhanced and Remaster rendering** map 2600 lines through a per-band vertical LUT
  (`yMapTab`): the Activision strip and the wasted sky are gone, the
  jungle band grows 1.5× and the cave 2×. Sprites are anchored by their
  feet through that map, so the same logic positions land on the
  stretched bands. Remaster parallax follows Harry's own movement (layers repeat
  every 256 px so any scroll offset is seam-free).

Known differences from the original are tracked in
[`docs/deviations.md`](docs/deviations.md).

## Building

Requires **SGDK 2.11** at `C:\SGDK`, a JDK and **Python 3** (with Pillow).
Windows / PowerShell:

```powershell
.\build.ps1              # fetch disassembly, generate assets, build -> out/rom.bin
.\build.ps1 -Playtest    # same, but deaths don't consume lives (map exploration)
.\build.ps1 clean
```

The first build downloads the disassembly into `third_party/` and runs
`tools/gen_assets.py`, which parses it and emits one shared
`src/gen/assets.c|h` pack containing both source-derived and remaster assets.
The generator is anchored on labels: if a label is missing it fails loudly
instead of producing silently wrong data. It also rejects packs that would
overlap the plane-name-table region in VRAM.

## Swapping the artwork

All remaster art lives in `remaster/` as plain PNGs, converted at build
time. To change something, edit the PNG and rebuild — no tooling in
between.

| folder | contents | canvas |
|---|---|---|
| `remaster/harry/` | 21 animation frames (`run0..run7`, `stand0/1`, `jump_rise/apex/fall`, `land`, `kneel`, `swing0/1`, `climb0..3`) | 24×32, feet on row 31, facing right |
| `remaster/objects/` | crocodiles, cobra, scorpion, rolling logs, treasures, oil | 16×16 (crocs and oil 32×16) |
| `remaster/bgskin/` | canopy, trunk, soil, cave, floor, water, ladder, parallax layers | see `bgskin/check.py` |
| `remaster/props/` | campfire (4 frames), brick wall, HUD font, lives icon | see `props/check.py` |

Rules the generator enforces:

- **Palette budget**: each pack shares one palette of at most 15 colors,
  quantized to the Mega Drive's 9-bit RGB (channels in
  `{0,36,73,109,146,182,219,255}`). `bgskin` → PAL0, `harry` → PAL1,
  `objects` → PAL2, `props` → PAL3.
- **Transparency** is alpha < 128.
- **Sizes are fixed** — the tile emitter assumes them.

Every pack has `generate.py` (the script that draws it) and `check.py`
(the validator). Run the validator after editing:

```powershell
cd remaster\harry ; python check.py
```

The validators encode the lessons that cost the most time: they measure
the **largest connected figure**, not the bounding box (stray pixels
otherwise hide a wrong-sized sprite), and they assert scale consistency —
body height 30–32 px, torso width 9–12 px in every frame, and a run cycle
whose foot spread alternates wide → medium → narrow → medium.

Rebuild after editing art: `build.ps1` compares PNG timestamps against
the generated assets and regenerates automatically.

## Verification

- `tests/test_lfsr.c` (host): the 255-room sequence — forward, backward
  and the underground triple step — verified against `tools/lfsr_ref.py`,
  an instruction-level port of the LFSR routines.
- `tests/host_sim.c` (host): the game logic compiled for the host with
  scripted input — 35 frame-accurate checks covering boot freeze, run
  speed, the jump profile against the jump table, hole falls, wall
  bounce, fire death and respawn, treasure scores, timer cadence and the
  crocodile jaw bounds:
  ```
  clang -DHOST_TEST -Isrc -Itests -o tests/out/host_sim tests/host_sim.c \
        src/game.c src/room.c src/sound.c src/gen/assets.c
  ```
- `tools/mame_menu.lua`: drives the real title menu in MAME and reads the
  selected `gameEdition` value from emulated RAM. The three menu paths are
  required to resolve to Original=0, Enhanced=1 and Remaster=2.
- Reference ROM: `dasm pitfall.asm -f3` reproduces the original 4K image
  for side-by-side runs (RetroArch's Stella core vs the GPGX core). The cold
  reference binary and assembler header are archived as described in
  [`docs/local-material.md`](docs/local-material.md).
- The combined ROM boots in both MAME's `genesis` driver and RetroArch's
  Genesis Plus GX core on the verified Linux setup.
- Speed: the reliable metric is the **in-game timer vs the emulated frame
  count** (`retroarch --max-frames=N` is deterministic). A lagging timer
  means dropped frames.

Exact commands and the latest release evidence are in
[`docs/verification.md`](docs/verification.md).

## Layout

```
build.ps1        SGDK build + asset regeneration
tools/           fetch script, asset generator, LFSR reference
third_party/     (gitignored) active disassembly input
src/             shared game code, title menu and edition render/HUD units
src/gen/         (gitignored) generated assets
remaster/        art packs (PNG + generate.py + check.py per pack)
tests/           host LFSR test + frame-accurate logic simulation
docs/            deviations, verification and local-material notes
```

## Versions

| tag / branch | what it is |
|---|---|
| **`v0.0.1`** | historical standalone **1:1 port** |
| `main` | one ROM with **Original**, **Enhanced** and **Remaster** |

## Download

Published builds are available on itch.io:
**[sirvh.itch.io/pitfall-2600-genesis](https://sirvh.itch.io/pitfall-2600-genesis)**

## Credits

Original *Pitfall!* by **David Crane** (Activision, 1982).

The commented disassembly that made a faithful port possible is by
**Thomas Jentzsch** — *Pitfall! Disassembly* v0.9 (2001), published as
[romhacking.net document 521](https://www.romhacking.net/documents/521/).
It is what every constant here was derived from; if you are porting a
2600 game, start there. The build fetches it from a
[mirror](https://raw.githubusercontent.com/johnidm/asm-atari-2600/master/pitfall.asm)
(see `tools/fetch_asm.ps1`).

Mega Drive port and remaster artwork by **Paulo Manrique**, developed with
AI assistance.

## License

[Unlicense](LICENSE) — public domain.
