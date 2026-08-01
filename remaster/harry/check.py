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
FOOT_RANGES={0:(14,22),1:(9,13),2:(1,7),3:(9,13),4:(14,22),5:(9,13),6:(1,7),7:(9,13)}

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
    run_centers=[]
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
        cadence=""
        if name.startswith('run'):
            frame=int(name[3]); feet=[x for x,y in main if 28<=y<=31]
            opening=max(feet)-min(feet)+1 if feet else 0
            lo_f,hi_f=FOOT_RANGES[frame]
            if not lo_f<=opening<=hi_f: failures.append(f"{name}: foot opening {opening}, expected {lo_f}..{hi_f}")
            torso_x=[x for x,y in main if 10<=y<=20]
            center=(min(torso_x)+max(torso_x))/2; run_centers.append((name,center))
            cadence=f", feet {opening}, torso center {center:.1f}"
        print(f"{name}: figure {width}x{height}, base y{base}, pixels {count}, trunk {trunk}, loose {loose}{cadence}")
    for (left,ca),(right,cb) in zip(run_centers,run_centers[1:]):
        if abs(ca-cb)>2: failures.append(f"{left}->{right}: torso center shift {abs(ca-cb):.1f}, expected <=2")
    if len(palette)>15: failures.append(f"shared palette {len(palette)}, expected <=15")
    if any(channel not in VALID for color in palette for channel in color): failures.append("non-MD color")
    if failures:
        print("FAIL"); [print(" -",f) for f in failures]; raise SystemExit(1)
    print(f"PASS: 21 connected figures; shared palette {len(palette)}/15")

if __name__=="__main__": main()
