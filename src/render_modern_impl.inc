/* Renderer: the only module that talks to the VDP.
 *
 * EXPANDED layout (Enhanced / Remaster): gameplay logic stays in original 2600 coordinates; the
 * renderer converts x (2600 px -> 2x1 MD px) and maps vertical positions
 * through yMapTab (generated), which stretches the world over the full 224
 * lines: the dedicated HUD band and the copyright strip are gone (the HUD
 * floats over the canopy), the jungle air band grows 1.5x and the cave 2x.
 * Sprites are anchored by their feet through the map, so the same logic
 * positions land on the stretched bands.
 *
 * Background = plane A over a plane-B green backdrop, rebuilt into a RAM map
 * and row-DMA'd on room change. Harry/objects/liana/branches = hardware
 * sprites. TIA priority tricks are reproduced with plane/sprite priority
 * bits (see the notes at each site).
 */
#include "game.h"

#define MDX(x)   ((s16)(x) * 2)
/* VDP_setSpriteFull takes screen coordinates (adds 0x80 itself) */
#define HWX(sx)  (sx)
#define HWY(sy)  (sy)
#define SPR_XOFS 0   /* players draw at exactly their position value */

#define VT_BASE     TILE_USER_INDEX
#define VT_ROPESEG  (VT_BASE + GFX_TILE_COUNT)    /* 14 baked slope variants */
#define VT_TAIL     (VT_ROPESEG + 14 * 4)         /* dynamic partial tail */
#define TILEA(i)    (VT_BASE + (i))

#define A_BG(t)      TILE_ATTR_FULL(PAL0, 0, 0, 0, TILEA(t))
#define A_BG_HI(t)   TILE_ATTR_FULL(PAL0, 1, 0, 0, TILEA(t))

/* PAL1 color index used for the liana rope (generated: the asm palette's
 * BROWN-2 slot, or the closest brown of the remaster Harry palette) */
#define LIANA_COLOR  LIANA_PAL_IDX

/* Harry sprite geometry: 24x32 PNG art (remaster) or 16x24 asm patterns */
#if HARRY_PNG
#define HARRY_SPR_SIZE  SPRITE_SIZE(3, 4)
#define HARRY_SPR_H     32
#define HARRY_SPR_XPIX  (-4)   /* center 24px art on the 16px logic footprint */
#else
#define HARRY_SPR_SIZE  SPRITE_SIZE(2, 3)
#define HARRY_SPR_H     24
#define HARRY_SPR_XPIX  0
#endif

#define LIANA_GROUPS 15

static u16 mapBuf[28][64];      /* full-screen plane map, 28 rows */
static u8  lastPf2[8];          /* pit-band change detection */
static u32 dirtyRows;           /* bit r = row r needs a row DMA */

extern void hud_invalidate(void);

#ifdef DEBUG_LOAD
u16 dbgV0, dbgV1, dbgN;
#endif

/* single write path for plane cells: everything (room bands, HUD digits)
 * goes through the RAM map, flushed as row DMAs -- no write-order races */
void render_set_cell(u8 row, u8 col, u16 attr)
{
    if (mapBuf[row][col] != attr) {
        mapBuf[row][col] = attr;
        dirtyRows |= (u32)1 << row;
    }
}

/* feet-anchored vertical placement: logic content line of the sprite's
 * bottom row -> screen line of its top, for a sprite h lines tall */
static s16 anchor_top(s16 feetLine, u8 h)
{
    if (feetLine < 0 || feetLine > 191)
        return 224;                     /* offscreen (sky-fall wrap etc.) */
    return (s16)yMapTab[feetLine] - h + 1;
}

/* ------------------------------------------------------------ pit bands */

