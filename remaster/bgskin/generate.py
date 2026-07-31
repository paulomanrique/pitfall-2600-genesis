"""Generate the original 16-bit background texture set.

All drawing is deterministic, uses only the fixed Mega Drive-style palette,
and is constructed from Pillow primitives (no source-image sampling).
"""
from pathlib import Path
import math
import random

from PIL import Image, ImageDraw


OUT = Path(__file__).resolve().parent
P = {
    "black": (0, 0, 0),
    "deep_green": (0, 36, 0),
    "forest": (36, 73, 36),
    "mist": (73, 109, 73),
    "leaf": (73, 146, 73),
    "lime": (109, 146, 0),
    "umber": (73, 36, 0),
    "brown": (109, 73, 0),
    "ochre": (146, 109, 0),
    "sand": (146, 146, 36),
    "gold": (182, 182, 36),
    "navy": (36, 73, 109),
    "water": (36, 109, 146),
    "gray": (109, 109, 109),
    "white": (255, 255, 255),
}
PALETTE = tuple(P.values())


def rng(seed):
    return random.Random(seed)


def save(img, name):
    img.save(OUT / name, optimize=False)


def seal_x(img):
    """Make the horizontal wrap explicit: right edge equals left edge."""
    px = img.load()
    for y in range(img.height):
        px[img.width - 1, y] = px[0, y]


def seal_y(img):
    """Make the vertical wrap explicit: bottom edge equals top edge."""
    px = img.load()
    for x in range(img.width):
        px[x, img.height - 1] = px[x, 0]


def flecks(draw, r, w, h, colors, count, y0=0):
    for _ in range(count):
        x, y = r.randrange(w), r.randrange(y0, h)
        c = r.choice(colors)
        if r.random() < 0.76:
            draw.point((x, y), fill=c)
        else:
            draw.line((x, y, min(w - 1, x + r.randrange(1, 3)), y), fill=c)


def make_forest():
    w, h = 320, 72
    im = Image.new("RGB", (w, h), P["mist"])
    d, r = ImageDraw.Draw(im), rng(2600)
    # Pixel-banded mist, brightest around the horizon and center.
    d.rectangle((0, 0, w - 1, 11), fill=P["forest"])
    d.rectangle((0, 12, w - 1, 43), fill=P["mist"])
    d.rectangle((0, 44, w - 1, h - 1), fill=P["forest"])
    # Farthest trunks and fine hanging verticals.
    for x in range(2, w, 7):
        width = r.choice((1, 1, 2))
        top = r.randrange(0, 18)
        d.rectangle((x, top, x + width, 62), fill=P["forest"])
        if r.random() < 0.4:
            d.line((x + width + 2, top + 7, x + width + 2, r.randrange(27, 58)),
                   fill=P["leaf"])
    # Mid-layer forked silhouettes.
    for x in range(-4, w, 23):
        x += r.randrange(-4, 5)
        bw = r.choice((3, 4, 5))
        top = r.randrange(7, 29)
        d.rectangle((x, top, x + bw, 67), fill=P["forest"])
        d.line((x + 1, top + 18, x - r.randrange(5, 12), top + r.randrange(5, 15)),
               fill=P["forest"], width=2)
        d.line((x + bw - 1, top + 12, x + bw + r.randrange(7, 14), top + r.randrange(1, 9)),
               fill=P["forest"], width=2)
    # Near shrubs and dark vignette at both sides.
    for x in range(w):
        shrub = 60 - int(4 * math.sin(x * math.pi / 17) ** 2)
        c = P["deep_green"] if x < 35 or x >= w - 35 else P["forest"]
        d.rectangle((x, shrub, x, h - 1), fill=c)
        if r.random() < 0.28:
            d.point((x, max(45, shrub - r.randrange(1, 8))), fill=P["deep_green"])
    for band, col in ((16, P["deep_green"]), (34, P["forest"])):
        for x in list(range(band)) + list(range(w - band, w)):
            if (x * 5 + band) % 11 < 3:
                d.line((x, 0, x, h - 1), fill=col)
    save(im, "bg_forest.png")


