"""Validate exact palette, dimensions, opacity, and declared seams."""
from pathlib import Path
import sys
from PIL import Image
ROOT=Path(__file__).resolve().parent
PALETTE=((0,0,0),(36,0,0),(73,36,0),(36,36,0),(109,73,0),(146,109,0),(182,146,36),(146,146,36),(0,36,0),(36,73,0),(73,109,0),(36,73,36),(73,109,73),(36,73,109),(36,109,146))
SPECS={"bg_mountains.png":((256,48),"x"),"bg_treeline.png":((256,24),"x"),"canopy_fill.png":((32,32),"xy"),"trunk.png":((8,48),"y"),"dirt_top.png":((32,16),"x"),"dirt_strata.png":((32,8),"x"),"water.png":((32,16),"x"),"ceiling.png":((32,16),"x"),"cave_fill.png":((32,32),"xy"),"cave_floor.png":((32,8),"x"),"ladder.png":((16,16),"y")}
def check(name,size,seams):
 e=[]; im=Image.open(ROOT/name).convert("RGBA")
 if im.size!=size:e.append(f"size {im.size}, expected {size}")
 data=set(im.getdata()); bad={(r,g,b) for r,g,b,a in data if a==255}-set(PALETTE)
 if bad:e.append(f"off-palette colors: {sorted(bad)}")
 if any(a not in (0,255) for *_,a in data):e.append("partial alpha")
 if name!="ladder.png" and any(a!=255 for *_,a in data):e.append("not opaque")
 p=im.load()
 if "x" in seams and any(p[0,y]!=p[-1,y] for y in range(im.height)):e.append("horizontal seam")
 if "y" in seams and any(p[x,0]!=p[x,-1] for x in range(im.width)):e.append("vertical seam")
 return e
def main():
 print("bgskin validation — exact fixed 15-color palette")
 failed=0
 for n,(s,z) in SPECS.items():
  e=check(n,s,z); failed+=bool(e); print(("FAIL " if e else "PASS ")+f"{n}: "+("; ".join(e) if e else f"{s[0]}x{s[1]}, palette OK, seams {z or 'n/a'}"))
 print(f"PASS preview.png: {Image.open(ROOT/'preview.png').size[0]}x{Image.open(ROOT/'preview.png').size[1]}")
 print(f"RESULT: {len(SPECS)-failed}/{len(SPECS)} textures passed")
 return bool(failed)
if __name__=="__main__":sys.exit(main())