#if !BGSKIN
static u16 splitTop(u8 k)   /* dirt over pit, k dirt lines (1..7) */
{
    u16 base = pitBlack ? GT_SPLIT_DIRT_BLACK_TOP : GT_SPLIT_DIRT_BLUE_TOP;
    return A_BG(base + k - 1);
}
static u16 splitBot(u8 k)   /* pit over dirt, k pit lines (1..7) */
{
    u16 base = pitBlack ? GT_SPLIT_DIRT_BLACK_BOT : GT_SPLIT_DIRT_BLUE_BOT;
    return A_BG(base + k - 1);
}
static u16 solidPit(void)
{
    return A_BG(pitBlack ? GT_SOL_BLACK : GT_SOL_BLUE);
}
#endif

static u8 pf2ColBit(u8 pat, u8 col)   /* col 12..27 -> PF2 bit (mirrored) */
{
    u8 j = (col < 20) ? (u8)(col - 12) : (u8)(27 - col);
    return (pat >> j) & 1;
}

static void update_pit_rows(void)
{
    for (u8 c = 0; c < 40; c++) {
#if BGSKIN
        u16 t15 = A_BG(GT_DIRT_T + (c & 3));
        u16 t16 = A_BG(GT_DIRT_T + 4 + (c & 3));
        u16 t17 = A_BG(GT_STRATA + (c & 3));
        u16 t18 = A_BG(GT_CEILF + (c & 3));
#else
        u16 t15 = A_BG(GT_SOL_DIRT), t16 = A_BG(GT_SOL_DIRT);
        u16 t17 = A_BG(GT_SOL_BROWN);
        u16 t18 = A_BG(GT_SPLIT_BROWN_BLACK_TOP + 3);   /* 4 brown lines */
#endif
        if (c >= 12 && c <= 27) {
            /* dirt upper row: pad line + K5 pattern (pit widens downward) */
            u8 k = 1;
            while (k < 8 && pf2ColBit(pf2Rows[7 - k], c)) k++;
            /* dirt lower row: K6 pattern (pit narrows again) */
            u8 g = 0;
            while (g < 8 && !pf2ColBit(pf2Rows[(g < 7) ? g : 6], c)) g++;
#if BGSKIN
#if OBJSKIN
            /* black pools outside the hole scenes are TAR: render them as
             * oil (sheen + bubbles) instead of the cave darkness */
            u8 oily = pitBlack && sceneType > HOLE3_SCENE;
#else
            u8 oily = 0;
#endif
            u16 pitFill  = oily ? GT_OILT + 4 + (c & 3)
                         : pitBlack ? GT_CAVET + (c & 3)
                         : GT_WATERT + 4 + (c & 3);
            u16 pitTopB  = oily ? GT_SPLITO_TOP
                         : pitBlack ? GT_SPLITK_TOP : GT_SPLITW_TOP;
            u16 pitBotB  = oily ? GT_SPLITO_BOT
                         : pitBlack ? GT_SPLITK_BOT : GT_SPLITW_BOT;
            if (k < 8)
                t15 = A_BG(pitTopB + k - 1);
            if (g == 8)
                t16 = A_BG(pitFill);
            else if (g > 0)
                t16 = A_BG(pitBotB + g - 1);
            if (!pf2ColBit(pf2QuickSand, c)) {
                if (oily) {
                    t17 = A_BG(GT_OILT + (c & 3));
                    t18 = A_BG(GT_OILT + 4 + (c & 3));
                } else
                    t17 = t18 = A_BG(GT_CAVET + (c & 3));
            }
#else
            if (k < 8)
                t15 = splitTop(k);
            t16 = (g == 0) ? A_BG(GT_SOL_DIRT) : (g == 8) ? solidPit() : splitBot(g);
            if (!pf2ColBit(pf2QuickSand, c))
                t17 = t18 = A_BG(GT_SOL_BLACK);
#endif
        }
        mapBuf[15][c] = t15;
        /* K6 draws objects but NOT Harry: high priority hides the sinking
         * (low-priority) Harry; object sprites carry the priority bit */
        mapBuf[16][c] = t16 | TILE_ATTR_PRIORITY_MASK;
        /* ContKernel sets playfield priority ON in no-ladder scenes: the
         * ceiling swallows the sinking Harry; ladder scenes show him fall */
        if (!ladderFlag) {
            t17 |= TILE_ATTR_PRIORITY_MASK;
            t18 |= TILE_ATTR_PRIORITY_MASK;
        }
        mapBuf[17][c] = t17;
        mapBuf[18][c] = t18;
    }
    if (ladderFlag) {
        for (u8 r = 17; r < 26; r++) {
#if BGSKIN
            mapBuf[r][19] = A_BG(GT_LADDERT + ((r - 17) & 1) * 2);
            mapBuf[r][20] = A_BG(GT_LADDERT + ((r - 17) & 1) * 2 + 1);
#else
            mapBuf[r][19] = A_BG(GT_LADDER_L);   /* rungs at 2600 78-81 */
            mapBuf[r][20] = A_BG(GT_LADDER_R);
#endif
        }
#if BGSKIN
        mapBuf[26][19] = A_BG(GT_LADDERT + 2);
        mapBuf[26][20] = A_BG(GT_LADDERT + 3);
#else
        mapBuf[26][19] = A_BG(GT_LADDER_LF);     /* down to the cave floor */
        mapBuf[26][20] = A_BG(GT_LADDER_RF);
#endif
    }
    dirtyRows |= 0x78000;               /* rows 15..18 */
}

