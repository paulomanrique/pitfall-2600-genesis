"""Generate the props pack v1 sprites and preview with Pillow."""
from pathlib import Path
from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parent
T = (0, 0, 0, 0)

# Palette B: one shared 15-colour Mega Drive 9-bit palette.
P = {
    "ink": (0, 0, 0, 255),
    "deep": (36, 0, 0, 255),
    "brown": (73, 36, 0, 255),
    "wood": (109, 73, 36, 255),
    "wood_hi": (146, 109, 73, 255),
    "brick_dark": (73, 0, 0, 255),
    "brick": (146, 36, 36, 255),
    "brick_hi": (182, 73, 36, 255),
    "mortar": (109, 109, 109, 255),
    "ash": (73, 73, 73, 255),
    "red": (219, 36, 0, 255),
    "orange": (255, 109, 0, 255),
    "gold": (255, 182, 0, 255),
    "yellow": (255, 255, 73, 255),
    "white": (255, 255, 255, 255),
}


def save_font():
    glyphs = {
        "0": ["01110", "11011", "11011", "11011", "11011", "11011", "01110"],
        "1": ["00110", "01110", "00110", "00110", "00110", "00110", "01111"],
        "2": ["01110", "11011", "00011", "00110", "01100", "11000", "11111"],
        "3": ["11110", "00011", "00011", "01110", "00011", "00011", "11110"],
        "4": ["11011", "11011", "11011", "11111", "00011", "00011", "00011"],
        "5": ["11111", "11000", "11000", "11110", "00011", "00011", "11110"],
        "6": ["01111", "11000", "11000", "11110", "11011", "11011", "01110"],
        "7": ["11111", "00011", "00110", "00110", "01100", "01100", "01100"],
        "8": ["01110", "11011", "11011", "01110", "11011", "11011", "01110"],
        "9": ["01110", "11011", "11011", "01111", "00011", "00011", "11110"],
        ":": ["00000", "00110", "00110", "00000", "00110", "00110", "00000"],
        " ": ["00000"] * 7,
    }
    image = Image.new("RGBA", (96, 16), T)
    px = image.load()
    for gi, char in enumerate("0123456789: "):
        mask = set()
        for y, row in enumerate(glyphs[char]):
            for x, bit in enumerate(row):
                if bit == "1":
                    mask.add((gi * 8 + x + 1, y + 4))
        for x, y in mask:
            for oy in (-1, 0, 1):
                for ox in (-1, 0, 1):
                    q = (x + ox, y + oy)
                    if q not in mask and 0 <= q[0] < 96 and 0 <= q[1] < 16:
                        px[q[0], q[1]] = (0, 0, 0, 255)
        for x, y in mask:
            px[x, y] = (255, 255, 255, 255)
        # One warm shine pixel-line follows exposed top faces.
        for x, y in mask:
            if (x, y - 1) not in mask:
                px[x, y] = (182, 182, 36, 255)
        # Stone-grey undersides give the chunky face a carved edge.
        for x, y in mask:
            if (x, y + 1) not in mask and px[x, y] != (182, 182, 36, 255):
                px[x, y] = (109, 109, 109, 255)
    image.save(OUT / "font.png")


def poly(draw, points, color):
    draw.polygon(points, fill=P[color])


def save_fire(frame):
    im = Image.new("RGBA", (16, 24), T)
    d = ImageDraw.Draw(im)
    # Sparks travel upward over the four-frame loop.
    sparks = [
        [(12, 8, "orange"), (4, 5, "gold")],
        [(11, 5, "gold"), (5, 2, "orange")],
        [(10, 2, "yellow"), (3, 7, "red")],
        [(13, 6, "red"), (5, 9, "gold")],
    ][frame]
    for x, y, c in sparks:
        d.point((x, y), fill=P[c])
        if c == "yellow":
            d.point((x + 1, y), fill=P["gold"])

    silhouettes = [
        [(4, 19), (3, 15), (5, 12), (5, 8), (8, 11), (10, 5), (12, 12), (13, 16), (11, 20)],
        [(4, 19), (3, 15), (6, 11), (7, 5), (9, 9), (12, 8), (11, 14), (13, 17), (11, 20)],
        [(4, 19), (3, 16), (5, 13), (4, 9), (7, 11), (9, 4), (11, 10), (12, 15), (11, 20)],
        [(4, 19), (3, 16), (5, 12), (7, 8), (8, 3), (10, 10), (13, 12), (12, 17), (11, 20)],
    ]
    poly(d, silhouettes[frame], "red")
    inner = [
        [(6, 19), (5, 15), (7, 12), (8, 8), (10, 13), (11, 17), (10, 20)],
        [(5, 19), (5, 15), (7, 12), (8, 8), (9, 13), (11, 15), (10, 20)],
        [(5, 19), (5, 16), (7, 13), (8, 8), (10, 13), (11, 16), (10, 20)],
        [(5, 19), (5, 15), (7, 12), (8, 7), (9, 13), (11, 15), (10, 20)],
    ]
    poly(d, inner[frame], "orange")
    poly(d, [(7, 19), (6, 16), (8, 13), (9, 16), (10, 19)], "yellow")
    d.point((8, 16), fill=P["white"])
    # Crossed logs and glowing cut ends. Base touches the bottom row.
    d.line((2, 22, 13, 20), fill=P["ink"], width=3)
    d.line((3, 20, 13, 23), fill=P["ink"], width=3)
    d.line((3, 21, 12, 19), fill=P["wood"], width=2)
    d.line((4, 19, 12, 22), fill=P["brown"], width=2)
    d.point((2, 22), fill=P["wood_hi"])
    d.point((13, 23), fill=P["wood_hi"])
    d.line((4, 23, 12, 23), fill=P["deep"], width=1)
    im.save(OUT / f"fire{frame}.png")


