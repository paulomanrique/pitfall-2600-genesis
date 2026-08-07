#!/usr/bin/env python3
"""Pack full-colour 4x PC assets from the remaster source sheets.

Reuses the Mega Drive pipeline's cell cuts, grids, names, and feet-bottom
anchoring from remaster/reference/build_remaster_assets.py — but skips
palette quantization and colour reduction. Output is assets/pc/atlas.png
(+ atlas.json + preview.png).

Deterministic: same inputs + same Pillow version => identical bytes.
"""
from __future__ import annotations

import json
import math
import struct
import zlib
import colorsys
from collections import deque
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
REF = ROOT / "remaster" / "reference"
SRC = REF / "sprites" / "sources"
LAYERS = REF / "background-layers"
OUT = ROOT / "assets" / "pc"
SCALE = 4
PAD = 1  # transparent padding between atlas frames

# These are the frames whose geometry was corrected after the full-colour
# chroma sheets were rendered.  The committed Mega Drive frame supplies the
# authoritative pose/silhouette; the sheet cut still supplies its colour and
# high-frequency detail.  Keep this list deliberately narrow: the other 29
# frames already agree with their Mega Drive counterparts.
CORRECTED_GEOMETRY = {
    *(('harry', f'run{i}') for i in range(8)),
    ('harry', 'stand0'),
    ('harry', 'stand1'),
    ('harry', 'jump_rise'),
    ('harry', 'jump_apex'),
    ('harry', 'jump_fall'),
    ('harry', 'land'),
    ('harry', 'kneel'),
    ('harry', 'climb2'),
    ('objects', 'croc0'),
    ('objects', 'croc1'),
    ('objects', 'ring'),
    ('objects', 'oil'),
    ('props', 'fire0'),
    ('props', 'fire3'),
    ('props', 'wall'),
    ('bgskin', 'ladder'),
}

# ---------------------------------------------------------------------------
# Pure helpers mirrored from build_remaster_assets.py (do NOT import that
# module — it rebuilds Mega Drive packs as a side effect of import).
# ---------------------------------------------------------------------------


def chroma_cell(sheet: Image.Image, cols: int, rows: int, index: int) -> Image.Image:
    """Cut a grid cell and drop the magenta chroma key (rr>180, b>150, g<100)."""
    w, h = sheet.size
    c, r = index % cols, index // cols
    box = (
        round(c * w / cols),
        round(r * h / rows),
        round((c + 1) * w / cols),
        round((r + 1) * h / rows),
    )
    im = sheet.crop(box).convert("RGBA")
    px = im.load()
    for y in range(im.height):
        for x in range(im.width):
            rr, g, b, _ = px[x, y]
            px[x, y] = (rr, g, b, 0 if rr > 180 and b > 150 and g < 100 else 255)
    bbox = im.getchannel("A").getbbox()
    if not bbox:
        raise RuntimeError(f"empty cell {index}")
    return im.crop(bbox)


def force_seam(im: Image.Image, axes: str) -> Image.Image:
    """Make opposite edges match so the tile still wraps after scaling."""
    p = im.load()
    if "x" in axes:
        for y in range(im.height):
            p[im.width - 1, y] = p[0, y]
    if "y" in axes:
        for x in range(im.width):
            p[x, im.height - 1] = p[x, 0]
    return im


