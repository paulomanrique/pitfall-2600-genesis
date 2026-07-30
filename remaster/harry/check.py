from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent
NAMES = [
    "pose0-air.png", "pose1-run1.png", "pose2-run2.png",
    "pose3-run3.png", "pose4-run4.png", "pose5-stand.png",
    "pose6-swing.png", "pose7-climb1.png", "pose8-climb2.png",
]
VALID = {0, 36, 73, 109, 146, 182, 219, 255}


def main():
    failures = []
    palettes = []
    union = set()
    for name in NAMES:
        path = ROOT / name
        if not path.exists():
            failures.append(f"{name}: missing")
            continue
        im = Image.open(path).convert("RGBA")
        pixels = (im.get_flattened_data() if hasattr(im, "get_flattened_data")
                  else im.getdata())
        opaque = {p[:3] for p in pixels if p[3] != 0}
        palettes.append(opaque)
        union |= opaque
        if im.size != (24, 32):
            failures.append(f"{name}: size {im.size}, expected (24, 32)")
        bad = sorted(c for c in opaque if any(v not in VALID for v in c))
        if bad:
            failures.append(f"{name}: non-MD colors {bad}")
        if not any(im.getpixel((x, 31))[3] for x in range(24)):
            failures.append(f"{name}: row 31 unoccupied")
        print(f"{name}: 24x32, {len(opaque):2d} opaque colors, feet row occupied")
    if len(union) > 15:
        failures.append(f"shared palette has {len(union)} opaque colors (max 15)")
    if any(not p <= union for p in palettes):
        failures.append("internal shared-palette consistency error")
    print(f"Shared opaque palette: {len(union)} colors")
    print("MD 9-bit quantization: OK" if not any(
        any(v not in VALID for v in c) for c in union
    ) else "MD 9-bit quantization: FAIL")
    if failures:
        print("FAIL")
        for failure in failures:
            print(" -", failure)
        raise SystemExit(1)
    print("PASS: all 9 hero sprites satisfy the hard constraints")


if __name__ == "__main__":
    main()
