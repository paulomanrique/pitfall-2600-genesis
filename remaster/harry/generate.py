from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent
S = 8
T = (0, 0, 0, 0)
INK = (36, 36, 0, 255)
BROWN_D = (73, 36, 0, 255)
BROWN = (109, 73, 36, 255)
BROWN_H = (146, 109, 36, 255)
LEATHER = (146, 73, 36, 255)
LEATHER_H = (182, 109, 36, 255)
KHAKI_D = (109, 109, 36, 255)
KHAKI = (182, 182, 109, 255)
KHAKI_H = (219, 219, 146, 255)
SKIN_D = LEATHER
SKIN = (219, 146, 109, 255)
SKIN_H = (255, 182, 146, 255)
PANTS_D = INK
PANTS = (73, 73, 36, 255)
BOOT = BROWN_D
BOOT_H = (109, 73, 0, 255)
STRAP = (219, 146, 36, 255)
WHITE = (255, 255, 255, 255)
PALETTE = [INK, BROWN_D, BROWN, BROWN_H, LEATHER, LEATHER_H, KHAKI_D,
           KHAKI, KHAKI_H, SKIN, SKIN_H, PANTS, BOOT_H, STRAP, WHITE]

NAMES = ([f"run{i}.png" for i in range(8)] +
         ["stand0.png", "stand1.png", "jump_rise.png", "jump_apex.png",
          "jump_fall.png", "land.png", "kneel.png", "swing0.png",
          "swing1.png"] + [f"climb{i}.png" for i in range(4)])


def rect(d, xy, c): d.rectangle(xy, fill=c)
def line(d, pts, c, w=1): d.line(pts, fill=c, width=w)


def head(d, x, y, hat_tilt=0, blink=False):
    # Compact fedora: indented crown, contrasting band and a silhouette brim.
    rect(d, (x + 1, y, x + 5, y), BROWN_H)
    rect(d, (x, y + 1, x + 6, y + 2), BROWN)
    rect(d, (x + 1, y + 1, x + 2, y + 1), BROWN_H)
    rect(d, (x, y + 2, x + 6, y + 2), BROWN_D)
    rect(d, (x - 1 - hat_tilt, y + 3, x + 8, y + 3), BROWN_D)
    rect(d, (x + 1, y + 4, x + 2, y + 7), BROWN)
    rect(d, (x + 2, y + 4, x + 6, y + 8), SKIN)
    rect(d, (x + 3, y + 4, x + 6, y + 5), SKIN_H)
    rect(d, (x + 6, y + 6, x + 7, y + 7), SKIN)
    rect(d, (x + 5, y + 5, x + 6, y + 5), INK if blink else WHITE)
    if not blink:
        rect(d, (x + 6, y + 5, x + 6, y + 5), INK)
    rect(d, (x + 4, y + 8, x + 6, y + 8), SKIN_D)


def torso(d, x, y, lean=0, short=0):
    bottom = y + 7 - short
    d.polygon([(x + 1, y), (x + 6, y + lean), (x + 7, bottom + lean),
               (x + 1, bottom)], fill=LEATHER)
    line(d, [(x + 1, y + 1), (x + 1, bottom)], BROWN_D)
    rect(d, (x + 3, y + 1, x + 5, bottom - 1), KHAKI)
    rect(d, (x + 4, y + 1, x + 5, y + 2), KHAKI_H)
    line(d, [(x + 2, y), (x + 6, bottom - 1 + lean)], STRAP)
    rect(d, (x + 6, y + 2 + lean, x + 6, bottom - 2 + lean), LEATHER_H)
    line(d, [(x + 1, bottom), (x + 7, bottom + lean)], BROWN_H)


def arm(d, pts):
    line(d, [(x, y + 1) for x, y in pts], BROWN_D, 3)
    line(d, pts, LEATHER, 2)
    if len(pts) > 1:
        line(d, [pts[-2], pts[-1]], SKIN_D, 2)
    x, y = pts[-1]
    rect(d, (x, y, x + 1, y + 1), SKIN_H)