def make_canopy():
    im = Image.new("RGB", (32, 32), P["forest"])
    d = ImageDraw.Draw(im)

    def wrapped_polygon(points, color):
        for ox in (-32, 0, 32):
            for oy in (-32, 0, 32):
                d.polygon([(x + ox, y + oy) for x, y in points], fill=color)

    # Interlocking leaf patches have stepped, unequal outlines instead of
    # repeated circular lobes. Wrapping copies make edge clusters continuous.
    leaf_patches = [
        [(-5, 2), (2, -2), (8, 0), (10, 5), (6, 9), (0, 8)],
        [(8, 3), (13, 0), (19, 2), (21, 7), (17, 11), (11, 9)],
        [(21, -2), (29, 0), (35, 5), (31, 10), (24, 8)],
        [(-3, 13), (3, 9), (9, 12), (11, 18), (6, 22), (0, 20)],
        [(10, 14), (15, 9), (22, 11), (24, 17), (20, 22), (13, 21)],
        [(23, 13), (29, 9), (36, 14), (34, 21), (28, 23), (22, 19)],
        [(-4, 27), (2, 21), (9, 23), (12, 29), (7, 35), (0, 34)],
        [(11, 26), (17, 20), (24, 24), (23, 31), (18, 35), (12, 32)],
        [(24, 26), (30, 21), (36, 26), (34, 34), (27, 35)],
    ]
    for points in leaf_patches:
        wrapped_polygon(points, P["leaf"])
    # Jagged recesses split the mass into depth planes.
    for points in [[(5, 7), (9, 6), (11, 9), (8, 12), (4, 10)],
                   [(19, 7), (24, 8), (23, 12), (19, 13), (17, 10)],
                   [(3, 20), (8, 19), (10, 23), (7, 26), (2, 24)],
                   [(18, 20), (22, 19), (26, 22), (23, 26), (18, 25)],
                   [(29, 29), (34, 27), (35, 33), (31, 35)]]:
        wrapped_polygon(points, P["deep_green"])
    # Bright pixels hug only exposed upper faces; paired pixels imply leaves.
    for x, y in [(1, 0), (2, 1), (10, 3), (11, 3), (15, 1), (24, 0),
                 (29, 1), (1, 12), (2, 12), (13, 12), (14, 11), (27, 11),
                 (0, 25), (12, 25), (13, 24), (28, 24), (29, 24)]:
        d.point((x, y), fill=P["lime"])
    seal_x(im)
    seal_y(im)
    save(im, "canopy_fill.png")


def make_mist():
    w, h = 320, 24
    im = Image.new("RGB", (w, h), P["mist"])
    d, r = ImageDraw.Draw(im), rng(32024)
    # A quiet opaque mist band with distant, low-contrast forest structure.
    d.rectangle((0, 0, w - 1, 2), fill=P["leaf"])
    for x in range(3, w, 11):
        width = r.choice((1, 1, 2))
        top = r.randrange(0, 8)
        d.rectangle((x, top, x + width, h - 1), fill=P["forest"])
        if r.random() < 0.55:
            side = r.choice((-1, 1))
            d.line((x + width // 2, top + 7,
                    x + side * r.randrange(3, 8), top + r.randrange(2, 7)),
                   fill=P["forest"])
    # Wisps break up the silhouettes while preserving a pale read.
    for x0, x1, y in [(0, 42, 9), (30, 91, 14), (78, 141, 7),
                      (128, 194, 17), (181, 247, 11), (231, 319, 16)]:
        d.line((x0, y, x1, y), fill=P["leaf"])
    seal_x(im)
    save(im, "bg_mist.png")


