#!/usr/bin/env python3
"""Validate assets/pc/atlas.{png,json} against the Mega Drive pack geometry.

Checks:
  - every expected name is present exactly once
  - every frame is exactly 4x its Mega Drive counterpart (w/h and md_w/md_h)
  - every reduced PC alpha mask has >= 0.85 IoU with its MD counterpart
  - no opaque reduced PC pixel lies more than 2 px outside the MD silhouette
  - every 4x-reduced content bounding box agrees with Mega Drive within 1 px
  - the reduced run cycle preserves the corrected Mega Drive foot cadence
  - no frame is empty (has at least one non-zero alpha pixel)
  - alpha channel is preserved (atlas is RGBA; sprites have transparency)
  - anchors reproduce Mega Drive anchoring when divided by 4
  - mean colours remain within 40/255 of each Mega Drive counterpart
  - tile boundary transitions are no harsher than ordinary interior steps
  - every atlas frame has fully transparent padding on every side
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets" / "pc"
REF = ROOT / "remaster" / "reference"
SCALE = 4
MAX_MEAN_CHANNEL_DELTA = 40.0
REQUIRED_PADDING = 2
MIN_ALPHA_MASK_IOU = 0.85
# BOX reduction turns a clean antialiased PC edge into partial coverage.  A
# 72/255 cutoff ignores that fringe but still treats any substantial ghost
# body as foreground.  "Opaque" for the distance guard uses the usual 128.
ALPHA_MASK_THRESHOLD = 72
OPAQUE_ALPHA_THRESHOLD = 128
MAX_OUTSIDE_DISTANCE = 2.0
EXPECTED_RUN_FOOT_SPREAD = [17, 12, 7, 9, 14, 9, 5, 13]

# Expected frames — same names as Mega Drive pack files (no extension).
HARRY = [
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
OBJECTS = [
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
PROPS = ["fire0", "fire1", "fire2", "fire3", "wall", "hat"]
BG = [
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

EXPECTED = (
    [("harry", n) for n in HARRY]
    + [("objects", n) for n in OBJECTS]
    + [("props", n) for n in PROPS]
    + [("bgskin", n) for n in BG]
)

# MD canvas sizes by name (for names that live under remaster/* packs).
MD_SIZE_OVERRIDES = {
    "croc0": (32, 16),
    "croc1": (32, 16),
    "oil": (32, 16),
    "fire0": (16, 24),
    "fire1": (16, 24),
    "fire2": (16, 24),
    "fire3": (16, 24),
    "wall": (16, 32),
    "hat": (16, 16),
    "bg_mountains": (256, 48),
    "bg_treeline": (256, 24),
    "canopy_fill": (32, 32),
    "trunk": (8, 48),
    "dirt_top": (32, 16),
    "dirt_strata": (32, 8),
    "cave_fill": (32, 32),
    "cave_floor": (32, 8),
    "water": (32, 16),
    "ladder": (16, 16),
    "ceiling": (32, 16),
}

SEAM_X = {"oil", "bg_mountains", "bg_treeline", "canopy_fill", "dirt_top",
          "dirt_strata", "cave_fill", "water", "ceiling", "cave_floor"}
SEAM_Y = {"wall", "trunk", "canopy_fill", "cave_fill", "ladder"}


def md_size(pack: str, name: str) -> tuple[int, int]:
    if name in MD_SIZE_OVERRIDES:
        return MD_SIZE_OVERRIDES[name]
    if pack == "harry":
        return (24, 32)
    if pack == "objects":
        return (16, 16)
    raise KeyError(f"unknown size for {pack}/{name}")


def load_md_sprite(pack: str, name: str) -> Image.Image | None:
    """Load the committed Mega Drive PNG if present (for anchor cross-check)."""
    # Prefer remaster/<pack>/ then remaster/reference/<pack>/
    for base in (ROOT / "remaster" / pack, REF / pack):
        path = base / f"{name}.png"
        if path.exists():
            return Image.open(path).convert("RGBA")
    return None


def content_offset(
    im: Image.Image, alpha_threshold: int = 1
) -> tuple[int, int, int, int] | None:
    """Return (x0, y0, w, h) of non-transparent content, or None if empty."""
    alpha = im.getchannel("A")
    if alpha_threshold > 1:
        alpha = alpha.point(
            lambda value: 255 if value >= alpha_threshold else 0,
            mode="L",
        )
    bbox = alpha.getbbox()
    if not bbox:
        return None
    x0, y0, x1, y1 = bbox
    return x0, y0, x1 - x0, y1 - y0


def alpha_mask(
    im: Image.Image, threshold: int
) -> set[tuple[int, int]]:
    """Return coordinates whose alpha meets the requested coverage cutoff."""
    alpha = im.convert("RGBA").getchannel("A").tobytes()
    return {
        (index % im.width, index // im.width)
        for index, value in enumerate(alpha)
        if value >= threshold
    }


def mask_iou(
    actual: set[tuple[int, int]], expected: set[tuple[int, int]]
) -> float:
    """Intersection over union for two binary alpha masks."""
    union = actual | expected
    return len(actual & expected) / len(union) if union else 1.0


def furthest_outside_distance(
    actual: set[tuple[int, int]], expected: set[tuple[int, int]]
) -> float:
    """Euclidean distance of the furthest unexpected opaque pixel."""
    outside = actual - expected
    if not outside:
        return 0.0
    if not expected:
        return float("inf")
    return max(
        min(((x - ex) ** 2 + (y - ey) ** 2) ** 0.5 for ex, ey in expected)
        for x, y in outside
    )


def mean_colour(im: Image.Image) -> tuple[float, float, float]:
    """Return alpha-weighted RGB, so transparent sprite canvas is ignored."""
    totals = [0.0, 0.0, 0.0]
    alpha_total = 0.0
    raw = im.convert("RGBA").tobytes()
    for i in range(0, len(raw), 4):
        alpha = raw[i + 3]
        if not alpha:
            continue
        alpha_total += alpha
        for channel in range(3):
            totals[channel] += raw[i + channel] * alpha
    if not alpha_total:
        raise ValueError("empty image has no mean colour")
    return tuple(total / alpha_total for total in totals)


def line_difference(im: Image.Image, axis: str, first: int, second: int) -> float:
    """Mean absolute RGBA difference between two rows or columns."""
    px = im.convert("RGBA").load()
    total = 0
    count = 0
    if axis == "x":
        for y in range(im.height):
            a, b = px[first, y], px[second, y]
            total += sum(abs(a[c] - b[c]) for c in range(4))
            count += 4
    elif axis == "y":
        for x in range(im.width):
            a, b = px[x, first], px[x, second]
            total += sum(abs(a[c] - b[c]) for c in range(4))
            count += 4
    else:
        raise ValueError(axis)
    return total / count


def seam_differences(
    im: Image.Image, axis: str
) -> tuple[dict[str, float], float]:
    """Return each boundary transition and the interior mean difference.

    Checking each boundary separately prevents one perfectly copied edge from
    hiding a harsh transition on the other side.  A sound tile makes its wrap
    and both edge-to-neighbour transitions no harsher than ordinary interior
    transitions.
    """
    extent = im.width if axis == "x" else im.height
    if extent < 4:
        raise ValueError(f"{axis}-tile extent {extent} is too small")
    boundary = {
        "wrap": line_difference(im, axis, extent - 1, 0),
        "first": line_difference(im, axis, 0, 1),
        "last": line_difference(im, axis, extent - 2, extent - 1),
    }
    interior = sum(
        line_difference(im, axis, index, index + 1)
        for index in range(1, extent - 2)
    ) / (extent - 3)
    return boundary, interior


def frame_padding_is_transparent(
    atlas: Image.Image, frame: dict, padding: int = REQUIRED_PADDING
) -> bool:
    """Check the complete guard ring, including atlas outer boundaries."""
    x, y, w, h = frame["x"], frame["y"], frame["w"], frame["h"]
    if (
        x < padding
        or y < padding
        or x + w + padding > atlas.width
        or y + h + padding > atlas.height
    ):
        return False
    alpha = atlas.getchannel("A")
    outer = alpha.crop(
        (x - padding, y - padding, x + w + padding, y + h + padding)
    )
    inner = Image.new("L", outer.size, 0)
    inner.paste(255, (padding, padding, padding + w, padding + h))
    # Mask out the frame itself; any remaining alpha is padding contamination.
    guard = Image.new("L", outer.size, 0)
    outer_raw = outer.tobytes()
    inner_raw = inner.tobytes()
    guard.putdata(
        [value if not inside else 0 for value, inside in zip(outer_raw, inner_raw)]
    )
    return guard.getbbox() is None


def largest_opaque_component(im: Image.Image) -> set[tuple[int, int]]:
    """Return the largest 8-connected group of non-transparent pixels."""
    alpha = im.getchannel("A").point(
        lambda value: 255 if value >= 128 else 0,
        mode="L",
    )
    remaining = {
        (x, y)
        for y in range(im.height)
        for x in range(im.width)
        if alpha.getpixel((x, y))
    }
    groups: list[set[tuple[int, int]]] = []
    while remaining:
        seed = remaining.pop()
        group = {seed}
        todo = [seed]
        while todo:
            x, y = todo.pop()
            for yy in range(max(0, y - 1), min(im.height, y + 2)):
                for xx in range(max(0, x - 1), min(im.width, x + 2)):
                    point = (xx, yy)
                    if point in remaining:
                        remaining.remove(point)
                        group.add(point)
                        todo.append(point)
        groups.append(group)
    return max(groups, key=len, default=set())


def run_foot_spread(im: Image.Image) -> int:
    """Measure the x footprint over the bottom four MD-space rows."""
    main = largest_opaque_component(im)
    feet = [x for x, y in main if 28 <= y <= 31]
    return max(feet) - min(feet) + 1 if feet else 0


def main() -> int:
    errors: list[str] = []
    warnings: list[str] = []
    geometry_checked = 0
    colour_checked = 0
    seam_checked = 0
    padding_checked = 0
    alpha_mask_checked = 0
    minimum_alpha_iou = 1.0
    maximum_outside_distance = 0.0
    run_spreads: dict[int, int] = {}

    atlas_path = OUT / "atlas.png"
    json_path = OUT / "atlas.json"
    if not atlas_path.exists():
        print(f"FAIL: missing {atlas_path}")
        return 1
    if not json_path.exists():
        print(f"FAIL: missing {json_path}")
        return 1

    meta = json.loads(json_path.read_text(encoding="utf-8"))
    atlas = Image.open(atlas_path)
    if atlas.mode != "RGBA":
        errors.append(f"atlas mode is {atlas.mode}, expected RGBA")
    atlas = atlas.convert("RGBA")

    aw = meta.get("atlas", {}).get("w")
    ah = meta.get("atlas", {}).get("h")
    if aw != atlas.width or ah != atlas.height:
        errors.append(
            f"atlas.json size {aw}x{ah} != image {atlas.width}x{atlas.height}"
        )

    frames = meta.get("frames", [])
    by_name: dict[str, dict] = {}
    for f in frames:
        n = f["name"]
        if n in by_name:
            errors.append(f"duplicate frame name: {n}")
        by_name[n] = f

    expected_names = [n for _, n in EXPECTED]
    missing = [n for n in expected_names if n not in by_name]
    extra = [n for n in by_name if n not in expected_names]
    if missing:
        errors.append(f"missing frames: {missing}")
    if extra:
        warnings.append(f"extra frames (ok if intentional): {extra}")

    pack_for = {n: p for p, n in EXPECTED}

    for name in expected_names:
        if name not in by_name:
            continue
        f = by_name[name]
        pack = f.get("pack")
        if pack != pack_for[name]:
            errors.append(f"{name}: pack={pack!r}, expected {pack_for[name]!r}")

        md_w, md_h = md_size(pack_for[name], name)
        if f.get("md_w") != md_w or f.get("md_h") != md_h:
            errors.append(
                f"{name}: md size {f.get('md_w')}x{f.get('md_h')}, "
                f"expected {md_w}x{md_h}"
            )
        exp_w, exp_h = md_w * SCALE, md_h * SCALE
        if f.get("w") != exp_w or f.get("h") != exp_h:
            errors.append(
                f"{name}: frame {f.get('w')}x{f.get('h')}, "
                f"expected {exp_w}x{exp_h} (4x MD)"
            )

        # Extract sub-image.
        x, y, w, h = f["x"], f["y"], f["w"], f["h"]
        if x < 0 or y < 0 or x + w > atlas.width or y + h > atlas.height:
            errors.append(f"{name}: rect out of atlas bounds")
            continue
        tile = atlas.crop((x, y, x + w, y + h))
        md_im = load_md_sprite(pack_for[name], name)

        padding_checked += 1
        if not frame_padding_is_transparent(atlas, f):
            errors.append(
                f"{name}: missing {REQUIRED_PADDING}px fully transparent padding"
            )

        # Non-empty.
        bbox = tile.getchannel("A").getbbox()
        if bbox is None:
            errors.append(f"{name}: empty (no opaque/translucent pixels)")
            continue

        # Alpha preserved: sprite packs must have at least one transparent pixel
        # (chroma key). Solid bg tiles may be fully opaque — that's fine.
        raw = tile.tobytes()
        alphas = {raw[i + 3] for i in range(0, len(raw), 4)}
        if pack in ("harry", "objects", "props"):
            md_has_transparency = (
                md_im is None or 0 in set(md_im.getchannel("A").tobytes())
            )
            if 0 not in alphas and md_has_transparency:
                errors.append(f"{name}: no transparent pixels (alpha not preserved?)")
            if max(alphas) == 0:
                errors.append(f"{name}: fully transparent")

        # Anchors: top-left of the PC canvas maps to MD canvas origin.
        # Stored at PC scale; dividing by 4 recovers the MD-space offset (0,0).
        ax, ay = f.get("anchor_x", None), f.get("anchor_y", None)
        if ax is None or ay is None:
            errors.append(f"{name}: missing anchor_x/anchor_y")
        else:
            if ax // SCALE != 0 or ay // SCALE != 0:
                errors.append(
                    f"{name}: anchor ({ax},{ay})/4 = ({ax // SCALE},{ay // SCALE}), "
                    f"expected (0,0) MD canvas origin"
                )
            if ax % SCALE or ay % SCALE:
                errors.append(
                    f"{name}: anchor ({ax},{ay}) not divisible by {SCALE}"
                )

        # Hard geometry check against every committed Mega Drive counterpart.
        # BOX is the literal 4x pixel-area reduction and avoids LANCZOS ringing
        # inventing faint pixels outside the source silhouette.
        if md_im is not None:
            geometry_checked += 1
            if md_im.size != (md_w, md_h):
                errors.append(
                    f"{name}: MD counterpart is {md_im.size}, expected {(md_w, md_h)}"
                )
            reduced = tile.resize(md_im.size, Image.Resampling.BOX)

            # Compare the complete reduced silhouettes, not only their
            # bounding boxes.  The IoU guard catches duplicate/ghost bodies;
            # the distance guard rejects even a small detached opaque piece.
            alpha_mask_checked += 1
            pc_mask = alpha_mask(reduced, ALPHA_MASK_THRESHOLD)
            md_mask = alpha_mask(md_im, 1)
            iou = mask_iou(pc_mask, md_mask)
            minimum_alpha_iou = min(minimum_alpha_iou, iou)
            if iou < MIN_ALPHA_MASK_IOU:
                errors.append(
                    f"{pack_for[name]}/{name}: alpha-mask IoU {iou:.3f}, "
                    f"minimum {MIN_ALPHA_MASK_IOU:.2f}"
                )

            pc_opaque = alpha_mask(reduced, OPAQUE_ALPHA_THRESHOLD)
            outside_distance = furthest_outside_distance(pc_opaque, md_mask)
            maximum_outside_distance = max(
                maximum_outside_distance, outside_distance
            )
            if outside_distance > MAX_OUTSIDE_DISTANCE:
                errors.append(
                    f"{pack_for[name]}/{name}: opaque pixel "
                    f"{outside_distance:.2f}px outside MD silhouette, "
                    f"limit {MAX_OUTSIDE_DISTANCE:.0f}px"
                )

            md_off = content_offset(md_im, alpha_threshold=128)
            pc_off = content_offset(reduced, alpha_threshold=128)
            if md_off is None or pc_off is None:
                errors.append(
                    f"{name}: cannot compare geometry (MD={md_off}, PC/4={pc_off})"
                )
            else:
                delta = tuple(abs(pc - md) for pc, md in zip(pc_off, md_off))
                if any(component > 1 for component in delta):
                    errors.append(
                        f"{pack_for[name]}/{name}: PC/4 bbox {pc_off} vs "
                        f"MD {md_off}, delta {delta} (limit 1 px)"
                    )

            if pack_for[name] == "harry" and name.startswith("run"):
                frame = int(name[3:])
                md_spread = run_foot_spread(md_im)
                pc_spread = run_foot_spread(reduced)
                expected_spread = EXPECTED_RUN_FOOT_SPREAD[frame]
                if md_spread != expected_spread:
                    errors.append(
                        f"{name}: MD foot spread {md_spread}, "
                        f"expected corrected value {expected_spread}"
                    )
                if abs(pc_spread - md_spread) > 2:
                    errors.append(
                        f"{name}: PC/4 foot spread {pc_spread} vs "
                        f"MD {md_spread} (limit 2 px)"
                    )
                run_spreads[frame] = pc_spread

            # Material/palette guard.  Alpha-weighted means make this useful
            # for sprites as well as solid background textures, without
            # transparent canvas pixels biasing either side toward black.
            colour_checked += 1
            pc_mean = mean_colour(tile)
            md_mean = mean_colour(md_im)
            delta = tuple(abs(pc - md) for pc, md in zip(pc_mean, md_mean))
            if any(channel > MAX_MEAN_CHANNEL_DELTA for channel in delta):
                errors.append(
                    f"{pack_for[name]}/{name}: mean RGB "
                    f"PC={tuple(round(v, 1) for v in pc_mean)} vs "
                    f"MD={tuple(round(v, 1) for v in md_mean)}, "
                    f"delta={tuple(round(v, 1) for v in delta)} "
                    f"(limit {MAX_MEAN_CHANNEL_DELTA:.0f}/255 per channel)"
                )

        # Cross-check feet-bottom anchoring against the MD sprite when available.
        # Content bottom row of the PC frame, divided by 4, should match MD.
        if md_im is not None and pack_for[name] in ("harry", "objects", "props"):
            md_off = content_offset(md_im)
            pc_off = content_offset(tile)
            if md_off and pc_off:
                md_x0, md_y0, md_cw, md_ch = md_off
                pc_x0, pc_y0, pc_cw, pc_ch = pc_off
                # Bottom of content should sit on the bottom row of the canvas
                # for grounded sprites (y0 + ch == h for both, within rounding).
                md_bottom = md_y0 + md_ch
                pc_bottom = pc_y0 + pc_ch
                if md_bottom == md_im.height and abs(pc_bottom - tile.height) > 1:
                    # MD was feet-bottom; PC should be too (allow 1px LANCZOS bleed).
                    warnings.append(
                        f"{name}: MD content bottom={md_bottom}/{md_im.height}, "
                        f"PC bottom={pc_bottom}/{tile.height}"
                    )
                # Horizontal centre: midpoints should agree within ~1 MD pixel.
                md_mid = md_x0 + md_cw / 2
                pc_mid = (pc_x0 + pc_cw / 2) / SCALE
                if abs(md_mid - pc_mid) > 1.5:
                    warnings.append(
                        f"{name}: content centre MD={md_mid:.1f} vs PC/4={pc_mid:.1f}"
                    )

        # Seam checks compare the wrap and its neighbouring edge transitions
        # with the mean transition inside the tile.  This rejects a visible
        # boundary even when a packer simply copied first pixels to last.
        for axis, names in (("x", SEAM_X), ("y", SEAM_Y)):
            if name not in names:
                continue
            seam_checked += 1
            boundary, interior = seam_differences(tile, axis)
            for transition, difference in boundary.items():
                if difference > interior + 1e-9:
                    errors.append(
                        f"{name}: {axis.upper()} {transition} MAD "
                        f"{difference:.2f} exceeds interior average "
                        f"{interior:.2f}"
                    )

    # Report.
    print(f"atlas: {atlas.width}x{atlas.height}  frames: {len(frames)}")
    print(f"expected: {len(EXPECTED)}  present: {len(by_name)}")
    print(f"geometry: {geometry_checked} Mega Drive counterparts checked")
    print(
        f"alpha masks: {alpha_mask_checked} checked "
        f"(min IoU {minimum_alpha_iou:.3f}, "
        f"max outside {maximum_outside_distance:.2f}px)"
    )
    print(
        f"colour: {colour_checked} Mega Drive means checked "
        f"({MAX_MEAN_CHANNEL_DELTA:.0f}/255 channel limit)"
    )
    print(f"seams: {seam_checked} transitions checked")
    print(f"padding: {padding_checked} frame guard rings checked")
    if run_spreads:
        cadence = [run_spreads.get(i, 0) for i in range(8)]
        print(f"run foot spread: {cadence}")
    if warnings:
        print("warnings:")
        for w in warnings:
            print(f"  - {w}")
    if errors:
        print("FAIL:")
        for e in errors:
            print(f"  - {e}")
        return 1
    print("OK: all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
