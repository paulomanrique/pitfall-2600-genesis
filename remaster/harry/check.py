"""Validate Harry by the largest 8-connected opaque component."""
from pathlib import Path
from PIL import Image

ROOT=Path(__file__).resolve().parent
NAMES=([f"run{i}.png" for i in range(8)]+["stand0.png","stand1.png","jump_rise.png",
       "jump_apex.png","jump_fall.png","land.png","kneel.png","swing0.png","swing1.png"]+
       [f"climb{i}.png" for i in range(4)])
HEIGHTS={name:(30,32) for name in NAMES}; HEIGHTS.update({"land.png":(27,30),"kneel.png":(24,27)})
GROUNDED={*[f"run{i}.png" for i in range(8)],"stand0.png","stand1.png","land.png","kneel.png",*[f"climb{i}.png" for i in range(4)]}
VALID={0,36,73,109,146,182,219,255}

def components(im):
    remaining={(x,y) for y in range(im.height) for x in range(im.width) if im.getpixel((x,y))[3]}
    groups=[]
    while remaining:
        todo=[remaining.pop()]; group=set(todo)
        while todo:
            x,y=todo.pop()
            for yy in range(max(0,y-1),min(im.height,y+2)):
                for xx in range(max(0,x-1),min(im.width,x+2)):
                    if (xx,yy) in remaining:
                        remaining.remove((xx,yy)); group.add((xx,yy)); todo.append((xx,yy))
        groups.append(group)
    return sorted(groups,key=len,reverse=True)

def main():
    failures=[]; palette=set()
    for name in NAMES:
        im=Image.open(ROOT/name).convert("RGBA"); groups=components(im)
        if im.size!=(24,32): failures.append(f"{name}: canvas {im.size}")
        if not groups: failures.append(f"{name}: empty"); continue
        main=groups[0]; xs=[x for x,y in main]; ys=[y for x,y in main]
        x0,y0,x1,y1=min(xs),min(ys),max(xs)+1,max(ys)+1
        width,height=x1-x0,y1-y0; base=y1-1; count=len(main)
        trunks=[]
        for canvas_y in range(10,21):
            row=[x for x,y in main if y==canvas_y]
            if row: trunks.append(max(row)-min(row)+1)
        trunk=max(trunks,default=0); loose=sum(len(g) for g in groups[1:])
        colors={im.getpixel(p)[:3] for p in main}; palette|=colors
        lo,hi=HEIGHTS[name]
        if not lo<=height<=hi: failures.append(f"{name}: figure height {height}, expected {lo}..{hi}")
        if not 12<=width<=22: failures.append(f"{name}: figure width {width}, expected 12..22")
        if not 200<=count<=300: failures.append(f"{name}: pixels {count}, expected 200..300")
        if not 9<=trunk<=12: failures.append(f"{name}: trunk {trunk}, expected 9..12")
        if loose: failures.append(f"{name}: {loose} loose pixels in {len(groups)-1} secondary components")
        if name in GROUNDED and base!=31: failures.append(f"{name}: base y{base}, expected y31")
        print(f"{name}: figure {width}x{height}, base y{base}, pixels {count}, trunk {trunk}, loose {loose}")
    if len(palette)>15: failures.append(f"shared palette {len(palette)}, expected <=15")
    if any(channel not in VALID for color in palette for channel in color): failures.append("non-MD color")
    if failures:
        print("FAIL"); [print(" -",f) for f in failures]; raise SystemExit(1)
    print(f"PASS: 21 connected figures; shared palette {len(palette)}/15")

if __name__=="__main__": main()
