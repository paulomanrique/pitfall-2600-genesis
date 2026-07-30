from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent
S = 8

# Shared MD 9-bit palette. Values are round(channel * 255 / 7).
T = (0, 0, 0, 0)
INK = (36, 36, 0, 255)
HAIR_D = (73, 36, 0, 255)
HAIR = (109, 73, 0, 255)
BOOT = (146, 109, 36, 255)
SKIN_D = (109, 73, 36, 255)
SKIN = (219, 146, 109, 255)
SKIN_H = (255, 182, 146, 255)
SHIRT_D = (36, 73, 36, 255)
SHIRT = (73, 219, 36, 255)
SHIRT_H = (109, 255, 73, 255)
PANTS_D = (0, 36, 0, 255)
PANTS = (73, 109, 36, 255)
GOLD = (219, 146, 0, 255)
WHITE = (255, 255, 255, 255)

PALETTE = [T, INK, HAIR_D, HAIR, BOOT, SKIN_D, SKIN, SKIN_H,
           SHIRT_D, SHIRT, SHIRT_H, PANTS_D, PANTS, GOLD, WHITE]


def rect(d, xy, color):
    d.rectangle(xy, fill=color)


def line(d, points, color, width=1):
    d.line(points, fill=color, width=width)


def head(d, x, y, facing=True):
    # Hair is the principal silhouette edge; the face remains clean.
    rect(d, (x + 1, y, x + 6, y + 1), HAIR_D)
    rect(d, (x, y + 2, x + 2, y + 5), HAIR)
    rect(d, (x + 2, y + 2, x + 6, y + 6), SKIN)
    rect(d, (x + 3, y + 2, x + 6, y + 3), SKIN_H)
    rect(d, (x + 6, y + 4, x + 7, y + 5), SKIN)
    rect(d, (x + 5, y + 3, x + 5, y + 3), WHITE)
    rect(d, (x + 6, y + 3, x + 6, y + 3), INK)
    rect(d, (x + 4, y + 6, x + 6, y + 6), SKIN_D)


def torso(d, x, y, lean=0):
    # x,y is shoulder/neck. Highlight to the right, shadow beneath/left.
    poly = [(x + 1, y), (x + 6, y + lean), (x + 7, y + 7 + lean),
            (x + 1, y + 7)]
    d.polygon(poly, fill=SHIRT)
    line(d, [(x + 1, y + 1), (x + 1, y + 7)], SHIRT_D)
    rect(d, (x + 5, y + 1 + lean, x + 6, y + 4 + lean), SHIRT_H)
    line(d, [(x + 1, y + 7), (x + 7, y + 7 + lean)], GOLD)


def arm(d, pts):
    # Selective outline under the arm, not a full enclosing contour.
    line(d, [(x, y + 1) for x, y in pts], SKIN_D, 3)
    line(d, pts, SKIN, 2)
    x, y = pts[-1]
    rect(d, (x, y, x + 1, y + 1), SKIN_H)


def leg(d, pts):
    line(d, [(x, y + 1) for x, y in pts], PANTS_D, 4)
    line(d, pts, PANTS, 3)
    x, y = pts[-1]
    line(d, [(x - 1, y), (x + 2, y)], HAIR_D, 2)
    rect(d, (x, y, x + 2, y), BOOT)


def base_pose():
    return Image.new("RGBA", (24, 32), T)


def stand():
    im = base_pose(); d = ImageDraw.Draw(im)
    head(d, 9, 2); torso(d, 8, 9)
    arm(d, [(9, 11), (7, 16), (8, 20)])
    arm(d, [(14, 11), (16, 16), (16, 20)])
    rect(d, (9, 17, 14, 20), PANTS)
    leg(d, [(10, 20), (10, 26), (9, 30)])
    leg(d, [(13, 20), (14, 26), (15, 30)])
    return im


def run(contact, recoil, passing, reach):
    im = base_pose(); d = ImageDraw.Draw(im)
    bob = 1 if recoil else 0
    head(d, 9, 2 + bob); torso(d, 8, 9 + bob, 1 if reach else 0)
    # Opposing arm/leg motion.
    if contact:
        arm(d, [(9, 11+bob), (6, 14+bob), (5, 18+bob)])
        arm(d, [(14, 11+bob), (17, 14+bob), (18, 17+bob)])
        leg(d, [(10, 20), (8, 25), (5, 30)])
        leg(d, [(13, 20), (15, 25), (18, 30)])
    elif recoil:
        arm(d, [(9, 12), (7, 16), (9, 19)])
        arm(d, [(14, 12), (16, 15), (15, 18)])
        leg(d, [(10, 21), (8, 26), (10, 30)])
        leg(d, [(13, 21), (15, 25), (14, 30)])
    elif passing:
        arm(d, [(9, 11), (7, 15), (7, 19)])
        arm(d, [(14, 11), (16, 15), (17, 19)])
        leg(d, [(10, 20), (12, 25), (13, 30)])
        leg(d, [(13, 20), (11, 25), (9, 30)])
    else:
        arm(d, [(9, 11), (6, 13), (5, 16)])
        arm(d, [(14, 11), (17, 14), (18, 19)])
        leg(d, [(10, 20), (7, 24), (5, 30)])
        leg(d, [(13, 20), (16, 24), (19, 30)])
    return im


