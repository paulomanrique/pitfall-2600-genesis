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
FULL_HEIGHT = {*(f"run{i}.png" for i in range(8)), "stand0.png", "stand1.png",
               "jump_rise.png", "jump_apex.png", "jump_fall.png",
               "swing0.png", "swing1.png", *(f"climb{i}.png" for i in range(4))}
GROUNDED = {*(f"run{i}.png" for i in range(8)), "stand0.png", "stand1.png",
            "land.png", "kneel.png", "jump_rise.png",
            *(f"climb{i}.png" for i in range(4))}
HEAD_AT_TOP = {*(f"run{i}.png" for i in range(8)), "stand0.png", "stand1.png",
               *(f"climb{i}.png" for i in range(4))}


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
        alpha_bbox = im.getchannel("A").getbbox()
        if not alpha_bbox:
            failures.append(f"{name}: sprite is fully transparent")
        else:
            x0, y0, x1, y1 = alpha_bbox
            width, height = x1 - x0, y1 - y0
            if not 12 <= width <= 22:
                failures.append(f"{name}: opaque width {width}, expected 12..22")
            expected_height = ((30, 32) if name in FULL_HEIGHT else
                               (24, 27) if name == "kneel.png" else
                               (27, 30) if name == "land.png" else None)
            if expected_height and not expected_height[0] <= height <= expected_height[1]:
                failures.append(f"{name}: opaque height {height}, expected {expected_height[0]}..{expected_height[1]}")
            if name in HEAD_AT_TOP and not 0 <= y0 <= 2:
                failures.append(f"{name}: head top row {y0}, expected 0..2")
        torso_spans = []
        for y in range(10, 21):
            row_xs = [x for x in range(24) if im.getpixel((x, y))[3]]
            if row_xs:
                torso_spans.append(max(row_xs) - min(row_xs) + 1)
        torso = max(torso_spans, default=0)
        if not 9 <= torso <= 12:
            failures.append(f"{name}: row-10..20 torso span {torso}, expected 9..12")
        if name in GROUNDED and (not alpha_bbox or alpha_bbox[3] != 32):
            lowest = alpha_bbox[3] - 1 if alpha_bbox else "none"
            failures.append(f"{name}: lowest opaque pixel is row {lowest}, expected 31")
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
        print(f"{name}: bbox={alpha_bbox}, torso={torso}px, {len(opaque):2d} colors")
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
