from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
S = 8


def canvas():
    return Image.new("RGBA", (16, 24), (0, 0, 0, 0))


def px(draw, xy, color):
    draw.rectangle(xy, fill=color)


def save_variant(folder, palette, stand_fn, run_fn):
    out = ROOT / folder
    out.mkdir(parents=True, exist_ok=True)
    for name, fn in (("stand", stand_fn), ("run", run_fn)):
        im = canvas()
        fn(ImageDraw.Draw(im), palette)
        im.save(out / f"{name}.png")


def faithful_stand(d, c):
    # Compact 2600-like anatomy, enriched with face and two-tone shading.
    px(d, (5, 1, 10, 2), c["hair"]); px(d, (4, 3, 11, 5), c["skin"])
    px(d, (4, 3, 6, 3), c["hair"]); px(d, (5, 4, 5, 4), c["eye"])
    px(d, (10, 4, 10, 4), c["eye"]); px(d, (7, 5, 9, 5), c["skin2"])
    px(d, (4, 6, 11, 12), c["shirt"]); px(d, (9, 7, 11, 11), c["shirt2"])
    px(d, (3, 7, 4, 14), c["skin"]); px(d, (11, 7, 12, 14), c["skin"])
    px(d, (3, 13, 4, 15), c["skin2"]); px(d, (11, 13, 12, 15), c["skin2"])
    px(d, (5, 12, 10, 13), c["belt"]); px(d, (5, 14, 10, 19), c["pants"])
    px(d, (8, 14, 10, 19), c["pants2"]); px(d, (5, 19, 7, 22), c["pants"])
    px(d, (9, 19, 11, 22), c["pants2"]); px(d, (4, 23, 7, 23), c["boot"])
    px(d, (9, 23, 12, 23), c["boot"])


def faithful_run(d, c):
    px(d, (5, 1, 10, 2), c["hair"]); px(d, (4, 3, 11, 5), c["skin"])
    px(d, (4, 3, 6, 3), c["hair"]); px(d, (5, 4, 5, 4), c["eye"])
    px(d, (10, 4, 10, 4), c["eye"]); px(d, (4, 6, 11, 12), c["shirt"])
    px(d, (9, 7, 11, 11), c["shirt2"]); px(d, (2, 7, 4, 9), c["skin"])
    px(d, (1, 9, 3, 11), c["skin2"]); px(d, (11, 8, 13, 10), c["skin"])
    px(d, (13, 10, 14, 12), c["skin2"]); px(d, (5, 12, 10, 13), c["belt"])
    px(d, (5, 14, 10, 17), c["pants"]); px(d, (8, 14, 10, 17), c["pants2"])
    d.polygon([(6, 17), (8, 17), (5, 22), (3, 22)], fill=c["pants"])
    d.polygon([(9, 17), (11, 18), (13, 22), (11, 22)], fill=c["pants2"])
    px(d, (2, 23, 5, 23), c["boot"]); px(d, (11, 23, 14, 23), c["boot"])


def sega_stand(d, c):
    # Narrow dark contour, athletic torso, highlighted hair and muscles.
    d.polygon([(5, 0), (10, 0), (12, 2), (11, 6), (4, 6), (3, 3)], fill=c["outline"])
    d.polygon([(5, 1), (9, 1), (11, 3), (10, 5), (5, 5), (4, 3)], fill=c["skin"])
    px(d, (4, 1, 9, 2), c["hair"]); px(d, (7, 0, 10, 1), c["hair2"])
    px(d, (5, 3, 5, 3), c["eye"]); px(d, (9, 3, 10, 3), c["eye"])
    px(d, (6, 5, 9, 5), c["skin2"])
    d.polygon([(4, 6), (11, 6), (12, 12), (10, 14), (5, 14), (3, 12)], fill=c["outline"])
    d.polygon([(5, 7), (10, 7), (11, 12), (9, 13), (6, 13), (4, 11)], fill=c["shirt"])
    px(d, (8, 7, 10, 12), c["shirt2"]); px(d, (3, 7, 4, 13), c["skin"])
    px(d, (2, 10, 3, 15), c["skin2"]); px(d, (11, 7, 12, 13), c["skin"])
    px(d, (12, 11, 13, 15), c["skin2"]); px(d, (5, 13, 10, 14), c["belt"])
    d.polygon([(5, 15), (10, 15), (11, 18), (10, 22), (8, 22), (8, 18), (7, 18), (7, 22), (5, 22), (4, 18)], fill=c["pants"])
    px(d, (8, 15, 10, 21), c["pants2"]); px(d, (4, 23, 7, 23), c["boot"])
    px(d, (8, 23, 11, 23), c["boot"])