def make_mountains():
    """Quiet blue-green distance with two wrapped ridges and basal haze."""
    w, h = 256, 48
    im = Image.new("RGB", (w, h), P["gray"])
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, w - 1, 18), fill=P["mist"])

    def ridge(points, color):
        d.polygon(points + [(w - 1, h - 1), (0, h - 1)], fill=color)

    back = [(0, 31), (18, 24), (36, 29), (57, 19), (76, 27),
            (99, 22), (122, 30), (147, 17), (171, 26), (196, 21),
            (222, 29), (242, 23), (255, 31)]
    front = [(0, 38), (21, 31), (43, 36), (68, 27), (92, 37),
             (116, 30), (139, 39), (165, 28), (190, 36), (214, 29),
             (237, 37), (255, 38)]
    ridge(back, P["navy"])
    # Sparse haze-colored cuts soften the far ridge.
    for x0, x1, y in [(23, 48, 29), (83, 111, 27), (175, 203, 28)]:
        d.line((x0, y, x1, y), fill=P["mist"])
    ridge(front, P["forest"])
    d.rectangle((0, 42, w - 1, 44), fill=P["mist"])
    d.rectangle((0, 45, w - 1, 47), fill=P["forest"])
    seal_x(im)
    save(im, "bg_mountains.png")


def make_treeline():
    """A crisp mid-distance jungle silhouette, explicitly wrap-safe."""
    w, h = 256, 24
    im = Image.new("RGB", (w, h), P["forest"])
    d, r = ImageDraw.Draw(im), rng(25624)
    d.rectangle((0, 11, w - 1, h - 1), fill=P["deep_green"])
    # Thin trunks show through the lower silhouette.
    for x in (9, 27, 54, 78, 105, 133, 158, 188, 218, 242):
        d.rectangle((x, 7 + x % 4, x + (x % 2), 23), fill=P["forest"])
    # Uneven crowns overlap to avoid a picket-fence rhythm.
    crowns = [(-8, 2, 13, 15), (7, 0, 27, 13), (22, 4, 43, 16),
              (38, 1, 64, 14), (58, 5, 76, 17), (70, 0, 96, 14),
              (91, 3, 113, 16), (108, 1, 137, 14), (132, 5, 151, 17),
              (145, 0, 174, 14), (169, 3, 190, 16), (184, 1, 212, 14),
              (207, 5, 227, 17), (220, 0, 247, 14), (241, 2, 264, 15)]
    for box in crowns:
        d.ellipse(box, fill=P["deep_green"])
    for _ in range(28):
        x = r.randrange(w)
        y = r.randrange(2, 12)
        if im.getpixel((x, y)) == P["deep_green"]:
            d.point((x, y), fill=P["leaf"] if r.random() < .35 else P["forest"])
    seal_x(im)
    save(im, "bg_treeline.png")


def make_trunk():
    im = Image.new("RGB", (8, 48), P["brown"])
    d = ImageDraw.Draw(im)
    d.line((0, 0, 0, 47), fill=P["black"])
    d.line((1, 0, 1, 47), fill=P["umber"])
    d.line((6, 0, 6, 47), fill=P["ochre"])
    d.line((7, 0, 7, 47), fill=P["umber"])
    # Broken vertical grain and a readable central knot.
    for x, y0, y1, c in [(2, 2, 12, "ochre"), (4, 0, 8, "umber"),
                          (3, 15, 26, "sand"), (5, 20, 34, "umber"),
                          (2, 31, 44, "ochre"), (4, 38, 47, "sand")]:
        d.line((x, y0, x, y1), fill=P[c])
    d.rectangle((2, 25, 5, 29), fill=P["umber"])
    d.rectangle((3, 26, 4, 28), fill=P["black"])
    d.point((5, 25), fill=P["sand"])
    # A slim vine crosses diagonally and wraps at both sides.
    for y in range(7, 16):
        x = (y - 7) % 8
        d.point((x, y), fill=P["deep_green"])
        if x < 7:
            d.point((x + 1, y), fill=P["forest"])
    seal_y(im)
    save(im, "trunk.png")


def make_dirt_top():
    im = Image.new("RGB", (32, 16), P["brown"])
    d, r = ImageDraw.Draw(im), rng(32016)
    d.line((0, 0, 31, 0), fill=P["gold"])
    d.line((0, 1, 31, 1), fill=P["sand"])
    d.rectangle((0, 2, 31, 4), fill=P["ochre"])
    flecks(d, r, 32, 16, [P["umber"], P["ochre"], P["sand"], P["black"]], 47, 3)
    for x in (5, 18, 25):
        d.point((x, 8 + x % 4), fill=P["gray"])
        d.point((x + 1, 8 + x % 4), fill=P["sand"])
    seal_x(im)
    save(im, "dirt_top.png")


