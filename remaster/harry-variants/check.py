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
            colors = {rgba for rgba in im.convert("RGBA").getdata() if rgba[3] != 0}
            shared.update(colors)
            ok = im.size == (16, 24) and im.mode == "RGBA" and len(colors) <= 15
            print(
                f"{'PASS' if ok else 'FAIL'} {variant}/{pose}.png: "
                f"{im.size[0]}x{im.size[1]} RGBA, {len(colors)} opaque colors"
            )
            failed |= not ok
    shared_ok = len(shared) <= 15
    print(f"{'PASS' if shared_ok else 'FAIL'} {variant} shared palette: {len(shared)} opaque colors")
    failed |= not shared_ok

if failed:
    raise SystemExit(1)
print("PASS all 10 sprites")