/* --------------------------------------------------------- room rebuild */

static void rebuild_room(void)
{
    /* rows 0-3: canopy (the HUD floats over it; hud_invalidate()
     * repaints the glyph cells after this wipes them) */
    for (u8 r = 0; r < 4; r++)
        for (u8 c = 0; c < 40; c++)
#if BGSKIN
            mapBuf[r][c] = A_BG_HI(GT_CANOPYT + (r & 3) * 4 + (c & 3));
#else
            mapBuf[r][c] = A_BG_HI(GT_SOL_LEAVES);
#endif
    /* rows 4-5: 2x scallop edge; trunk columns show wood in the gaps */
#if BGSKIN
    for (u8 c = 0; c < 40; c++) {
        mapBuf[4][c] = A_BG_HI(GT_SCALLOPT + leafMask[treePat][c] * 2);
        mapBuf[5][c] = A_BG_HI(GT_SCALLOPT + leafMask[treePat][c] * 2 + 1);
    }
    for (u8 i = 0; i < trunkColCnt[treePat]; i++) {
        u8 c = trunkCols[treePat][i];
        mapBuf[4][c] = A_BG_HI(GT_SCALLOPT_WOOD + leafMask[treePat][c] * 2);
        mapBuf[5][c] = A_BG_HI(GT_SCALLOPT_WOOD + leafMask[treePat][c] * 2 + 1);
    }
#else
    for (u8 c = 0; c < 40; c++) {
        mapBuf[4][c] = A_BG_HI(GT_SCALLOP2 + leafMask[treePat][c] * 2);
        mapBuf[5][c] = A_BG_HI(GT_SCALLOP2 + leafMask[treePat][c] * 2 + 1);
    }
    for (u8 i = 0; i < trunkColCnt[treePat]; i++) {
        u8 c = trunkCols[treePat][i];
        mapBuf[4][c] = A_BG_HI(GT_SCALLOP2_WOOD + leafMask[treePat][c] * 2);
        mapBuf[5][c] = A_BG_HI(GT_SCALLOP2_WOOD + leafMask[treePat][c] * 2 + 1);
    }
#endif
    /* rows 6-14: jungle air (transparent -> plane B backdrop) + trunks */
    for (u8 r = 6; r < 15; r++)
        for (u8 c = 0; c < 40; c++)
            mapBuf[r][c] = 0;
    for (u8 i = 0; i < trunkColCnt[treePat]; i++)
        for (u8 r = 6; r < 15; r++)
#if BGSKIN
            mapBuf[r][trunkCols[treePat][i]] = A_BG(GT_TRUNKT + (r - 6) % 6);
#else
            mapBuf[r][trunkCols[treePat][i]] = A_BG(GT_SOL_WOOD);
#endif
    /* rows 19-25: cave; rows 26-27: the floor strip transition */
    for (u8 r = 19; r < 26; r++)
        for (u8 c = 0; c < 40; c++)
#if BGSKIN
            mapBuf[r][c] = A_BG(GT_CAVET + ((r - 19) & 3) * 4 + (c & 3));
#else
            mapBuf[r][c] = A_BG(GT_SOL_BLACK);
#endif
    for (u8 c = 0; c < 40; c++) {
#if BGSKIN
        mapBuf[26][c] = A_BG(GT_FLOORA + (c & 3));
        mapBuf[27][c] = A_BG(GT_FLOORB + (c & 3));
#else
        mapBuf[26][c] = A_BG(GT_SPLIT_DIRT_BLACK_BOT + 5);  /* 2 dirt lines */
        mapBuf[27][c] = A_BG(GT_SPLIT_DIRT_BLACK_TOP + 5);  /* 6 dirt + 2 black */
#endif
    }
    dirtyRows |= 0x0FFFFFFF;
    lastPf2[0] ^= 0xFF;             /* force pit-row refresh */
    hud_invalidate();
}