def make_dirt_strata():
    im = Image.new("RGB", (32, 16), P["umber"])
    d, r = ImageDraw.Draw(im), rng(1616)
    d.rectangle((0, 0, 31, 2), fill=P["brown"])
    flecks(d, r, 32, 16, [P["black"], P["brown"], P["ochre"], P["gray"]], 38)
    d.line((4, 0, 7, 6, 10, 8), fill=P["brown"])
    d.line((22, 2, 20, 7, 17, 12), fill=P["black"])
    d.rectangle((26, 10, 29, 12), fill=P["gray"])
    d.line((27, 9, 29, 9), fill=P["sand"])
    seal_x(im)
    save(im, "dirt_strata.png")


def make_water():
    im = Image.new("RGB", (32, 16), P["navy"])
    d = ImageDraw.Draw(im)
    # Broken, offset bands give the tiny tile a layered pond surface rather
    # than a single flat fill. The navy gaps read as depth between ripples.
    d.rectangle((0, 2, 31, 13), fill=P["water"])
    for x0, x1, y in [
        (1, 7, 2), (12, 20, 2), (25, 31, 2),
        (0, 3, 5), (8, 15, 5), (21, 28, 5),
        (3, 10, 8), (15, 24, 8), (29, 31, 8),
        (0, 5, 11), (10, 18, 11), (23, 30, 11),
        (4, 12, 13), (18, 26, 13),
    ]:
        d.line((x0, y, x1, y), fill=P["navy"])

    # Short pale reflections sit on different bands; isolated white pixels
    # create sparkle without repeating the old dashed-line motif.
    for x0, x1, y in [(4, 8, 3), (17, 21, 6), (26, 29, 10), (8, 11, 12)]:
        d.line((x0, y, x1, y), fill=P["gray"])
    for x, y in [(9, 3), (16, 6), (30, 9), (7, 12)]:
        d.point((x, y), fill=P["white"])
    d.point((15, 5), fill=P["white"])
    d.point((15, 7), fill=P["white"])
    d.point((14, 6), fill=P["white"])

    # Dark contact rows visually tuck the water into the earthen pit edge.
    d.line((0, 14, 31, 14), fill=P["navy"])
    d.line((0, 15, 31, 15), fill=P["navy"])
    seal_x(im)
    save(im, "water.png")


def make_ceiling():
    im = Image.new("RGB", (32, 16), P["black"])
    d, r = ImageDraw.Draw(im), rng(770)
    d.rectangle((0, 0, 31, 2), fill=P["ochre"])
    d.rectangle((0, 3, 31, 5), fill=P["brown"])
    d.rectangle((0, 6, 31, 8), fill=P["umber"])
    flecks(d, r, 32, 9, [P["sand"], P["black"], P["brown"]], 22)
    for x in (3, 11, 23, 29):
        d.line((x, 7, x, 8 + (x % 3)), fill=P["umber"])
    seal_x(im)
    save(im, "ceiling.png")


def make_cave():
    im = Image.new("RGB", (32, 32), P["black"])
    d, r = ImageDraw.Draw(im), rng(1)
    for _ in range(18):
        x, y = r.randrange(1, 31), r.randrange(1, 31)
        d.point((x, y), fill=r.choice((P["umber"], P["deep_green"], P["forest"])))
    seal_x(im)
    seal_y(im)
    save(im, "cave_fill.png")


