"""Deterministically draw Harry's 24x32 Mega Drive-style sprite set."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent
T = (0, 0, 0, 0)
INK = (36, 36, 0, 255)
SHADOW = (73, 36, 0, 255)
MID_BROWN = (109, 73, 36, 255)       # shared with the vine rope
HAT = (146, 109, 36, 255)
LEATHER = (146, 73, 36, 255)
LEATHER_HI = (182, 109, 36, 255)
KHAKI_D = (109, 109, 36, 255)
KHAKI = (182, 182, 109, 255)
KHAKI_HI = (219, 219, 146, 255)
SKIN_D = (182, 109, 73, 255)
SKIN = (219, 146, 109, 255)
SKIN_HI = (255, 182, 146, 255)
OLIVE_D = (36, 73, 36, 255)
OLIVE = (73, 73, 36, 255)
WHIP = (219, 146, 36, 255)
PALETTE = [INK, SHADOW, MID_BROWN, HAT, LEATHER, LEATHER_HI, KHAKI_D,
           KHAKI, KHAKI_HI, SKIN_D, SKIN, SKIN_HI, OLIVE_D, OLIVE, WHIP]

NAMES = ([f"run{i}.png" for i in range(8)] +
         ["stand0.png", "stand1.png", "jump_rise.png", "jump_apex.png",
          "jump_fall.png", "land.png", "kneel.png", "swing0.png",
          "swing1.png"] + [f"climb{i}.png" for i in range(4)])


def rect(d, box, color): d.rectangle(box, fill=color)
def px(d, x, y, color): d.point((x, y), fill=color)
def line(d, points, color, width=1): d.line(points, fill=color, width=width)


def hat_head(d, x, y, tilt=0):
    """Right-facing profile: pinched crown, band, brim, shade, stubble, eye."""
    # Fedora crown has a pinched top instead of a generic rectangular hat.
    d.polygon([(x+1, y+1), (x+2, y), (x+5, y), (x+7, y+2),
               (x+6, y+4), (x+1, y+4)], fill=HAT)
    px(d, x+3, y, MID_BROWN); px(d, x+6, y+2, LEATHER_HI)
    rect(d, (x+1, y+3, x+7, y+4), SHADOW)       # dark hat band
    line(d, [(x-1-tilt, y+5), (x+9, y+5+tilt)], MID_BROWN, 2)  # brim
    rect(d, (x+1, y+6, x+6, y+9), SKIN)
    rect(d, (x+2, y+6, x+5, y+6), SKIN_HI)
    rect(d, (x+6, y+7, x+8, y+8), SKIN)          # nose
    px(d, x+6, y+6, INK)                         # determined 1px eye
    line(d, [(x+2, y+9), (x+6, y+9), (x+7, y+8)], MID_BROWN)  # stubble jaw
    px(d, x+1, y+8, SHADOW)


def body(d, x, y, lean=0, tail=False, back=False):
    """Leather jacket around a visible khaki shirt; returns hip centre."""
    if back:
        d.polygon([(x+1,y), (x+7,y), (x+8,y+9), (x,y+9)], fill=LEATHER)
        rect(d, (x+2,y+1,x+6,y+7), LEATHER_HI)
        line(d, [(x+1,y+1),(x+7,y+8)], MID_BROWN)  # rear satchel strap
        line(d, [(x,y+9),(x+8,y+9)], SHADOW)
    else:
        d.polygon([(x+1,y), (x+7,y+lean), (x+8,y+9+lean),
                   (x,y+9)], fill=LEATHER)
        rect(d, (x+3,y+1,x+5,y+7), KHAKI)
        px(d, x+4, y+1, KHAKI_HI)
        line(d, [(x+1,y), (x+7,y+8+lean)], SHADOW) # diagonal satchel strap
        line(d, [(x,y+9),(x+8,y+9+lean)], LEATHER_HI)
        if tail:
            d.polygon([(x,y+8),(x-2,y+10),(x+1,y+10)], fill=LEATHER)
        # Tiny coiled whip at rear/left hip, always readable as a tan spiral.
        px(d,x-1,y+7,WHIP); px(d,x-2,y+8,WHIP); px(d,x-2,y+9,WHIP)
        px(d,x-1,y+10,WHIP); px(d,x,y+10,WHIP); px(d,x,y+9,MID_BROWN)
    return x+4, y+10


def arm(d, shoulder, elbow, hand, sleeve=True):
    line(d, [shoulder, elbow], SHADOW, 3)
    line(d, [shoulder, elbow], LEATHER if sleeve else SKIN, 2)
    line(d, [elbow, hand], SKIN_D, 2)
    px(d, hand[0], hand[1], SKIN_HI)


def leg(d, hip, knee, foot):
    line(d, [hip, knee], OLIVE_D, 4)
    line(d, [hip, knee], OLIVE, 2)
    line(d, [knee, foot], OLIVE_D, 4)
    line(d, [knee, foot], OLIVE, 2)
    # Brown boot with a forward (right) toe; feet always occupy bottom row.
    line(d, [(foot[0]-1,31),(min(22,foot[0]+3),31)], SHADOW, 2)
    line(d, [(foot[0],30),(min(22,foot[0]+2),30)], MID_BROWN, 1)


def lifted_leg(d, hip, knee, foot):
    """Bent running leg whose boot is visibly clear of the ground."""
    line(d, [hip, knee], OLIVE_D, 4)
    line(d, [hip, knee], OLIVE, 2)
    line(d, [knee, foot], OLIVE_D, 4)
    line(d, [knee, foot], OLIVE, 2)
    line(d, [(foot[0]-2,foot[1]),(foot[0]+1,foot[1])], SHADOW, 2)
    px(d, foot[0]-2, foot[1]-1, MID_BROWN)


def new(): return Image.new("RGBA", (24, 32), T)


def finish(im):
    """Keep the jacket/body mass invariant where gameplay reads the torso.

    Limbs are deliberately posed above or below this band; clipping their
    occasional antialias-free line overshoot here prevents a diagonal arm from
    making the character appear broader for a single frame.
    """
    for y in range(10, 21):
        for x in range(24):
            if x < 7 or x > 18:
                im.putpixel((x, y), T)
    return im


# Explicit contact/down/passing/drive half-cycle, then the legs swap.  Points
# are knee/boot coordinates; the final flag says whether the boot is planted.
# Contact boot anchors are x=6 and x=18: exactly +/-6 from sprite centre.
RUN = [
    # bob, back leg, front leg, back hand, front hand
    (0, ((9,25),(6,31),1),   ((15,24),(18,31),1), (5,18),(18,9)),
    (1, ((10,25),(8,28),0),  ((15,27),(15,31),1), (6,20),(19,12)),
    (0, ((11,25),(10,25),0), ((13,27),(12,31),1), (7,20),(18,11)),
    (-1,((10,26),(7,31),1),  ((16,22),(14,25),0), (18,11),(6,18)),
    (0, ((15,24),(18,31),1), ((9,25),(6,31),1),   (18,9),(5,18)),
    (1, ((15,27),(15,31),1), ((10,25),(8,28),0),  (19,12),(6,20)),
    (0, ((13,27),(12,31),1), ((11,25),(10,25),0), (18,11),(7,20)),
    (-1,((16,22),(14,25),0), ((10,26),(7,31),1),  (6,18),(18,11)),
]


def run(i):
    im=new(); d=ImageDraw.Draw(im); bob, rear, front, rh, fh = RUN[i]
    # The down frames visibly start at y=1; all other hats start at y=0.
    hat_head(d, 9, 1 if i in (1,5) else 0)
    hip=body(d, 8, 10+bob, lean=2, tail=i in (3,7))
    # Rear limbs first: overlap makes the near-side/front limb read cleanly.
    arm(d,(10,12+bob),((10+rh[0])//2,15+bob),rh)
    (leg if rear[2] else lifted_leg)(d,(11,hip[1]),rear[0],rear[1])
    arm(d,(15,12+bob),((15+fh[0])//2,15+bob),fh)
    (leg if front[2] else lifted_leg)(d,(14,hip[1]),front[0],front[1])
    return finish(im)


def stand(breathe=False):
    im=new(); d=ImageDraw.Draw(im); b=int(breathe)
    hat_head(d,9,1+b, tilt=b)
    hip=body(d,8,10+b)
    arm(d,(10,12+b),(8,16+b),(9,20+b))
    arm(d,(15,12+b),(17,16+b),(16,20+b))
    leg(d,(11,hip[1]),(10,26),(9,31)); leg(d,(14,hip[1]),(15,26),(16,31))
    return finish(im)


def action(kind):
    im=new(); d=ImageDraw.Draw(im)
    if kind == "rise":
        hat_head(d,9,2); hip=body(d,8,11,tail=True)
        arm(d,(10,13),(13,9),(17,6)); arm(d,(15,13),(17,10),(20,8))
        leg(d,(11,hip[1]),(7,25),(8,31)); leg(d,(14,hip[1]),(18,25),(19,31))
    elif kind == "apex":
        hat_head(d,9,2); hip=body(d,8,11,tail=True)
        arm(d,(10,13),(7,14),(5,17)); arm(d,(15,13),(18,14),(20,17))
        leg(d,(11,hip[1]),(7,24),(4,31)); leg(d,(14,hip[1]),(17,24),(20,31))
    elif kind == "fall":
        hat_head(d,9,2); hip=body(d,8,11,tail=True)
        arm(d,(10,13),(7,16),(5,19)); arm(d,(15,13),(18,16),(20,19))
        leg(d,(11,hip[1]),(10,27),(9,31)); leg(d,(14,hip[1]),(15,27),(16,31))
    elif kind == "land":
        hat_head(d,10,5); hip=body(d,9,14,lean=1)
        arm(d,(11,18),(7,21),(5,24)); arm(d,(16,18),(19,21),(20,24))
        leg(d,(12,hip[1]),(7,27),(5,31)); leg(d,(15,hip[1]),(19,27),(20,31))
    else:  # one knee down, forward hand braced
        hat_head(d,10,6); hip=body(d,9,15,lean=1)
        arm(d,(11,17),(8,21),(6,25)); arm(d,(16,17),(19,21),(20,26))
        leg(d,(12,hip[1]),(8,27),(6,31)); leg(d,(15,hip[1]),(16,30),(20,31))
    return finish(im)


def swing(kick=False):
    im=new(); d=ImageDraw.Draw(im); dx=int(kick)
    # Hands touch at the top; both arms are visibly straight and raised.
    hat_head(d,8+dx,7); hip=body(d,7+dx,16,tail=kick)
    arm(d,(9+dx,18),(10,10),(11,2),False)
    arm(d,(14+dx,18),(13,10),(12,2),False)
    rect(d,(11,1,12,2),SKIN_HI)
    if kick:
        leg(d,(10+dx,hip[1]),(14,27),(18,31)); leg(d,(13+dx,hip[1]),(17,26),(21,31))
    else:
        leg(d,(10,hip[1]),(9,27),(8,31)); leg(d,(13,hip[1]),(15,27),(16,31))
    return finish(im)


def back_head(d, x, y, look_up=False):
    y -= int(look_up)
    d.polygon([(x+1,y+1),(x+2,y),(x+6,y),(x+7,y+2),(x+7,y+4),(x+1,y+4)],fill=HAT)
    rect(d,(x+1,y+3,x+7,y+4),SHADOW); rect(d,(x-1,y+5,x+9,y+6),MID_BROWN)
    rect(d,(x+2,y+6,x+6,y+9),MID_BROWN); rect(d,(x+3,y+7,x+5,y+9),SKIN_D)


def climb(i):
    im=new(); d=ImageDraw.Draw(im)
    # Extremes alternate with unmistakably high, outward knees; transitions
    # cross at mid-reach on different vertical beats.
    bob = (0, -1, 0, 1)[i]
    back_head(d,8,1+bob,look_up=i in (0,2)); hip=body(d,8,10+bob,back=True)
    if i == 0:
        arms=((10,12+bob),(7,7),(7,1)),((15,12+bob),(18,13),(19,14))
        legs=((11,hip[1]),(10,26),(9,31)),((14,hip[1]),(19,21),(19,31))
    elif i == 1:
        arms=((10,12+bob),(7,10),(7,7)),((15,12+bob),(18,10),(18,7))
        legs=((11,hip[1]),(7,22),(7,31)),((14,hip[1]),(16,27),(17,31))
    elif i == 2:
        arms=((10,12+bob),(5,13),(4,14)),((15,12+bob),(18,7),(18,1))
        legs=((11,hip[1]),(5,21),(5,31)),((14,hip[1]),(15,26),(16,31))
    else:
        arms=((10,12+bob),(7,11),(7,8)),((15,12+bob),(18,11),(18,8))
        legs=((11,hip[1]),(9,27),(8,31)),((14,hip[1]),(19,23),(19,31))
    arm(d,*arms[0]); arm(d,*arms[1]); leg(d,*legs[0]); leg(d,*legs[1])
    return finish(im)


FRAMES = ([(f"run{i}.png",run(i)) for i in range(8)] +
          [("stand0.png",stand()),("stand1.png",stand(True)),
           ("jump_rise.png",action("rise")),("jump_apex.png",action("apex")),
           ("jump_fall.png",action("fall")),("land.png",action("land")),
           ("kneel.png",action("kneel")),("swing0.png",swing(False)),
           ("swing1.png",swing(True))] +
          [(f"climb{i}.png",climb(i)) for i in range(4)])


def make_preview():
    """All sprites; the complete run cycle owns one 4x inspection row."""
    run_cell_w=96; run_h=148; cell_w=78; cell_h=112
    rows=[FRAMES[8:15],FRAMES[15:]]
    p=Image.new("RGB",(run_cell_w*8,run_h+cell_h*2),(18,25,12))
    d=ImageDraw.Draw(p); font=ImageFont.load_default()
    d.rectangle((0,0,p.width-1,127),fill=(36,73,36))
    for col,(name,im) in enumerate(FRAMES[:8]):
        x=col*run_cell_w; big=im.resize((96,128),Image.Resampling.NEAREST)
        p.paste(big,(x,0),big); d.text((x+3,132),name[:-4],fill=(219,219,146),font=font)
    bgs=[(24,24,16),(36,36,0)]
    for row,frames in enumerate(rows):
        y=run_h+row*cell_h; d.rectangle((0,y,p.width-1,y+95),fill=bgs[row])
        for col,(name,im) in enumerate(frames):
            x=col*cell_w+3; big=im.resize((72,96),Image.Resampling.NEAREST)
            p.paste(big,(x,y),big); d.text((x+2,y+98),name[:-4],fill=(219,219,146),font=font)
    p.save(OUT/"preview.png")


def main():
    for name,im in FRAMES: im.save(OUT/name)
    pal=Image.new("RGBA",(15,1),T)
    for x,color in enumerate(PALETTE): pal.putpixel((x,0),color)
    pal.save(OUT/"palette.png")
    make_preview()


if __name__ == "__main__": main()