def fit_sprite_fullcolor(
    source: Image.Image,
    size: tuple[int, int],
    max_content: tuple[int, int] | None = None,
) -> tuple[Image.Image, int, int]:
    """Scale source into a canvas with feet on the bottom row, centred in X.

    Same geometry as build_remaster_assets.fit_sprite, but keeps full colour
    and the LANCZOS alpha channel (no palette, no alpha threshold).
    Returns (canvas, content_x, content_y).
    """
    tw, th = size
    mw, mh = max_content or (tw, th)
    scale = min(mw / source.width, mh / source.height)
    nw = max(1, round(source.width * scale))
    nh = max(1, round(source.height * scale))
    scaled = source.resize((nw, nh), Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA", size, (0, 0, 0, 0))
    x, y = (tw - nw) // 2, th - nh
    canvas.alpha_composite(scaled, (x, y))
    return sanitize_alpha(canvas), x, y


def _rgba_pixels(im: Image.Image):
    """Yield (r,g,b,a) tuples without relying on deprecated Image.getdata()."""
    raw = im.tobytes()
    for i in range(0, len(raw), 4):
        yield raw[i], raw[i + 1], raw[i + 2], raw[i + 3]


def sanitize_alpha(im: Image.Image) -> Image.Image:
    """Zero RGB on fully-transparent pixels so PNG output is deterministic."""
    data = []
    for r, g, b, a in _rgba_pixels(im):
        if a == 0:
            data.append((0, 0, 0, 0))
        else:
            data.append((r, g, b, a))
    out = Image.new("RGBA", im.size)
    out.putdata(data)
    return out


def fill_transparent_rgb(im: Image.Image) -> Image.Image:
    """Extend the nearest opaque colour through transparent pixels.

    Geometry correction maps an old pose's texture into a new silhouette.
    Without this colour extension, newly positioned arms, legs, and jaws can
    land on transparent holes from the old pose.  A deterministic four-way
    flood gives every pixel a nearby source colour while leaving alpha alone.
    """
    im = im.convert("RGBA")
    width, height = im.size
    rgba = list(_rgba_pixels(im))
    owner = [-1] * (width * height)
    todo: deque[int] = deque()
    for index, (_, _, _, alpha) in enumerate(rgba):
        if alpha:
            owner[index] = index
            todo.append(index)
    if not todo:
        raise RuntimeError("cannot extend colour from an empty image")

    while todo:
        index = todo.popleft()
        x, y = index % width, index // width
        for neighbour in (
            index - 1 if x else -1,
            index + 1 if x + 1 < width else -1,
            index - width if y else -1,
            index + width if y + 1 < height else -1,
        ):
            if neighbour >= 0 and owner[neighbour] < 0:
                owner[neighbour] = owner[index]
                todo.append(neighbour)

    filled = Image.new("RGBA", im.size)
    filled.putdata(
        [(*rgba[source][:3], rgba[index][3]) for index, source in enumerate(owner)]
    )
    return filled


def geometry_correct_fullcolor(
    sheet_frame: Image.Image, pack: str, name: str
) -> Image.Image:
    """Re-pose a full-colour sheet frame through the shipped MD stencil.

    The stencil is enlarged with hard 4x coverage so reducing with a BOX
    filter reconstructs the exact MD silhouette.  A small inward-only blur
    softens PC-scale edges without adding pixels outside that silhouette.
    MD colours act as a semantic guide (skin stays skin, trousers stay green),
    while value, saturation variation, and a small colour contribution come
    from the high-resolution sheet texture.
    """
    if (pack, name) not in CORRECTED_GEOMETRY:
        return sheet_frame

    md_path = ROOT / "remaster" / pack / f"{name}.png"
    if not md_path.exists():
        raise RuntimeError(f"missing geometry stencil: {md_path}")
    md = Image.open(md_path).convert("RGBA")
    expected_size = (md.width * SCALE, md.height * SCALE)
    if sheet_frame.size != expected_size:
        raise RuntimeError(
            f"{pack}/{name}: PC canvas {sheet_frame.size}, expected {expected_size}"
        )

    md_bbox = md.getchannel("A").getbbox()
    source_bbox = sheet_frame.getchannel("A").getbbox()
    if not md_bbox or not source_bbox:
        raise RuntimeError(f"{pack}/{name}: empty source or stencil")

    x0, y0, x1, y1 = md_bbox
    target_size = ((x1 - x0) * SCALE, (y1 - y0) * SCALE)
    texture = sheet_frame.crop(source_bbox).resize(
        target_size, Image.Resampling.LANCZOS
    )
    texture = fill_transparent_rgb(texture)

    # The guide is colour-filled before enlargement to avoid dark fringes at
    # transparent MD pixels.  Nearest enlargement keeps each semantic colour
    # attached to the corrected limb/jaw that owns it.
    guide = fill_transparent_rgb(md).resize(expected_size, Image.Resampling.NEAREST)
    texture_canvas = Image.new("RGBA", expected_size, (0, 0, 0, 0))
    texture_canvas.paste(texture, (x0 * SCALE, y0 * SCALE))
    texture_canvas = fill_transparent_rgb(texture_canvas)

    hard_alpha = md.getchannel("A").point(lambda value: 255 if value else 0)
    hard_alpha = hard_alpha.resize(expected_size, Image.Resampling.NEAREST)
    soft_alpha = hard_alpha.filter(ImageFilter.GaussianBlur(radius=0.65))
    # Multiplication clamps the blur to the exact enlarged stencil: smoothing
    # happens only inward and cannot grow the geometry by a pixel.
    soft_alpha = ImageChops.multiply(soft_alpha, hard_alpha)

    guide_pixels = list(_rgba_pixels(guide))
    texture_pixels = list(_rgba_pixels(texture_canvas))
    alpha_pixels = list(soft_alpha.tobytes())
    output = []
    for guide_px, texture_px, alpha in zip(
        guide_pixels, texture_pixels, alpha_pixels
    ):
        gr, gg, gb, _ = guide_px
        sr, sg, sb, _ = texture_px
        gh, gs, gv = colorsys.rgb_to_hsv(gr / 255, gg / 255, gb / 255)
        _, ss, sv = colorsys.rgb_to_hsv(sr / 255, sg / 255, sb / 255)

        # Preserve the MD part colour, but let the source texture drive light
        # and shade at PC resolution.  The small raw-colour blend prevents the
        # result from collapsing back to the 15-colour console palette.
        saturation = min(1.0, gs * 0.72 + ss * 0.28)
        value = min(1.0, gv * (0.55 + 0.90 * sv))
        rr, rg, rb = colorsys.hsv_to_rgb(gh, saturation, value)
        output.append(
            (
                round((rr * 0.86 + sr / 255 * 0.14) * 255),
                round((rg * 0.86 + sg / 255 * 0.14) * 255),
                round((rb * 0.86 + sb / 255 * 0.14) * 255),
                alpha,
            )
        )

    corrected = Image.new("RGBA", expected_size)
    corrected.putdata(output)
    return sanitize_alpha(corrected)


def bg_tile_fullcolor(
    source: Path,
    crop: tuple[int, int, int, int],
    size: tuple[int, int],
    axes: str = "x",
    keep_alpha: bool = False,
) -> Image.Image:
    """Crop + LANCZOS-resize a background tile at full colour, then fix seams."""
    im = Image.open(source).convert("RGBA").crop(crop).resize(size, Image.Resampling.LANCZOS)
    if not keep_alpha:
        im.putdata([(r, g, b, 255) for r, g, b, a in _rgba_pixels(im)])
    return sanitize_alpha(force_seam(im, axes))


def next_pot(n: int) -> int:
    p = 1
    while p < n:
        p *= 2
    return p


def save_png_deterministic(im: Image.Image, path: Path) -> None:
    """Write a deterministic RGBA PNG (fixed zlib level, no ancillary noise)."""
    im = im.convert("RGBA")
    w, h = im.size
    raw = b"".join(
        b"\x00" + bytes(im.crop((0, y, w, y + 1)).tobytes()) for y in range(h)
    )
    compressed = zlib.compress(raw, level=9)

    def chunk(tag: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + tag
            + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)  # 8-bit RGBA
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", compressed)
        + chunk(b"IEND", b"")
    )


