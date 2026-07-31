from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent
NAMES = ([f"run{i}.png" for i in range(8)] +
         ["stand0.png", "stand1.png", "jump_rise.png", "jump_apex.png",
          "jump_fall.png", "land.png", "kneel.png", "swing0.png",
          "swing1.png"] + [f"climb{i}.png" for i in range(4)])
VALID = {0, 36, 73, 109, 146, 182, 219, 255}
BOOT_TROUSER = {
    (36, 73, 36), (73, 73, 36),  # trouser shadow/highlight
    (73, 36, 0), (109, 73, 36),  # boot shadow/highlight
}
RUN_SPREAD = {
    0: (12, None), 4: (12, None),
    2: (None, 7), 6: (None, 7),
    1: (6, 12), 3: (6, 12), 5: (6, 12), 7: (6, 12),
}
HEIGHT_RANGES = {name: (30, 32) for name in NAMES}
HEIGHT_RANGES.update({"land.png": (27, 30), "kneel.png": (24, 27)})


def main():
    failures = []
    union = set()
    for name in NAMES:
        path = ROOT / name
        if not path.exists():
            failures.append(f"{name}: missing")
            continue
        im = Image.open(path).convert("RGBA")
        pixels = list(im.get_flattened_data() if hasattr(im, "get_flattened_data")
                      else im.getdata())
        opaque = {p[:3] for p in pixels if p[3] != 0}
        union |= opaque
        if im.size != (24, 32):
            failures.append(f"{name}: size {im.size}, expected (24, 32)")
        if any(any(v not in VALID for v in c) for c in opaque):
            failures.append(f"{name}: contains non-MD color")
        if not any(im.getpixel((x,31))[3] for x in range(24)):
            failures.append(f"{name}: feet row 31 unoccupied")
        xs = [i % 24 for i,p in enumerate(pixels) if p[3]]
        ys = [i // 24 for i,p in enumerate(pixels) if p[3]]
        width = max(xs)-min(xs)+1 if xs else 0
        height = max(ys)-min(ys)+1 if ys else 0
        low_h, high_h = HEIGHT_RANGES[name]
        if not 12 <= width <= 22:
            failures.append(f"{name}: silhouette width {width}, expected 12..22")
        if not low_h <= height <= high_h:
            failures.append(f"{name}: silhouette height {height}, expected {low_h}..{high_h}")
        trunk_widths = []
        for y in range(10, 21):
            row = [x for x in range(24) if im.getpixel((x, y))[3]]
            if row:
                trunk_widths.append(max(row)-min(row)+1)
        trunk = max(trunk_widths, default=0)
        if not 9 <= trunk <= 12:
            failures.append(f"{name}: trunk width {trunk}, expected 9..12")
        if name.startswith("run"):
            frame = int(name[3])
            stride_xs = [x for y in range(26, 32) for x in range(24)
                         if im.getpixel((x, y))[:3] in BOOT_TROUSER
                         and im.getpixel((x, y))[3] != 0]
            spread = max(stride_xs) - min(stride_xs) if stride_xs else -1
            low, high = RUN_SPREAD[frame]
            if low is not None and spread < low:
                failures.append(f"{name}: bottom-six spread {spread}, expected >= {low}")
            if high is not None and spread > high:
                failures.append(f"{name}: bottom-six spread {spread}, expected <= {high}")
            print(f"{name}: bottom-six boot/trouser spread = {spread}px")
        print(f"{name}: bbox {width}x{height}, trunk {trunk}, {len(opaque):2d} colors")
    if len(union) > 15:
        failures.append(f"shared palette has {len(union)} opaque colors (max 15)")
    print(f"Shared opaque palette: {len(union)} colors")
    quantized = all(all(v in VALID for v in c) for c in union)
    print("MD 9-bit quantization: " + ("OK" if quantized else "FAIL"))
    if failures:
        print("FAIL")
        for failure in failures: print(" -", failure)
        raise SystemExit(1)
    print("PASS: all 21 hero sprites satisfy the hard constraints")


if __name__ == "__main__":
    main()
