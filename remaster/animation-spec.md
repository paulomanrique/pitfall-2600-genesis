# Harry animation spec (remaster, 21 visual frames)

Gameplay logic keeps the original 9 pattern ids (collision masks unchanged);
the renderer selects a VISUAL frame from game state. Canvas 24x32, feet on
row 31, art faces right, one shared <=15-color palette from the style guide.
Direction: 16-bit action-hero animation density — full run cycle, jump arc
phases, landing recovery, secondary motion (hair, arm sweep) on every frame.

## Frames (file name -> selection rule)

| file | pose | selected when |
|---|---|---|
| run0..run7 | 8-frame run cycle: contact, down, passing, up ×2 sides | moving on ground; advances every 2 frames (30 fps) |
| stand0, stand1 | idle + subtle breathing/blink shift | on ground, no input; alternates every 32 frames |
| jump_rise | legs tucking, arms driving up | jumpIndex 1..11 |
| jump_apex | legs apart (the classic 2600 silhouette, refined) | jumpIndex 12..20 |
| jump_fall | legs preparing, arms balancing | jumpIndex 21..32 / any fall |
| land | knees bent absorbing | 6 frames after touchdown |
| kneel | hit-by-log crouch | patOfsHarry != 0 |
| swing0, swing1 | vine grip, body trailing the swing | on the liana; picks by swing direction |
| climb0..climb3 | ladder cycle, alternating arms/legs | on the ladder; frame = climbPos & 3 |

## Animation craft requirements
- Run cycle: 4 distinct leg positions per side, arm swing opposing legs,
  1px vertical bob on passing frames, hair reacts on contact frames.
- Jump frames must read as a sequence (anticipation -> extension -> recovery).
- Swing frames: body angled with the motion, legs trailing.
- Silhouettes readable at 1x on jungle green and cave black.