def save_wall():
    im = Image.new("RGBA", (16, 32), P["mortar"])
    d = ImageDraw.Draw(im)
    # Row edges match so the segment repeats seamlessly on Y.
    d.line((0, 0, 15, 0), fill=P["deep"])
    d.line((0, 31, 15, 31), fill=P["deep"])
    courses = [(1, 6), (8, 14), (16, 22), (24, 30)]
    for ci, (top, bottom) in enumerate(courses):
        split = 8 if ci % 2 == 0 else None
        blocks = [(0, 7), (9, 15)] if split else [(0, 15)]
        for left, right in blocks:
            d.rectangle((left, top, right, bottom), fill=P["brick_dark"])
            d.rectangle((left + 1, top, right, bottom - 1), fill=P["brick"])
            d.line((left + 2, top + 1, right - 1, top + 1), fill=P["brick_hi"])
            d.line((left + 1, bottom - 1, right, bottom - 1), fill=P["deep"])
    # Chips, soot and pitted highlights.
    for x, y in [(1, 5), (6, 2), (12, 4), (3, 12), (10, 10), (14, 18), (5, 20), (2, 28), (11, 26)]:
        d.point((x, y), fill=P["deep"])
    for x, y in [(4, 3), (13, 2), (2, 9), (6, 11), (11, 17), (4, 25), (13, 28)]:
        d.point((x, y), fill=P["brick_hi"])
    im.save(OUT / "wall.png")


def save_hat():
    im = Image.new("RGBA", (16, 16), T)
    d = ImageDraw.Draw(im)
    # Fedora crown, pinched top, dark band, and asymmetric adventurer brim.
    poly(d, [(4, 4), (6, 2), (11, 3), (13, 9), (3, 9)], "deep")
    poly(d, [(5, 4), (7, 3), (10, 4), (11, 8), (4, 8)], "wood")
    d.line((6, 4, 10, 4), fill=P["wood_hi"])
    d.line((4, 7, 11, 7), fill=P["ink"], width=2)
    poly(d, [(1, 9), (5, 8), (12, 8), (15, 10), (13, 12), (4, 11)], "deep")
    poly(d, [(2, 9), (12, 9), (14, 10), (12, 11), (4, 10)], "wood")
    d.line((4, 10, 12, 10), fill=P["wood_hi"])
    d.point((11, 7), fill=P["gold"])
    im.save(OUT / "hat.png")


def save_preview():
    scale = 4
    green = (18, 70, 38, 255)
    black = (0, 0, 0, 255)
    canvas = Image.new("RGBA", (384, 512), green)
    d = ImageDraw.Draw(canvas)
    d.rectangle((0, 256, 383, 511), fill=black)

    font = Image.open(OUT / "font.png")
    fires = [Image.open(OUT / f"fire{i}.png").resize((64, 96), Image.Resampling.NEAREST) for i in range(4)]
    wall = Image.open(OUT / "wall.png").resize((64, 128), Image.Resampling.NEAREST)
    hat = Image.open(OUT / "hat.png").resize((64, 64), Image.Resampling.NEAREST)
    for strip_y in (0, 256):
        canvas.alpha_composite(font.resize((384, 64), Image.Resampling.NEAREST), (0, strip_y + 8))
        for i, fire in enumerate(fires):
            canvas.alpha_composite(fire, (8 + i * 68, strip_y + 88))
        canvas.alpha_composite(wall, (312, strip_y + 80))
        canvas.alpha_composite(hat, (224, strip_y + 184))
    canvas.save(OUT / "preview.png")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    save_font()
    for frame in range(4):
        save_fire(frame)
    save_wall()
    save_hat()
    save_preview()


if __name__ == "__main__":
    main()
