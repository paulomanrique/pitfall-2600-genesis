"""Validate props pack v1."""
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent
SIZES = {
    "font.png": (96, 16),
    "fire0.png": (16, 24),
    "fire1.png": (16, 24),
    "fire2.png": (16, 24),
    "fire3.png": (16, 24),
    "wall.png": (16, 32),
    "hat.png": (16, 16),
}
FONT_PALETTE = {(0, 0, 0), (109, 109, 109), (182, 182, 36), (255, 255, 255)}
MD = {0, 36, 73, 109, 146, 182, 219, 255}


def opaque_rgb(im):
    rgba = im.convert("RGBA")
    return {p[:3] for p in rgba.get_flattened_data() if p[3]}


def main():
    failures = []
    print("props pack v1 checker")
    for name, expected in SIZES.items():
        path = ROOT / name
        if not path.exists():
            failures.append(f"missing {name}")
            continue
        size = Image.open(path).size
        print(f"  {name}: {size[0]}x{size[1]}")
        if size != expected:
            failures.append(f"{name}: expected {expected}, got {size}")

    font_colors = opaque_rgb(Image.open(ROOT / "font.png"))
    print(f"  font palette: {len(font_colors)} colors {sorted(font_colors)}")
    if not font_colors <= FONT_PALETTE:
        failures.append("font uses colors outside Palette A")

    shared = set()
    for name in [f"fire{i}.png" for i in range(4)] + ["wall.png", "hat.png"]:
        shared |= opaque_rgb(Image.open(ROOT / name))
    print(f"  shared Palette B: {len(shared)}/15 colors")
    if len(shared) > 15:
        failures.append(f"Palette B has {len(shared)} colors")
    if any(c not in MD for rgb in shared for c in rgb):
        failures.append("Palette B contains non-MD-quantized channels")

    wall = Image.open(ROOT / "wall.png").convert("RGBA")
    top = [wall.getpixel((x, 0)) for x in range(wall.width)]
    bottom = [wall.getpixel((x, wall.height - 1)) for x in range(wall.width)]
    tiles = top == bottom
    print(f"  wall vertical seam: {'PASS' if tiles else 'FAIL'}")
    if not tiles:
        failures.append("wall top and bottom rows do not tile")

    for i in range(4):
        fire = Image.open(ROOT / f"fire{i}.png").convert("RGBA")
        if not any(fire.getpixel((x, 23))[3] for x in range(16)):
            failures.append(f"fire{i}.png base does not touch bottom row")

    if not (ROOT / "preview.png").exists():
        failures.append("missing preview.png")

    if failures:
        print("FAIL")
        for failure in failures:
            print(f"  - {failure}")
        raise SystemExit(1)
    print("PASS")


if __name__ == "__main__":
    main()
