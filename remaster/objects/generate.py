"""Generate the original objects pack with deterministic Pillow primitives."""
from pathlib import Path
from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parent
T = (0, 0, 0, 0)
P = {
    "black": (0, 0, 0, 255),
    "oil": (36, 0, 36, 255),
    "blue": (73, 73, 109, 255),
    "bark_dark": (73, 36, 0, 255),
    "bark": (109, 73, 36, 255),
    "tan": (182, 146, 73, 255),
    "green_dark": (0, 73, 36, 255),
    "green": (36, 146, 36, 255),
    "lime": (109, 182, 36, 255),
    "grey": (73, 73, 73, 255),
    "silver": (182, 182, 182, 255),
    "white": (255, 255, 255, 255),
    "red": (219, 36, 0, 255),
    "gold": (219, 146, 0, 255),
    "yellow": (255, 255, 73, 255),
}


def new(size, opaque=False):
    return Image.new("RGBA", size, P["black"] if opaque else T)


def save_log(frame):
    im, d = new((16, 16)), None
    d = ImageDraw.Draw(im)
    d.ellipse((1, 5, 14, 15), fill=P["black"])
    d.polygon(((3, 4), (11, 3), (15, 7), (13, 13), (5, 14), (1, 10)),
              fill=P["bark_dark"])
    d.polygon(((4, 5), (11, 4), (14, 7), (12, 12), (5, 13), (2, 10)),
              fill=P["bark"])
    # Circular cut end; the off-centre ring mark rotates with the roll.
    d.ellipse((8, 5, 14, 12), fill=P["tan"])
    ring = [((9, 6), (12, 6), (13, 8), (12, 10), (10, 10), (10, 8)),
            ((10, 6), (12, 7), (12, 10), (10, 11), (9, 9), (11, 8)),
            ((13, 10), (10, 10), (9, 8), (10, 6), (12, 6), (12, 8)),
            ((12, 11), (10, 10), (10, 7), (12, 6), (13, 8), (11, 9))][frame]
    d.line(ring, fill=P["bark_dark"])
    marks = [[(4, 6, 7, 5), (3, 9, 7, 9), (5, 12, 8, 11)],
             [(5, 5, 5, 8), (3, 10, 7, 11), (8, 4, 9, 7)],
             [(4, 5, 7, 6), (3, 9, 7, 9), (5, 12, 8, 13)],
             [(4, 5, 4, 8), (3, 10, 7, 11), (7, 5, 8, 8)]][frame]
    for mark in marks:
        d.line(mark, fill=P["tan"])
    d.line((3, 14, 12, 14), fill=P["black"])
    d.point((5, 15), fill=P["bark_dark"])
    d.point((11, 15), fill=P["bark_dark"])
    im.save(OUT / f"log{frame}.png")


def save_cobra(frame):
    im = new((16, 16)); d = ImageDraw.Draw(im)
    # Side-view coil pile, echoing the Atari S-shaped silhouette.
    d.polygon(((1, 14), (3, 12), (8, 12), (10, 13), (14, 13),
               (15, 15), (9, 15), (7, 14), (5, 15), (1, 15)), fill=P["black"])
    d.line((2, 14, 5, 13, 8, 13, 10, 14, 13, 14), fill=P["green_dark"], width=2)
    d.point((4, 13), fill=P["lime"]); d.point((10, 14), fill=P["green"])
    # Black under-stroke keeps the narrow S-neck readable on dirt.
    neck = [(7, 13), (6, 11), (7, 9), (9, 8), (8, 6), (7, 5)]
    d.line(neck, fill=P["black"], width=3)
    d.line(neck, fill=P["green"], width=1)
    d.point((6, 10), fill=P["lime"]); d.point((8, 7), fill=P["green_dark"])
    # Flared hood and right-facing head shift a pixel in the tongue frame.
    hx = frame
    d.polygon(((5, 3), (7, 1), (10, 2), (11 + hx, 3), (11 + hx, 6),
               (9, 8), (6, 7), (4, 5)), fill=P["black"])
    d.polygon(((6, 3), (7, 2), (10, 3), (10 + hx, 5), (9, 7),
               (6, 6), (5, 5)), fill=P["green"])
    d.line((6, 4, 6, 6), fill=P["lime"])
    d.point((9 + hx, 3), fill=P["yellow"]); d.point((10 + hx, 3), fill=P["black"])
    if frame:
        d.line((11, 5, 14, 5), fill=P["red"])
        d.point((15, 4), fill=P["red"]); d.point((15, 6), fill=P["red"])
    im.save(OUT / f"cobra{frame}.png")


