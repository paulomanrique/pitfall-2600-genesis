#!/usr/bin/env python3
"""Build-time asset generator.

Parses third_party/pitfall.asm (Thomas Jentzsch's commented disassembly,
romhacking.net doc 521 -- downloaded by tools/fetch_asm.ps1, gitignored) and
emits src/gen/assets.c / assets.h with:
  - Mega Drive 4bpp tiles for all sprites, digits and background patterns
    (2600 pixels doubled horizontally: 1 px -> 2 MD px),
  - the four CRAM palettes,
  - raw logic tables (jump curve, hole bounds, sound sequences, ...).

No original data is committed to git; this runs on the user's local copy.
Anchored on labels: a missing label is a hard error, never a silent skip.
"""
import re, sys, os
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
ASM = REPO / "third_party" / "pitfall.asm"
OUT_DIR = REPO / "src" / "gen"

SWITCHES = {"OPTIMIZE": 0, "FILL_OPT": 1, "SCREENSAVER": 1, "TRAINER": 0, "NTSC": 1}

# ---------------------------------------------------------------- parsing

class Asm:
    def __init__(self, text):
        self.equates = {}
        self.labels = {}      # name -> stream offset
        self.stream = bytearray()
        self.byte_exprs = []  # parallel to stream: raw expr strings (for <Name tables)
        self._parse(text)

    def _parse(self, text):
        cond = [True]   # IF/ELSE/ENDIF stack
        in_mac = False
        for raw in text.splitlines():
            line = raw.split(";", 1)[0].rstrip()
            if not line.strip():
                continue
            stripped = line.strip()
            up = stripped.upper()
            if up.startswith("MAC "):
                in_mac = True; continue
            if up == "ENDM":
                in_mac = False; continue
            if in_mac:
                continue
            if up.startswith("IF ") or up.startswith("IFCONST"):
                cond.append(all(cond) and self._cond(stripped[2:].strip()))
                continue
            if up == "ELSE":
                cond[-1] = (not cond[-1]) and all(cond[:-1]); continue
            if up == "ENDIF":
                cond.pop(); continue
            if not all(cond):
                continue
            # equate:  NAME = expr   (column 0)
            m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.+)$", line)
            if m and not line[0].isspace():
                self.equates[m.group(1)] = m.group(2).strip()
                continue
            # label at column 0 ("Name:", "Name", "Name SUBROUTINE")
            m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*):?(\s+SUBROUTINE)?\s*$", line)
            if m and not line[0].isspace():
                self.labels[m.group(1)] = len(self.stream)
                continue
            # data directives (may be indented)
            m = re.match(r"^\s*\.?(byte|word|ds)(\.w)?\s+(.*)$", line, re.I)
            if m:
                kind = m.group(1).lower()
                args = [a.strip() for a in m.group(3).split(",")]
                if kind == "ds":
                    n = self.eval(args[0])
                    val = self.eval(args[1]) if len(args) > 1 else 0
                    width = 2 if m.group(2) else 1
                    for _ in range(n * width):
                        self.stream.append(val & 0xFF)
                        self.byte_exprs.append(None)
                elif kind == "byte":
                    for a in args:
                        try:
                            v = self.eval(a)
                        except KeyError:
                            v = 0   # forward label ref -- value unused, size matters
                        self.stream.append(v & 0xFF)
                        self.byte_exprs.append(a)
                elif kind == "word":
                    for a in args:
                        try:
                            v = self.eval(a)
                        except KeyError:
                            v = 0   # forward label ref -- value unused, size matters
                        self.stream.append(v & 0xFF); self.byte_exprs.append(a)
                        self.stream.append((v >> 8) & 0xFF); self.byte_exprs.append(None)
                continue
            # anything else: code / directives we don't need

    def _cond(self, expr):
        m = re.match(r"^(.+?)\s*(!=|==?)\s*(.+)$", expr)
        if m:
            a, op, b = self.eval(m.group(1)), m.group(2), self.eval(m.group(3))
            return (a != b) if op == "!=" else (a == b)
        return bool(self.eval(expr))

    def eval(self, expr):
        expr = expr.strip()
        if expr.startswith("<"):
            return self._pyeval(expr[1:]) & 0xFF
        if expr.startswith(">"):
            return (self._pyeval(expr[1:]) >> 8) & 0xFF
        return self._pyeval(expr)

    def _pyeval(self, expr):
        e = expr.replace("[", "(").replace("]", ")")
        e = re.sub(r"\$([0-9a-fA-F]+)", lambda m: str(int(m.group(1), 16)), e)
        e = re.sub(r"%([01]+)", lambda m: str(int(m.group(1), 2)), e)
        names = {}
        for name in set(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", e)):
            names[name] = self._resolve(name)
        return eval(e, {"__builtins__": {}}, names)

    def _resolve(self, name):
        if name in self.equates:
            v = self.equates[name]
            if not isinstance(v, int):
                self.equates[name] = 0  # break recursion guard
                self.equates[name] = self.eval(v)
            return self.equates[name]
        if name in self.labels:
            return self.labels[name]
        if name in SWITCHES:
            return SWITCHES[name]
        raise KeyError(f"unresolved symbol: {name}")

    def get(self, label, count):
        if label not in self.labels:
            sys.exit(f"gen_assets: label '{label}' not found in {ASM.name} -- "
                     "mirror layout changed? Check tools/fetch_asm.ps1 source.")
        off = self.labels[label]
        if off + count > len(self.stream):
            sys.exit(f"gen_assets: label '{label}' + {count} exceeds data stream")
        return bytes(self.stream[off:off + count])

    def get_names(self, label, count):
        """Names of `.byte <Name` entries (for pointer tables)."""
        off = self.labels[label]
        out = []
        for i in range(count):
            e = self.byte_exprs[off + i]
            m = re.match(r"^<\s*([A-Za-z_][A-Za-z0-9_]*)", e or "")
            out.append(m.group(1) if m else None)
        return out

# ------------------------------------------------------------ TIA colors

# Approximate NTSC TIA palette entries for every value the game uses
# (verified/tweaked against Stella side-by-side; MD only keeps 3 bits/channel).
TIA_RGB = {
    0x00: (0, 0, 0),        0x04: (42, 42, 42),     0x06: (72, 72, 72),
    0x0C: (200, 200, 200),  0x0E: (240, 240, 240),
    0x10: (72, 44, 0),      0x12: (100, 64, 8),     0x13: (108, 70, 12),
    0x14: (124, 92, 20),    0x18: (196, 176, 60),   0x1E: (252, 224, 120),
    0x2E: (252, 188, 92),   0x3E: (252, 164, 124),
    0x42: (116, 24, 24),    0x48: (168, 60, 60),    0x4A: (224, 104, 120),
    0xA4: (64, 84, 184),    0xC8: (112, 180, 84),
    0xD0: (16, 76, 16),     0xD2: (24, 100, 24),    0xD6: (108, 184, 76),
}

def vdp_color(tia):
    r, g, b = TIA_RGB[tia]
    return ((b >> 5) << 9) | ((g >> 5) << 5) | ((r >> 5) << 1)

# palette layout (index -> TIA value); index 0 = transparent/backdrop
PAL0 = [0x00, 0xD6, 0xD2, 0x10, 0x18, 0x00, 0xA4, 0x14, 0x0C]          # background
PAL1 = [0x00, 0xD2, 0xC8, 0x4A, 0x12, 0x10, 0x13]                      # Harry+liana+branch
PAL2 = [0x00, 0x12, 0x10, 0x3E, 0x2E, 0x00, 0x04, 0x42, 0xD0, 0x06, 0x0E, 0x1E]  # objects
PAL3 = [0x00]                                                          # spare

# background palette indices (into PAL0)
BG = {"trans": 0, "green": 1, "leaves": 2, "wood": 3, "dirt": 4, "black": 5,
      "blue": 6, "brown": 7, "text": 8}

def pal_index(pal, tia):
    try:
        return pal.index(tia, 1)
    except ValueError:
        sys.exit(f"gen_assets: TIA color ${tia:02x} missing from palette {pal}")

# ------------------------------------------------------------- tile emit

class Tiles:
    def __init__(self):
        self.words = []   # u32 per tile row, 8 rows per tile
        self.count = 0
    def add_tile(self, pixels):
        """pixels: 8 rows x 8 cols of palette indices"""
        for row in pixels:
            w = 0
            for px in row:
                w = (w << 4) | (px & 0xF)
            self.words.append(w)
        self.count += 1
        return self.count - 1

def sprite_tiles(tiles, pat_bottom_up, col_bottom_up, pal, h_tiles):
    """2600 8px-wide sprite -> MD 16 x (8*h_tiles) sprite tiles (column-major).
    Returns first tile index. Rows beyond the pattern are blank."""
    H = h_tiles * 8
    rows = []
    n = len(pat_bottom_up)
    for r in range(H):
        i = n - 1 - r          # pattern stored bottom-up
        if 0 <= i < n:
            b = pat_bottom_up[i]
            c = pal_index(pal, col_bottom_up[i]) if b else 0
            row = []
            for bit in range(7, -1, -1):
                v = c if (b >> bit) & 1 else 0
                row += [v, v]
        else:
            row = [0] * 16
        rows.append(row)
    first = tiles.count
    for colt in range(2):                 # column-major tile order
        for rowt in range(h_tiles):
            px = [[rows[rowt * 8 + y][colt * 8 + x] for x in range(8)] for y in range(8)]
            tiles.add_tile(px)
    return first

def solid_tile(tiles, idx):
    return tiles.add_tile([[idx] * 8 for _ in range(8)])

def split_tile(tiles, top, bot, k):
    """8x8 tile: rows 0..k-1 = top color, rows k..7 = bottom color."""
    return tiles.add_tile([[top if y < k else bot] * 8 for y in range(8)])

def glyph_tiles(tiles, pat_bottom_up, fg, bg):
    """8x8 2600 glyph -> 16x8 MD (single scanline per row, like ShowDigits)
    = 2 tiles [L,R]."""
    rows = []
    for r in range(8):
        b = pat_bottom_up[7 - r]
        row = []
        for bit in range(7, -1, -1):
            v = fg if (b >> bit) & 1 else bg
            row += [v, v]
        rows.append(row)
    first = tiles.count
    for ct in range(2):
        px = [[rows[y][ct * 8 + x] for x in range(8)] for y in range(8)]
        tiles.add_tile(px)
    return first

# --------------------------------------------------------------- helpers

def tight_box(pat_bottom_up):
    """Pixel-tight box of a sprite pattern (patterns are stored bottom-up).
    Returns (x0, x1, topOfs, botOfs): x in bit columns (bit7 = column 0),
    line offsets from the sprite's top line. The 2600 collides per pixel;
    these boxes make the port's AABB match the drawn pixels."""
    n = len(pat_bottom_up)
    rows = [i for i, b in enumerate(pat_bottom_up) if b]
    if not rows:
        return (0, 0, 0, 0)
    ored = 0
    for b in pat_bottom_up:
        ored |= b
    x0 = min(7 - b for b in range(8) if (ored >> b) & 1)
    x1 = max(7 - b for b in range(8) if (ored >> b) & 1)
    return (x0, x1, (n - 1) - max(rows), (n - 1) - min(rows))

def pf_columns(b):
    """playfield byte written to PF0+PF1+PF2 -> 40 column bits (mirrored PF)."""
    left = []
    left += [(b >> (4 + i)) & 1 for i in range(4)]        # PF0 bits 4..7
    left += [(b >> (7 - i)) & 1 for i in range(8)]        # PF1 bits 7..0
    left += [(b >> i) & 1 for i in range(8)]              # PF2 bits 0..7
    return left + left[::-1]

def pf2_columns(b):
    """PF2 byte -> 16 column bits (cols 12..27 of the 40-col screen)."""
    left = [(b >> i) & 1 for i in range(8)]
    return left + left[::-1]

# ------------------------------------------------------------------ main

def main():
    if not ASM.exists():
        sys.exit(f"gen_assets: {ASM} missing -- run tools/fetch_asm.ps1 first")
    asm = Asm(ASM.read_text(encoding="utf-8", errors="replace"))

    g = asm.get
    tiles = Tiles()
    defines = {}   # NAME -> tile index

    # ---- sprite color tables
    runCol   = g("RunColTab", 22)     # [21] overlaps SoundTab ($13)
    climbCol = g("ClimbColTab", 22)
    wallCol  = g("WallColor", 16)     # 14 + RingColor overlap
    ringCol  = g("RingColor", 16)     # 2 + GoldBarColor overlap
    goldCol  = g("GoldBarColor", 17)[1:]   # used via <GoldBarColor+1
    objCols = {
        "LogColor": g("LogColor", 16), "FireColor": g("FireColor", 16),
        "CobraColor": g("CobraColor", 16), "CrocoColor": g("CrocoColor", 16),
        "MoneyBagColor": g("MoneyBagColor", 16), "ScorpionColor": g("ScorpionColor", 16),
        "WallColor": wallCol, "RingColor": ringCol,
        "GoldBarColor": goldCol, "SilverBarColor": g("SilverBarColor", 16),
    }

    # ---- Harry frames. Remaster: if remaster/harry/pose*.png exist (the
    # original 24x32 art set), build Harry from PNGs with PAL1 taken from
    # their shared palette; otherwise the faithful path renders the asm
    # patterns. Collision masks ALWAYS come from the asm patterns so
    # gameplay is identical either way.
    harry_boxes = []
    harry_pats = []
    # visual frame order consumed by render.c's harry_vis_frame()
    VIS_FRAMES = ([f"run{i}" for i in range(8)] +
                  ["stand0", "stand1", "jump_rise", "jump_apex", "jump_fall",
                   "land", "kneel", "swing0", "swing1"] +
                  [f"climb{i}" for i in range(4)])
    png_poses = [REPO / "remaster" / "harry" / f"{n}.png" for n in VIS_FRAMES]
    harry_png_mode = all(p.exists() for p in png_poses)
    for i in range(9):
        col = climbCol if i >= 7 else runCol
        data = g(f"Harry{i}", 22)
        harry_boxes.append(tight_box(data))
        harry_pats.append(data)
        original_tile = sprite_tiles(tiles, data, col, PAL1, 3)
        defines[f"GT_ORIG_HARRY{i}"] = original_tile
        if not harry_png_mode:
            defines[f"GT_HARRY{i}"] = original_tile
    pal1_words = None
    liana_idx = 5
    if harry_png_mode:
        from PIL import Image
        cols9 = []
        imgs = []
        for p in png_poses:
            im = Image.open(p).convert("RGBA")
            assert im.size == (24, 32), f"{p.name}: not 24x32"
            imgs.append(im)
            for px_ in im.getdata():
                if px_[3] >= 128:
                    c9 = (round(px_[0]/255*7), round(px_[1]/255*7), round(px_[2]/255*7))
                    if c9 not in cols9:
                        cols9.append(c9)
        # liana/branch wood: reuse the closest brown, else append one
        def dist(a, b): return sum((x-y)*(x-y) for x, y in zip(a, b))
        wood9 = (2, 1, 0)
        best = min(range(len(cols9)), key=lambda i2: dist(cols9[i2], wood9))
        if dist(cols9[best], wood9) > 3 and len(cols9) < 15:
            cols9.append(wood9)
            best = len(cols9) - 1
        assert len(cols9) <= 15, f"harry png palette has {len(cols9)} colors"
        liana_idx = best + 1
        pal1_words = [0] + [((b << 9) | (g_ << 5) | (r << 1))
                            for r, g_, b in cols9]
        vis_tiles = []
        for im in imgs:
            data_px = list(im.getdata())
            first = tiles.count
            for colt in range(3):                 # column-major 3x4 tiles
                for rowt in range(4):
                    px = []
                    for y in range(8):
                        row = []
                        for x in range(8):
                            c = data_px[(rowt*8 + y)*24 + colt*8 + x]
                            if c[3] < 128:
                                row.append(0)
                            else:
                                c9 = (round(c[0]/255*7), round(c[1]/255*7), round(c[2]/255*7))
                                row.append(cols9.index(c9) + 1)
                        px.append(row)
                    tiles.add_tile(px)
            vis_tiles.append(first)
        # legacy 9-pattern mapping (keeps harryFrameTile valid): air/kneel,
        # run 1-4, stand, swing, climb A/B
        legacy_map = [11, 0, 2, 4, 6, 8, 15, 17, 18]
        for i, v in enumerate(legacy_map):
            defines[f"GT_HARRY{i}"] = vis_tiles[v]
    defines["HARRY_PNG"] = 1 if harry_png_mode else 0
    defines["LIANA_PAL_IDX"] = liana_idx
    # rope shading color: darkest brown in the shared PNG palette
    liana_dark = liana_idx
    if harry_png_mode:
        dk = min(range(len(cols9)), key=lambda i2: dist(cols9[i2], (1, 0, 0)))
        liana_dark = dk + 1
    defines["LIANA_PAL_DARK"] = liana_dark

    # ---- ground/underground object frames (16 rows each)
    obj_frames = [
        ("GT_LOG0", "Log0", "LogColor"), ("GT_LOG1", "Log1", "LogColor"),
        ("GT_FIRE0", "Fire0", "FireColor"), ("GT_FIRE1", "Fire1", "FireColor"),
        ("GT_COBRA0", "Cobra0", "CobraColor"), ("GT_COBRA1", "Cobra1", "CobraColor"),
        ("GT_CROCO0", "Croco0", "CrocoColor"), ("GT_CROCO1", "Croco1", "CrocoColor"),
        ("GT_MONEY", "MoneyBag", "MoneyBagColor"),
        ("GT_SILVER0", "Bar0", "SilverBarColor"), ("GT_SILVER1", "Bar1", "SilverBarColor"),
        ("GT_GOLD0", "Bar0", "GoldBarColor"), ("GT_GOLD1", "Bar1", "GoldBarColor"),
        ("GT_RING", "Ring", "RingColor"),
        ("GT_SCORP0", "Scorpion0", "ScorpionColor"), ("GT_SCORP1", "Scorpion1", "ScorpionColor"),
        ("GT_WALL", "Wall", "WallColor"),
    ]
    obj_tiles = []
    obj_boxes = []
    obj_pats = []
    for name, pat, colname in obj_frames:
        data = g(pat, 16)
        defines[name] = sprite_tiles(tiles, data, objCols[colname], PAL2, 2)
        obj_tiles.append(defines[name])
        obj_boxes.append(tight_box(data))
        obj_pats.append(data)
    original_obj_tiles = list(obj_tiles)

    # ---- branches (drawn as sprite behind the canopy edge)
    # kernel draws BranchTab[8..1] top->bottom (strips joining into the fork),
    # so rows [1..8] are already bottom-up
    branch = g("BranchTab", 9)
    wood = asm.eval("BROWN") - 2
    defines["GT_ORIG_BRANCH"] = sprite_tiles(
        tiles, branch[1:9], bytes([wood]) * 8, PAL1, 2)
    if harry_png_mode:
        branch_pal = [None] * 16
        branch_pal[liana_idx] = wood        # route pal_index to the PNG brown
        defines["GT_BRANCH"] = sprite_tiles(tiles, branch[1:9], bytes([wood]) * 8,
                                            branch_pal, 2)
    else:
        defines["GT_BRANCH"] = defines["GT_ORIG_BRANCH"]

    # ---- solid background tiles
    for name, idx in [("GT_SOL_GREEN", BG["green"]), ("GT_SOL_LEAVES", BG["leaves"]),
                      ("GT_SOL_WOOD", BG["wood"]), ("GT_SOL_DIRT", BG["dirt"]),
                      ("GT_SOL_BLACK", BG["black"]), ("GT_SOL_BLUE", BG["blue"]),
                      ("GT_SOL_BROWN", BG["brown"])]:
        defines[name] = solid_tile(tiles, idx)

    # ---- canopy scallop tiles: 16 masks, 2 lines/PF row; gaps are
    # TRANSPARENT so branch sprites show through (plane B holds the green),
    # reproducing the TIA playfield-priority trick
    first = tiles.count
    for mask in range(16):
        px = []
        for r in range(4):
            c = BG["leaves"] if (mask >> r) & 1 else 0
            px += [[c] * 8, [c] * 8]
        tiles.add_tile(px)
    defines["GT_SCALLOP"] = first   # + column mask 0..15
    # trunk-column variant: the gaps show the tree wood behind the leaves
    # (the original's playfield priority keeps trunks brown up to the canopy)
    first = tiles.count
    for mask in range(16):
        px = []
        for r in range(4):
            c = BG["leaves"] if (mask >> r) & 1 else BG["wood"]
            px += [[c] * 8, [c] * 8]
        tiles.add_tile(px)
    defines["GT_SCALLOP_WOOD"] = first

    # remaster: 2x-stretched scallop (4 lines per PF row -> 16 lines over two
    # tile rows). Index: base + mask*2 + half (0 = rows 0-1, 1 = rows 2-3).
    def scallop2(bg):
        first2 = tiles.count
        for mask in range(16):
            for half in range(2):
                px = []
                for r in (half * 2, half * 2 + 1):
                    c = BG["leaves"] if (mask >> r) & 1 else bg
                    px += [[c] * 8] * 4
                tiles.add_tile(px)
        return first2
    defines["GT_SCALLOP2"] = scallop2(0)
    defines["GT_SCALLOP2_WOOD"] = scallop2(BG["wood"])

    # ---- vertical split tiles for the ground/pit/ceiling bands
    # order: pairs x direction x k(1..7)
    split_pairs = [("DIRT_BLACK", BG["dirt"], BG["black"]),
                   ("DIRT_BLUE", BG["dirt"], BG["blue"]),
                   ("BROWN_BLACK", BG["brown"], BG["black"])]
    for pname, a, b in split_pairs:
        firsts = []
        for k in range(1, 8):
            firsts.append(split_tile(tiles, a, b, k))      # a on top
        defines[f"GT_SPLIT_{pname}_TOP"] = firsts[0]       # k-1 indexes
        firsts = []
        for k in range(1, 8):
            firsts.append(split_tile(tiles, b, a, k))      # a on bottom
        defines[f"GT_SPLIT_{pname}_BOT"] = firsts[0]

    # ---- ladder tiles (brown rungs on black, 2-on/2-off). The ball sits at
    # 2600 x 78-81 (cycle-derived from ContKernel: RESBL ends cycle 45 ->
    # clock 135-68+4 = 71, then HMBL $90 moves it right 7; 4 clocks wide),
    # i.e. MD px 156-163: right half of tile col 19 + left half of col 20.
    def ladder_tile(left_half, floor):
        px = []
        for y in range(8):
            on = y in (0, 1, 4, 5)
            row = [BG["dirt"] if (floor and y == 7) else BG["black"]] * 8
            if on:
                for i in range(4):
                    row[i if left_half else 4 + i] = BG["brown"]
            px.append(row)
        return tiles.add_tile(px)
    defines["GT_LADDER_L"] = ladder_tile(False, False)  # rungs right half
    defines["GT_LADDER_R"] = ladder_tile(True, False)   # rungs left half
    defines["GT_LADDER_LF"] = ladder_tile(False, True)  # + cave floor line
    defines["GT_LADDER_RF"] = ladder_tile(True, True)

    # Source-derived HUD tiles are always retained for Original and Enhanced,
    # even when the Remaster pack replaces the active font and palettes.
    digit_names = ["Zero", "One", "Two", "Three", "Four", "Five", "Six", "Seven",
                   "Eight", "Nine", "DoublePoint", "Space"]
    original_digit_tiles = [
        glyph_tiles(tiles, g(name, 8), BG["text"], BG["leaves"])
        for name in digit_names
    ]
    original_lives_tiles = [
        glyph_tiles(tiles, bytes([pat] * 8), BG["text"], BG["leaves"])
        for pat in (0xA0, 0x80, 0x00)
    ]

    # ---- HUD digits (16x16, text on green) + colon + space + lives bars
    # ---- remaster background skin: textures from remaster/bgskin/ replace
    # the flat band tiles (render switches on the BGSKIN define). The skin
    # palette REPLACES PAL0; digit glyphs are baked accordingly below.
    BGSKIN_FILES = ["canopy_fill", "trunk", "dirt_top",
                    "dirt_strata", "water", "ceiling", "cave_fill",
                    "cave_floor", "ladder"]
    bg_dir = REPO / "remaster" / "bgskin"
    bgskin_mode = all((bg_dir / f"{f}.png").exists() for f in BGSKIN_FILES)
    defines["BGSKIN"] = 1 if bgskin_mode else 0
    pal0_words = None
    if bgskin_mode:
        from PIL import Image as _Im
        # 15 colors MEASURED from the reference mockup (sampled per region:
        # cave, soil, grass crust, canopy, distant forest, water)
        SKIN9 = [(0,0,0),(1,0,0),(2,1,0),(1,1,0),(3,2,0),(4,3,0),(5,4,1),
                 (4,4,1),(0,1,0),(1,2,0),(2,3,0),(1,2,1),(2,3,2),(1,2,3),
                 (1,3,4)]
        pal0_words = [0] + [((b << 9) | (g_ << 5) | (r << 1)) for r, g_, b in SKIN9]
        tex = {}
        for f in BGSKIN_FILES:
            im = _Im.open(bg_dir / f"{f}.png").convert("RGBA")
            tex[f] = (im.size, list(im.getdata()))

        def tpx(name, x, y):
            (w, h), d = tex[name]
            c = d[(y % h) * w + (x % w)]
            if c[3] < 128:
                return 0
            c9 = (round(c[0]/255*7), round(c[1]/255*7), round(c[2]/255*7))
            return SKIN9.index(c9) + 1

        def emit_region(name, x0, y0):
            """one 8x8 tile sampled from a texture at (x0,y0)"""
            return tiles.add_tile([[tpx(name, x0+x, y0+y) for x in range(8)]
                                   for y in range(8)])

        defines["GT_FOREST"] = tiles.count   # legacy slot, unused
        # canopy fill 4x4
        defines["GT_CANOPYT"] = tiles.count
        for r in range(4):
            for c in range(4):
                emit_region("canopy_fill", c*8, r*8)
        # scallop edges from the canopy texture (transparent / trunk-backed)
        def scallop_tex(bgname):
            first2 = tiles.count
            for mask in range(16):
                for half in range(2):
                    px = []
                    for i in range(8):
                        y = half*8 + i
                        row = []
                        for x in range(8):
                            if (mask >> (y // 4)) & 1:
                                row.append(tpx("canopy_fill", x, y))
                            elif bgname:
                                row.append(tpx(bgname, x, y))
                            else:
                                row.append(0)
                        px.append(row)
                    tiles.add_tile(px)
            return first2
        defines["GT_SCALLOPT"] = scallop_tex(None)
        defines["GT_SCALLOPT_WOOD"] = scallop_tex("trunk")
        # trunk column: 6 tiles
        defines["GT_TRUNKT"] = tiles.count
        for r in range(6):
            emit_region("trunk", 0, r*8)
        # dirt band (4x2), strata row, ceiling fade row
        defines["GT_DIRT_T"] = tiles.count
        for r in range(2):
            for c in range(4):
                emit_region("dirt_top", c*8, r*8)
        defines["GT_STRATA"] = tiles.count
        for c in range(4):
            emit_region("dirt_strata", c*8, 0)
        defines["GT_CEILF"] = tiles.count
        for c in range(4):
            emit_region("ceiling", c*8, 8)
        # water (4x2), cave fill (4x4), floor composites, ladder (2x2)
        defines["GT_WATERT"] = tiles.count
        for r in range(2):
            for c in range(4):
                emit_region("water", c*8, r*8)
        defines["GT_CAVET"] = tiles.count
        for r in range(4):
            for c in range(4):
                emit_region("cave_fill", c*8, r*8)
        defines["GT_FLOORA"] = tiles.count   # 6 cave lines + floor rows 0-1
        for c in range(4):
            tiles.add_tile([[tpx("cave_fill", c*8+x, y) for x in range(8)] for y in range(6)] +
                           [[tpx("cave_floor", c*8+x, y-6) for x in range(8)] for y in range(6, 8)])
        defines["GT_FLOORB"] = tiles.count   # floor rows 2-7 + 2 black lines
        for c in range(4):
            tiles.add_tile([[tpx("cave_floor", c*8+x, y+2) for x in range(8)] for y in range(6)] +
                           [[1]*8, [1]*8])
        defines["GT_LADDERT"] = tiles.count
        for r in range(2):
            for c in range(2):
                emit_region("ladder", c*8, r*8)
        # composed split tiles: dirt over water/black and the reverse.
        # band-line-correct: row15 covers texture lines 0-7, row16 lines 8-15
        def split_tex(kind, top):
            first2 = tiles.count
            for k in range(1, 8):
                px = []
                for y in range(8):
                    line = y if top else y + 8
                    dirt_side = (y < k) if top else (y >= k)
                    row = []
                    for x in range(8):
                        if dirt_side:
                            row.append(tpx("dirt_top", x, line))
                        elif kind == "water":
                            row.append(tpx("water", x, line))
                        else:
                            row.append(tpx("cave_fill", x, line))
                    px.append(row)
                tiles.add_tile(px)
            return first2
        defines["GT_SPLITW_TOP"] = split_tex("water", True)
        defines["GT_SPLITW_BOT"] = split_tex("water", False)
        defines["GT_SPLITK_TOP"] = split_tex("black", True)
        defines["GT_SPLITK_BOT"] = split_tex("black", False)

    # HUD glyphs sit on the DARK canopy green: the kernel leaves PF=$ff in
    # the leaves color through vblank and the score area, so the canopy
    # visually extends to the top of the screen
    # ---- props pack: HUD font (PAL0 white/grey/black), animated campfire,
    # brick wall and lives hat icon on PAL3 (their own shared palette)
    PROPS_FILES = ["font", "fire0", "fire1", "fire2", "fire3", "wall", "hat"]
    pr_dir = REPO / "remaster" / "props"
    props_mode = bgskin_mode and all((pr_dir / f"{f}.png").exists() for f in PROPS_FILES)
    defines["PROPS"] = 1 if props_mode else 0
    pal3_words = None
    if props_mode:
        from PIL import Image as _Im2
        def load_rgba(name):
            im = _Im2.open(pr_dir / f"{name}.png").convert("RGBA")
            return im.size, list(im.getdata())
        # shared PAL3 from fire+wall+hat
        p3 = []
        srcs = {}
        for f in PROPS_FILES[1:]:
            srcs[f] = load_rgba(f)
            for c in srcs[f][1]:
                if c[3] >= 128:
                    c9 = (round(c[0]/255*7), round(c[1]/255*7), round(c[2]/255*7))
                    if c9 not in p3:
                        p3.append(c9)
        assert len(p3) <= 15, f"props palette has {len(p3)} colors"
        pal3_words = [0] + [((b << 9) | (g_ << 5) | (r << 1)) for r, g_, b in p3]

        def png_tiles_cm(name, wt, ht):
            """column-major sprite tiles from a props png, PAL3 indexes"""
            (w, h), d = srcs[name]
            first2 = tiles.count
            for colt in range(wt):
                for rowt in range(ht):
                    px = []
                    for y in range(8):
                        row = []
                        for x in range(8):
                            c = d[(rowt*8+y)*w + colt*8+x]
                            if c[3] < 128:
                                row.append(0)
                            else:
                                c9 = (round(c[0]/255*7), round(c[1]/255*7), round(c[2]/255*7))
                                row.append(p3.index(c9) + 1)
                        px.append(row)
                    tiles.add_tile(px)
            return first2
        defines["GT_FIREV"] = png_tiles_cm("fire0", 2, 3)
        for f in ("fire1", "fire2", "fire3"):
            png_tiles_cm(f, 2, 3)
        defines["GT_WALLV"] = png_tiles_cm("wall", 2, 4)
        defines["GT_HATICON"] = tiles.count   # 2x2 map cells, row-major
        (hw, hh), hd = srcs["hat"]
        for rowt in range(2):
            for colt in range(2):
                px = []
                for y in range(8):
                    row = []
                    for x in range(8):
                        c = hd[(rowt*8+y)*hw + colt*8+x]
                        if c[3] < 128:
                            row.append(0)
                        else:
                            c9 = (round(c[0]/255*7), round(c[1]/255*7), round(c[2]/255*7))
                            row.append(p3.index(c9) + 1)
                    px.append(row)
                tiles.add_tile(px)
        # HUD font: 12 glyphs of 8x16 -> 2 tiles each (top, bottom). The
        # measured skin palette has no white/grey, so the font rides PAL3
        # (props) instead, appending the ink colors when there is room.
        def p3_idx(c9):
            if c9 in p3:
                return p3.index(c9) + 1
            if len(p3) < 15:
                p3.append(c9)
                pal3_words.append(((c9[2] << 9) | (c9[1] << 5) | (c9[0] << 1)))
                return len(p3)
            return 1 + min(range(len(p3)),
                           key=lambda k: sum((a-b)**2 for a, b in zip(p3[k], c9)))
        (fw, fh), fd = load_rgba("font")
        FONT_MAP = {(0,0,0): p3_idx((0,0,0)), (3,3,3): p3_idx((3,3,3)),
                    (7,7,7): p3_idx((7,7,7)), (5,5,1): p3_idx((5,5,1))}
        FONT_DEFAULT = FONT_MAP[(7,7,7)]
        defines["GT_FONT"] = tiles.count
        for gi in range(12):
            for half in range(2):
                px = []
                for y in range(8):
                    row = []
                    for x in range(8):
                        c = fd[(half*8+y)*fw + gi*8+x]
                        if c[3] < 128:
                            row.append(0)
                        else:
                            c9 = (round(c[0]/255*7), round(c[1]/255*7), round(c[2]/255*7))
                            row.append(FONT_MAP.get(c9, FONT_DEFAULT))
                    px.append(row)
                tiles.add_tile(px)

    # ---- objects pack: full creature/treasure reskin on a replaced PAL2,
    # plus the oil texture for tar/quicksand pools
    OBJ_FILES = ["log0", "log1", "log2", "log3", "cobra0", "cobra1",
                 "croc0", "croc1", "scorpion0", "scorpion1", "moneybag",
                 "silverbar", "goldbar", "ring", "oil"]
    ob_dir = REPO / "remaster" / "objects"
    objskin_mode = (bgskin_mode and props_mode and
                    all((ob_dir / f"{f}.png").exists() for f in OBJ_FILES))
    defines["OBJSKIN"] = 1 if objskin_mode else 0
    pal2_words = None
    if objskin_mode:
        from PIL import Image as _Im3
        osrc = {}
        p2 = []
        for f in OBJ_FILES:
            im = _Im3.open(ob_dir / f"{f}.png").convert("RGBA")
            osrc[f] = (im.size, list(im.getdata()))
            for c in osrc[f][1]:
                if c[3] >= 128:
                    c9 = (round(c[0]/255*7), round(c[1]/255*7), round(c[2]/255*7))
                    if c9 not in p2:
                        p2.append(c9)
        assert len(p2) <= 15, f"objects palette has {len(p2)} colors"
        pal2_words = [0] + [((b << 9) | (g_ << 5) | (r << 1)) for r, g_, b in p2]

        def obj_tiles_cm(name, wt, ht):
            (w, h), d = osrc[name]
            first2 = tiles.count
            for colt in range(wt):
                for rowt in range(ht):
                    px = []
                    for y in range(8):
                        row = []
                        for x in range(8):
                            c = d[(rowt*8+y)*w + colt*8+x]
                            if c[3] < 128:
                                row.append(0)
                            else:
                                c9 = (round(c[0]/255*7), round(c[1]/255*7), round(c[2]/255*7))
                                if c9 in p2:
                                    row.append(p2.index(c9) + 1)
                                else:   # picker candidates: snap to nearest
                                    row.append(1 + min(range(len(p2)), key=lambda k:
                                        sum((a-b)**2 for a, b in zip(p2[k], c9))))
                        px.append(row)
                    tiles.add_tile(px)
            return first2
        skin_obj = {}
        for f in ("log0", "log1", "cobra0", "cobra1", "scorpion0",
                  "scorpion1", "moneybag", "silverbar", "goldbar", "ring"):
            skin_obj[f] = obj_tiles_cm(f, 2, 2)
        croc_wt = osrc["croc0"][0][0] // 8       # 3 (24px) or 4 (32px) tiles
        skin_obj["croc0"] = obj_tiles_cm("croc0", croc_wt, 2)
        skin_obj["croc1"] = obj_tiles_cm("croc1", croc_wt, 2)
        defines["CROC_WT"] = croc_wt
        # candidate picker: remaster/objects/pick/<n>/croc{0,1}.png emit
        # contiguously (16 tiles per candidate) so a debug build can show
        # each candidate on a different croc copy for side-by-side choice
        pick_dir = ob_dir / "pick"
        picks = sorted(p for p in pick_dir.glob("*") if p.is_dir()) if pick_dir.exists() else []
        defines["CROC_PICK_N"] = len(picks)
        if picks:
            defines["GT_CROCPICK"] = tiles.count
            for pd in picks:
                for fn in ("croc0", "croc1"):
                    im = _Im3.open(pd / f"{fn}.png").convert("RGBA")
                    osrc[f"pick_{pd.name}_{fn}"] = (im.size, list(im.getdata()))
                    obj_tiles_cm(f"pick_{pd.name}_{fn}", croc_wt, 2)
        # 4-frame rolling-log animation, contiguous for GT_LOGV + f*4
        defines["GT_LOGV"] = tiles.count
        for f in ("log0", "log1", "log2", "log3"):
            obj_tiles_cm(f, 2, 2)
        # override objFrameTile entries (OF_* order). Fire and wall entries
        # are dummies: PROPS renders both from GT_FIREV/GT_WALLV instead.
        obj_tiles = [skin_obj["log0"], skin_obj["log1"],
                     skin_obj["log0"], skin_obj["log1"],          # fire dummies
                     skin_obj["cobra0"], skin_obj["cobra1"],
                     skin_obj["croc0"], skin_obj["croc1"],
                     skin_obj["moneybag"],
                     skin_obj["silverbar"], skin_obj["silverbar"],
                     skin_obj["goldbar"], skin_obj["goldbar"],
                     skin_obj["ring"],
                     skin_obj["scorpion0"], skin_obj["scorpion1"],
                     skin_obj["log0"]]                            # wall dummy
        # oil pool: MAP tiles drawn with PAL0, so oil colors are approximated
        # into the nearest skin-palette entries
        def skin_idx(c9):
            best, bd = 1, 999
            for i, sc in enumerate(SKIN9):
                d2 = sum((a-b)*(a-b) for a, b in zip(c9, sc))
                if d2 < bd:
                    best, bd = i + 1, d2
            return best
        (ow, oh), od = osrc["oil"]
        def opx0(x, y):
            c = od[(y % oh) * ow + (x % ow)]
            c9 = (round(c[0]/255*7), round(c[1]/255*7), round(c[2]/255*7))
            return skin_idx(c9)
        defines["GT_OILT"] = tiles.count
        for r in range(2):
            for c in range(4):
                tiles.add_tile([[opx0(c*8+x, r*8+y) for x in range(8)] for y in range(8)])
        def oil_split0(top):
            first2 = tiles.count
            for k in range(1, 8):
                px = []
                for y in range(8):
                    line = y if top else y + 8
                    dirt_side = (y < k) if top else (y >= k)
                    row = []
                    for x in range(8):
                        if dirt_side:
                            row.append(tpx("dirt_top", x, line))
                        else:
                            row.append(opx0(x, line))
                    px.append(row)
                tiles.add_tile(px)
            return first2
        defines["GT_SPLITO_TOP"] = oil_split0(True)
        defines["GT_SPLITO_BOT"] = oil_split0(False)

    # ---- parallax v2: Harry-driven layers (far mountains + mid treeline),
    # 256px horizontal period so any hscroll value is seam-free on the
    # 512px plane
    p2_files = ["bg_mountains", "bg_treeline"]
    parallax2 = bgskin_mode and all(
        (REPO / "remaster" / "bgskin" / f"{f}.png").exists() for f in p2_files)
    defines["PARALLAX2"] = 1 if parallax2 else 0
    if parallax2:
        from PIL import Image as _Im5
        for fname, dname, rows_n in (("bg_mountains", "GT_MOUNT", 6),
                                     ("bg_treeline", "GT_TREEL", 3)):
            im = _Im5.open(REPO / "remaster" / "bgskin" / f"{fname}.png").convert("RGBA")
            (pw, ph), pd = im.size, list(im.getdata())
            assert (pw, ph) == (256, rows_n * 8), f"{fname}: bad size {im.size}"
            def ppx(x, y):
                c = pd[(y % ph) * pw + (x % pw)]
                c9 = (round(c[0]/255*7), round(c[1]/255*7), round(c[2]/255*7))
                return SKIN9.index(c9) + 1 if c9 in SKIN9 else 4
            defines[dname] = tiles.count
            for r in range(rows_n):
                for c in range(32):
                    tiles.add_tile([[ppx(c*8+x, r*8+y) for x in range(8)]
                                    for y in range(8)])

    defines["MIST"] = 0

    hud_fg = 15 if bgskin_mode else BG["text"]   # white in the skin palette
    hud_bg = 2 if bgskin_mode else BG["leaves"]  # deep forest green
    for n in digit_names:
        defines[f"GT_{n.upper()}"] = glyph_tiles(tiles, g(n, 8), hud_fg, hud_bg)
    for lives, pat in [("GT_LIVES2", 0xA0), ("GT_LIVES1", 0x80), ("GT_LIVES0", 0x00)]:
        defines[lives] = glyph_tiles(tiles, bytes([pat] * 8), hud_fg, hud_bg)

    # ---- copyright bytes: 8 zero-pad (window can read before CopyRight0) + 96
    cr = bytes(8) + g("CopyRight0", 96)

    # ---- logic tables
    jumpTab   = g("JumpTab", 32)
    holeB     = g("HoleBoundsTab", 40)
    soundTab  = g("SoundTab", 90)
    treasMask = g("TreasureMask", 8)
    groundTyp = g("GroundTypeTab", 8)
    crocoTab  = g("CrocoTab", 8)
    lianaTab  = g("LianaTab", 8)
    ladderTab = g("LadderTab", 20)     # 12 + LianaTab overlap (kernel reads past)
    qsTab     = g("QuickSandTab", 6)   # 5 + overlap byte
    qsSize    = g("QuickSandSize", 5)
    nusizTab  = g("NuSize1Tab", 12)
    animTab   = g("AnimateTab", 13)
    pf2Pat    = g("PF2PatTab", 40)
    pf1Log    = g("PF1LogTab", 4)
    pf2Log    = g("PF2LogTab", 4)
    leaves    = g("PFLeavesTab", 16)

    # leaf column masks per treePat: bit r = PF row r set for that column
    leafMask = []
    for tp in range(4):
        cols = [0] * 40
        for r in range(4):
            bits = pf_columns(leaves[tp * 4 + r])
            for c in range(40):
                if bits[c]:
                    cols[c] |= 1 << r
        leafMask.append(cols)

    # trunk columns per treePat (PF1/PF2 single bits, plus mirrors) as tile cols
    trunkCols = []
    for tp in range(4):
        cols = []
        for c, bit in enumerate([(pf1Log[tp] >> (7 - i)) & 1 for i in range(8)]):
            if bit: cols.append(4 + c)
        for c, bit in enumerate([(pf2Log[tp] >> i) & 1 for i in range(8)]):
            if bit: cols.append(12 + c)
        cols += [39 - c for c in cols]
        trunkCols.append(sorted(cols))

    # remaster vertical layout: logic content line (2600 coords, HARRY_Y0
    # space) -> screen line. Gameplay stays in 2600 coordinates; only the
    # renderer stretches. Bands: (logic_start, logic_len, screen_start,
    # screen_len). HUD band (0-31) and copyright are gone; cave doubles.
    Y_BANDS = [
        (32, 24, 0, 32),      # canopy solid      x1.33
        (56, 8, 32, 16),      # scallop edge      x2
        (64, 48, 48, 72),     # jungle air        x1.5
        (112, 16, 120, 16),   # dirt/pits         x1
        (128, 16, 136, 16),   # underground ceil  x1
        (144, 32, 152, 64),   # cave              x2
        (176, 16, 216, 8),    # (tail, unused by sprites)
    ]
    ymap = [0] * 192
    for l in range(192):
        for ls, ll, ss, sl in Y_BANDS:
            if ls <= l < ls + ll:
                ymap[l] = min(223, ss + (l - ls) * sl // ll)
                break

    # TIA AUDC=1 is a 4-bit poly pulse train with ~53% duty -- effectively a
    # rough SQUARE at 31399.5/(f+1)/15 Hz. Two PSG mappings:
    #  - tia2psgTone: direct square tone (N = 3579545/(32*freq) ~ 53.43*(f+1));
    #    0 = fundamental below PSG range (use the noise path instead).
    #    Values within ~1 semitone of the floor are clamped to 1023.
    #  - tia2psg: ch2 value for the periodic-noise fallback (pitch = ch2/15),
    #    which reaches the low death-dirge notes.
    tia2psg = [min(1023, round(3579545 * (f + 1) / (32 * 31399.5))) for f in range(32)]
    tia2psgTone = []
    for f in range(32):
        n = round(53.43 * (f + 1))
        while n > 1023:
            n >>= 1          # octave-fold low notes into PSG range
        tia2psgTone.append(n)

    # The largest edition-specific scratch allocation follows the shared
    # pack: Original needs 44 liana tiles plus 24 copyright tiles.  Plane A's
    # name table begins at tile 1536, so fail here instead of allowing a later
    # art change to corrupt VRAM at runtime.
    max_runtime_tiles = 68
    assert tiles.count + max_runtime_tiles <= 1536, (
        f"combined edition assets need {tiles.count + max_runtime_tiles} tiles; "
        "plane A starts at tile 1536"
    )

    # ------------------------------------------------------------- emit
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    def c_bytes(name, data, type_="u8"):
        vals = ", ".join(str(b if type_ == "u8" else (b - 256 if b > 127 else b))
                         for b in data)
        return f"const {'s8' if type_ == 's8' else 'u8'} {name}[{len(data)}] = {{ {vals} }};\n"

    with open(OUT_DIR / "assets.h", "w", newline="\n") as h:
        h.write("/* GENERATED by tools/gen_assets.py -- do not edit, not committed */\n")
        h.write("#ifndef GEN_ASSETS_H\n#define GEN_ASSETS_H\n"
                "#ifdef HOST_TEST\n#include \"host_stub.h\"\n"
                "#else\n#include <genesis.h>\n#endif\n\n")
        for k, v in defines.items():
            h.write(f"#define {k} {v}\n")
        h.write(f"\n#define GFX_TILE_COUNT {tiles.count}\n")
        h.write("""
extern const u32 gfx_tiles[];
extern const u16 pal_full[64];
extern const u16 pal_original[64];
extern const s8  jumpTab[32];
extern const u8  holeBoundsTab[40];
extern const u8  soundTab[90];
extern const u8  treasureMask[8];
extern const u8  groundTypeTab[8];
extern const u8  crocoTab[8];
extern const u8  lianaTab[8];
extern const u8  ladderTab[20];
extern const u8  quickSandTab[6];
extern const u8  quickSandSize[5];
extern const u8  nusizTab[12];
extern const u8  animateTab[13];
extern const u8  pf2PatTab[40];
extern const u8  leafMask[4][40];
extern const u8  trunkCols[4][8];
extern const u8  trunkColCnt[4];
extern const u8  crBytes[104];
extern const u16 tia2psg[32];
extern const u16 tia2psgTone[32];
extern const u8  yMapTab[192];
extern const u16 harryFrameTile[9];
extern const u16 harryVisTile[21];
extern const u16 objFrameTile[17];
extern const u16 origHarryFrameTile[9];
extern const u16 objFrameTileOriginal[17];
extern const u16 origDigitTile[12];
extern const u16 origLivesTile[3];
extern const u8  objBoxTab[17][4];
extern const u8  harryBoxTab[9][4];
extern const u8  harryPat[9][22];
extern const u8  harryPatR[9][22];
extern const u8  objPat[17][16];
extern const u8  objPatR[17][16];
#endif
""")

    with open(OUT_DIR / "assets.c", "w", newline="\n") as c:
        c.write("/* GENERATED by tools/gen_assets.py -- do not edit, not committed */\n")
        c.write('#include "assets.h"\n\n')
        c.write(f"const u32 gfx_tiles[{len(tiles.words)}] = {{\n")
        for i in range(0, len(tiles.words), 8):
            c.write("  " + ", ".join(f"0x{w:08x}" for w in tiles.words[i:i+8]) + ",\n")
        c.write("};\n\n")
        pal = [0] * 64
        for base, p in [(0, PAL0), (16, PAL1), (32, PAL2), (48, PAL3)]:
            for i, tia in enumerate(p):
                pal[base + i] = vdp_color(tia)
        c.write("const u16 pal_original[64] = { " +
                ", ".join(f"0x{v:04x}" for v in pal) + " };\n\n")
        if pal1_words:                       # remaster: PAL1 from the PNG set
            for i, w in enumerate(pal1_words):
                pal[16 + i] = w
        if pal0_words:                       # remaster: PAL0 from the bg skin
            for i, w in enumerate(pal0_words):
                pal[i] = w
        if pal3_words:                       # remaster: PAL3 for the props
            for i, w in enumerate(pal3_words):
                pal[48 + i] = w
        if pal2_words:                       # remaster: PAL2 from the objects pack
            for i, w in enumerate(pal2_words):
                pal[32 + i] = w
        c.write("const u16 pal_full[64] = { " + ", ".join(f"0x{v:04x}" for v in pal) + " };\n\n")
        c.write(c_bytes("jumpTab", jumpTab, "s8").replace("const s8", "const s8 "))
        c.write(c_bytes("holeBoundsTab", holeB))
        c.write(c_bytes("soundTab", soundTab))
        c.write(c_bytes("treasureMask", treasMask))
        c.write(c_bytes("groundTypeTab", groundTyp))
        c.write(c_bytes("crocoTab", crocoTab))
        c.write(c_bytes("lianaTab", lianaTab))
        c.write(c_bytes("ladderTab", ladderTab))
        c.write(c_bytes("quickSandTab", qsTab))
        c.write(c_bytes("quickSandSize", qsSize))
        c.write(c_bytes("nusizTab", nusizTab))
        c.write(c_bytes("animateTab", animTab))
        c.write(c_bytes("pf2PatTab", pf2Pat))
        c.write("const u8 leafMask[4][40] = {\n")
        for tp in range(4):
            c.write("  { " + ", ".join(str(v) for v in leafMask[tp]) + " },\n")
        c.write("};\n")
        c.write("const u8 trunkCols[4][8] = {\n")
        for tp in range(4):
            padded = (trunkCols[tp] + [0] * 8)[:8]
            c.write("  { " + ", ".join(str(v) for v in padded) + " },\n")
        c.write("};\n")
        c.write("const u8 trunkColCnt[4] = { " +
                ", ".join(str(len(t)) for t in trunkCols) + " };\n")
        c.write(c_bytes("crBytes", cr))
        c.write("const u16 tia2psg[32] = { " + ", ".join(str(v) for v in tia2psg) + " };\n")
        c.write("const u16 tia2psgTone[32] = { " + ", ".join(str(v) for v in tia2psgTone) + " };\n")
        c.write("const u8 yMapTab[192] = {\n")
        for i in range(0, 192, 16):
            c.write("  " + ", ".join(str(v) for v in ymap[i:i+16]) + ",\n")
        c.write("};\n")
        c.write("const u16 harryFrameTile[9] = { " +
                ", ".join(str(defines[f"GT_HARRY{i}"]) for i in range(9)) + " };\n")
        c.write("const u16 origHarryFrameTile[9] = { " +
                ", ".join(str(defines[f"GT_ORIG_HARRY{i}"]) for i in range(9)) + " };\n")
        if harry_png_mode:
            c.write("const u16 harryVisTile[21] = { " +
                    ", ".join(str(v) for v in vis_tiles) + " };\n")
        else:
            c.write("const u16 harryVisTile[21] = { " +
                    ", ".join(str(defines[f"GT_HARRY{i}"]) for i in
                              [0,1,2,3,4,1,2,3, 5,5, 0,0,0, 5, 0, 6,6, 7,8,7,8]) + " };\n")
        c.write("const u16 objFrameTile[17] = { " +
                ", ".join(str(t) for t in obj_tiles) + " };\n")
        c.write("const u16 objFrameTileOriginal[17] = { " +
                ", ".join(str(t) for t in original_obj_tiles) + " };\n")
        c.write("const u16 origDigitTile[12] = { " +
                ", ".join(str(t) for t in original_digit_tiles) + " };\n")
        c.write("const u16 origLivesTile[3] = { " +
                ", ".join(str(t) for t in original_lives_tiles) + " };\n")
        c.write("const u8 objBoxTab[17][4] = {\n")
        for b in obj_boxes:
            c.write("  { %d, %d, %d, %d },\n" % b)
        c.write("};\n")
        c.write("const u8 harryBoxTab[9][4] = {\n")
        for b in harry_boxes:
            c.write("  { %d, %d, %d, %d },\n" % b)
        c.write("};\n")
        # raw patterns (and mirrored copies) for TIA-style pixel collision
        rev = [int(f"{b:08b}"[::-1], 2) for b in range(256)]
        def pat_table(cname, pats, h):
            c.write(f"const u8 {cname}[{len(pats)}][{h}] = {{\n")
            for p in pats:
                c.write("  { " + ", ".join(str(b) for b in p) + " },\n")
            c.write("};\n")
        pat_table("harryPat", harry_pats, 22)
        pat_table("harryPatR", [[rev[b] for b in p] for p in harry_pats], 22)
        pat_table("objPat", obj_pats, 16)
        pat_table("objPatR", [[rev[b] for b in p] for p in obj_pats], 16)

    print(f"gen_assets: {tiles.count} tiles, {len(asm.stream)} data bytes parsed -> src/gen/")

if __name__ == "__main__":
    main()