def sega_run(d, c):
    d.polygon([(5, 1), (9, 0), (13, 2), (11, 6), (4, 6), (3, 3)], fill=c["outline"])
    d.polygon([(5, 2), (10, 2), (11, 4), (10, 5), (5, 5), (4, 3)], fill=c["skin"])
    d.polygon([(4, 1), (9, 1), (11, 2), (14, 1), (12, 3), (6, 2)], fill=c["hair"])
    px(d, (8, 0, 12, 1), c["hair2"]); px(d, (5, 3, 5, 3), c["eye"])
    px(d, (9, 3, 10, 3), c["eye"]); px(d, (4, 6, 11, 13), c["outline"])
    d.polygon([(5, 7), (10, 7), (11, 11), (9, 13), (5, 12), (4, 9)], fill=c["shirt"])
    px(d, (8, 7, 10, 11), c["shirt2"])
    d.polygon([(4, 7), (2, 8), (1, 11), (2, 12), (4, 10)], fill=c["skin"])
    d.polygon([(11, 8), (13, 10), (14, 13), (13, 14), (11, 11)], fill=c["skin2"])
    px(d, (5, 12, 10, 14), c["belt"]); px(d, (5, 15, 10, 17), c["pants"])
    d.polygon([(6, 17), (8, 18), (5, 22), (2, 22), (4, 19)], fill=c["pants"])
    d.polygon([(9, 17), (11, 18), (13, 22), (11, 22), (8, 19)], fill=c["pants2"])
    px(d, (1, 23, 5, 23), c["boot"]); px(d, (11, 23, 14, 23), c["boot"])


def cartoon_stand(d, c):
    # Oversized head, one-pixel eyes, broad outlined mitten-like limbs.
    d.rounded_rectangle((3, 0, 12, 8), radius=2, fill=c["black"])
    d.rectangle((4, 2, 11, 7), fill=c["skin"]); px(d, (4, 1, 10, 2), c["hair"])
    px(d, (3, 2, 5, 4), c["hair"]); px(d, (5, 4, 5, 5), c["black"])
    px(d, (10, 4, 10, 5), c["black"]); px(d, (7, 6, 9, 6), c["pink"])
    d.rounded_rectangle((3, 8, 12, 15), radius=2, fill=c["black"])
    px(d, (4, 9, 11, 14), c["green"]); px(d, (8, 9, 11, 13), c["lime"])
    px(d, (1, 9, 3, 15), c["black"]); px(d, (2, 10, 3, 14), c["skin"])
    px(d, (12, 9, 14, 15), c["black"]); px(d, (12, 10, 13, 14), c["skin"])
    px(d, (4, 15, 11, 16), c["black"]); px(d, (5, 17, 10, 22), c["green2"])
    px(d, (4, 17, 7, 22), c["green"]); px(d, (4, 22, 7, 23), c["black"])
    px(d, (9, 22, 12, 23), c["black"])


def cartoon_run(d, c):
    d.rounded_rectangle((3, 0, 12, 8), radius=2, fill=c["black"])
    d.rectangle((4, 2, 11, 7), fill=c["skin"]); px(d, (4, 1, 10, 2), c["hair"])
    px(d, (3, 2, 5, 4), c["hair"]); px(d, (5, 4, 5, 5), c["black"])
    px(d, (10, 4, 10, 5), c["black"]); px(d, (7, 6, 9, 6), c["pink"])
    d.rounded_rectangle((3, 8, 12, 15), radius=2, fill=c["black"])
    px(d, (4, 9, 11, 14), c["green"]); px(d, (8, 9, 11, 13), c["lime"])
    d.polygon([(4, 9), (2, 9), (0, 12), (1, 14), (4, 12)], fill=c["black"])
    px(d, (1, 11, 3, 12), c["skin"])
    d.polygon([(11, 9), (13, 10), (15, 13), (14, 15), (11, 12)], fill=c["black"])
    px(d, (12, 11, 14, 13), c["skin"]); px(d, (4, 15, 11, 16), c["black"])
    d.polygon([(5, 17), (8, 17), (5, 22), (2, 22), (3, 20)], fill=c["green"])
    d.polygon([(8, 17), (11, 18), (13, 22), (10, 22), (7, 19)], fill=c["green2"])
    px(d, (1, 22, 5, 23), c["black"]); px(d, (10, 22, 14, 23), c["black"])


