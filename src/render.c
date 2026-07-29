/* Renderer: the only module that talks to the VDP.
 *
 * H40 320x224. One 2600 pixel = 2x1 MD pixels (exact aspect: both span the
 * full active width, scanlines map 1:1). The 192 content lines sit 16 lines
 * from the top; the 40 playfield "pixels" of the 2600 map exactly onto the
 * 40 tile columns of the plane.
 *
 * Background = plane A, rebuilt into a RAM map buffer and row-DMA'd on room
 * change (hard cut, like the original). Harry/objects/liana/branches =
 * hardware sprites. The liana is re-plotted per line into dynamic tiles each
 * frame, running the same phase-accumulator walk the 2600 kernel runs per
 * scanline. Collision flags for the next logic frame are latched here.
 */
#include "game.h"

#define MDX(x)   ((s16)(x) * 2)
#define MDY(ln)  ((s16)(ln) + 16)
#define HWX(sx)  (0x80 + (sx))
#define HWY(sy)  (0x80 + (sy))

#define VT_BASE   TILE_USER_INDEX
#define VT_LIANA  (VT_BASE + GFX_TILE_COUNT)      /* 11 groups x 4 tiles */
#define VT_CR     (VT_LIANA + 44)                 /* copyright: 6 slots x 4 */
#define TILEA(i)  (VT_BASE + (i))

#define A_BG(t)      TILE_ATTR_FULL(PAL0, 0, 0, 0, TILEA(t))
#define A_BG_HI(t)   TILE_ATTR_FULL(PAL0, 1, 0, 0, TILEA(t))

/* PAL1 color index used for the liana rope (BROWN-2, see gen_assets PAL1) */
#define LIANA_COLOR  5

static u16 mapBuf[24][64];      /* content rows; plane row = content row + 2 */
static u32 lianaBuf[44 * 8];
static u8  lastPf2[8];          /* pit-band change detection */

u16 vtCr(u8 slot, u8 idx) { return VT_CR + slot * 4 + idx; }

/* ------------------------------------------------------------ pit bands */

static u16 splitTop(u8 k)   /* dirt over pit, k dirt lines (1..7) */
{
    u8 base = pitBlack ? GT_SPLIT_DIRT_BLACK_TOP : GT_SPLIT_DIRT_BLUE_TOP;
    return A_BG(base + k - 1);
}
static u16 splitBot(u8 k)   /* pit over dirt, k pit lines (1..7) */
{
    u8 base = pitBlack ? GT_SPLIT_DIRT_BLACK_BOT : GT_SPLIT_DIRT_BLUE_BOT;
    return A_BG(base + k - 1);
}
static u16 solidPit(void)
{
    return A_BG(pitBlack ? GT_SOL_BLACK : GT_SOL_BLUE);
}

static u8 pf2ColBit(u8 pat, u8 col)   /* col 12..27 -> PF2 bit (mirrored) */
{
    u8 j = (col < 20) ? (u8)(col - 12) : (u8)(27 - col);
    return (pat >> j) & 1;
}

static void update_pit_rows(void)
{
    for (u8 c = 0; c < 40; c++) {
        u16 t14 = A_BG(GT_SOL_DIRT), t15 = A_BG(GT_SOL_DIRT);
        u16 t16 = A_BG(GT_SOL_BROWN);
        u16 t17 = A_BG(GT_SPLIT_BROWN_BLACK_TOP + 3);   /* 4 brown lines */
        if (c >= 12 && c <= 27) {
            /* row 14: pad line + K5 pattern (pit widens downward) */
            u8 k = 1;
            while (k < 8 && pf2ColBit(pf2Rows[7 - k], c)) k++;
            t14 = (k == 8) ? A_BG(GT_SOL_DIRT) : splitTop(k);
            /* row 15: K6 pattern (pit narrows again) */
            u8 g = 0;
            while (g < 8 && !pf2ColBit(pf2Rows[(g < 7) ? g : 6], c)) g++;
            t15 = (g == 0) ? A_BG(GT_SOL_DIRT) : (g == 8) ? solidPit() : splitBot(g);
            /* underground ceiling: hole continues through it (ladder rooms) */
            if (!pf2ColBit(pf2QuickSand, c))
                t16 = t17 = A_BG(GT_SOL_BLACK);
        }
        mapBuf[14][c] = t14;
        mapBuf[15][c] = t15;
        mapBuf[16][c] = t16;
        mapBuf[17][c] = t17;
    }
    if (ladderFlag)
        for (u8 r = 16; r < 22; r++)
            mapBuf[r][LADDER_X / 4] = A_BG(GT_LADDER);
    for (u8 r = 14; r < 18; r++)
        VDP_setTileMapDataRow(BG_A, mapBuf[r], r + 2, 0, 64, DMA_QUEUE);
}

