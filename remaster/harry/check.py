from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent
NAMES = ([f"run{i}.png" for i in range(8)] +
         ["stand0.png", "stand1.png", "jump_rise.png", "jump_apex.png",
          "jump_fall.png", "land.png", "kneel.png", "swing0.png",
          "swing1.png"] + [f"climb{i}.png" for i in range(4)])
VALID = {0, 36, 73, 109, 146, 182, 219, 255}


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
        if xs and max(xs)-min(xs)+1 > 20:
            failures.append(f"{name}: silhouette width {max(xs)-min(xs)+1} exceeds 20")
        print(f"{name}: 24x32, {len(opaque):2d} opaque colors, feet row occupied")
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