def leg(d, pts, foot=0):
    line(d, [(x, y + 1) for x, y in pts], PANTS_D, 4)
    line(d, pts, PANTS, 3)
    x, y = pts[-1]
    line(d, [(x - 1, y), (x + 2 + foot, y)], BROWN_D, 2)
    rect(d, (x, y, x + 2 + foot, y), BOOT_H)


def canvas():
    return Image.new("RGBA", (24, 32), T)


def run_frame(i):
    # contact, down, passing, up, then mirrored limb phase; passing bobs 1px.
    poses = [
        ((5, 31), (17, 31), (5, 17), (18, 16)),
        ((7, 31), (16, 31), (7, 19), (17, 17)),
        ((10, 31), (15, 31), (8, 19), (17, 18)),
        ((7, 31), (18, 31), (6, 16), (18, 19)),
        ((18, 31), (6, 31), (18, 17), (5, 16)),
        ((16, 31), (7, 31), (17, 19), (7, 17)),
        ((14, 31), (9, 31), (17, 19), (7, 18)),
        ((18, 31), (7, 31), (18, 16), (6, 19)),
    ]
    im = canvas(); d = ImageDraw.Draw(im)
    bob = 1 if i in (2, 6) else 0
    hair = 1 if i in (0, 4) else 0
    head(d, 9, 2 + bob, hair)
    torso(d, 8, 9 + bob, 1 if i in (3, 7) else 0)
    lf, rf, lh, rh = poses[i]
    # Arms oppose their corresponding legs and change elbow shape per phase.
    arm(d, [(9, 11+bob), (7 if lh[0] < 10 else 15, 14+bob), lh])
    arm(d, [(14, 11+bob), (16 if rh[0] > 13 else 8, 14+bob), rh])
    hip_y = 20 + bob
    leg(d, [(10, hip_y), ((10+lf[0])//2, 25+bob), lf], 1 if lf[0] > 14 else 0)
    leg(d, [(13, hip_y), ((13+rf[0])//2, 25+bob), rf], 1 if rf[0] > 14 else 0)
    return im


def stand(blink=False):
    im = canvas(); d = ImageDraw.Draw(im)
    head(d, 9, 2 + int(blink), 0, blink)
    torso(d, 8, 9 + int(blink))
    arm(d, [(9, 11), (7, 16), (8, 20)])
    arm(d, [(14, 11), (16, 16), (16, 20)])
    rect(d, (9, 17, 14, 20), PANTS)
    leg(d, [(10, 20), (10, 26), (9, 31)])
    leg(d, [(13, 20), (14, 26), (15, 31)])
    return im


def jump(kind):
    im = canvas(); d = ImageDraw.Draw(im)
    if kind == "rise":
        head(d, 9, 3, 1); torso(d, 8, 10)
        arm(d, [(9, 12), (7, 8), (8, 5)])
        arm(d, [(14, 12), (17, 9), (18, 6)])
        leg(d, [(10, 20), (7, 25), (6, 31)])
        leg(d, [(13, 20), (15, 24), (17, 31)])
    elif kind == "apex":
        head(d, 9, 3); torso(d, 8, 10)
        arm(d, [(9, 12), (6, 13), (4, 16)])
        arm(d, [(14, 12), (17, 13), (19, 16)])
        leg(d, [(10, 20), (7, 24), (5, 31)])
        leg(d, [(13, 20), (16, 24), (19, 31)])
    else:
        head(d, 9, 3); torso(d, 8, 10, 1)
        arm(d, [(9, 12), (6, 15), (5, 19)])
        arm(d, [(14, 12), (17, 15), (18, 19)])
        leg(d, [(10, 21), (9, 26), (8, 31)])
        leg(d, [(13, 21), (15, 26), (16, 31)])
    return im


def crouch(kneeling=False):
    im = canvas(); d = ImageDraw.Draw(im)
    y = 8 if kneeling else 7
    head(d, 10, y, 1 if kneeling else 0)
    torso(d, 8, y + 7, 1, 1)
    if kneeling:
        arm(d, [(10, y+9), (7, y+12), (6, y+15)])
        arm(d, [(14, y+9), (16, y+12), (17, y+14)])
    else:
        arm(d, [(9, y+9), (6, y+11), (5, y+14)])
        arm(d, [(14, y+9), (17, y+11), (18, y+14)])
    leg(d, [(10, 22), (7, 27), (6, 31)])
    leg(d, [(13, 22), (16, 27), (18, 31)])
    return im


def swing(phase):
    im = canvas(); d = ImageDraw.Draw(im)
    dx = phase
    head(d, 9+dx, 7, 1-phase)
    torso(d, 8+dx, 14, 1 if phase == 0 else -1)
    arm(d, [(10+dx, 16), (8+dx, 11), (9, 5), (10, 2)])
    arm(d, [(14+dx, 16), (15+dx, 11), (14, 6), (14, 2)])
    if phase == 0:
        leg(d, [(11, 23), (8, 27), (6, 31)])
        leg(d, [(14, 23), (16, 27), (19, 31)])
    else:
        leg(d, [(12, 23), (10, 27), (8, 31)])
        leg(d, [(15, 23), (18, 27), (20, 31)])
    return im


def climb(i):
    im = canvas(); d = ImageDraw.Draw(im)
    bob = i & 1
    head(d, 8, 3+bob); torso(d, 8, 10+bob)
    left_up = i in (0, 3)
    if left_up:
        arm(d, [(9, 12+bob), (7, 8), (7, 4)])
        arm(d, [(14, 12+bob), (16, 16), (16, 20)])
    else:
        arm(d, [(9, 12+bob), (7, 16), (7, 20)])
        arm(d, [(14, 12+bob), (16, 8), (16, 4)])
    # Four readable foot phases, not two duplicated ladder poses.
    feet = [((6,31),(16,31)), ((8,31),(18,31)),
            ((16,31),(6,31)), ((18,31),(8,31))][i]
    leg(d, [(10,20+bob), (8 if feet[0][0]<10 else 14,26), feet[0]])
    leg(d, [(13,20+bob), (15 if feet[1][0]>13 else 9,26), feet[1]])
    return im


FRAMES = (
    [(f"run{i}.png", run_frame(i)) for i in range(8)] +
    [("stand0.png", stand()), ("stand1.png", stand(True)),
     ("jump_rise.png", jump("rise")), ("jump_apex.png", jump("apex")),
     ("jump_fall.png", jump("fall")), ("land.png", crouch(False)),
     ("kneel.png", crouch(True)), ("swing0.png", swing(0)),
     ("swing1.png", swing(1))] +
    [(f"climb{i}.png", climb(i)) for i in range(4)]
)


def paste_strip(p, frames, y, bg, label=True):
    d = ImageDraw.Draw(p); font = ImageFont.load_default()
    d.rectangle((0, y, p.width-1, y+32*S-1), fill=bg)
    for i, (name, im) in enumerate(frames):
        x = i * 26*S + S
        big = im.resize((24*S, 32*S), Image.Resampling.NEAREST)
        p.paste(big, (x, y), big)
        if label:
            d.text((x, y+32*S+1), name[:-4], fill=(255,255,255), font=font)


def make_preview():
    cell = 26*S
    w = cell * 21
    block = 32*S + 13
    h = block*2 + 18 + 32*S + 18 + 32*S
    p = Image.new("RGB", (w, h), (0,0,0))
    paste_strip(p, FRAMES, 0, (73,109,36))
    paste_strip(p, FRAMES, block, (0,0,0))
    d = ImageDraw.Draw(p); font = ImageFont.load_default()
    y = block*2 + 18
    d.text((S,y-14), "RUN CYCLE x2", fill=(255,255,255), font=font)
    runs = [(f"run{i}", FRAMES[i][1]) for i in list(range(8))*2]
    paste_strip(p, runs, y, (36,73,36), False)
    y += 32*S + 18
    d.text((S,y-14), "JUMP: RISE / APEX / FALL / LAND", fill=(255,255,255), font=font)
    jumps = [FRAMES[i] for i in (10,11,12,13)]
    paste_strip(p, jumps, y, (0,0,0), False)
    p.save(OUT / "preview.png")


def main():
    for name, im in FRAMES:
        im.save(OUT / name)
    pal = Image.new("RGBA", (15,1), T)
    for x, color in enumerate(PALETTE): pal.putpixel((x,0), color)
    pal.save(OUT / "palette.png")
    make_preview()


if __name__ == "__main__":
    main()