/* --------------------------------------------------------- room rebuild */

static void rebuild_room(void)
{
    /* rows 4-6: solid canopy; row 7: scallop edge (both above sprites) */
    for (u8 c = 0; c < 40; c++) {
        mapBuf[4][c] = mapBuf[5][c] = mapBuf[6][c] = A_BG_HI(GT_SOL_LEAVES);
        mapBuf[7][c] = A_BG_HI(GT_SCALLOP + leafMask[treePat][c]);
    }
    /* rows 8-13: jungle air + tree trunks */
    for (u8 r = 8; r < 14; r++)
        for (u8 c = 0; c < 40; c++)
            mapBuf[r][c] = A_BG(GT_SOL_GREEN);
    for (u8 i = 0; i < trunkColCnt[treePat]; i++)
        for (u8 r = 8; r < 14; r++)
            mapBuf[r][trunkCols[treePat][i]] = A_BG(GT_SOL_WOOD);
    /* rows 18-21: cave */
    for (u8 r = 18; r < 22; r++)
        for (u8 c = 0; c < 40; c++)
            mapBuf[r][c] = A_BG(GT_SOL_BLACK);
    /* rows 22-23: copyright strip (dynamic tiles at fixed cells) */
    for (u8 c = 0; c < 40; c++)
        mapBuf[22][c] = mapBuf[23][c] = A_BG(GT_SOL_BLACK);
    for (u8 k = 0; k < 6; k++) {
        mapBuf[22][14 + k * 2]     = TILE_ATTR_FULL(PAL0, 0, 0, 0, vtCr(k, 0));
        mapBuf[22][14 + k * 2 + 1] = TILE_ATTR_FULL(PAL0, 0, 0, 0, vtCr(k, 1));
        mapBuf[23][14 + k * 2]     = TILE_ATTR_FULL(PAL0, 0, 0, 0, vtCr(k, 2));
        mapBuf[23][14 + k * 2 + 1] = TILE_ATTR_FULL(PAL0, 0, 0, 0, vtCr(k, 3));
    }
    for (u8 r = 4; r < 14; r++)
        VDP_setTileMapDataRow(BG_A, mapBuf[r], r + 2, 0, 64, DMA_QUEUE);
    for (u8 r = 18; r < 24; r++)
        VDP_setTileMapDataRow(BG_A, mapBuf[r], r + 2, 0, 64, DMA_QUEUE);
    lastPf2[0] ^= 0xFF;             /* force pit-row refresh */
}

/* -------------------------------------------------------------- sprites */

static const u8 copyOffs[7][3] = {
    /* NUSIZ -> copy x offsets (2600 px), 0xFF = unused */
    {0, 0xFF, 0xFF}, {0, 16, 0xFF}, {0, 32, 0xFF}, {0, 16, 32},
    {0, 0xFF, 0xFF}, {0, 0xFF, 0xFF}, {0, 32, 64},
};

