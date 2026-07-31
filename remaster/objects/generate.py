"""Generate the original objects pack with deterministic Pillow primitives."""
from pathlib import Path
from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parent
T = (0, 0, 0, 0)
P = {
    "black": (0, 0, 0, 255),
    "oil": (36, 0, 73, 255),
    "blue": (36, 73, 146, 255),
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
    # Circular cut end with readable growth rings.
    d.ellipse((8, 5, 14, 12), fill=P["tan"])
    d.ellipse((9, 6, 13, 11), outline=P["bark_dark"])
    d.point((11, 8), fill=P["bark"])
    marks = [[(4, 6, 7, 5), (3, 9, 7, 9), (5, 12, 8, 11)],
             [(5, 5, 5, 8), (3, 10, 7, 11), (8, 4, 9, 7)]][frame]
    for mark in marks:
        d.line(mark, fill=P["tan"])
    d.line((3, 14, 12, 14), fill=P["black"])
    d.point((5, 15), fill=P["bark_dark"])
    d.point((11, 15), fill=P["bark_dark"])
    im.save(OUT / f"log{frame}.png")


def save_cobra(frame):
    im = new((16, 16)); d = ImageDraw.Draw(im)
    d.ellipse((2, 11, 13, 15), fill=P["black"])
    d.ellipse((3, 11, 12, 14), fill=P["green_dark"])
    d.arc((4, 10, 13, 15), 180, 350, fill=P["lime"], width=1)
    hood = ((4, 3), (7, 1), (11, 3), (12 + frame, 7), (10, 10),
            (7, 9), (3 - frame, 7))
    d.polygon(hood, fill=P["black"])
    d.polygon(((5, 4), (7, 2), (10, 4), (11 + frame, 7), (9, 9),
               (7, 8), (4 - frame, 7)), fill=P["green"])
    d.rectangle((7, 7, 9, 12), fill=P["green_dark"])
    d.line((8, 7, 8, 11), fill=P["lime"])
    d.point((9, 4), fill=P["yellow"])
    d.point((10, 4), fill=P["black"])
    if frame:
        d.line((11, 6, 14, 6), fill=P["red"])
        d.point((14, 5), fill=P["red"])
        d.point((14, 7), fill=P["red"])
    d.line((4, 15, 11, 15), fill=P["green_dark"])
    im.save(OUT / f"cobra{frame}.png")


def save_croc(frame):
    im = new((32, 16)); d = ImageDraw.Draw(im)
    # Long tail, armored back and heavy head, all outlined against the water.
    d.polygon(((0, 12), (3, 10), (6, 8), (9, 7), (12, 7), (14, 6),
               (17, 7), (19, 6), (22, 7), (24, 9), (26, 10),
               (25, 14), (5, 14)), fill=P["black"])
    d.polygon(((2, 12), (6, 9), (10, 8), (14, 8), (17, 8), (20, 8),
               (23, 9), (25, 11), (24, 13), (6, 13)), fill=P["green_dark"])
    d.polygon(((5, 11), (9, 9), (15, 9), (20, 9), (23, 10),
               (22, 12), (7, 12)), fill=P["green"])
    # Two broken rows of scale highlights and shadowed armor bumps.
    for x in (8, 13, 18):
        d.point((x, 7), fill=P["green_dark"])
        d.point((x + 1, 8), fill=P["lime"])
    for x in (7, 11, 16, 20):
        d.point((x, 10), fill=P["lime"])
        d.point((x + 1, 11), fill=P["green_dark"])
    d.line((6, 13, 23, 13), fill=P["lime"])
    d.point((3, 12), fill=P["green"]); d.point((1, 13), fill=P["green_dark"])

    # Raised brow: bright eye with a dark pupil and a tiny brow shadow.
    d.rectangle((22, 7, 24, 9), fill=P["black"])
    d.point((22, 7), fill=P["green_dark"])
    d.point((23, 7), fill=P["lime"])
    d.point((23, 8), fill=P["yellow"])
    d.point((24, 8), fill=P["black"])
    if frame == 0:
        # Upper jaw rises six pixels above the hinge; lower jaw rests at waterline.
        d.polygon(((23, 9), (25, 4), (29, 3), (31, 5), (31, 7),
                   (27, 8)), fill=P["black"])
        d.polygon(((24, 9), (26, 5), (29, 4), (30, 5), (30, 6),
                   (27, 7)), fill=P["green"])
        d.line((27, 5, 30, 5), fill=P["lime"])
        d.point((30, 4), fill=P["green_dark"])  # nostril bump
        d.point((30, 5), fill=P["black"])
        d.polygon(((23, 10), (30, 7), (31, 8), (28, 12), (24, 13)),
                  fill=P["red"])
        d.polygon(((23, 13), (28, 12), (31, 12), (31, 15), (22, 15)),
                  fill=P["black"])
        d.polygon(((24, 13), (29, 13), (31, 14), (30, 14), (23, 14)),
                  fill=P["green_dark"])
        for xy in ((25, 9), (27, 8), (29, 7), (24, 12), (27, 12), (30, 11)):
            d.point(xy, fill=P["white"])
    else:
        d.polygon(((23, 9), (27, 8), (31, 9), (31, 13), (23, 13)),
                  fill=P["black"])
        d.polygon(((24, 10), (27, 9), (30, 10), (30, 12), (24, 12)),
                  fill=P["green"])
        d.line((25, 11, 30, 11), fill=P["black"])
        d.point((27, 11), fill=P["white"]); d.point((29, 11), fill=P["white"])
        d.point((30, 9), fill=P["green_dark"]); d.point((31, 10), fill=P["black"])
    # Sparse ripple pixels anchor the animal on, rather than under, the surface.
    d.line((0, 15, 8, 15), fill=P["blue"])
    d.line((12, 15, 31, 15), fill=P["blue"])
    d.point((9, 15), fill=P["white"]); d.point((11, 15), fill=P["blue"])
    im.save(OUT / f"croc{frame}.png")


def save_scorpion(frame):
    im = new((16, 16)); d = ImageDraw.Draw(im)
    leg_sets = [[((6, 11), (2, 14)), ((8, 11), (5, 15)), ((10, 11), (13, 14))],
                [((6, 11), (3, 15)), ((8, 11), (4, 14)), ((10, 11), (14, 15))]]
    for a, b in leg_sets[frame]:
        d.line((*a, *b), fill=P["silver"])
        d.point(b, fill=P["tan"])
    d.ellipse((5, 8, 11, 13), fill=P["black"])
    d.rectangle((6, 9, 10, 12), fill=P["silver"])
    d.line((9, 9, 12, 7, 12, 4, 10, 2, 7, 2), fill=P["tan"], width=2)
    d.point((6, 2), fill=P["gold"]); d.point((6, 1), fill=P["black"])
    d.line((5, 10, 2, 9, 1, 11), fill=P["silver"])
    d.line((11, 10, 14, 9, 15, 11), fill=P["silver"])
    d.point((3, 15), fill=P["silver"]); d.point((13, 15), fill=P["silver"])
    im.save(OUT / f"scorpion{frame}.png")


def save_moneybag():
    im = new((16, 16)); d = ImageDraw.Draw(im)
    d.polygon(((6, 2), (10, 2), (9, 5), (13, 9), (12, 14),
               (3, 14), (2, 10), (6, 5)), fill=P["black"])
    d.polygon(((6, 5), (10, 5), (12, 9), (11, 13), (4, 13),
               (3, 10)), fill=P["grey"])
    d.line((5, 4, 11, 4), fill=P["gold"])
    # Tiny but unambiguous dollar glyph.
    d.line((8, 7, 8, 12), fill=P["silver"])
    d.line((6, 8, 10, 8, 10, 10, 6, 10, 6, 12, 10, 12), fill=P["silver"])
    for x in (2, 5, 9, 13):
        d.ellipse((x, 13, x + 2, 15), fill=P["gold"], outline=P["bark_dark"])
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
    d.ellipse((4, 7, 12, 15), outline=P["silver"], width=2)
    d.polygon(((8, 1), (12, 4), (9, 8), (5, 4)), fill=P["blue"])
    d.line((6, 3, 10, 3), fill=P["white"])
    d.point((8, 2), fill=P["white"])
    d.line((13, 1, 13, 5), fill=P["yellow"])
    d.line((11, 3, 15, 3), fill=P["yellow"])
    d.point((4, 15), fill=P["silver"]); d.point((11, 15), fill=P["silver"])
    im.save(OUT / "ring.png")


def save_oil():
    im = new((32, 16), opaque=True); d = ImageDraw.Draw(im)
    # Every edge-crossing streak is explicitly continued at the other edge.
    for seg in ((0, 4, 6, 4), (26, 4, 31, 4), (0, 11, 3, 11),
                (25, 11, 31, 11)):
        d.line(seg, fill=P["oil"])
    for seg in ((3, 7, 13, 7), (8, 8, 18, 8), (18, 3, 25, 3),
                (15, 12, 24, 12)):
        d.line(seg, fill=P["blue"])
    d.point((6, 6), fill=P["oil"]); d.point((19, 4), fill=P["white"])
    d.ellipse((10, 2, 12, 4), outline=P["blue"])
    d.point((11, 1), fill=P["oil"])
    d.ellipse((27, 7, 29, 9), outline=P["oil"])
    # Seal boundary pixels so direct side-by-side repetition has no seam.
    px = im.load()
    for y in range(im.height):
        px[31, y] = px[0, y]
    im.save(OUT / "oil.png")


def save_preview():
    scale = 4
    names = ["log0.png", "log1.png", "cobra0.png", "cobra1.png",
             "croc0.png", "croc1.png", "scorpion0.png", "scorpion1.png",
             "moneybag.png", "silverbar.png", "goldbar.png", "ring.png"]
    canvas = Image.new("RGBA", (704, 224), P["bark"])
    d = ImageDraw.Draw(canvas)
    d.rectangle((0, 112, 703, 223), fill=P["black"])
    positions = [(8, 8), (80, 8), (152, 8), (224, 8), (288, 8), (424, 8),
                 (568, 8), (632, 8), (8, 120), (80, 120), (152, 120), (224, 120)]
    # A visible water strip frames both 4x crocodile states.
    d.rectangle((280, 64, 559, 75), fill=P["blue"])
    for name, pos in zip(names, positions):
        src = Image.open(OUT / name)
        src = src.resize((src.width * scale, src.height * scale), Image.Resampling.NEAREST)
        canvas.alpha_composite(src, pos)
    oil = Image.open(OUT / "oil.png").resize((128, 64), Image.Resampling.NEAREST)
    canvas.alpha_composite(oil, (304, 144))
    canvas.alpha_composite(oil, (432, 144))
    canvas.save(OUT / "preview.png")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for frame in range(2):
        save_log(frame); save_cobra(frame); save_croc(frame); save_scorpion(frame)
    save_moneybag()
    save_bars("silverbar.png", "silver", "white")
    save_bars("goldbar.png", "gold", "yellow")
    save_ring(); save_oil(); save_preview()
    print("Generated 13 sprites, oil texture, and preview.png")


if __name__ == "__main__":
    main()
