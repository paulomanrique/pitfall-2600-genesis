"""Validate sizes, one shared palette, anchors, and the oil X seam."""
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent
SIZES = {
    "log0.png": (16, 16), "log1.png": (16, 16),
    "log2.png": (16, 16), "log3.png": (16, 16),
    "cobra0.png": (16, 16), "cobra1.png": (16, 16),
    "croc0.png": (32, 16), "croc1.png": (32, 16),
    "scorpion0.png": (16, 16), "scorpion1.png": (16, 16),
    "moneybag.png": (16, 16), "silverbar.png": (16, 16),
    "goldbar.png": (16, 16), "ring.png": (16, 16),
    "oil.png": (32, 16),
}
MD = {0, 36, 73, 109, 146, 182, 219, 255}


def pixels(image):
    rgba = image.convert("RGBA")
    getter = getattr(rgba, "get_flattened_data", rgba.getdata)
    return list(getter())


def main():
    failures, shared = [], set()
    print("objects pack checker")
    for name, expected in SIZES.items():
        path = ROOT / name
        if not path.exists():
            failures.append(f"missing {name}")
            continue
        im = Image.open(path).convert("RGBA")
        print(f"  {name}: {im.width}x{im.height}")
        if im.size != expected:
            failures.append(f"{name}: expected {expected}, got {im.size}")
        shared |= {p[:3] for p in pixels(im) if p[3]}
        if name != "oil.png" and not any(im.getpixel((x, im.height - 1))[3]
                                         for x in range(im.width)):
            failures.append(f"{name}: base does not touch bottom row")

    print(f"  shared palette: {len(shared)}/15 colors")
    print(f"  colors: {sorted(shared)}")
    if len(shared) > 15:
        failures.append(f"shared palette has {len(shared)} colors")
    if any(channel not in MD for color in shared for channel in color):
        failures.append("non-MD-quantized channel found")

    oil = Image.open(ROOT / "oil.png").convert("RGBA")
    opaque = all(p[3] == 255 for p in pixels(oil))
    seam = all(oil.getpixel((0, y)) == oil.getpixel((31, y)) for y in range(16))
    print(f"  oil opaque: {'PASS' if opaque else 'FAIL'}")
    print(f"  oil horizontal seam: {'PASS' if seam else 'FAIL'}")
    if not opaque:
        failures.append("oil is not fully opaque")
    if not seam:
        failures.append("oil left/right edges do not match")

    # Crocodile animation: same 27px creature and identical body outside jaw.
    croc0 = Image.open(ROOT / "croc0.png").convert("RGBA")
    croc1 = Image.open(ROOT / "croc1.png").convert("RGBA")
    boxes = [croc0.getchannel("A").getbbox(), croc1.getchannel("A").getbbox()]
    for index, box in enumerate(boxes):
        width = box[2] - box[0] if box else 0
        if not 26 <= width <= 28:
            failures.append(f"croc{index}: opaque width {width}, expected 26..28")
    if boxes[0] and boxes[1] and (abs(boxes[0][0]-boxes[1][0]) > 1 or abs(boxes[0][2]-boxes[1][2]) > 1):
        failures.append("croc frames do not share the same horizontal bounds")
    jaw_columns = set(range(2, 16))
    body_mismatch = [(x,y) for y in range(15) for x in range(32)
                     if x not in jaw_columns and croc0.getpixel((x,y)) != croc1.getpixel((x,y))]
    if body_mismatch:
        failures.append(f"croc body differs outside jaw columns at {len(body_mismatch)} pixels")
    if any(croc0.getpixel((x,15)) != croc1.getpixel((x,15)) for x in range(32)):
        failures.append("croc waterline row 15 differs between frames")
    print(f"  croc widths: {[box[2]-box[0] for box in boxes]}")
    print(f"  croc shared body: {'PASS' if not body_mismatch else 'FAIL'}")
    if not (ROOT / "preview.png").exists():
        failures.append("missing preview.png")

    # Literal directory-wide guarantee: preview and every sprite share the same set.
    all_png_colors = set()
    for path in ROOT.glob("*.png"):
        all_png_colors |= {p[:3] for p in pixels(Image.open(path)) if p[3]}
    print(f"  all PNG palette: {len(all_png_colors)}/15 colors")
    if len(all_png_colors) > 15:
        failures.append(f"all PNG palette has {len(all_png_colors)} colors")
    if any(channel not in MD for color in all_png_colors for channel in color):
        failures.append("a PNG contains a non-MD-quantized channel")

    if failures:
        print("FAIL")
        for failure in failures:
            print(f"  - {failure}")
        raise SystemExit(1)
    print("PASS")


if __name__ == "__main__":
    main()
