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
import random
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
PAD = 2  # transparent guard pixels on every side of every atlas frame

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

# These poses moved far enough that projecting the obsolete sheet texture into
# the corrected stencil leaves recognisable fragments of the old body.  They
# are painted from the MD pose itself, using colour/sub-pixel statistics from
# the known-good PC Harry frames.  No pixel from the obsolete pose is sampled.
REAUTHORED_HARRY = {
    "stand0",
    "stand1",
    "run2",
    "run4",
    "jump_rise",
    "jump_apex",
    "jump_fall",
    "land",
}

HARRY_STYLE_REFERENCES = {
    "run0",
    "run1",
    "run3",
    "run5",
    "run6",
    "run7",
    "kneel",
    "climb0",
    "climb1",
    "climb2",
    "climb3",
    "swing0",
    "swing1",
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


def _median_rgb(samples: list[tuple[int, int, int]]) -> tuple[int, int, int]:
    """Channel median used to remove pose-specific marks from style samples."""
    middle = len(samples) // 2
    return tuple(sorted(pixel[channel] for pixel in samples)[middle] for channel in range(3))


def author_harry_fullcolor(
    md: Image.Image,
    style_frames: list[tuple[Image.Image, Image.Image]],
    name: str,
) -> Image.Image:
    """Paint one corrected Harry pose without reusing the obsolete pose.

    The 24x32 MD art owns anatomy, part boundaries, proportions, and shading
    placement.  Known-good 96x128 frames contribute only robust colour and
    sub-pixel brush statistics, grouped by the exact MD palette colour.  This
    retains the PC atlas' full-colour language while making it impossible for
    an arm, leg, or torso from a different pose to survive in the new frame.
    """
    md = md.convert("RGBA")
    expected_size = (md.width * SCALE, md.height * SCALE)
    by_colour: dict[tuple[int, int, int], list[tuple[int, int, int]]] = {}
    by_subpixel: dict[
        tuple[tuple[int, int, int], int, int], list[tuple[int, int, int]]
    ] = {}

    for guide, painted in style_frames:
        guide = guide.convert("RGBA")
        painted = painted.convert("RGBA")
        if guide.size != md.size or painted.size != expected_size:
            raise RuntimeError(f"{name}: incompatible Harry style reference")
        guide_px = guide.load()
        painted_px = painted.load()
        for gy in range(guide.height):
            for gx in range(guide.width):
                colour = guide_px[gx, gy][:3]
                if not guide_px[gx, gy][3]:
                    continue
                for sy in range(SCALE):
                    for sx in range(SCALE):
                        sample = painted_px[gx * SCALE + sx, gy * SCALE + sy]
                        # Ignore the antialiased fringe; it describes the old
                        # edge position, not the material being sampled.
                        if sample[3] < 128:
                            continue
                        rgb = sample[:3]
                        by_colour.setdefault(colour, []).append(rgb)
                        by_subpixel.setdefault((colour, sx, sy), []).append(rgb)

    palette = {colour: _median_rgb(samples) for colour, samples in by_colour.items()}
    brush = {
        key: _median_rgb(samples) for key, samples in by_subpixel.items()
    }

    # A softly rounded colour field joins the 4x blocks into the same painted
    # surface language as the source sheet.  It affects RGB only; alpha is
    # clamped separately to the authoritative MD stencil.
    mapped_md = Image.new("RGBA", md.size, (0, 0, 0, 0))
    mapped_px = mapped_md.load()
    md_px = md.load()
    for y in range(md.height):
        for x in range(md.width):
            r, g, b, a = md_px[x, y]
            if a:
                mapped_px[x, y] = palette.get((r, g, b), (r, g, b)) + (255,)
    rounded = mapped_md.resize(expected_size, Image.Resampling.NEAREST).filter(
        ImageFilter.GaussianBlur(radius=0.72)
    )
    rounded = fill_transparent_rgb(rounded)
    rounded_px = rounded.load()

    hard_alpha = md.getchannel("A").point(lambda value: 255 if value else 0)
    hard_alpha = hard_alpha.resize(expected_size, Image.Resampling.NEAREST)
    soft_alpha = ImageChops.multiply(
        hard_alpha.filter(ImageFilter.GaussianBlur(radius=0.65)), hard_alpha
    )
    alpha_bytes = soft_alpha.tobytes()

    output: list[tuple[int, int, int, int]] = []
    name_seed = sum((index + 1) * ord(char) for index, char in enumerate(name))
    for y in range(expected_size[1]):
        gy, sy = divmod(y, SCALE)
        for x in range(expected_size[0]):
            gx, sx = divmod(x, SCALE)
            alpha = alpha_bytes[y * expected_size[0] + x]
            source = md_px[gx, gy]
            if not source[3] or not alpha:
                output.append((0, 0, 0, 0))
                continue

            colour = source[:3]
            base = palette.get(colour, colour)
            detailed = brush.get((colour, sx, sy), base)
            smooth = rounded_px[x, y][:3]

            # Preserve the learned brush mark while gently rounding console
            # colour steps.  A tiny deterministic grain prevents broad shirt
            # and trouser areas from becoming flat 4x colour slabs.
            grain = ((x * 17 + y * 29 + name_seed) % 5) - 2
            luminance = sum(base) / 3
            edge_light = 0
            if luminance > 28:
                if sx == 0 and (gx == 0 or not md_px[gx - 1, gy][3]):
                    edge_light += 3
                if sy == 0 and (gy == 0 or not md_px[gx, gy - 1][3]):
                    edge_light += 2
                if sx == SCALE - 1 and (
                    gx + 1 == md.width or not md_px[gx + 1, gy][3]
                ):
                    edge_light -= 5
                if sy == SCALE - 1 and (
                    gy + 1 == md.height or not md_px[gx, gy + 1][3]
                ):
                    edge_light -= 4
            rgb = tuple(
                max(
                    0,
                    min(
                        255,
                        round(detailed[channel] * 0.78 + smooth[channel] * 0.22)
                        + grain
                        + edge_light,
                    ),
                )
                for channel in range(3)
            )
            output.append(rgb + (alpha,))

    authored = Image.new("RGBA", expected_size)
    authored.putdata(output)
    return sanitize_alpha(authored)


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
    return sanitize_alpha(force_seam(soften_tile_seams(im, axes), axes))


def soften_tile_seams(im: Image.Image, axes: str, band: int = 12) -> Image.Image:
    """Cross-fade opposite edge bands without flattening the source detail.

    A tile seam is the transition from the last sample back to the first, not
    merely a requirement that those two samples are equal.  Blending paired
    pixels over a short band makes that transition behave like an ordinary
    interior texture step.  The outermost pair receives the same average, so
    the legacy exact-edge invariant is retained too.
    """
    out = im.convert("RGBA").copy()

    if "x" in axes:
        width = min(band, out.width // 2)
        source = out.copy()
        src = source.load()
        px = out.load()
        for d in range(width):
            amount = (d / width) ** 2
            left, right = d, out.width - 1 - d
            for y in range(out.height):
                a, b = src[left, y], src[right, y]
                edge = tuple(
                    round((av + bv) / 2)
                    for av, bv in zip(src[0, y], src[out.width - 1, y])
                )
                px[left, y] = tuple(
                    round(ev * (1.0 - amount) + av * amount)
                    for ev, av in zip(edge, a)
                )
                px[right, y] = tuple(
                    round(ev * (1.0 - amount) + bv * amount)
                    for ev, bv in zip(edge, b)
                )

    if "y" in axes:
        height = min(band, out.height // 2)
        source = out.copy()
        src = source.load()
        px = out.load()
        for d in range(height):
            amount = (d / height) ** 2
            top, bottom = d, out.height - 1 - d
            for x in range(out.width):
                a, b = src[x, top], src[x, bottom]
                edge = tuple(
                    round((av + bv) / 2)
                    for av, bv in zip(src[x, 0], src[x, out.height - 1])
                )
                px[x, top] = tuple(
                    round(ev * (1.0 - amount) + av * amount)
                    for ev, av in zip(edge, a)
                )
                px[x, bottom] = tuple(
                    round(ev * (1.0 - amount) + bv * amount)
                    for ev, bv in zip(edge, b)
                )

    return out


def match_reference_mean(im: Image.Image, reference: Image.Image) -> Image.Image:
    """Shift RGB means toward the MD material while retaining local detail."""
    out = im.convert("RGBA")
    reference = reference.convert("RGBA")

    def mean_rgb(image: Image.Image) -> tuple[float, float, float]:
        totals = [0.0, 0.0, 0.0]
        alpha_total = 0.0
        for r, g, b, a in _rgba_pixels(image):
            if not a:
                continue
            alpha_total += a
            totals[0] += r * a
            totals[1] += g * a
            totals[2] += b * a
        if not alpha_total:
            raise RuntimeError("cannot colour-match an empty image")
        return tuple(total / alpha_total for total in totals)

    target = mean_rgb(reference)
    # Repeat because channel clipping can leave a small residual after a
    # single shift, especially for cave_fill's nearly black blue channel.
    for _ in range(4):
        current = mean_rgb(out)
        shifts = tuple(target[i] - current[i] for i in range(3))
        data = []
        for r, g, b, a in _rgba_pixels(out):
            rgb = (r, g, b)
            data.append(
                tuple(
                    max(0, min(255, round(rgb[i] + shifts[i])))
                    for i in range(3)
                )
                + (a,)
            )
        out.putdata(data)
    return out


def material_tile_fullcolor(
    name: str,
    source: Image.Image,
    crop: tuple[int, int, int, int],
    size: tuple[int, int],
    axes: str,
    detail_strength: float = 0.34,
) -> Image.Image:
    """Build a 4x material tile from an MD guide and source-sheet detail.

    The committed MD texture owns the material, large shapes, and palette.
    A curated high-resolution crop contributes only zero-mean local contrast,
    so scene objects (roots, crocodiles, ladders, and so on) cannot leak into
    a tile or change what it depicts.
    """
    md_path = ROOT / "remaster" / "bgskin" / f"{name}.png"
    if not md_path.exists():
        raise RuntimeError(f"missing material guide: {md_path}")
    guide_md = Image.open(md_path).convert("RGBA")
    if size != (guide_md.width * SCALE, guide_md.height * SCALE):
        raise RuntimeError(
            f"{name}: output {size} is not 4x guide size {guide_md.size}"
        )

    # NEAREST retains the deliberately authored MD structure; a sub-pixel
    # blur rounds console-scale corners without erasing thin roots/ripples.
    guide = guide_md.resize(size, Image.Resampling.NEAREST).filter(
        ImageFilter.GaussianBlur(radius=0.65)
    )
    detail = source.convert("RGBA").crop(crop).convert("L").resize(
        size, Image.Resampling.LANCZOS
    )
    low_frequency = detail.filter(
        ImageFilter.GaussianBlur(radius=max(3.0, min(size) / 18.0))
    )

    pixels = []
    for base, fine, broad in zip(
        _rgba_pixels(guide), detail.tobytes(), low_frequency.tobytes()
    ):
        # Source luminance supplies bark grain, leaf facets, stone texture,
        # and water shimmer.  Removing its broad component prevents figures
        # or scene lighting from becoming baked structure in the tile.
        delta = (fine - broad) * detail_strength
        pixels.append(
            tuple(max(0, min(255, round(channel + delta))) for channel in base[:3])
            + (255,)
        )

    out = Image.new("RGBA", size)
    out.putdata(pixels)
    out = soften_tile_seams(out, axes)
    out = match_reference_mean(out, guide_md)
    return sanitize_alpha(force_seam(out, axes))


def add_source_luminance_detail(
    base: Image.Image,
    source: Image.Image,
    crop: tuple[int, int, int, int],
    strength: float = 0.25,
) -> Image.Image:
    """Emboss clean, zero-mean source-sheet detail onto authored material."""
    base = base.convert("RGBA")
    detail = source.convert("RGBA").crop(crop).convert("L").resize(
        base.size, Image.Resampling.LANCZOS
    )
    broad = detail.filter(
        ImageFilter.GaussianBlur(radius=max(3.0, min(base.size) / 18.0))
    )
    pixels = []
    for colour, fine, low in zip(
        _rgba_pixels(base), detail.tobytes(), broad.tobytes()
    ):
        delta = (fine - low) * strength
        pixels.append(
            tuple(max(0, min(255, round(channel + delta))) for channel in colour[:3])
            + (colour[3],)
        )
    out = Image.new("RGBA", base.size)
    out.putdata(pixels)
    return out


def canopy_tile_fullcolor(source: Image.Image) -> Image.Image:
    """Rounded, overlapping leaf masses on a seamless toroidal canvas."""
    size = (32 * SCALE, 32 * SCALE)
    out = Image.new("RGBA", size, (8, 22, 3, 255))
    draw = ImageDraw.Draw(out)
    rng = random.Random(0xCA70)
    width, height = size

    # Large shadow/base/highlight ellipses make clustered crowns instead of
    # grass blades.  Repeating each primitive around the torus lets clusters
    # cross both edges naturally.
    masses = []
    for _ in range(42):
        cx = rng.randrange(width)
        cy = rng.randrange(height)
        rx = rng.randrange(11, 25)
        ry = rng.randrange(7, 17)
        colour = rng.choice(((16, 39, 4), (21, 49, 5), (29, 59, 7), (35, 67, 8)))
        highlight = rng.choice(((49, 82, 11), (58, 91, 13), (43, 76, 9)))
        masses.append((cx, cy, rx, ry, colour, highlight))

    for cx, cy, rx, ry, colour, highlight in masses:
        for ox in (-width, 0, width):
            for oy in (-height, 0, height):
                box = (cx - rx + ox, cy - ry + oy, cx + rx + ox, cy + ry + oy)
                shadow = (box[0], box[1] + 4, box[2], box[3] + 4)
                draw.ellipse(shadow, fill=(5, 15, 2, 255))
                draw.ellipse(box, fill=colour + (255,))
                draw.arc(box, 190, 350, fill=highlight + (255,), width=2)

    # Short paired marks read as individual leaves without introducing long
    # vertical strokes that can be mistaken for lawn or hanging roots.
    for _ in range(75):
        x, y = rng.randrange(width), rng.randrange(height)
        length = rng.randrange(2, 6)
        colour = rng.choice(((41, 73, 8, 255), (12, 31, 3, 255), (54, 86, 10, 255)))
        draw.line((x, y, x + length, y - rng.randrange(0, 3)), fill=colour, width=1)

    out = add_source_luminance_detail(out, source, (800, 10, 1150, 140), 0.18)
    out = soften_tile_seams(out, "xy")
    reference = Image.open(ROOT / "remaster" / "bgskin" / "canopy_fill.png")
    return sanitize_alpha(force_seam(match_reference_mean(out, reference), "xy"))


def trunk_tile_fullcolor(source: Image.Image) -> Image.Image:
    """Straight, vertically repeating bark with grain and a lit right edge."""
    width, height = 8 * SCALE, 48 * SCALE
    out = Image.new("RGBA", (width, height), (31, 16, 2, 255))
    draw = ImageDraw.Draw(out)
    rng = random.Random(0x7A11)

    draw.rectangle((0, 0, 4, height - 1), fill=(12, 7, 1, 255))
    draw.rectangle((5, 0, 8, height - 1), fill=(22, 11, 1, 255))
    draw.rectangle((25, 0, 28, height - 1), fill=(48, 27, 4, 255))
    draw.rectangle((29, 0, 31, height - 1), fill=(66, 39, 7, 255))

    # Narrow vertical fissures and highlights may cross the wrap, but nothing
    # spans the trunk horizontally; repeated sections therefore never look
    # like roots, crowns, or a coloured belt around the tree.
    for _ in range(34):
        x = rng.randrange(6, 28)
        y = rng.randrange(height)
        length = rng.randrange(10, 42)
        colour = rng.choice(
            ((18, 9, 1, 255), (43, 23, 3, 255), (57, 32, 5, 255), (74, 43, 8, 255))
        )
        for oy in (-height, 0, height):
            draw.line(
                (x, y + oy, x + rng.choice((-1, 0, 0, 1)), y + oy + length),
                fill=colour,
                width=rng.choice((1, 1, 2)),
            )

    out = add_source_luminance_detail(out, source, (1245, 230, 1320, 620), 0.18)
    out = soften_tile_seams(out, "y", band=18)
    reference = Image.open(ROOT / "remaster" / "bgskin" / "trunk.png")
    return sanitize_alpha(force_seam(match_reference_mean(out, reference), "y"))


def darken_cave_fill(im: Image.Image) -> Image.Image:
    """Keep MD structure but move its dark olive toward near-black rock."""
    data = []
    for r, g, b, a in _rgba_pixels(im.convert("RGBA")):
        data.append((round(r * 0.38), round(g * 0.38), round(b * 0.38), a))
    out = Image.new("RGBA", im.size)
    out.putdata(data)
    return sanitize_alpha(force_seam(out, "xy"))


def dirt_top_tile_fullcolor(source: Image.Image) -> Image.Image:
    """Ochre pebble crust over visibly darker compacted soil."""
    width, height = 32 * SCALE, 16 * SCALE
    out = Image.new("RGBA", (width, height), (125, 78, 10, 255))
    draw = ImageDraw.Draw(out)
    rng = random.Random(0xD170)
    draw.rectangle((0, 0, width - 1, 5), fill=(235, 190, 60, 255))
    draw.rectangle((0, 6, width - 1, 12), fill=(210, 165, 45, 255))

    # An irregular crust boundary and small embedded pebbles establish a top
    # surface while leaving most of the tile unmistakably brown soil.
    points = [(0, 12)]
    for x in range(0, width + 8, 8):
        points.append((x, 13 + rng.randrange(0, 8)))
    points.extend(((width, 0), (0, 0)))
    draw.polygon(points, fill=(195, 146, 30, 255))
    for _ in range(54):
        x = rng.randrange(width)
        y = rng.randrange(2, height)
        radius = rng.choice((1, 1, 2))
        colour = rng.choice(
            ((210, 176, 61, 255), (113, 79, 15, 255), (151, 119, 29, 255))
        )
        for ox in (-width, 0, width):
            draw.ellipse(
                (x + ox - radius, y - radius, x + ox + radius, y + radius),
                fill=colour,
            )

    out = add_source_luminance_detail(out, source, (400, 420, 1000, 610), 0.20)
    out = soften_tile_seams(out, "x")
    reference = Image.open(ROOT / "remaster" / "bgskin" / "dirt_top.png")
    return sanitize_alpha(force_seam(match_reference_mean(out, reference), "x"))


def dirt_strata_tile_fullcolor(source: Image.Image) -> Image.Image:
    """Deep compacted soil with sparse, isolated mineral pebbles."""
    width, height = 32 * SCALE, 8 * SCALE
    out = Image.new("RGBA", (width, height), (67, 34, 3, 255))
    draw = ImageDraw.Draw(out)
    rng = random.Random(0xD18A)
    draw.rectangle((0, height - 7, width - 1, height - 1), fill=(48, 22, 1, 255))
    for _ in range(24):
        x, y = rng.randrange(width), rng.randrange(height)
        radius = rng.choice((1, 1, 2))
        colour = rng.choice(
            ((91, 53, 8, 255), (39, 24, 2, 255), (106, 67, 13, 255))
        )
        for ox in (-width, 0, width):
            draw.ellipse((x + ox - radius, y - radius, x + ox + radius, y + radius), fill=colour)
    out = add_source_luminance_detail(out, source, (400, 520, 1000, 690), 0.18)
    out = soften_tile_seams(out, "x", band=10)
    reference = Image.open(ROOT / "remaster" / "bgskin" / "dirt_strata.png")
    return sanitize_alpha(force_seam(match_reference_mean(out, reference), "x"))


def cave_floor_tile_fullcolor(source: Image.Image) -> Image.Image:
    """Two staggered rows of rounded stones separated by dark mortar."""
    width, height = 32 * SCALE, 8 * SCALE
    out = Image.new("RGBA", (width, height), (15, 8, 0, 255))
    draw = ImageDraw.Draw(out)
    rng = random.Random(0xCAFE)
    for y0, y1, offset in ((1, 16, -10), (15, 31, 5)):
        x = offset
        while x < width:
            stone_w = rng.randrange(23, 35)
            fill = rng.choice(
                ((54, 31, 4, 255), (65, 39, 6, 255), (73, 44, 8, 255))
            )
            for ox in (-width, 0, width):
                box = (x + ox, y0, x + ox + stone_w, y1)
                draw.rounded_rectangle(
                    box,
                    radius=6,
                    fill=fill,
                    outline=(20, 9, 0, 255),
                    width=2,
                )
                draw.arc(
                    (box[0] + 2, box[1] + 2, box[2] - 2, box[3] - 2),
                    190,
                    340,
                    fill=(103, 67, 16, 255),
                    width=2,
                )
            x += stone_w - 1

    out = add_source_luminance_detail(out, source, (500, 815, 1000, 900), 0.16)
    out = soften_tile_seams(out, "x", band=10)
    reference = Image.open(ROOT / "remaster" / "bgskin" / "cave_floor.png")
    return sanitize_alpha(force_seam(match_reference_mean(out, reference), "x"))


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
    prepared = []
    tw, th = HARRY_MD[0] * SCALE, HARRY_MD[1] * SCALE
    mw, mh = HARRY_MAX[0] * SCALE, HARRY_MAX[1] * SCALE
    for i, name in enumerate(HARRY_NAMES):
        cell = chroma_cell(sheet, 7, 3, i)
        canvas, cx, cy = fit_sprite_fullcolor(cell, (tw, th), (mw, mh))
        canvas = geometry_correct_fullcolor(canvas, "harry", name)
        md = Image.open(ROOT / "remaster" / "harry" / f"{name}.png").convert("RGBA")
        prepared.append((name, md, canvas, cx, cy))

    style_frames = [
        (md, canvas)
        for name, md, canvas, _, _ in prepared
        if name in HARRY_STYLE_REFERENCES
    ]
    frames = []
    for name, md, canvas, cx, cy in prepared:
        if name in REAUTHORED_HARRY:
            canvas = author_harry_fullcolor(md, style_frames, name)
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
            # Horizontally repeatable hazard — blend the full edge transition,
            # rather than only duplicating the two outermost columns.
            canvas = soften_tile_seams(force_seam(canvas, "x"), "x", band=8)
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
    mock = Image.open(REF / "mockup.png")

    specs: list[tuple[str, Image.Image, tuple[int, int]]] = []

    # Keep the two existing parallax source regions and dimensions unchanged.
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
            canopy_tile_fullcolor(trees),
            (32, 32),
        )
    )
    specs.append(
        (
            "trunk",
            trunk_tile_fullcolor(trees),
            (8, 48),
        )
    )
    specs.append(
        (
            "dirt_top",
            dirt_top_tile_fullcolor(ground),
            (32, 16),
        )
    )
    specs.append(
        (
            "dirt_strata",
            dirt_strata_tile_fullcolor(ground),
            (32, 8),
        )
    )
    specs.append(
        (
            "cave_fill",
            darken_cave_fill(
                material_tile_fullcolor(
                    "cave_fill",
                    mock,
                    (500, 620, 950, 790),
                    (32 * SCALE, 32 * SCALE),
                    "xy",
                    detail_strength=0.22,
                )
            ),
            (32, 32),
        )
    )
    specs.append(
        (
            "water",
            material_tile_fullcolor(
                "water",
                mock,
                (700, 440, 755, 485),
                (32 * SCALE, 16 * SCALE),
                "x",
                detail_strength=0.20,
            ),
            (32, 16),
        )
    )
    specs.append(
        (
            "ceiling",
            material_tile_fullcolor(
                "ceiling",
                mock,
                (400, 510, 900, 600),
                (32 * SCALE, 16 * SCALE),
                "x",
            ),
            (32, 16),
        )
    )
    specs.append(
        (
            "cave_floor",
            cave_floor_tile_fullcolor(mock),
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
    """Shelf-pack frames with a transparent guard ring around every rect."""
    # Sort by height desc for tighter shelves, but keep a stable secondary key.
    order = sorted(
        range(len(frames)),
        key=lambda i: (-frames[i]["image"].height, frames[i]["name"]),
    )

    # Estimate minimum side from total area, then grow until packing succeeds.
    area = sum(
        (f["image"].width + PAD * 2) * (f["image"].height + PAD * 2)
        for f in frames
    )
    side = next_pot(max(int(math.ceil(math.sqrt(area * 1.15))), 64))

    entries: list[dict] = []
    atlas: Image.Image | None = None

    while True:
        atlas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
        entries = []
        x = y = PAD
        shelf_h = 0
        ok = True
        for idx in order:
            f = frames[idx]
            im = f["image"]
            fw, fh = im.size
            if fw + PAD * 2 > side or fh + PAD * 2 > side:
                ok = False
                break
            if x + fw + PAD > side:
                x = PAD
                y += shelf_h + PAD * 2
                shelf_h = 0
            if y + fh + PAD > side:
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
            x += fw + PAD * 2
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