CROC_CHARS = {"K": "black", "D": "green_dark", "G": "green", "L": "lime",
              "W": "white", "R": "red", "Y": "yellow", "T": "tan",
              "B": "blue", ".": None}
# Explicit pixel maps: low wedge skull, eye ON TOP of the head, toothy
# jaws (visible even closed), nostril bump, scute ridge on the neck.
CROC_MAPS = [[
    "...KK...........................",
    "...KGGKK.........................",
    "...KKGGGKK.......................",
    "....KGGGGGKK.....................",
    "...KKGWGGGGKK.KKKKK..............",
    "...KRRKWGGGGKKGGYYGK............",
    "...KRRRRKKKKKGGLLGDGK...........",
    "....KRRRRRRRKGGGGGGGGK...........",
    "...KKRRRRRRRKGGGGGGGGKKK.........",
    "...KDKKRRRRRKGGGGGGGGKDK.........",
    "...KDDWDWDKKKGGGGGGGGKDDKK.......",
    "...KKKKKDDDKGGGGGGGKKDDGDKK......",
    "........KKKKKGGGGGKKDDDDDDK......",
    ".............KKKKKKDDDDDDDKK.....",
    "..................KKKKKKKKKKK....",
    "...BBBBBBBBBBBBBBBBBBBBBBBBBBB..",
], [
    "................................",
    "................................",
    "................................",
    "................................",
    "..............KKKKK..............",
    ".............KGGYYGK.............",
    "............KGGLLGDGK............",
    "...KKKKKKKKKKGGGGGGGGK...........",
    "...KGGWGWGWGKGGGGGGGGKKK.........",
    "...KKKKKKKKKKGGGGGGGGKDK.........",
    "...KDDWDWDKKKGGGGGGGGKDDKK.......",
    "...KKKKKDDDKGGGGGGGKKDDGDKK......",
    "........KKKKKGGGGGKKDDDDDDK......",
    ".............KKKKKKDDDDDDDKK.....",
    "..................KKKKKKKKKKK....",
    "...BBBBBBBBBBBBBBBBBBBBBBBBBBB..",
]]


def save_croc(frame):
    im = new((32, 16))
    for y, row in enumerate(CROC_MAPS[frame]):
        for x, ch in enumerate(row):
            key = CROC_CHARS[ch]
            if key is not None:
                im.putpixel((x, y), P[key])
    im.save(OUT / f"croc{frame}.png")