static u8 obj_frame_tile(u16 *tile)
{
    /* returns 0 if nothing to draw */
    if (crocoTab[sceneType]) {
        *tile = dispAlt ? GT_CROCO1 : GT_CROCO0;
        return 1;
    }
    switch (dispObj) {
    case 0: case 1: case 2: case 3: case 4: case 5:
        *tile = dispAlt ? GT_LOG1 : GT_LOG0; return 1;
    case ID_FIRE:  *tile = dispAlt ? GT_FIRE1 : GT_FIRE0; return 1;
    case ID_COBRA: *tile = dispAlt ? GT_COBRA1 : GT_COBRA0; return 1;
    case 8:  *tile = GT_MONEY; return 1;
    case 9:  *tile = dispAlt ? GT_SILVER1 : GT_SILVER0; return 1;
    case 10: *tile = dispAlt ? GT_GOLD1 : GT_GOLD0; return 1;
    case 11: *tile = GT_RING; return 1;
    default: return 0;              /* ID_NOTHING */
    }
}

static u8 boxes_overlap(s16 ax0, s16 ax1, s16 ay0, s16 ay1,
                        s16 bx0, s16 bx1, s16 by0, s16 by1)
{
    return ax0 <= bx1 && bx0 <= ax1 && ay0 <= by1 && by0 <= ay1;
}

static void plot_liana_px(u8 grp, u8 row, s16 px)
{
    for (u8 i = 0; i < 2; i++, px++) {   /* rope is 1 2600-px = 2 MD px */
        if (px < 0 || px > 31)
            continue;
        u32 *w = &lianaBuf[(u16)grp * 32 + (u16)((px >> 3) << 3) + row];
        *w |= (u32)LIANA_COLOR << (28 - ((px & 7) << 2));
    }
}

