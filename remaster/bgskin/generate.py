"""Generate the remastered, palette-locked jungle background skin."""
from pathlib import Path
import random
from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parent
C = [
 (0,0,0),(36,0,0),(73,36,0),(36,36,0),(109,73,0),
 (146,109,0),(182,146,36),(146,146,36),(0,36,0),(36,73,0),
 (73,109,0),(36,73,36),(73,109,73),(36,73,109),(36,109,146),
]

def img(size, c): return Image.new("RGB", size, C[c-1])
def save(im, name): im.save(OUT/name, optimize=False)
def seal(im, axes="x"):
 p=im.load()
 if "x" in axes:
  for y in range(im.height): p[-1,y]=p[0,y]
 if "y" in axes:
  for x in range(im.width): p[x,-1]=p[x,0]

def mountains():
 im=img((256,48),13); d=ImageDraw.Draw(im); r=random.Random(31)
 # pale, fine far trunks, then progressively denser silhouettes
 for layer,(col,step,y0) in enumerate(((13,5,5),(12,9,10),(12,15,17))):
  for x in range(-8,264,step):
   x+=r.randrange(-2,3); w=1+(layer==2 and r.randrange(3)==0)
   d.rectangle((x,y0+r.randrange(0,8),x+w,47),fill=C[col-1])
   if layer:
    y=r.randrange(14,33); side=r.choice((-1,1))
    d.line((x,y,x+side*r.randrange(3,9),y-r.randrange(2,7)),fill=C[col-1])
 # broken haze holes and a crowded basal forest
 for _ in range(80):
  x=r.randrange(1,255); y=r.randrange(8,34)
  d.point((x,y),fill=C[12])
 for x in range(256):
  top=34+r.randrange(-4,5)
  d.line((x,top,x,47),fill=C[11])
  if r.random()<.42: d.point((x,max(27,top-r.randrange(1,6))),fill=C[10])
 seal(im); save(im,"bg_mountains.png")

