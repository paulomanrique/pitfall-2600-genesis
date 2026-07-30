from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
SIZE = (24, 32)
SCALE = 8


def rect(d, box, color):
    d.rectangle(box, fill=color)


def poly(d, points, color):
    d.polygon(points, fill=color)


def face(d, p, cartoon=False, swept=False):
    outline = p.get("outline")
    if outline:
        d.rounded_rectangle((7, 1, 16, 10), radius=2 if cartoon else 1, fill=outline)
    skin_box = (8, 3, 15, 9) if outline else (8, 2, 15, 9)
    rect(d, skin_box, p["skin"])
    rect(d, (9, 8, 14, 9), p["skin_shadow"])
    rect(d, (8, 1, 14, 3), p["hair"])
    rect(d, (7, 2, 9, 5), p["hair"])
    rect(d, (10, 1, 13, 1), p["hair_hi"])
    if swept:
        poly(d, [(13, 1), (18, 2), (16, 3), (14, 3)], p["hair"])
        rect(d, (15, 1, 16, 1), p["hair_hi"])
    eye = p.get("eye", p.get("outline", p["hair"]))
    rect(d, (9, 5, 9, 5), eye)
    rect(d, (14, 5, 14, 5), eye)
    rect(d, (11, 6, 12, 6), p["skin_hi"])
    rect(d, (11, 8, 13, 8), p.get("mouth", p["hair"]))
    rect(d, (8, 6, 8, 7), p["skin_hi"])


def torso(d, p, explorer=False, cartoon=False):
    outline = p.get("outline")
    if outline:
        poly(d, [(7, 10), (16, 10), (18, 13), (17, 21), (6, 21), (5, 13)], outline)
        body = [(8, 11), (15, 11), (16, 14), (15, 20), (8, 20), (7, 14)]
    else:
        body = [(7, 10), (16, 10), (17, 14), (16, 20), (7, 20), (6, 14)]
    poly(d, body, p["shirt"])
    poly(d, [(13, 11), (16, 12), (15, 19), (12, 19)], p["shirt_shadow"])
    rect(d, (8, 11, 12, 11), p["shirt_hi"])
    rect(d, (8, 15, 9, 15), p["shirt_hi"])
    rect(d, (9, 19, 14, 19), p["shirt_shadow"])
    if explorer:
        rect(d, (9, 10, 14, 11), p["scarf"])
        for i in range(8):
            rect(d, (8 + i, 11 + i, 8 + i, 11 + i), p["strap"])
        rect(d, (15, 17, 18, 21), p["satchel"])
        rect(d, (16, 18, 17, 18), p["shirt_hi"])
    elif cartoon:
        rect(d, (8, 12, 10, 13), p["shirt_hi"])
        rect(d, (14, 12, 15, 17), p["shirt_hi"])
    rect(d, (7, 20, 16, 21), p["belt"])
    rect(d, (11, 20, 12, 21), p.get("buckle", p["shirt_hi"]))


def stand_arms(d, p, explorer=False):
    outline = p.get("outline")
    if outline:
        rect(d, (4, 12, 7, 21), outline)
        rect(d, (16, 12, 19, 21), outline)
        rect(d, (4, 20, 7, 23), outline)
        rect(d, (16, 20, 19, 23), outline)
    rect(d, (5, 12, 6, 19), p["skin"])
    rect(d, (17, 12, 18, 19), p["skin_shadow"])
    hand = p.get("glove", p["skin"])
    rect(d, (4 if outline else 5, 20, 6, 22), hand)
    rect(d, (17, 20, 19 if outline else 18, 22), hand)
    rect(d, (5, 20, 5, 20), p["skin_hi"] if not explorer else hand)