# ---------------------------------------------------------------------------
# Frame definitions — names/grids/sizes mirror the Mega Drive packer.
# ---------------------------------------------------------------------------

HARRY_NAMES = [
    *[f"run{i}" for i in range(8)],
    "stand0",
    "stand1",
    "jump_rise",
    "jump_apex",
    "jump_fall",
    "land",
    "kneel",
    "swing0",
    "swing1",
    *[f"climb{i}" for i in range(4)],
]
# MD canvas (24,32), max_content (20,32)
HARRY_MD = (24, 32)
HARRY_MAX = (20, 32)

OBJECT_NAMES = [
    *[f"log{i}" for i in range(4)],
    "cobra0",
    "cobra1",
    "croc0",
    "croc1",
    "scorpion0",
    "scorpion1",
    "moneybag",
    "silverbar",
    "goldbar",
    "ring",
    "oil",
]


def object_md_size(name: str) -> tuple[int, int]:
    return (32, 16) if name.startswith("croc") or name == "oil" else (16, 16)


PROP_SPECS = [
    ("fire0", (16, 24)),
    ("fire1", (16, 24)),
    ("fire2", (16, 24)),
    ("fire3", (16, 24)),
    ("wall", (16, 32)),
    ("hat", (16, 16)),
]

# Background tiles: (name, md_size, builder kwargs handled in build_bg)
BG_NAMES = [
    "canopy_fill",
    "trunk",
    "dirt_top",
    "dirt_strata",
    "cave_fill",
    "cave_floor",
    "water",
    "ladder",
    "ceiling",
    "bg_mountains",
    "bg_treeline",
]


# ---------------------------------------------------------------------------
# Build frames
# ---------------------------------------------------------------------------


