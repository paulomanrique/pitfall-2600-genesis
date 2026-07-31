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


def save_croc(frame):
    im = new((32, 16)); d = ImageDraw.Draw(im)
    # Low tapered tail/body: the jaws, not the torso, own the silhouette.
    d.polygon(((0, 13), (4, 11), (8, 9), (12, 8), (15, 7), (18, 8),
               (21, 7), (24, 9), (25, 13), (21, 15), (4, 15)), fill=P["black"])
    d.polygon(((2, 13), (7, 11), (11, 10), (14, 9), (17, 9), (19, 8),
               (22, 9), (24, 11), (23, 13), (5, 14)), fill=P["green_dark"])
    d.polygon(((6, 12), (11, 10), (17, 10), (21, 9), (23, 11),
               (21, 13), (8, 13)), fill=P["green"])
    for x, y in ((10, 9), (14, 8), (18, 8), (21, 9)):
        d.point((x, y), fill=P["lime"])
    d.line((8, 13, 21, 13), fill=P["lime"])
    # Brow and hinge lead into a head that occupies the final 13 pixels.
    d.polygon(((19, 8), (21, 6), (25, 6), (26, 9), (23, 11)), fill=P["black"])
    d.polygon(((20, 8), (22, 7), (24, 7), (25, 9), (23, 10)), fill=P["green"])
    d.point((23, 7), fill=P["yellow"]); d.point((24, 7), fill=P["black"])
    if frame == 0:
        # Long, flat upper and lower jaws form the original's wide open V.
        d.polygon(((23, 9), (25, 4), (31, 3), (31, 7), (26, 9)), fill=P["black"])
        d.polygon(((24, 8), (26, 5), (30, 4), (30, 6), (26, 8)), fill=P["green"])
        d.line((26, 5, 30, 5), fill=P["lime"]); d.point((30, 4), fill=P["black"])
        d.polygon(((23, 10), (31, 8), (31, 11), (25, 13)), fill=P["red"])
        d.polygon(((23, 12), (27, 13), (31, 13), (31, 15), (22, 15)), fill=P["black"])
        d.polygon(((24, 13), (30, 14), (30, 14), (23, 14)), fill=P["green_dark"])
        for xy in ((25, 8), (27, 7), (29, 7), (25, 11), (27, 11), (29, 10)):
            d.point(xy, fill=P["white"])
    else:
        d.polygon(((22, 9), (26, 7), (31, 8), (31, 13), (23, 13)), fill=P["black"])
        d.polygon(((23, 10), (27, 8), (30, 9), (30, 12), (23, 12)), fill=P["green"])
        d.line((24, 11, 31, 11), fill=P["black"])
        d.point((26, 10), fill=P["white"]); d.point((29, 10), fill=P["white"])
        d.point((30, 8), fill=P["black"])
    # Bottom row is explicitly the waterline.
    d.line((0, 15, 7, 15), fill=P["blue"]); d.line((9, 15, 31, 15), fill=P["blue"])
    d.point((8, 15), fill=P["white"])
    im.save(OUT / f"croc{frame}.png")


def save_scorpion(frame):
    im = new((16, 16)); d = ImageDraw.Draw(im)
    pale, hi, shade = P["silver"], P["white"], P["grey"]
    # Alternating spindly legs beneath a low, segmented side-view body.
    legs = [[(5, 11, 2, 14), (7, 12, 5, 15), (9, 12, 11, 15)],
            [(5, 12, 3, 15), (7, 11, 5, 14), (9, 12, 12, 14)]][frame]
    for seg in legs:
        d.line(seg, fill=pale); d.point((seg[2], seg[3]), fill=hi)
    d.polygon(((3, 9), (5, 8), (10, 8), (12, 10), (10, 12), (5, 12)), fill=P["black"])
    d.line((4, 10, 6, 9, 8, 10, 10, 9, 11, 10), fill=pale, width=2)
    d.point((6, 10), fill=hi); d.point((9, 10), fill=shade)
    # Forward arm and two-pronged pincer face right.
    d.line((10, 9, 13, 8), fill=pale, width=2)
    d.line((13, 8, 15, 7), fill=hi); d.line((13, 8, 15, 10), fill=pale)
    # Heavy pearl-like tail curls up and over the back to a leftward stinger.
    tail = ([(9, 8), (11, 6), (11, 4), (9, 2), (6, 2), (4, 4)] if frame == 0 else
            [(9, 8), (12, 6), (12, 4), (10, 2), (7, 1), (5, 3)])
    d.line(tail, fill=P["black"], width=3); d.line(tail, fill=pale, width=1)
    for x, y in tail[1:-1]: d.point((x, y), fill=hi)
    sx, sy = tail[-1]
    d.polygon(((sx, sy), (sx - 3, sy), (sx - 1, sy + 2)), fill=hi)
    d.line((2, 15, 12, 15), fill=shade)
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
    # Each row is Atari silhouette (left) versus remastered sprite (right), both 4x.
    scale = 4
    names = ["cobra0.png", "cobra1.png", "croc0.png", "croc1.png",
             "scorpion0.png", "scorpion1.png", "ring.png"]
    crops = [(10, 16, 58, 100), (68, 16, 116, 100),
             (242, 22, 290, 76), (300, 40, 348, 76),
             (126, 40, 174, 106), (184, 46, 232, 106),
             (364, 28, 394, 94)]
    original_path = OUT.parent.parent / "out" / "original_shapes.png"
    original = Image.open(original_path).convert("RGBA")
    canvas = Image.new("RGBA", (288, 560), (40, 40, 60, 255))
    d = ImageDraw.Draw(canvas)
    for row, (name, box) in enumerate(zip(names, crops)):
        y = row * 80 + 8
        ref = original.crop(box)
        ref = ref.resize((ref.width * 2 // 3, ref.height * 2 // 3), Image.Resampling.NEAREST)
        canvas.alpha_composite(ref, (8, y + (64 - ref.height) // 2))
        d.line((140, y, 140, y + 63), fill=P["grey"])
        src = Image.open(OUT / name).convert("RGBA")
        src = src.resize((src.width * scale, src.height * scale), Image.Resampling.NEAREST)
        canvas.alpha_composite(src, (152, y))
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