def explorer_stand(d, c):
    # Muted expedition gear: neck scarf, diagonal satchel strap and pouch.
    px(d, (5, 1, 10, 1), c["hair"]); px(d, (4, 2, 11, 5), c["skin"])
    px(d, (4, 2, 6, 3), c["hair"]); px(d, (10, 2, 11, 3), c["hair"])
    px(d, (5, 4, 5, 4), c["dark"]); px(d, (9, 4, 9, 4), c["dark"])
    px(d, (6, 5, 9, 5), c["stubble"]); px(d, (5, 6, 10, 7), c["scarf"])
    px(d, (4, 7, 11, 14), c["olive"]); px(d, (9, 8, 11, 13), c["olive2"])
    for i in range(7):
        px(d, (5+i, 7+i, 5+i, 8+i), c["strap"])
    px(d, (3, 8, 4, 15), c["skin"]); px(d, (11, 8, 12, 15), c["skin2"])
    px(d, (3, 14, 4, 16), c["glove"]); px(d, (11, 14, 12, 16), c["glove"])
    px(d, (5, 14, 10, 15), c["belt"]); px(d, (10, 12, 12, 16), c["satchel"])
    px(d, (5, 16, 10, 22), c["pants"]); px(d, (8, 16, 10, 22), c["pants2"])
    px(d, (4, 23, 7, 23), c["boot"]); px(d, (8, 23, 11, 23), c["boot"])


def explorer_run(d, c):
    px(d, (5, 1, 10, 1), c["hair"]); px(d, (4, 2, 11, 5), c["skin"])
    px(d, (4, 2, 6, 3), c["hair"]); px(d, (5, 4, 5, 4), c["dark"])
    px(d, (9, 4, 9, 4), c["dark"]); px(d, (6, 5, 9, 5), c["stubble"])
    px(d, (5, 6, 10, 7), c["scarf"]); px(d, (4, 7, 11, 14), c["olive"])
    px(d, (9, 8, 11, 13), c["olive2"])
    for i in range(7):
        px(d, (5+i, 7+i, 5+i, 7+i), c["strap"])
    d.polygon([(4, 8), (2, 9), (1, 12), (2, 13), (4, 11)], fill=c["skin"])
    d.polygon([(11, 8), (13, 10), (14, 13), (13, 14), (11, 11)], fill=c["skin2"])
    px(d, (1, 12, 2, 14), c["glove"]); px(d, (13, 13, 14, 15), c["glove"])
    px(d, (5, 14, 10, 15), c["belt"]); px(d, (10, 12, 12, 16), c["satchel"])
    px(d, (5, 16, 10, 18), c["pants"])
    d.polygon([(6, 18), (8, 18), (5, 22), (2, 22)], fill=c["pants"])
    d.polygon([(9, 18), (11, 19), (13, 22), (10, 22), (8, 20)], fill=c["pants2"])
    px(d, (1, 23, 5, 23), c["boot"]); px(d, (10, 23, 14, 23), c["boot"])


def minimal_stand(d, c):
    # Flat color blocks, no contour color; silhouette comes from clean geometry.
    px(d, (5, 1, 10, 2), c["hair"]); px(d, (4, 3, 11, 6), c["skin"])
    px(d, (4, 3, 6, 4), c["hair"]); px(d, (4, 7, 11, 13), c["shirt"])
    px(d, (3, 8, 4, 15), c["skin"]); px(d, (11, 8, 12, 15), c["skin"])
    px(d, (5, 13, 10, 14), c["belt"]); px(d, (5, 15, 10, 19), c["pants"])
    px(d, (5, 19, 7, 22), c["pants"]); px(d, (9, 19, 11, 22), c["pants"])
    px(d, (4, 23, 7, 23), c["boots"]); px(d, (9, 23, 12, 23), c["boots"])


