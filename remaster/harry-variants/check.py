from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent
VARIANTS = [
    "variant1-faithful-plus",
    "variant2-sega-hero",
    "variant3-cartoon",
    "variant4-explorer",
    "variant5-minimal",
]

failed = False
for variant in VARIANTS:
    shared = set()
    for pose in ("stand", "run"):
        path = ROOT / variant / f"{pose}.png"
        if not path.exists():
            print(f"FAIL {variant}/{pose}.png: missing")
            failed = True
            continue
        with Image.open(path) as im:
            rgba = im.convert("RGBA")
            colors = {color for _, color in (rgba.getcolors(maxcolors=24 * 32) or []) if color[3] != 0}
            shared.update(colors)
            alpha = rgba.getchannel("A")
            feet_on_bottom = alpha.getbbox() is not None and alpha.getbbox()[3] == 32
            transparent_bg = rgba.getpixel((0, 0))[3] == 0
            ok = (
                im.size == (24, 32)
                and im.mode == "RGBA"
                and len(colors) <= 15
                and feet_on_bottom
                and transparent_bg
            )
            print(
                f"{'PASS' if ok else 'FAIL'} {variant}/{pose}.png: "
                f"{im.size[0]}x{im.size[1]} RGBA, {len(colors)} opaque colors, "
                f"bottom={'yes' if feet_on_bottom else 'no'}, "
                f"transparent={'yes' if transparent_bg else 'no'}"
            )
            failed |= not ok
    shared_ok = len(shared) <= 15
    print(f"{'PASS' if shared_ok else 'FAIL'} {variant} shared palette: {len(shared)} opaque colors")
    failed |= not shared_ok

if failed:
    raise SystemExit(1)
print("PASS all 10 sprites")
