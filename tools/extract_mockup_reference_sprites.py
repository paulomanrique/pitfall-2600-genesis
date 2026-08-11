#!/usr/bin/env python3
"""Extract reusable foreground and terrain sprites from the remaster mockup."""
from __future__ import annotations

from pathlib import Path

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "remaster" / "reference"
LAYERS = REFERENCE / "background-layers"
OUT = REFERENCE / "sprites" / "sources"

TREE_CELL = (560, 864)
TREE_SPECS = (
    ((0, 0, 450, 857), False),
    ((0, 0, 450, 857), True),
    ((1000, 0, 1490, 857), False),
    ((1490, 0, 1835, 857), False),
)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)

    trees = Image.open(LAYERS / "trees-foreground.png").convert("RGBA")
    tree_sheet = Image.new(
        "RGBA", (TREE_CELL[0] * len(TREE_SPECS), TREE_CELL[1]), (0, 0, 0, 0)
    )
    for index, (box, flip) in enumerate(TREE_SPECS):
        tree = trees.crop(box)
        if flip:
            tree = tree.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        tree_sheet.alpha_composite(
            tree,
            (
                index * TREE_CELL[0] + (TREE_CELL[0] - tree.width) // 2,
                TREE_CELL[1] - tree.height,
            ),
        )
    tree_path = OUT / "foreground-trees-4.png"
    tree_sheet.save(tree_path, format="PNG", compress_level=9)

    mockup = Image.open(REFERENCE / "mockup.png").convert("RGBA")
    # A clean 512px-wide region without ladder, switch, treasure, or enemies.
    transition = mockup.crop((594, 505, 1106, 610))
    transition_path = OUT / "upper-lower-transition.png"
    transition.save(transition_path, format="PNG", compress_level=9)

    # The rocky shelf directly below the underground monster.
    monster_ground = mockup.crop((594, 824, 1106, 900))
    monster_ground_path = OUT / "ground-under-monster.png"
    monster_ground.save(monster_ground_path, format="PNG", compress_level=9)

    print(f"Wrote {tree_path.relative_to(ROOT)} ({tree_sheet.width}x{tree_sheet.height})")
    print(
        f"Wrote {transition_path.relative_to(ROOT)} "
        f"({transition.width}x{transition.height})"
    )
    print(
        f"Wrote {monster_ground_path.relative_to(ROOT)} "
        f"({monster_ground.width}x{monster_ground.height})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