/* -------------------------------------------------------------- sprites */

static const u8 copyOffs[7][3] = {
    /* NUSIZ -> copy x offsets (2600 px), 0xFF = unused */
    {0, 0xFF, 0xFF}, {0, 16, 0xFF}, {0, 32, 0xFF}, {0, 16, 32},
    {0, 0xFF, 0xFF}, {0, 0xFF, 0xFF}, {0, 32, 64},
};

/* Braided rope, drawn WITHOUT per-frame pixel plotting: per-scanline
 * plotting + a 60-tile DMA every frame cost most of a Mega Drive frame, so
 * instead the rope is 15 sprites of 32x8 pointing at PREBAKED slope-segment
 * tiles. Per 8-line group the rope moves dx in [-3..3] 2600 px (endpoints
 * exact from the accumulator walk; the bend inside a group is linearized).
 * Only the final partial group is plotted dynamically (<= 8 rows, 128B).
 * Look: 4 MD px wide, light core, dark twist thread alternating sides every
 * 2 lines, a knot (1px bulge each side) every 16 lines (row 0, even group).
 */
static u32 tailBuf[4 * 8];          /* dynamic tiles for the partial tail */

static void plot_rope_row(u32 *strip, u8 row, s16 px, u8 variant)
{
    u8 knot = (variant == 2);       /* variant 0/1 = twist parity, 2 = knot */
    s16 x0 = px - (knot ? 2 : 1);
    s16 x1 = px + (knot ? 3 : 2);
    for (s16 x = x0; x <= x1; x++) {
        if (x < 0 || x > 31)
            continue;
        u8 c = LIANA_COLOR;
        if (knot ? (x == x0 || x == x1)
                 : ((variant == 0) ? (x == x0) : (x == x1)))
            c = LIANA_PAL_DARK;
        strip[((u16)(x >> 3) << 3) + row] |= (u32)c << (28 - ((x & 7) << 2));
    }
}

/* 14 variants: [knot set (even groups) | plain set] x dx -3..3; 4 tiles
 * each, baked once and loaded at VT_ROPESEG */
static void bake_rope_segments(void)
{
    static u32 segBuf[14 * 4 * 8];
    for (u8 ks = 0; ks < 2; ks++)
        for (s8 dx = -3; dx <= 3; dx++) {
            u32 *strip = &segBuf[((u16)(ks * 7 + dx + 3)) * 32];
            for (u8 r = 0; r < 8; r++) {
                s16 px = 16 + ((s16)(2 * dx * r) >> 3);
                u8 v = (ks && r == 0) ? 2 : ((r & 2) ? 1 : 0);
                plot_rope_row(strip, r, px, v);
            }
        }
    VDP_loadTileData(segBuf, VT_ROPESEG, 14 * 4, DMA);
}