def run_arms(d, p, explorer=False):
    outline = p.get("outline")
    back = [(7, 12), (5, 12), (2, 16), (3, 18), (8, 15)]
    front = [(16, 12), (18, 13), (21, 18), (20, 20), (15, 16)]
    if outline:
        poly(d, back, outline)
        poly(d, front, outline)
        poly(d, [(3, 15), (1, 17), (2, 20), (5, 18)], outline)
        poly(d, [(20, 17), (22, 19), (21, 22), (19, 20)], outline)
    poly(d, [(7, 13), (5, 13), (3, 16), (4, 17), (8, 14)], p["skin"])
    poly(d, [(16, 13), (18, 14), (20, 18), (19, 19), (15, 15)], p["skin_shadow"])
    hand = p.get("glove", p["skin"])
    rect(d, (2, 17, 4, 19), hand)
    rect(d, (19, 19, 21, 21), hand)
    rect(d, (3, 17, 3, 17), p["skin_hi"] if not explorer else hand)


def stand_legs(d, p):
    outline = p.get("outline")
    if outline:
        poly(d, [(7, 21), (16, 21), (17, 29), (15, 31), (11, 31),
                 (11, 25), (10, 25), (10, 31), (6, 31), (6, 28)], outline)
    poly(d, [(7, 22), (11, 22), (10, 29), (7, 29)], p["pants"])
    poly(d, [(12, 22), (16, 22), (16, 29), (12, 29)], p["pants_shadow"])
    rect(d, (8, 22, 9, 26), p["pants_hi"])
    rect(d, (13, 23, 13, 27), p["pants_hi"])
    rect(d, (6, 29, 10, 31), p["boot"])
    rect(d, (12, 29, 17, 31), p["boot"])
    rect(d, (7, 29, 9, 29), p["boot_hi"])
    rect(d, (13, 29, 15, 29), p["boot_hi"])


def run_legs(d, p):
    outline = p.get("outline")
    if outline:
        poly(d, [(7, 21), (15, 21), (18, 24), (21, 29), (20, 31),
                 (15, 31), (14, 29), (12, 27), (8, 31), (2, 31),
                 (2, 28), (7, 24)], outline)
    poly(d, [(7, 22), (11, 22), (10, 25), (7, 29), (3, 29), (7, 24)], p["pants"])
    poly(d, [(11, 22), (15, 22), (17, 25), (20, 29), (16, 29), (12, 26)], p["pants_shadow"])
    rect(d, (7, 24, 8, 25), p["pants_hi"])
    rect(d, (14, 23, 15, 25), p["pants_hi"])
    rect(d, (2, 29, 8, 31), p["boot"])
    rect(d, (16, 29, 21, 31), p["boot"])
    rect(d, (3, 29, 6, 29), p["boot_hi"])
    rect(d, (17, 29, 19, 29), p["boot_hi"])