def save_scorpion(frame):
    im = new((16, 16)); d = ImageDraw.Draw(im)
    pale, hi, shade = P["silver"], P["white"], P["grey"]
    shift = frame
    # Small bone heap and curled vertebra tail beneath the oversized skull.
    d.line((1 + shift, 14, 4 + shift, 12, 7 + shift, 14, 10 + shift, 12), fill=P["black"], width=3)
    d.line((1 + shift, 14, 4 + shift, 12, 7 + shift, 14, 10 + shift, 12), fill=pale)
    d.ellipse((2 + shift, 11, 4 + shift, 13), fill=hi)
    d.line((9, 13, 12, 11, 13, 8, 12, 6), fill=P["black"], width=3)
    d.line((9, 13, 12, 11, 13, 8, 12, 6), fill=pale)
    # Skull dome, huge socket, snout and jaw.
    d.polygon(((5, 3), (7, 1), (12, 1), (15, 4), (14, 8), (11, 10),
               (6, 9), (4, 6)), fill=P["black"])
    d.polygon(((6, 3), (8, 2), (11, 2), (14, 4), (13, 7), (11, 9),
               (7, 8), (5, 6)), fill=pale)
    d.polygon(((9, 3), (12, 3), (13, 5), (12, 7), (9, 7), (8, 5)), fill=P["black"])
    d.point((6, 4), fill=hi); d.point((7, 3), fill=hi); d.point((7, 7), fill=shade)
    d.polygon(((7, 8), (11, 8), (12, 10 + frame), (9, 11 + frame), (6, 10)), fill=P["black"])
    d.line((7, 9, 10, 9, 11, 10 + frame), fill=pale)
    d.point((8, 10), fill=hi); d.point((10, 10), fill=shade)
    d.line((0, 15, 14, 15), fill=shade)
    im.save(OUT / f"scorpion{frame}.png")


def save_moneybag():
    im = new((16, 16)); d = ImageDraw.Draw(im)
    d.polygon(((6, 2), (10, 2), (9, 5), (13, 9), (12, 14),
               (3, 14), (2, 10), (6, 5)), fill=P["bark_dark"])
    d.polygon(((6, 5), (10, 5), (12, 9), (11, 13), (4, 13),
               (3, 10)), fill=P["gold"])
    d.polygon(((4, 9), (6, 6), (10, 6), (12, 10), (10, 13), (5, 13)), fill=P["yellow"])
    d.line((5, 4, 11, 4), fill=P["yellow"])
    # Tiny but unambiguous dollar glyph.
    d.line((8, 7, 8, 12), fill=P["bark_dark"])
    d.line((6, 8, 10, 8, 10, 10, 6, 10, 6, 12, 10, 12), fill=P["bark_dark"])
    for x in (1, 5, 12):
        d.ellipse((x, 13, x + 2, 15), fill=P["gold"], outline=P["bark_dark"])
    d.point((1, 7), fill=P["yellow"]); d.line((1, 6, 1, 8), fill=P["yellow"])
    d.line((0, 7, 2, 7), fill=P["yellow"]); d.point((14, 5), fill=P["yellow"])
    im.save(OUT / "moneybag.png")


def save_bars(name, metal, shine):
    im = new((16, 16)); d = ImageDraw.Draw(im)
    for box in ((2, 10, 9, 14), (7, 10, 14, 14), (4, 6, 11, 10)):
        x0, y0, x1, y1 = box
        d.polygon(((x0 + 1, y0), (x1 - 1, y0), (x1, y1),
                   (x0, y1)), fill=P["black"])
        d.polygon(((x0 + 1, y0 + 1), (x1 - 1, y0 + 1),
                   (x1 - 1, y1 - 1), (x0 + 1, y1 - 1)), fill=P[metal])
        d.line((x0 + 2, y0 + 1, x1 - 2, y0 + 1), fill=P[shine])
    d.line((3, 15, 13, 15), fill=P[metal])
    im.save(OUT / name)


def save_ring():
    im = new((16, 16)); d = ImageDraw.Draw(im)
    # Thick, open gold band with shadow and a bright lower-right rim.
    d.ellipse((2, 5, 12, 15), fill=P["bark_dark"])
    d.ellipse((3, 5, 13, 15), fill=P["gold"])
    d.ellipse((6, 8, 10, 13), fill=T)
    d.arc((3, 5, 13, 15), 205, 345, fill=P["yellow"], width=2)
    d.line((4, 15, 12, 15), fill=P["gold"])
    # Faceted triangular diamond mounted squarely above the band.
    d.polygon(((5, 3), (7, 0), (10, 0), (12, 3), (9, 6)), fill=P["white"])
    d.polygon(((5, 3), (8, 2), (9, 6)), fill=P["blue"])
    d.polygon(((8, 2), (10, 0), (12, 3), (9, 6)), fill=P["silver"])
    d.line((5, 3, 12, 3), fill=P["white"])
    # One uncluttered four-point sparkle.
    d.line((14, 0, 14, 4), fill=P["yellow"]); d.line((12, 2, 15, 2), fill=P["yellow"])
    im.save(OUT / "ring.png")