void render_init(void)
{
    VDP_setScreenWidth320();
    PAL_setColors(0, pal_full, 64, DMA);
    VDP_loadTileData(gfx_tiles, VT_BASE, GFX_TILE_COUNT, DMA);
    VDP_setBackgroundColor(0);
    /* score/timer rows: green backdrop for the HUD glyph cells */
    for (u8 r = 0; r < 4; r++) {
        for (u8 c = 0; c < 40; c++)
            mapBuf[r][c] = A_BG(GT_SOL_GREEN);
        VDP_setTileMapDataRow(BG_A, mapBuf[r], r + 2, 0, 64, DMA_QUEUE);
    }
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
    s16 harryTop = (s16)HARRY_Y0 + yPosHarry + patOfsHarry;

    /* Harry */
    VDP_setSpriteFull(si, HWX(MDX(xPosHarry)), HWY(MDY(harryTop)),
                      SPRITE_SIZE(2, 3),
                      TILE_ATTR_FULL(PAL1, 0, 0, reflectHarry,
                                     TILEA(harryFrameTile[patIdHarry])),
                      si + 1);
    si++;

    /* ground object copies */
    u16 objTile;
    u8 haveObj = obj_frame_tile(&objTile);
    s16 objY = OBJ_TOP + (logShift ? 1 : 0);
    u8 nCopies = 0;
    if (haveObj) {
        const u8 *offs = copyOffs[nusize1 < 7 ? nusize1 : 0];
        for (u8 i = 0; i < 3 && offs[i] != 0xFF; i++) {
            VDP_setSpriteFull(si, HWX(MDX((u8)(xPosObject + offs[i]))),
                              HWY(MDY(objY)), SPRITE_SIZE(2, 2),
                              TILE_ATTR_FULL(PAL2, 0, 0, 0, TILEA(objTile)),
                              si + 1);
            si++;
            nCopies++;
        }
    }

    /* underground: brick wall (ladder rooms) or scorpion */
    wallInScene = (ladderFlag != 0);
    if (wallInScene) {
        VDP_setSpriteFull(si, HWX(MDX(xPosScorpion)), HWY(MDY(WALL_TOP)),
                          SPRITE_SIZE(2, 2),
                          TILE_ATTR_FULL(PAL2, 0, 0, 0, TILEA(GT_WALL)), si + 1);
        si++;
        VDP_setSpriteFull(si, HWX(MDX(xPosScorpion)), HWY(MDY(WALL_TOP + 16)),
                          SPRITE_SIZE(2, 2),
                          TILE_ATTR_FULL(PAL2, 0, 0, 0, TILEA(GT_WALL)), si + 1);
        si++;
    } else {
        VDP_setSpriteFull(si, HWX(MDX(xPosScorpion)), HWY(MDY(SCORP_TOP)),
                          SPRITE_SIZE(2, 2),
                          TILE_ATTR_FULL(PAL2, 0, 0, reflectScorpion,
                                         TILEA((xPosScorpion & 1) ? GT_SCORP1
                                                                  : GT_SCORP0)),
                          si + 1);
        si++;
    }

    /* branches (one per trunk, just above the canopy edge) */
    for (u8 i = 0; i < trunkColCnt[treePat]; i++) {
        s16 bx = (s16)trunkCols[treePat][i] * 4 - 2;
        VDP_setSpriteFull(si, HWX(MDX(bx)), HWY(MDY(LN_BRANCH)),
                          SPRITE_SIZE(2, 2),
                          TILE_ATTR_FULL(PAL1, 0, 0, 0, TILEA(GT_BRANCH)),
                          si + 1);
        si++;
    }

    /* liana: per-line phase-accumulator walk, plotted into dynamic tiles */
    hitLianaFlag = 0;
    if (lianaOn) {
        memset(lianaBuf, 0, sizeof lianaBuf);
        u16 sum = 0;
        u8 lx = LIANA_ANCHOR;
        u8 bottomLine = (u8)(110 - lianaBottom);
        u8 grp = 0xFF, baseX = 0;
        s16 hx0 = xPosHarry + 1, hx1 = xPosHarry + 6;
        for (u8 line = LIANA_TOP; line <= bottomLine; line++) {
            sum += hmblAdd;
            if (sum > 0xFF) {
                sum &= 0xFF;
                lx += lianaDirRight ? 1 : (u8)-1;
            }
            u8 g = (u8)((line - LIANA_TOP) >> 3);
            if (g >= 11)
                break;
            if (g != grp) {
                grp = g;
                baseX = lx;
                VDP_setSpriteFull(si + g, HWX(MDX((s16)baseX - 8)),
                                  HWY(MDY(LIANA_TOP + g * 8)),
                                  SPRITE_SIZE(4, 1),
                                  TILE_ATTR_FULL(PAL1, 0, 0, 0, VT_LIANA + g * 4),
                                  si + g + 1);
            }
            plot_liana_px(g, (u8)(line & 7), ((s16)lx - baseX + 8) * 2);
            if (line >= harryTop && line <= harryTop + 21 &&
                lx >= hx0 && lx <= hx1)
                hitLianaFlag = 1;
        }
        si += grp + 1;
        VDP_loadTileData(lianaBuf, VT_LIANA, 44, DMA_QUEUE);
    }

    /* terminate the sprite link list and push the table */
    VDP_setSpriteFull(si, HWX(-32), HWY(-32), SPRITE_SIZE(1, 1),
                      TILE_ATTR_FULL(PAL0, 0, 0, 0, 0), 0);
    si++;
    VDP_updateSprites(si, DMA_QUEUE);

    /* ---- collision latch for the next logic frame (TIA CXPPMM analog) ---- */
    cxHarryObj = 0;
    s16 hx0 = xPosHarry + 1, hx1 = xPosHarry + 6;
    s16 hy0 = harryTop, hy1 = harryTop + HARRY_H - 1;
    if (haveObj) {
        const u8 *offs = copyOffs[nusize1 < 7 ? nusize1 : 0];
        for (u8 i = 0; i < nCopies; i++) {
            s16 ox = (u8)(xPosObject + offs[i]);
            if (boxes_overlap(hx0, hx1, hy0, hy1,
                              ox, ox + 7, objY, objY + 15))
                cxHarryObj = 1;
        }
    }
    if (wallInScene) {
        if (boxes_overlap(hx0, hx1, hy0, hy1, xPosScorpion, xPosScorpion + 7,
                          WALL_TOP, WALL_TOP + 31))
            cxHarryObj = 1;
    } else {
        if (boxes_overlap(hx0, hx1, hy0, hy1, xPosScorpion, xPosScorpion + 7,
                          SCORP_TOP + 5, SCORP_TOP + 15))
            cxHarryObj = 1;
    }
}