def air():
    im = base_pose(); d = ImageDraw.Draw(im)
    head(d, 9, 3); torso(d, 8, 10)
    arm(d, [(9, 12), (6, 13), (4, 16)])
    arm(d, [(14, 12), (17, 13), (19, 16)])
    rect(d, (9, 18, 14, 20), PANTS)
    leg(d, [(10, 20), (7, 24), (6, 30)])
    leg(d, [(13, 20), (16, 24), (18, 30)])
    return im


def swing():
    im = base_pose(); d = ImageDraw.Draw(im)
    # Diagonal, compact body with both hands visibly gripping overhead.
    head(d, 10, 7); torso(d, 9, 14, 1)
    arm(d, [(10, 16), (8, 11), (9, 5), (10, 2)])
    arm(d, [(14, 16), (15, 11), (14, 6), (14, 2)])
    rect(d, (10, 22, 15, 23), PANTS)
    leg(d, [(11, 23), (9, 27), (7, 30)])
    leg(d, [(14, 23), (16, 27), (18, 30)])
    return im


def climb(phase):
    im = base_pose(); d = ImageDraw.Draw(im)
    head(d, 8, 3); torso(d, 8, 10)
    if phase == 0:
        arm(d, [(9, 12), (7, 8), (7, 5)])
        arm(d, [(14, 12), (16, 16), (16, 19)])
        leg(d, [(10, 20), (8, 25), (7, 30)])
        leg(d, [(13, 20), (15, 24), (16, 30)])
    else:
        arm(d, [(9, 12), (7, 16), (7, 19)])
        arm(d, [(14, 12), (16, 8), (16, 5)])
        leg(d, [(10, 20), (8, 24), (7, 30)])
        leg(d, [(13, 20), (15, 25), (16, 30)])
    return im


POSES = [
    ("pose0-air.png", air()),
    ("pose1-run1.png", run(True, False, False, False)),
    ("pose2-run2.png", run(False, True, False, False)),
    ("pose3-run3.png", run(False, False, True, False)),
    ("pose4-run4.png", run(False, False, False, True)),
    ("pose5-stand.png", stand()),
    ("pose6-swing.png", swing()),
    ("pose7-climb1.png", climb(0)),
    ("pose8-climb2.png", climb(1)),
]


def make_preview():
    labels = ["AIR", "RUN1", "RUN2", "RUN3", "RUN4", "STAND",
              "SWING", "CLIMB1", "CLIMB2"]
    cell_w, sprite_h, label_h = 26 * S, 32 * S, 12
    w = cell_w * 9
    h = (sprite_h + label_h) * 2 + 18 + sprite_h
    p = Image.new("RGB", (w, h), (0, 0, 0))
    pd = ImageDraw.Draw(p)
    font = ImageFont.load_default()
    for strip, bg in enumerate(((108, 184, 76), (0, 0, 0))):
        y0 = strip * (sprite_h + label_h)
        pd.rectangle((0, y0, w-1, y0+sprite_h-1), fill=bg)
        for i, ((_, im), label) in enumerate(zip(POSES, labels)):
            big = im.resize((24*S, 32*S), Image.Resampling.NEAREST)
            p.paste(big, (i*cell_w + S, y0), big)
            pd.text((i*cell_w + S, y0+sprite_h+1), label, fill=(255,255,255), font=font)
    y = 2 * (sprite_h + label_h) + 18
    pd.text((S, y-14), "RUN CYCLE x2", fill=(255,255,255), font=font)
    runs = [POSES[i][1] for i in (1,2,3,4,1,2,3,4)]
    for i, im in enumerate(runs):
        big = im.resize((24*S, 32*S), Image.Resampling.NEAREST)
        p.paste(big, (i*24*S, y), big)
    p.save(OUT / "preview.png")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name, im in POSES:
        im.save(OUT / name)
    pal = Image.new("RGBA", (16, 1), T)
    for x, color in enumerate(PALETTE):
        pal.putpixel((x, 0), color)
    pal.save(OUT / "palette.png")
    make_preview()


if __name__ == "__main__":
    main()