void render_init(void)
{
    VDP_setScreenWidth320();
    PAL_setColors(0, pal_full, 64, DMA);
    /* load in chunks: a single huge immediate DMA gets truncated */
    for (u16 i = 0; i < GFX_TILE_COUNT; i += 128) {
        u16 n = (u16)((GFX_TILE_COUNT - i < 128) ? GFX_TILE_COUNT - i : 128);
        VDP_loadTileData(gfx_tiles + (u32)i * 8, VT_BASE + i, n, DMA);
    }
    bake_rope_segments();
    VDP_setBackgroundColor(0);
#if BGSKIN
    /* plane B backdrop behind the transparent air band */
    {
        static u16 rowBuf[64];
        for (u8 r = 0; r < 15; r++) {
#if !PARALLAX2
            u8 fr = (r < 6) ? 0 : (u8)(r - 6);
#endif
            for (u8 c = 0; c < 64; c++)
#if PARALLAX2
                /* rows 0-5: dense canopy behind the scallop gaps;
                 * rows 6-11: far mountains; rows 12-14: jungle treeline.
                 * Both layers repeat every 32 cols (256px | 512px plane),
                 * so any hscroll value is seam-free. */
                rowBuf[c] = (r < 6)
                    ? A_BG(GT_CANOPYT + (r & 3) * 4 + (c & 3))
                    : (r < 12)
                    ? A_BG(GT_MOUNT + (r - 6) * 32 + (c & 31))
                    : A_BG(GT_TREEL + (r - 12) * 32 + (c & 31));
#elif MIST
                rowBuf[c] = (r >= 9 && r <= 11)
                    ? A_BG(GT_MIST + (r - 9) * 40 + (c % 40))
                    : A_BG(GT_FOREST + fr * 40 + (c % 40));
#else
                rowBuf[c] = A_BG(GT_FOREST + fr * 40 + (c % 40));
#endif
            VDP_setTileMapDataRow(BG_B, rowBuf, r, 0, 64, CPU);
        }
    }
#if MIST || PARALLAX2
    /* per-tile-row hscroll: plane A pinned at 0, plane B rows move as
     * independent parallax layers in render_frame */
    VDP_setScrollingMode(HSCROLL_TILE, VSCROLL_PLANE);
    {
        static s16 zeros[28];
        VDP_setHorizontalScrollTile(BG_A, 0, zeros, 28, CPU);
    }
#endif
#else
    /* plane B: green backdrop behind the transparent jungle cells */
    VDP_fillTileMapRect(BG_B, A_BG(GT_SOL_GREEN), 0, 0, 64, 15);
#endif
}

