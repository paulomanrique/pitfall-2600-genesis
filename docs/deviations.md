# Known deviations from the original

Method note: horizontal positions are **derived from the disassembly's
cycle timing**, not calibrated from captures — `CalcPosX` places players at
exactly their position value (the +1 entry and the `eor #7` HMOVE nibble
cancel the strobe/delay constants), and the ladder ball lands at x 78-81
(RESBL at cycle 45 → clock 135−68+4 = 71, then HMBL $90 = +7 right, 4
clocks wide). Screenshots of the rebuilt reference ROM are used only to
*verify* derivations; note the original HMOVE-blanks 2600 x 0..7 every
line, which skews naive screenshot rulers.

Tracked differences between this port and Pitfall! (Atari 2600, NTSC),
compared against the reference ROM assembled from the disassembly (DASM) and
running in the RetroArch Stella core. The cold reference binary is archived at
the location recorded in [`local-material.md`](local-material.md).

## Edition scope

- **Original** retains the source-derived graphics, palette, HUD,
  copyright strip and 192-line presentation from tag `v0.0.1`.
- **Enhanced** deliberately keeps Original's source-derived art and shared
  gameplay, but adopts the 224-line expanded renderer, floating HUD and
  optimized liana renderer. The dedicated copyright band is omitted.
- **Remaster** inherits Enhanced's layout and adds the target-owned Harry,
  object, background and prop art, plus parallax.

The gameplay deviations below are shared by all three editions. Presentation
items apply to Original unless the edition scope above says otherwise.

## By design

- **Collision detection.** The 2600 latches pixel-perfect hardware
  collisions; the port uses bounding boxes calibrated to the sprite bands
  (`latch_collisions` in `src/game.c`). Croco heads and hole/pit falls use
  the original's literal `HoleBoundsTab` positional rules, so the tightest
  gameplay checks are exact. Box extents for logs/fire/cobra/scorpion may
  differ from pixel overlap by ~1 px at sprite edges.
- **Sound timbre.** TIA channel 0 with AUDC=1 (4-bit poly) is approximated
  by SN76489 periodic noise clocked by tone channel 2; pitches follow the
  original divider table within ~1%. Contact blips (log graze, wall thump:
  TIA channel 1) are a one-frame PSG tone tick. Volume balance is
  best-effort.
- **Vertical presentation.** Scanlines map 1:1; 192 content lines sit
  centered in the MD's 224, so the picture has small top/bottom borders
  where the 2600 fills its whole raster. Proportions and speeds in
  pixels/frame are identical; the image is ~14% smaller on screen than an
  Atari stretched full-frame. (A future enhancement phase could stretch,
  at the cost of non-integer scaling.)
- **Horizontal aspect.** The MD H40 dot clock (6.71 MHz) is not exactly 2x
  the TIA color clock (3.58 MHz), so two MD pixels are ~7% wider than one
  TIA pixel on a real TV: the picture is slightly wider/flatter than the
  original. 2:1 is the only integer mapping H40 allows; H32 would need a
  non-integer 1.6x. Inherent to the platform, accepted.
- **Screensaver.** The 2600 color-cycling screensaver (SCREENSAVER build
  switch) is not implemented.
- **Reset.** START maps to the console RESET switch (full reinit).

## Approximations to refine (M8 backlog)

- Sprite x offset vs playfield: pixel-measured as 0 (`SPR_XOFS 0`) against
  the reference ROM. Beware when re-measuring: the original HMOVE-blanks
  the first 8 pixels of every line, shifting any naive screenshot ruler.
- The 8-px HMOVE blank bar on the left edge of the original picture is not
  reproduced (the MD picture shows the full 160-px width).
- Ladder rung phase: drawn as a repeating 2-on/2-off tile; the original's
  phase shifts slightly across the three kernel bands. (Position and width
  are cycle-derived, not approximated: ball at x 78-81.)
- Copyright banner scroll animation window ported from the pointer math;
  the exact glyph rows at window edges during the death scroll are
  unverified against frame captures.
- Band boundary lines were snapped to the tile grid (±3 scanlines) —
  score/timer rows, canopy 32..63, dirt 112..127, ceiling 128..143,
  cave 144..175, copyright 176..191.
- Canopy underside: branch forks show through the scallop gaps via
  plane-B/priority; the original's fork visibility is slightly wider.
- Palette: hand-tuned against Stella captures, quantized to MD 3-bit
  channels; jungle/dirt hues are close but not colorimetric.