def minimal_run(d, c):
    px(d, (5, 1, 10, 2), c["hair"]); px(d, (4, 3, 11, 6), c["skin"])
    px(d, (4, 3, 6, 4), c["hair"]); px(d, (4, 7, 11, 13), c["shirt"])
    d.polygon([(4, 8), (2, 9), (1, 12), (2, 13), (5, 10)], fill=c["skin"])
    d.polygon([(11, 8), (13, 10), (14, 13), (13, 14), (10, 10)], fill=c["skin"])
    px(d, (5, 13, 10, 14), c["belt"]); px(d, (5, 15, 10, 17), c["pants"])
    d.polygon([(6, 17), (8, 18), (5, 22), (2, 22)], fill=c["pants"])
    d.polygon([(9, 17), (11, 19), (13, 22), (10, 22), (8, 19)], fill=c["pants"])
    px(d, (1, 23, 5, 23), c["boots"]); px(d, (10, 23, 14, 23), c["boots"])


VARIANTS = [
    ("variant1-faithful-plus", {
        "hair": "#5A2C18", "skin": "#F08A86", "skin2": "#C95F62", "eye": "#241711",
        "shirt": "#3A8D3B", "shirt2": "#226329", "pants": "#347A38", "pants2": "#20562A",
        "belt": "#6B3C1E", "boot": "#321D18"}, faithful_stand, faithful_run),
    ("variant2-sega-hero", {
        "outline": "#17151B", "hair": "#633018", "hair2": "#B5652A", "skin": "#F29A88",
        "skin2": "#C96362", "eye": "#201820", "shirt": "#2E9B50", "shirt2": "#70C75E",
        "pants": "#28733D", "pants2": "#174B34", "belt": "#8A4B25", "boot": "#29202A"},
     sega_stand, sega_run),
    ("variant3-cartoon", {
        "black": "#15151A", "hair": "#76351E", "skin": "#FF9D9D", "pink": "#D94E67",
        "green": "#35A84B", "lime": "#84DD58", "green2": "#24743B"},
     cartoon_stand, cartoon_run),
    ("variant4-explorer", {
        "hair": "#4A2D1C", "skin": "#D98676", "skin2": "#B9635D", "dark": "#27241F",
        "stubble": "#704A3C", "scarf": "#9B5535", "olive": "#68743B", "olive2": "#424D2B",
        "strap": "#5A3825", "satchel": "#80512F", "glove": "#493525", "belt": "#342A20",
        "pants": "#566A3D", "pants2": "#35472E", "boot": "#2C2620"},
     explorer_stand, explorer_run),
    ("variant5-minimal", {
        "hair": "#54301F", "skin": "#ED8C84", "shirt": "#278D4C",
        "pants": "#175F3E", "belt": "#68412A", "boots": "#2B2422"},
     minimal_stand, minimal_run),
]


def make_preview():
    panel_w, panel_h, title_h, gap = 280, 216, 22, 8
    width, row_h = panel_w * 2 + gap * 3, title_h + panel_h
    sheet = Image.new("RGB", (width, row_h * 5 + gap), "#D8D4B0")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()
    for row, (folder, *_rest) in enumerate(VARIANTS):
        y0 = gap + row * row_h
        draw.text((gap, y0), folder, fill="#171717", font=font)
        for col, bg in enumerate(("#6CB84C", "#000000")):
            x0 = gap + col * (panel_w + gap)
            py = y0 + title_h
            draw.rectangle((x0, py, x0 + panel_w - 1, py + panel_h - 1), fill=bg)
            for pose_i, pose in enumerate(("stand", "run")):
                sprite = Image.open(ROOT / folder / f"{pose}.png").convert("RGBA")
                large = sprite.resize((16 * S, 24 * S), Image.Resampling.NEAREST)
                sx = x0 + 8 + pose_i * 136
                sheet.paste(large, (sx, py + 4), large)
                label_color = "#FFFFFF" if bg == "#000000" else "#102010"
                draw.text((sx + 46, py + 198), pose, fill=label_color, font=font)
    sheet.save(ROOT / "preview.png")


def main():
    for args in VARIANTS:
        save_variant(*args)
    make_preview()


if __name__ == "__main__":
    main()