def treeline():
 im=img((256,24),12); d=ImageDraw.Draw(im); r=random.Random(42)
 for x in range(4,256,19):
  d.rectangle((x,5+r.randrange(5),x+r.choice((1,2)),23),fill=C[9])
 for x in range(-8,264,8):
  y=r.randrange(4,14); rad=r.randrange(5,10)
  d.ellipse((x-rad,y-rad//2,x+rad,y+rad//2+5),fill=C[8])
 d.rectangle((0,17,255,23),fill=C[8])
 for _ in range(70):
  x=r.randrange(256); y=r.randrange(10,21)
  d.rectangle((x,y,x+r.randrange(1,3),23),fill=C[r.choice((8,9))])
 seal(im); save(im,"bg_treeline.png")

def canopy():
 im=img((32,32),9); d=ImageDraw.Draw(im); r=random.Random(7)
 for _ in range(34):
  x,y=r.randrange(-5,32),r.randrange(-5,32); rr=r.randrange(3,7)
  col=r.choice((9,10,10,11))
  for ox in (-32,0,32):
   for oy in (-32,0,32): d.rectangle((x+ox,y+oy,x+ox+rr,y+oy+rr//2),fill=C[col-1])
 for _ in range(34):
  x,y=r.randrange(32),r.randrange(32)
  d.point((x,y),fill=C[10 if y<17 else r.choice((8,9,10))])
 seal(im,"xy"); save(im,"canopy_fill.png")

def trunk():
 im=img((8,48),5); d=ImageDraw.Draw(im); r=random.Random(8)
 d.line((0,0,0,47),fill=C[3]); d.line((1,0,1,47),fill=C[2]); d.line((6,0,6,47),fill=C[4]); d.line((7,0,7,47),fill=C[3])
 for _ in range(22):
  x=r.randrange(2,7); y=r.randrange(47); ln=r.randrange(2,8)
  d.line((x,y,x,min(47,y+ln)),fill=C[r.choice((2,3,4,5))-1])
 seal(im,"y"); save(im,"trunk.png")

def dirt_top():
 im=img((32,16),3); d=ImageDraw.Draw(im); r=random.Random(16)
 d.line((0,0,31,0),fill=C[6]); d.line((0,1,31,1),fill=C[7]); d.line((0,2,31,2),fill=C[5])
 for x in range(32):
  if r.random()<.55: d.point((x,3+r.randrange(2)),fill=C[r.choice((5,6,7))-1])
 for _ in range(33):
  x,y=r.randrange(32),r.randrange(5,16); d.point((x,y),fill=C[r.choice((1,2,3,4))-1])
 for x in (7,19,27): d.line((x,7,x+(x%3)-1,12),fill=C[3])
 seal(im); save(im,"dirt_top.png")

def strata():
 im=img((32,8),3); d=ImageDraw.Draw(im); r=random.Random(18)
 d.rectangle((0,5,31,7),fill=C[1])
 for _ in range(18):
  x,y=r.randrange(32),r.randrange(8); d.point((x,y),fill=C[r.choice((1,2,4))-1])
 for x in (5,23): d.line((x,0,x+r.choice((-1,1)),5),fill=C[3])
 seal(im); save(im,"dirt_strata.png")

def cave():
 im=img((32,32),1); d=ImageDraw.Draw(im); r=random.Random(1)
 for _ in range(12): d.point((r.randrange(1,31),r.randrange(1,31)),fill=C[r.choice((2,4))-1])
 seal(im,"xy"); save(im,"cave_fill.png")

def floor():
 im=img((32,8),3); d=ImageDraw.Draw(im)
 d.line((0,0,31,0),fill=C[4])
 for a,b,col in ((0,7,5),(8,16,3),(17,24,5),(25,31,3)):
  d.polygon(((a,2),(b,1),(b,5),(max(a,b-2),7),(a,6)),fill=C[col-1]); d.line((a,6,b,6),fill=C[1])
 seal(im); save(im,"cave_floor.png")

def water():
 im=img((32,16),14); d=ImageDraw.Draw(im)
 for a,b,y in ((1,9,2),(15,26,3),(5,15,7),(21,30,8),(0,7,11),(12,24,12)):
  d.line((a,y,b,y),fill=C[14])
 # palette has no white: sand is the prescribed near-white glint surrogate
 for x,y in ((10,2),(27,3),(16,7)): d.point((x,y),fill=C[6])
 d.line((0,15,31,15),fill=C[12]); seal(im); save(im,"water.png")

def forest():
 im=img((320,72),13); d=ImageDraw.Draw(im); r=random.Random(72)
 for x in range(0,320,6): d.rectangle((x,r.randrange(2,24),x+r.randrange(1,3),71),fill=C[11])
 for x in range(3,320,18):
  y=r.randrange(8,30); d.rectangle((x,y,x+r.randrange(2,5),71),fill=C[11]); d.line((x,y+15,x-r.randrange(4,11),y+5),fill=C[11],width=2)
 for x in range(320):
  top=52+r.randrange(-5,5); d.line((x,top,x,71),fill=C[9 if r.random()<.45 else 11])

def mist():
 im=img((320,24),13); d=ImageDraw.Draw(im); r=random.Random(24)
 for x in range(2,320,10): d.rectangle((x,r.randrange(2,10),x+1,23),fill=C[11])
 for x in range(320):
  if r.random()<.5: d.line((x,17+r.randrange(4),x,23),fill=C[11])

def ceiling():
 im=img((32,16),1); d=ImageDraw.Draw(im); r=random.Random(70)
 d.rectangle((0,0,31,2),fill=C[5]); d.rectangle((0,3,31,5),fill=C[4]); d.rectangle((0,6,31,8),fill=C[2])
 for _ in range(20): d.point((r.randrange(32),r.randrange(9)),fill=C[r.choice((2,3,4,5))-1])
 seal(im); save(im,"ceiling.png")

def ladder():
 im=Image.new("RGBA",(16,16),(0,0,0,0)); d=ImageDraw.Draw(im)
 for x,c in ((3,3),(4,5),(11,3),(12,4)): d.line((x,0,x,15),fill=C[c-1]+(255,))
 for y in (4,11): d.rectangle((3,y,12,y+1),fill=C[4]+(255,)); d.line((4,y,11,y),fill=C[5]+(255,))
 seal(im,"y"); save(im,"ladder.png")

def tile(dst,src,box):
 for y in range(box[1],box[3],src.height):
  for x in range(box[0],box[2],src.width): dst.paste(src,(x,y),src if src.mode=="RGBA" else None)

def preview():
 names=["bg_mountains.png","bg_treeline.png","canopy_fill.png","trunk.png","dirt_top.png","dirt_strata.png","water.png","ceiling.png","cave_fill.png","cave_floor.png","ladder.png"]
 out=img((768,1040),1)
 for i,n in enumerate(names):
  src=Image.open(OUT/n); panel=img((256,80),1); tile(panel,src,(0,0,256,80)); out.paste(panel.resize((768,240),Image.Resampling.NEAREST),(0,i*80))
 out=out.crop((0,0,768,1040)); save(out,"preview.png")

def main():
 OUT.mkdir(exist_ok=True); mountains(); treeline(); canopy(); trunk(); dirt_top(); strata(); cave(); floor(); water(); forest(); mist(); ceiling(); ladder(); preview(); print("Generated 13 textures and preview.png")
if __name__=="__main__": main()