def make_floor():
    im = Image.new("RGB", (32, 8), P["umber"])
    d = ImageDraw.Draw(im)
    d.line((0, 0, 31, 0), fill=P["sand"])
    blocks = [(0, 8), (9, 17), (18, 25), (26, 31)]
    for i, (a, b) in enumerate(blocks):
        d.polygon(((a, 2), (b, 1), (min(31, b + 1), 5), (a + 2, 7), (a, 5)),
                  fill=P["brown"] if i % 2 else P["ochre"])
        d.line((a + 1, 2, b - 1, 2), fill=P["sand"])
        d.point(((a + b) // 2, 5), fill=P["umber"])
    seal_x(im)
    save(im, "cave_floor.png")


def make_ladder():
    im = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    # Rails run through the vertical boundary; row 0 and row 15 match.
    for x in (3, 4, 11, 12):
        d.line((x, 0, x, 15), fill=P["brown"] + (255,))
    d.line((4, 0, 4, 15), fill=P["sand"] + (255,))
    d.line((12, 0, 12, 15), fill=P["umber"] + (255,))
    for y in (4, 11):
        d.rectangle((3, y, 12, y + 1), fill=P["ochre"] + (255,))
        d.line((4, y, 11, y), fill=P["sand"] + (255,))
    seal_y(im)
    save(im, "ladder.png")


def tile(draw_on, texture, box):
    x0, y0, x1, y1 = box
    for y in range(y0, y1, texture.height):
        for x in range(x0, x1, texture.width):
            draw_on.paste(texture, (x, y))


def make_preview():
    names = [
        "bg_mountains.png", "bg_treeline.png", "bg_forest.png", "bg_mist.png",
        "canopy_fill.png", "trunk.png", "dirt_top.png",
        "dirt_strata.png", "water.png", "ceiling.png", "cave_fill.png",
        "cave_floor.png", "ladder.png",
    ]
    thumbs = []
    for name in names:
        src = Image.open(OUT / name).convert("RGBA")
        # Show small textures repeated, so seams are visible.
        panel = Image.new("RGBA", (320, 96), P["black"] + (255,))
        if name in ("bg_mountains.png", "bg_treeline.png", "bg_forest.png", "bg_mist.png"):
            panel.paste(src, (0, 12))
        else:
            tile(panel, src, (0, 0, 320, 96))
        thumbs.append(panel.resize((960, 288), Image.Resampling.NEAREST))
    # Cohesion strip: forest, canopy, surface/water, ceiling, cave and floor.
    strip = Image.new("RGBA", (320, 176), P["black"] + (255,))
    strip.paste(Image.open(OUT / "bg_forest.png").convert("RGBA"), (0, 0))
    strip.paste(Image.open(OUT / "bg_mist.png").convert("RGBA"), (0, 36))
    tile(strip, Image.open(OUT / "canopy_fill.png").convert("RGBA"), (0, 0, 320, 18))
    for x in (34, 102, 174, 250):
        trunk = Image.open(OUT / "trunk.png").convert("RGBA")
        tile(strip, trunk, (x, 10, x + 8, 72))
    tile(strip, Image.open(OUT / "dirt_top.png").convert("RGBA"), (0, 72, 320, 88))
    tile(strip, Image.open(OUT / "water.png").convert("RGBA"), (112, 72, 240, 88))
    tile(strip, Image.open(OUT / "dirt_strata.png").convert("RGBA"), (0, 88, 320, 104))
    tile(strip, Image.open(OUT / "ceiling.png").convert("RGBA"), (0, 104, 320, 120))
    tile(strip, Image.open(OUT / "cave_fill.png").convert("RGBA"), (0, 120, 320, 168))
    tile(strip, Image.open(OUT / "cave_floor.png").convert("RGBA"), (0, 168, 320, 176))
    ladder = Image.open(OUT / "ladder.png").convert("RGBA")
    tile(strip, ladder, (64, 88, 80, 168))
    strip = strip.resize((960, 528), Image.Resampling.NEAREST)
    canvas = Image.new("RGB", (960, len(thumbs) * 288 + 528), P["black"])
    for i, thumb in enumerate(thumbs):
        canvas.paste(thumb.convert("RGB"), (0, i * 288))
    canvas.paste(strip.convert("RGB"), (0, len(thumbs) * 288))
    save(canvas, "preview.png")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    make_forest()
    make_mist()
    make_mountains()
    make_treeline()
    make_canopy()
    make_trunk()
    make_dirt_top()
    make_dirt_strata()
    make_water()
    make_ceiling()
    make_cave()
    make_floor()
    make_ladder()
    make_preview()
    print("Generated 13 textures and preview.png")


if __name__ == "__main__":
    main()