def draw_pose(p, running=False, explorer=False, cartoon=False, swept=False):
    im = Image.new("RGBA", SIZE, (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    face(d, p, cartoon=cartoon, swept=swept and running)
    torso(d, p, explorer=explorer, cartoon=cartoon)
    if running:
        run_arms(d, p, explorer=explorer)
        run_legs(d, p)
    else:
        stand_arms(d, p, explorer=explorer)
        stand_legs(d, p)
    return im


VARIANTS = [
    ("variant1-faithful-plus", {
        "hair": "#5A2C18", "hair_hi": "#8A4826", "skin": "#E9877E",
        "skin_hi": "#FFB09A", "skin_shadow": "#B95756", "eye": "#241711",
        "shirt": "#378B42", "shirt_hi": "#63B653", "shirt_shadow": "#205D32",
        "pants": "#30783C", "pants_hi": "#4B9A4A", "pants_shadow": "#1D512F",
        "belt": "#6B3C1E", "boot": "#2E1B18", "boot_hi": "#59352A",
    }, {}),
    ("variant2-sega-hero", {
        "outline": "#17151B", "hair": "#70351B", "hair_hi": "#C16A2D",
        "skin": "#EF927F", "skin_hi": "#FFC0A0", "skin_shadow": "#B95658",
        "eye": "#17151B", "shirt": "#29994E", "shirt_hi": "#7BD162",
        "shirt_shadow": "#176236", "pants": "#247342", "pants_hi": "#45A25B",
        "pants_shadow": "#123F31", "belt": "#784421", "buckle": "#7BD162",
        "boot": "#26212A", "boot_hi": "#514354",
    }, {"swept": True}),
    ("variant3-cartoon", {
        "outline": "#15151A", "hair": "#74361F", "hair_hi": "#B45B2E",
        "skin": "#F99A91", "skin_hi": "#FFC0AA", "skin_shadow": "#D65E64",
        "eye": "#15151A", "mouth": "#B43E56", "shirt": "#35A84B",
        "shirt_hi": "#8ADD5D", "shirt_shadow": "#20713B",
        "pants": "#278443", "pants_hi": "#55B951", "pants_shadow": "#185634",
        "belt": "#15151A", "boot": "#15151A", "boot_hi": "#4B4650",
    }, {"cartoon": True}),
    ("variant4-explorer", {
        "hair": "#49301F", "hair_hi": "#745137", "skin": "#D98272",
        "skin_hi": "#F4AA8A", "skin_shadow": "#AC5752", "eye": "#27241F",
        "mouth": "#49301F", "shirt": "#69753E", "shirt_hi": "#929851",
        "shirt_shadow": "#404D2C", "pants": "#586B40", "pants_hi": "#929851",
        "pants_shadow": "#35482E", "belt": "#342A20", "boot": "#29231E",
        "boot_hi": "#514437", "scarf": "#80512F", "strap": "#342A20",
        "satchel": "#80512F", "glove": "#514437",
    }, {"explorer": True}),
    ("variant5-minimal", {
        "hair": "#54301F", "hair_hi": "#8A4D2B", "skin": "#E8887F",
        "skin_hi": "#FFAD96", "skin_shadow": "#BE5D59", "eye": "#2B2422",
        "shirt": "#278D4C", "shirt_hi": "#55B862", "shirt_shadow": "#176038",
        "pants": "#1A6942", "pants_hi": "#368552", "pants_shadow": "#10482F",
        "belt": "#68412A", "boot": "#2B2422", "boot_hi": "#51413B",
    }, {}),
]


def generate():
    for folder, palette, options in VARIANTS:
        out = ROOT / folder
        out.mkdir(exist_ok=True)
        draw_pose(palette, **options).save(out / "stand.png")
        draw_pose(palette, running=True, **options).save(out / "run.png")


def make_preview():
    label_h, strip_h, gap = 18, 32 * SCALE, 8
    strip_w = 2 * (24 * SCALE) + 3 * gap
    width = 2 * strip_w + 3 * gap
    row_h = label_h + strip_h + gap
    sheet = Image.new("RGB", (width, 5 * row_h + gap), "#D8D4B0")
    d = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()
    for row, (folder, _, _) in enumerate(VARIANTS):
        y = gap + row * row_h
        d.text((gap, y + 3), folder, fill="#171717", font=font)
        for col, bg in enumerate(("#6CB84C", "#000000")):
            x = gap + col * (strip_w + gap)
            sy = y + label_h
            d.rectangle((x, sy, x + strip_w - 1, sy + strip_h - 1), fill=bg)
            for pose_i, pose in enumerate(("stand", "run")):
                sprite = Image.open(ROOT / folder / f"{pose}.png").convert("RGBA")
                large = sprite.resize((24 * SCALE, 32 * SCALE), Image.Resampling.NEAREST)
                sx = x + gap + pose_i * (24 * SCALE + gap)
                sheet.paste(large, (sx, sy), large)
                color = "#FFFFFF" if bg == "#000000" else "#102010"
                d.text((sx + 4, sy + 4), pose, fill=color, font=font)
    sheet.save(ROOT / "preview.png")


if __name__ == "__main__":
    generate()
    make_preview()