def build_harry() -> list[dict]:
    sheet = Image.open(SRC / "harry-sheet-chroma.png").convert("RGBA")
    frames = []
    tw, th = HARRY_MD[0] * SCALE, HARRY_MD[1] * SCALE
    mw, mh = HARRY_MAX[0] * SCALE, HARRY_MAX[1] * SCALE
    for i, name in enumerate(HARRY_NAMES):
        cell = chroma_cell(sheet, 7, 3, i)
        canvas, cx, cy = fit_sprite_fullcolor(cell, (tw, th), (mw, mh))
        canvas = geometry_correct_fullcolor(canvas, "harry", name)
        frames.append(
            {
                "name": name,
                "pack": "harry",
                "image": canvas,
                "md_w": HARRY_MD[0],
                "md_h": HARRY_MD[1],
                "content_x": cx,
                "content_y": cy,
            }
        )
    return frames


def build_objects() -> list[dict]:
    sheet = Image.open(SRC / "objects-sheet-chroma.png").convert("RGBA")
    log_sheet = Image.open(SRC / "logs-wheel-sheet-chroma.png").convert("RGBA")
    frames = []
    for i, name in enumerate(OBJECT_NAMES):
        md_w, md_h = object_md_size(name)
        tw, th = md_w * SCALE, md_h * SCALE
        if name.startswith("log"):
            # Override with wheel/front-face logs (same as MD pipeline).
            log_i = int(name[-1])
            cell = chroma_cell(log_sheet, 4, 1, log_i)
            max_c = (14 * SCALE, 14 * SCALE)
        else:
            cell = chroma_cell(sheet, 5, 3, i)
            max_c = (tw, th)
        canvas, cx, cy = fit_sprite_fullcolor(cell, (tw, th), max_c)
        canvas = geometry_correct_fullcolor(canvas, "objects", name)
        if name == "oil":
            # Horizontally repeatable hazard — match opposite X edges.
            canvas = force_seam(canvas, "x")
            canvas = sanitize_alpha(canvas)
        frames.append(
            {
                "name": name,
                "pack": "objects",
                "image": canvas,
                "md_w": md_w,
                "md_h": md_h,
                "content_x": cx,
                "content_y": cy,
            }
        )
    return frames


def build_props() -> list[dict]:
    sheet = Image.open(SRC / "props-sheet-chroma.png").convert("RGBA")
    frames = []
    for i, (name, md_size) in enumerate(PROP_SPECS):
        md_w, md_h = md_size
        tw, th = md_w * SCALE, md_h * SCALE
        cell = chroma_cell(sheet, 3, 2, i)
        canvas, cx, cy = fit_sprite_fullcolor(cell, (tw, th), (tw, th))
        canvas = geometry_correct_fullcolor(canvas, "props", name)
        if name == "wall":
            canvas = force_seam(canvas, "y")
            canvas = sanitize_alpha(canvas)
        frames.append(
            {
                "name": name,
                "pack": "props",
                "image": canvas,
                "md_w": md_w,
                "md_h": md_h,
                "content_x": cx,
                "content_y": cy,
            }
        )
    return frames


