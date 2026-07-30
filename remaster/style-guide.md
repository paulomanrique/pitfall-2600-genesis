# Remaster style guide

Art direction for the Pitfall 2600 remaster. Color language derived from
studying the Mega Drive jungle-adventure idiom (palette analysis of the
user's own reference material); every asset drawn for this project is
original pixel art following these ramps. All colors are MD 9-bit
(R,G,B ∈ 0..7; VDP word 0x0BGR).

## Color ramps

| ramp | steps (R,G,B) | VDP words | use |
|---|---|---|---|
| jungle green | (0,2,0) (1,4,0) (2,6,1) (3,7,2) | 0040 0082 02C6? — compute per asset | foliage, Harry's shirt, bright leaf light |
| deep green | (0,1,0) (1,2,1) (2,3,1) | 0020 0242 0262 | silhouette foliage, pants, shadows on green |
| earth/wood | (2,1,0) (3,2,0) (4,3,1) (5,4,2) | trunks, hair, boots, logs |
| gold/stone | (3,1,0) (4,2,0) (5,3,0) (6,4,1) (7,5,2) | accents, treasures, stone, belt |
| skin | (3,2,1) (5,3,2) (6,4,3) (7,5,4) | Harry skin, shadow to highlight |
| mist purple | (2,1,3) (3,2,4) (4,3,5) (5,4,6) (6,5,7) | far background atmosphere (future parallax) |
| neutrals | (0,0,0) (1,1,0) (7,7,7) | outline, dark warm shadow, highlights/eyes |

## Principles

1. Foreground elements read as **saturated shapes over darker depth** — the
   scene gets contrast from value steps, not from outlines everywhere.
2. Max 15 colors + transparent per sprite palette line; background line
   shares the jungle/earth ramps.
3. Character art: 2-3 value steps per material, dark warm outline (1,1,0)
   only where the silhouette needs separation, white kept for eyes and
   glints only.
4. Silhouettes must stay readable at 1x on both jungle green and cave
   black.
5. Gameplay geometry is untouchable: art is skinned onto logic positions
   (feet anchors, fixed x footprints).

## Harry (chosen direction)

Base: the "sega-hero" body language (variant 2 proportions and run
dynamics) with variant 1's restraint — cleaner face, no heavy full-body
outline. Canvas 24×32, feet at y=31, shared ≤15-color palette drawn from
the ramps above: skin ramp, jungle-green shirt, deep-green pants,
earth/wood hair and boots, gold belt, neutrals.

## Pose set (engine pattern ids)

| id | pose |
|---|---|
| 0 | airborne/tuck (legs apart mid-jump; also shown kneeling when hit) |
| 1-4 | run cycle (4 distinct stride frames) |
| 5 | standing idle |
| 6 | vine swing (body angled, arms up gripping) |
| 7-8 | ladder climb A/B (alternating) |

Renderer flips horizontally; art faces right.