void render_frame(void)
{
    if (roomDirty) {
        rebuild_room();
        roomDirty = 0;
    }
    {
        u8 changed = (lastPf2[7] != (u8)(pf2QuickSand ^ pitBlack));
        for (u8 i = 0; i < 7; i++)
            if (lastPf2[i] != pf2Rows[i])
                changed = 1;
        if (changed) {
            for (u8 i = 0; i < 7; i++)
                lastPf2[i] = pf2Rows[i];
            lastPf2[7] = (u8)(pf2QuickSand ^ pitBlack);
            update_pit_rows();
        }
    }

    u8 si = 0;

    /* Harry: low priority so the K6 band / no-ladder ceiling swallow him.
     * The VISUAL frame is picked from game state (21-frame remaster set);
     * the logic keeps its 9 pattern ids and pixel collision masks. */
    {
        u16 visTile;
#if HARRY_PNG
        static u8 lastX, runHold, landTimer, wasAir;
        static u8 climbAnim, lastClimb;
        u8 vis;
        u8 air = (jumpIndex != 0) ||
                 (yPosHarry != JUNGLE_GROUND && yPosHarry != UNDER_GROUND &&
                  climbPos == 0 && atLiana == 0);
        if (xPosHarry != lastX) { lastX = xPosHarry; runHold = 6; }
        else if (runHold) runHold--;
        if (climbPos) {
            /* advance one climb phase per actual movement step (works the
             * same going up and down; holds the pose when idle) */
            if (climbPos != lastClimb) {
                climbAnim++;
                lastClimb = climbPos;
            }
            vis = 17 + (climbAnim & 3);
        }
        else if (atLiana)      vis = lianaDirRight ? 15 : 16;
        else if (patOfsHarry)  vis = 14;                  /* kneel */
        else if (air) {
            wasAir = 1;
            vis = (jumpIndex && jumpIndex < 12) ? 10      /* rise */
                : (jumpIndex && jumpIndex <= 20) ? 11     /* apex */
                : 12;                                     /* fall */
        } else {
            if (wasAir) { wasAir = 0; landTimer = 6; }
            if (landTimer) { landTimer--; vis = 13; }     /* land */
            else if (runHold) vis = (frameCnt >> 1) & 7;  /* run cycle */
            else vis = 8 + ((frameCnt >> 5) & 1);         /* idle */
        }
        visTile = harryVisTile[vis];
#else
        visTile = harryFrameTile[patIdHarry];
#endif
        s16 top = anchor_top((s16)HARRY_Y0 + yPosHarry + patOfsHarry + HARRY_H - 1,
                             HARRY_SPR_H);
        /* The K5/K6 ground bands are high-priority so they swallow Harry as
         * he SINKS into water/tar/a hole (the kernel's playfield-priority
         * trick). On the surface he must ride above them, or kneeling over
         * a rolling log clips his legs -- so the priority bit follows the
         * sink state instead of being permanently low. */
        u8 sinking = (yPosHarry > JUNGLE_GROUND && yPosHarry < UNDER_GROUND);
        VDP_setSpriteFull(si, HWX(MDX(xPosHarry + SPR_XOFS) + HARRY_SPR_XPIX),
                          HWY(top), HARRY_SPR_SIZE,
                          TILE_ATTR_FULL(PAL1, sinking ? 0 : 1, 0, reflectHarry,
                                         TILEA(visTile)),
                          si + 1);
        si++;
    }

    /* ground object copies (priority bit: they ride above the water band) */
    if (dispFrameId != OF_NONE) {
        u16 objTile = TILEA(objFrameTile[dispFrameId]);
        u8 objPal = PAL2, objH = 16, objSize = SPRITE_SIZE(2, 2);
        s16 objXpix = 0;
#if PROPS
        if (dispFrameId == OF_FIRE0 || dispFrameId == OF_FIRE1) {
            /* living campfire: 4-frame 16x24 animation on the props palette
             * (collision still uses the logic fire mask) */
            objTile = TILEA(GT_FIREV + ((frameCnt >> 2) & 3) * 6);
            objPal = PAL3;
            objH = 24;
            objSize = SPRITE_SIZE(2, 3);
        }
#endif
#if OBJSKIN
        if (dispFrameId == OF_LOG0 || dispFrameId == OF_LOG1)
            /* 4-frame roll tied to the log's position (2px per frame) */
            objTile = TILEA(GT_LOGV + (((xPosObject >> 1) & 3) * 4));
        if (dispFrameId == OF_CROCO0 || dispFrameId == OF_CROCO1) {
            /* croc art is wider than the 16px logic slot; center it
             * (jaw collision still uses the logic croc mask) */
            objSize = SPRITE_SIZE(CROC_WT, 2);
            objXpix = -(CROC_WT * 8 - 16) / 2;
        }
#endif
        s16 top = anchor_top(OBJ_TOP + 15 + (logShift ? 1 : 0), objH);
        const u8 *offs = copyOffs[nusize1 < 7 ? nusize1 : 0];
        for (u8 i = 0; i < 3 && offs[i] != 0xFF; i++) {
            u16 t = objTile;
#if defined(CROC_PICK) && CROC_PICK_N > 0
            /* candidate picker build: each croc copy shows a different
             * candidate so they can be compared in game, at real size */
            if (dispFrameId == OF_CROCO0 || dispFrameId == OF_CROCO1)
                t = TILEA(GT_CROCPICK + (i % CROC_PICK_N) * 16
                          + ((dispFrameId == OF_CROCO1) ? 8 : 0));
#endif
            VDP_setSpriteFull(si, HWX(MDX((u8)(xPosObject + offs[i]) + SPR_XOFS) + objXpix),
                              HWY(top), objSize,
                              TILE_ATTR_FULL(objPal, 1, 0, 0, t),
                              si + 1);
            si++;
        }
    }

    /* underground: brick wall (ladder rooms) or scorpion */
    if (wallInScene) {
        s16 bot = yMapTab[WALL_TOP + 31];        /* floor-anchored */
#if PROPS
        for (u8 k = 0; k < 2; k++) {             /* two 16x32 mockup-style segments */
            VDP_setSpriteFull(si, HWX(MDX(xPosScorpion + SPR_XOFS)),
                              HWY(bot - 32 * (2 - k) + 1), SPRITE_SIZE(2, 4),
                              TILE_ATTR_FULL(PAL3, 1, 0, 0, TILEA(GT_WALLV)),
                              si + 1);
            si++;
        }
#else
        for (u8 k = 0; k < 4; k++) {
            VDP_setSpriteFull(si, HWX(MDX(xPosScorpion + SPR_XOFS)),
                              HWY(bot - 16 * (4 - k) + 1), SPRITE_SIZE(2, 2),
                              TILE_ATTR_FULL(PAL2, 1, 0, 0, TILEA(GT_WALL)),
                              si + 1);
            si++;
        }
#endif
    } else {
        s16 top = anchor_top(SCORP_TOP + 15, 16);
        VDP_setSpriteFull(si, HWX(MDX(xPosScorpion + SPR_XOFS)), HWY(top),
                          SPRITE_SIZE(2, 2),
                          TILE_ATTR_FULL(PAL2, 1, 0, reflectScorpion,
                                         TILEA(objFrameTile[(xPosScorpion & 1)
                                               ? OF_SCORP1 : OF_SCORP0])),
                          si + 1);
        si++;
    }

    /* branches at the canopy edge (behind the high-priority leaves) */
    for (u8 i = 0; i < trunkColCnt[treePat]; i++) {
        s16 bx = (s16)trunkCols[treePat][i] * 4 - 2;
        VDP_setSpriteFull(si, HWX(MDX(bx)), HWY(yMapTab[LN_BRANCH]),
                          SPRITE_SIZE(2, 2),
                          TILE_ATTR_FULL(PAL1, 0, 0, 0, TILEA(GT_BRANCH)),
                          si + 1);
        si++;
    }

    /* liana: the per-scanline accumulator walk, stretched through the y
     * map (screen lines between consecutive logic lines repeat the x) */
    if (lianaOn) {
#ifdef DEBUG_LOAD
        dbgV0 = GET_VCOUNTER;
        dbgN = 0;
#endif
        u16 sum = 0;
        u8 lx = LIANA_ANCHOR;
        u8 bottomLine = (u8)(110 - lianaBottom);
        s16 prevS = -1;
        u8 grpX[LIANA_GROUPS], rowX[8];
        s16 lastFs = -1;
        for (u8 line = LIANA_TOP; line <= bottomLine; line++) {
            sum += hmblAdd;
            if (sum > 0xFF) {
                sum &= 0xFF;
                lx += lianaDirRight ? 1 : (u8)-1;
            }
            s16 s = yMapTab[line];
            for (s16 fs = (prevS < 0) ? s : prevS + 1; fs <= s; fs++) {
                u8 g = (u8)(fs >> 3);
                if (g >= LIANA_GROUPS)
                    break;
                if ((fs & 7) == 0)
                    grpX[g] = lx;
                rowX[fs & 7] = lx;
                lastFs = fs;
#ifdef DEBUG_LOAD
                dbgN++;
#endif
            }
            prevS = s;
        }
        if (lastFs >= 0) {
            u8 lastG = (u8)(lastFs >> 3);
            u8 endRow = (u8)(lastFs & 7);
            for (u8 g = 0; g < lastG; g++) {   /* full groups: baked tiles */
                s8 dx = (s8)(grpX[g + 1] - grpX[g]);
                if (dx < -3) dx = -3;
                else if (dx > 3) dx = 3;
                u8 v = (u8)(((g & 1) ? 0 : 7) + dx + 3);
                VDP_setSpriteFull(si, HWX(MDX((s16)grpX[g] - 8)),
                                  HWY(g * 8), SPRITE_SIZE(4, 1),
                                  TILE_ATTR_FULL(PAL1, 0, 0, 0,
                                                 VT_ROPESEG + v * 4),
                                  si + 1);
                si++;
            }
            /* partial tail group: plotted dynamically (<= 8 rows, 128B) */
            memset(tailBuf, 0, sizeof tailBuf);
            for (u8 r = 0; r <= endRow; r++) {
                u8 v = (((lastG & 1) == 0) && r == 0) ? 2
                     : ((r & 2) ? 1 : 0);
                plot_rope_row(tailBuf, r,
                              ((s16)rowX[r] - grpX[lastG] + 8) * 2, v);
            }
            VDP_setSpriteFull(si, HWX(MDX((s16)grpX[lastG] - 8)),
                              HWY(lastG * 8), SPRITE_SIZE(4, 1),
                              TILE_ATTR_FULL(PAL1, 0, 0, 0, VT_TAIL),
                              si + 1);
            si++;
            VDP_loadTileData(tailBuf, VT_TAIL, 4, DMA_QUEUE);
        }
#ifdef DEBUG_LOAD
        dbgV1 = GET_VCOUNTER;
#endif
    }

#if PARALLAX2
    /* parallax follows Harry's walking (not ambient drift): accumulate his
     * horizontal movement, far mountains at 1/8, treeline at 1/4. 65536 is
     * divisible by 8*512 and 4*512, so the u16 phase wraps seamlessly. */
    {
        static u16 pxw;
        static u8  lastXH;
        static s16 hsB[15];
        s16 d = (s16)xPosHarry - (s16)lastXH;
        lastXH = xPosHarry;
        if (d >= -4 && d <= 4)          /* ignore respawn/transition jumps */
            pxw += (u16)(d * 2);
        /* ONE backdrop: mountains and treeline are a single scene, so they
         * share a single scroll rate -- separate rates made the tree line
         * slide against the forest behind it and the scene came apart.
         * Rows 0-5 (canopy behind the scallop gaps) stay pinned to plane A. */
        s16 h = -(s16)((pxw >> 2) & 511);
        for (u8 r = 0; r < 15; r++)
            hsB[r] = (r < 6) ? 0 : h;
        VDP_setHorizontalScrollTile(BG_B, 0, hsB, 15, DMA_QUEUE);
    }
#elif MIST
    /* ambient parallax fallback: bounded drift (320px pattern only covers
     * map cols 0-63, so hscroll must stay in (-33, 0]) */
    {
        static u16 wt;
        static s16 hsB[15];
        wt++;
        u16 pf = (u16)(wt >> 5) % 48;
        u16 pm = (u16)(wt >> 6) % 64;
        s16 hf = -(s16)((pf < 24) ? pf : 47 - pf);
        s16 hm = -(s16)((pm < 32) ? pm : 63 - pm);
        for (u8 r = 0; r < 15; r++)
            hsB[r] = (r >= 9 && r <= 11) ? hm : hf;
        VDP_setHorizontalScrollTile(BG_B, 0, hsB, 15, DMA_QUEUE);
    }
#endif

    /* terminate the sprite link list and push the table */
    VDP_setSpriteFull(si, HWX(-32), HWY(-32), SPRITE_SIZE(1, 1),
                      TILE_ATTR_FULL(PAL0, 0, 0, 0, 0), 0);
    si++;
    VDP_updateSprites(si, DMA_QUEUE);

    /* flush dirty plane rows */
    for (u8 r = 0; r < 28; r++)
        if (dirtyRows & ((u32)1 << r))
            VDP_setTileMapDataRow(BG_A, mapBuf[r], r, 0, 64, DMA_QUEUE);
    dirtyRows = 0;
}
