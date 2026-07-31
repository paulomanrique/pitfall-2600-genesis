"""Validate dimensions, palette discipline, opacity, and declared seams."""
from pathlib import Path
import sys

from PIL import Image


ROOT = Path(__file__).resolve().parent
PALETTE = {
    (0, 0, 0), (0, 36, 0), (36, 73, 36), (73, 109, 73),
    (73, 146, 73), (109, 146, 0), (73, 36, 0), (109, 73, 0),
    (146, 109, 0), (146, 146, 36), (182, 182, 36),
    (36, 73, 109), (36, 109, 146), (109, 109, 109),
    (255, 255, 255),
}
SPECS = {
    "bg_forest.png": ((320, 72), ""),
    "bg_mist.png": ((320, 24), "x"),
    "bg_mountains.png": ((256, 48), "x"),
    "bg_treeline.png": ((256, 24), "x"),
    "canopy_fill.png": ((32, 32), "xy"),
    "trunk.png": ((8, 48), "y"),
    "dirt_top.png": ((32, 16), "x"),
    "dirt_strata.png": ((32, 16), "x"),
    "water.png": ((32, 16), "x"),
    "ceiling.png": ((32, 16), "x"),
    "cave_fill.png": ((32, 32), "xy"),
    "cave_floor.png": ((32, 8), "x"),
    "ladder.png": ((16, 16), "y"),
}


def check_one(name, expected_size, seams):
    errors = []
    path = ROOT / name
    if not path.exists():
        return ["missing"]
    im = Image.open(path).convert("RGBA")
    if im.size != expected_size:
        errors.append(f"size {im.size}, expected {expected_size}")
    rgba = set(im.getdata())
    opaque_rgb = {(r, g, b) for r, g, b, a in rgba if a == 255}
    bad = opaque_rgb - PALETTE
    if bad:
        errors.append(f"{len(bad)} off-palette opaque color(s)")
    partial = {(r, g, b, a) for r, g, b, a in rgba if a not in (0, 255)}
    if partial:
        errors.append("partially transparent pixels present")
    if name != "ladder.png" and any(a != 255 for _, _, _, a in rgba):
        errors.append("texture is not fully opaque")
    if name == "ladder.png":
        transparent = [(r, g, b) for r, g, b, a in rgba if a == 0]
        if not transparent:
            errors.append("ladder has no transparent background")
    px = im.load()
    if "x" in seams and any(px[0, y] != px[im.width - 1, y] for y in range(im.height)):
        errors.append("horizontal seam mismatch")
    if "y" in seams and any(px[x, 0] != px[x, im.height - 1] for x in range(im.width)):
        errors.append("vertical seam mismatch")
    return errors


def main():
    failed = 0
    print("bgskin validation")
    for name, (size, seams) in SPECS.items():
        errors = check_one(name, size, seams)
        if errors:
            failed += 1
            print(f"FAIL {name}: {'; '.join(errors)}")
        else:
            seam_text = seams or "n/a"
            print(f"PASS {name}: {size[0]}x{size[1]}, palette OK, seams {seam_text}")
    preview = ROOT / "preview.png"
    if preview.exists():
        print(f"PASS preview.png: {Image.open(preview).size[0]}x{Image.open(preview).size[1]}")
    else:
        failed += 1
        print("FAIL preview.png: missing")
    print(f"RESULT: {len(SPECS) - failed}/{len(SPECS)} textures passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