def build_bg() -> list[dict]:
    """Background textures at 4x MD tile sizes, full colour, seams preserved."""
    frames = []
    forest = Image.open(LAYERS / "forest-background.png")
    trees = Image.open(LAYERS / "trees-foreground.png")
    ground = Image.open(LAYERS / "ground-strip.png")
    dirt = Image.open(LAYERS / "underground-dirt.png")
    mock = Image.open(REF / "mockup.png")

    specs: list[tuple[str, Image.Image, tuple[int, int]]] = []

    # crops/sizes mirror build_remaster_assets.py, sizes * SCALE
    specs.append(
        (
            "bg_mountains",
            bg_tile_fullcolor(
                LAYERS / "forest-background.png",
                (0, 0, forest.width, forest.height * 3 // 4),
                (256 * SCALE, 48 * SCALE),
                "x",
            ),
            (256, 48),
        )
    )
    specs.append(
        (
            "bg_treeline",
            bg_tile_fullcolor(
                LAYERS / "forest-background.png",
                (0, forest.height // 2, forest.width, forest.height),
                (256 * SCALE, 24 * SCALE),
                "x",
            ),
            (256, 24),
        )
    )
    specs.append(
        (
            "canopy_fill",
            bg_tile_fullcolor(
                LAYERS / "trees-foreground.png",
                (0, 0, trees.width, trees.height // 3),
                (32 * SCALE, 32 * SCALE),
                "xy",
            ),
            (32, 32),
        )
    )
    specs.append(
        (
            "trunk",
            bg_tile_fullcolor(
                LAYERS / "trees-foreground.png",
                (100, trees.height // 5, 350, trees.height),
                (8 * SCALE, 48 * SCALE),
                "y",
            ),
            (8, 48),
        )
    )
    specs.append(
        (
            "dirt_top",
            bg_tile_fullcolor(
                LAYERS / "ground-strip.png",
                (0, 0, ground.width, ground.height * 2 // 3),
                (32 * SCALE, 16 * SCALE),
                "x",
            ),
            (32, 16),
        )
    )
    specs.append(
        (
            "dirt_strata",
            bg_tile_fullcolor(
                LAYERS / "ground-strip.png",
                (0, ground.height * 2 // 3, ground.width, ground.height),
                (32 * SCALE, 8 * SCALE),
                "x",
            ),
            (32, 8),
        )
    )
    specs.append(
        (
            "cave_fill",
            bg_tile_fullcolor(
                LAYERS / "underground-dirt.png",
                (0, 0, dirt.width, dirt.height),
                (32 * SCALE, 32 * SCALE),
                "xy",
            ),
            (32, 32),
        )
    )
    specs.append(
        (
            "water",
            bg_tile_fullcolor(
                REF / "mockup.png",
                (445, 435, 1190, 495),
                (32 * SCALE, 16 * SCALE),
                "x",
            ),
            (32, 16),
        )
    )
    specs.append(
        (
            "ceiling",
            bg_tile_fullcolor(
                REF / "mockup.png",
                (0, 505, 1698, 610),
                (32 * SCALE, 16 * SCALE),
                "x",
            ),
            (32, 16),
        )
    )
    specs.append(
        (
            "cave_floor",
            bg_tile_fullcolor(
                REF / "mockup.png",
                (0, 815, 1698, 900),
                (32 * SCALE, 8 * SCALE),
                "x",
            ),
            (32, 8),
        )
    )

    # Ladder: single sprite fitted like MD (16x16 canvas, max 12x16), then y-seam.
    ladder_src = Image.open(REF / "sprites" / "ladder.png").convert("RGBA")
    # Drop near-magenta if any; ladder source is already keyed in practice.
    ladder_canvas, lcx, lcy = fit_sprite_fullcolor(
        ladder_src, (16 * SCALE, 16 * SCALE), (12 * SCALE, 16 * SCALE)
    )
    ladder_canvas = geometry_correct_fullcolor(ladder_canvas, "bgskin", "ladder")
    ladder_canvas = force_seam(ladder_canvas, "y")
    ladder_canvas = sanitize_alpha(ladder_canvas)
    specs.append(("ladder", ladder_canvas, (16, 16)))

    # Emit in the declared BG_NAMES order.
    by_name = {n: (im, md) for n, im, md in specs}
    # content offsets only meaningful for ladder (fitted); tiles fill their canvas.
    content = {"ladder": (lcx, lcy)}
    for name in BG_NAMES:
        im, (md_w, md_h) = by_name[name]
        cx, cy = content.get(name, (0, 0))
        frames.append(
            {
                "name": name,
                "pack": "bgskin",
                "image": im,
                "md_w": md_w,
                "md_h": md_h,
                "content_x": cx,
                "content_y": cy,
            }
        )
    return frames


# ---------------------------------------------------------------------------
# Atlas packing
# ---------------------------------------------------------------------------


def pack_atlas(frames: list[dict]) -> tuple[Image.Image, list[dict]]:
    """Shelf-pack frames into a power-of-two RGBA atlas with 1px padding."""
    # Sort by height desc for tighter shelves, but keep a stable secondary key.
    order = sorted(
        range(len(frames)),
        key=lambda i: (-frames[i]["image"].height, frames[i]["name"]),
    )

    # Estimate minimum side from total area, then grow until packing succeeds.
    area = sum(
        (f["image"].width + PAD) * (f["image"].height + PAD) for f in frames
    )
    side = next_pot(max(int(math.ceil(math.sqrt(area * 1.15))), 64))

    entries: list[dict] = []
    atlas: Image.Image | None = None

    while True:
        atlas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
        entries = []
        x = y = shelf_h = 0
        ok = True
        for idx in order:
            f = frames[idx]
            im = f["image"]
            fw, fh = im.size
            if x + fw > side:
                x = 0
                y += shelf_h + PAD
                shelf_h = 0
            if y + fh > side:
                ok = False
                break
            atlas.alpha_composite(im, (x, y))
            # Anchor: PC point that maps to the Mega Drive canvas origin
            # (top-left). Full-canvas 4x frames => (0, 0). Stored at PC scale
            # so renderer/logic can divide by 4 to recover MD origin offset.
            entries.append(
                {
                    "name": f["name"],
                    "pack": f["pack"],
                    "x": x,
                    "y": y,
                    "w": fw,
                    "h": fh,
                    "anchor_x": 0,
                    "anchor_y": 0,
                    "md_w": f["md_w"],
                    "md_h": f["md_h"],
                }
            )
            x += fw + PAD
            shelf_h = max(shelf_h, fh)
        if ok:
            break
        side *= 2
        if side > 8192:
            raise RuntimeError("atlas exceeds 8192px — packing failed")

    # Restore declaration order in the JSON (not shelf order).
    by_name = {e["name"]: e for e in entries}
    ordered = [by_name[f["name"]] for f in frames]
    return sanitize_alpha(atlas), ordered


def build_preview(frames: list[dict], entries: list[dict]) -> Image.Image:
    """Contact sheet of every packed frame at 1x with its name underneath."""
    cell_w = max(f["image"].width for f in frames) + 8
    label_h = 14
    cell_h = max(f["image"].height for f in frames) + label_h + 8
    cols = 8
    rows = (len(frames) + cols - 1) // cols
    out = Image.new("RGBA", (cols * cell_w, rows * cell_h), (18, 22, 28, 255))
    draw = ImageDraw.Draw(out)
    try:
        font = ImageFont.load_default()
    except Exception:
        font = None

    by_name = {f["name"]: f for f in frames}
    for i, e in enumerate(entries):
        f = by_name[e["name"]]
        im = f["image"]
        col, row = i % cols, i // cols
        ox = col * cell_w
        oy = row * cell_h
        # Centre horizontally, bottom-align above the label band.
        px = ox + (cell_w - im.width) // 2
        py = oy + (cell_h - label_h - im.height) // 2
        out.alpha_composite(im, (px, py))
        label = e["name"]
        # Rough centre for default bitmap font (~6px/char).
        tw = 6 * len(label)
        draw.text(
            (ox + max(0, (cell_w - tw) // 2), oy + cell_h - label_h + 1),
            label,
            fill=(220, 220, 220, 255),
            font=font,
        )
    return out


def main() -> int:
    if not SRC.is_dir():
        raise SystemExit(f"missing source sheets under {SRC}")

    print("Cutting Harry frames…")
    frames = build_harry()
    print(f"  {len(frames)} harry frames")

    print("Cutting object frames…")
    objs = build_objects()
    print(f"  {len(objs)} object frames")
    frames.extend(objs)

    print("Cutting prop frames…")
    props = build_props()
    print(f"  {len(props)} prop frames")
    frames.extend(props)

    print("Building background tiles…")
    bgs = build_bg()
    print(f"  {len(bgs)} bgskin frames")
    frames.extend(bgs)

    failed = [f["name"] for f in frames if f["image"].getchannel("A").getbbox() is None]
    if failed:
        print("WARNING: empty frames:", ", ".join(failed))

    print(f"Packing {len(frames)} frames into atlas…")
    atlas, entries = pack_atlas(frames)
    OUT.mkdir(parents=True, exist_ok=True)

    atlas_path = OUT / "atlas.png"
    json_path = OUT / "atlas.json"
    preview_path = OUT / "preview.png"

    save_png_deterministic(atlas, atlas_path)
    # Canonical JSON: stable key order, LF newlines, trailing newline.
    payload = {
        "scale": SCALE,
        "atlas": {"w": atlas.width, "h": atlas.height, "file": "atlas.png"},
        "frames": entries,
    }
    text = json.dumps(payload, indent=2, ensure_ascii=True) + "\n"
    # Force LF even on Windows so re-runs match across OS.
    json_path.write_bytes(text.encode("utf-8"))

    preview = build_preview(frames, entries)
    save_png_deterministic(preview, preview_path)

    print(f"Wrote {atlas_path.relative_to(ROOT)}  ({atlas.width}x{atlas.height})")
    print(f"Wrote {json_path.relative_to(ROOT)}  ({len(entries)} frames)")
    print(f"Wrote {preview_path.relative_to(ROOT)}")
    if failed:
        print(f"Could not cut / empty: {failed}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