def save_oil():
    im = new((32, 16), opaque=True); d = ImageDraw.Draw(im)
    d.line((0, 0, 31, 0), fill=P["oil"]); d.line((0, 15, 31, 15), fill=P["oil"])
    # Connected, smooth wavy sheen bands rather than dotted dashes.
    d.line((0, 5, 4, 4, 8, 5, 12, 7, 16, 7, 20, 5, 24, 4, 28, 5, 31, 5), fill=P["oil"], width=2)
    d.line((0, 11, 4, 12, 8, 11, 12, 9, 17, 9, 21, 11, 26, 12, 31, 11), fill=P["blue"], width=2)
    d.ellipse((9, 2, 12, 5), outline=P["blue"])
    d.ellipse((25, 7, 28, 10), outline=P["oil"])
    d.point((11, 2), fill=P["white"])
    # Seal boundary pixels so direct side-by-side repetition has no seam.
    px = im.load()
    for y in range(im.height):
        px[31, y] = px[0, y]
    im.save(OUT / "oil.png")


def save_preview():
    # Each row is Atari silhouette (left) versus remastered sprite (right), both 4x.
    scale = 4
    rows = [("croc0.png", "ref_crocs.png"), ("croc1.png", "ref_crocs.png"),
            ("scorpion0.png", "ref_skull.png"), ("scorpion1.png", "ref_skull.png"),
            ("moneybag.png", "ref_gold.png"), ("log0.png", None), ("log1.png", None),
            ("log2.png", None), ("log3.png", None), ("oil.png", None)]
    canvas = Image.new("RGBA", (720, len(rows) * 76), (36, 36, 36, 255))
    d = ImageDraw.Draw(canvas)
    for row, (name, ref_name) in enumerate(rows):
        y = row * 76 + 6
        if ref_name:
            ref = Image.open(OUT.parent.parent / "out" / ref_name).convert("RGBA")
            ref.thumbnail((520, 64), Image.Resampling.NEAREST)
            canvas.alpha_composite(ref, (4, y + (64-ref.height)//2))
        d.line((540, y, 540, y + 63), fill=P["grey"])
        src = Image.open(OUT / name).convert("RGBA")
        src = src.resize((src.width * scale, src.height * scale), Image.Resampling.NEAREST)
        canvas.alpha_composite(src, (560, y))
    # The preview itself also obeys the pack palette, including its reference crops.
    palette = [color[:3] for color in P.values()]
    rgb = canvas.convert("RGB")
    quantized = Image.new("RGBA", rgb.size, P["black"])
    src_px, dst_px = rgb.load(), quantized.load()
    for y in range(rgb.height):
        for x in range(rgb.width):
            r, g, b = src_px[x, y]
            nearest = min(palette, key=lambda c: (r-c[0])**2 + (g-c[1])**2 + (b-c[2])**2)
            dst_px[x, y] = (*nearest, 255)
    quantized.save(OUT / "preview.png")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for frame in range(4): save_log(frame)
    for frame in range(2):
        save_cobra(frame); save_croc(frame); save_scorpion(frame)
    save_moneybag()
    save_bars("silverbar.png", "silver", "white")
    save_bars("goldbar.png", "gold", "yellow")
    save_ring(); save_oil(); save_preview()
    print("Generated 15 sprites, oil texture, and preview.png")


if __name__ == "__main__":
    main()
