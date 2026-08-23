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
/* VDP_setSpriteFull takes screen coordinates (adds 0x80 itself) */
#define HWX(sx)  (sx)
#define HWY(sy)  (sy)
/* Player draw offset vs position value: pixel-measured as 0 against the
 * reference (Harry face at x19-21 for xPos 16; log at 125-131 for 124).
 * Note the original HMOVE-blanks 2600 x 0..7 every line; measurements of
 * Stella captures must treat the first visible column as x=8. */
#define SPR_XOFS 0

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
static u32 dirtyRows;           /* bit r = content row r needs a row DMA */

u16 vtCr(u8 slot, u8 idx) { return VT_CR + slot * 2 + idx; }

/* single write path for plane cells: everything (room bands, HUD digits)
 * goes through the RAM map, flushed as row DMAs -- no write-order races */
void render_set_cell(u8 contentRow, u8 col, u16 attr)
{
    if (mapBuf[contentRow][col] != attr) {
        mapBuf[contentRow][col] = attr;
        dirtyRows |= (u32)1 << contentRow;
    }
}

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
        /* lower pit band = the original's kernel stripe 6, which draws
         * objects but NOT Harry: high priority hides the (low-priority)
         * Harry sprite so he sinks "into" water/pits; object sprites carry
         * the sprite priority bit and stay above it */
        mapBuf[15][c] = t15 | TILE_ATTR_PRIORITY_MASK;
        /* underground ceiling: ContKernel sets playfield priority ON in
         * no-ladder scenes (CTRLPF %100101), so the sinking Harry vanishes
         * behind it; ladder scenes run with priority OFF and show him
         * falling through the hole */
        if (!ladderFlag) {
            t16 |= TILE_ATTR_PRIORITY_MASK;
            t17 |= TILE_ATTR_PRIORITY_MASK;
        }
        mapBuf[16][c] = t16;
        mapBuf[17][c] = t17;
    }
    if (ladderFlag) {
        for (u8 r = 16; r < 21; r++) {
            mapBuf[r][19] = A_BG(GT_LADDER_L);   /* rungs at 2600 78-81 */
            mapBuf[r][20] = A_BG(GT_LADDER_R);
        }
        mapBuf[21][19] = A_BG(GT_LADDER_LF);     /* down to the cave floor */
        mapBuf[21][20] = A_BG(GT_LADDER_RF);
    }
    dirtyRows |= 0x3C000;               /* rows 14..17 */
}

/* --------------------------------------------------------- room rebuild */

static void rebuild_room(void)
{
    /* rows 4-6: solid canopy; row 7: scallop edge (both above sprites);
     * trunk columns use the wood-backed scallop so the tree stays brown
     * up to the leaves, as the original's playfield priority does */
    for (u8 c = 0; c < 40; c++) {
        mapBuf[4][c] = mapBuf[5][c] = mapBuf[6][c] = A_BG_HI(GT_SOL_LEAVES);
        mapBuf[7][c] = A_BG_HI(GT_SCALLOP + leafMask[treePat][c]);
    }
    for (u8 i = 0; i < trunkColCnt[treePat]; i++) {
        u8 c = trunkCols[treePat][i];
        mapBuf[7][c] = A_BG_HI(GT_SCALLOP_WOOD + leafMask[treePat][c]);
    }
    /* rows 8-13: jungle air (transparent -> plane B green) + tree trunks */
    for (u8 r = 8; r < 14; r++)
        for (u8 c = 0; c < 40; c++)
            mapBuf[r][c] = 0;
    for (u8 i = 0; i < trunkColCnt[treePat]; i++)
        for (u8 r = 8; r < 14; r++)
            mapBuf[r][trunkCols[treePat][i]] = A_BG(GT_SOL_WOOD);
    /* rows 18-21: cave. The floor strip is the copyright-setup lines'
     * solid playfield: it starts 2 lines BELOW Harry's underground feet
     * (kernel-relative 109..115), i.e. content 175-181 */
    for (u8 r = 18; r < 22; r++)
        for (u8 c = 0; c < 40; c++)
            mapBuf[r][c] = A_BG(GT_SOL_BLACK);
    for (u8 c = 0; c < 40; c++) {
        mapBuf[21][c] = A_BG(GT_SPLIT_DIRT_BLACK_BOT + 6);  /* last line dirt */
        mapBuf[22][c] = A_BG(GT_SPLIT_DIRT_BLACK_TOP + 5);  /* 6 dirt + 2 black */
        mapBuf[23][c] = A_BG(GT_SOL_BLACK);
    }
    /* row 23: copyright strip (dynamic tiles at fixed cells) */
    for (u8 k = 0; k < 6; k++) {
        mapBuf[23][4 + k * 2]     = TILE_ATTR_FULL(PAL0, 0, 0, 0, vtCr(k, 0));
        mapBuf[23][4 + k * 2 + 1] = TILE_ATTR_FULL(PAL0, 0, 0, 0, vtCr(k, 1));
    }
    dirtyRows |= 0xFC3FF0;          /* rows 4..13 and 18..23 */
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
    /* returns 0 if nothing to draw; frame selected by the game logic */
    if (dispFrameId == OF_NONE)
        return 0;
    *tile = objFrameTile[dispFrameId];
    return 1;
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
    /* The combined ROM retains all three editions' tiles. Immediate DMA must
     * be chunked or the transfer is truncated. */
    for (u16 i = 0; i < GFX_TILE_COUNT; i += 128) {
        u16 n = (u16)((GFX_TILE_COUNT - i < 128) ? GFX_TILE_COUNT - i : 128);
        VDP_loadTileData(gfx_tiles + (u32)i * 8, VT_BASE + i, n, DMA);
    }
    VDP_setBackgroundColor(0);
    /* plane B: green backdrop behind the jungle bands (rows 0-13), so the
     * canopy scallop can keep transparent gaps over the branch sprites */
    VDP_fillTileMapRect(BG_B, A_BG(GT_SOL_GREEN), 0, 2, 64, 14);
    /* score/timer rows: the canopy's dark green runs to the top of the
     * screen (leftover PF=$ff in the leaves color) */
    for (u8 r = 0; r < 4; r++)
        for (u8 c = 0; c < 40; c++)
            mapBuf[r][c] = A_BG(GT_SOL_LEAVES);
    dirtyRows |= 0x0F;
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
    VDP_setSpriteFull(si, HWX(MDX(xPosHarry + SPR_XOFS)), HWY(MDY(harryTop)),
                      SPRITE_SIZE(2, 3),
                      TILE_ATTR_FULL(PAL1, 0, 0, reflectHarry,
                                     TILEA(harryFrameTile[patIdHarry])),
                      si + 1);
    si++;

    /* ground object copies */
    u16 objTile;
    u8 haveObj = obj_frame_tile(&objTile);
    s16 objY = OBJ_TOP + (logShift ? 1 : 0);
    if (haveObj) {
        const u8 *offs = copyOffs[nusize1 < 7 ? nusize1 : 0];
        for (u8 i = 0; i < 3 && offs[i] != 0xFF; i++) {
            VDP_setSpriteFull(si, HWX(MDX((u8)(xPosObject + offs[i]) + SPR_XOFS)),
                              HWY(MDY(objY)), SPRITE_SIZE(2, 2),
                              TILE_ATTR_FULL(PAL2, 1, 0, 0, TILEA(objTile)),
                              si + 1);
            si++;
        }
    }

    /* underground: brick wall (ladder rooms) or scorpion */
    if (wallInScene) {
        VDP_setSpriteFull(si, HWX(MDX(xPosScorpion + SPR_XOFS)), HWY(MDY(WALL_TOP)),
                          SPRITE_SIZE(2, 2),
                          TILE_ATTR_FULL(PAL2, 1, 0, 0, TILEA(GT_WALL)), si + 1);
        si++;
        VDP_setSpriteFull(si, HWX(MDX(xPosScorpion + SPR_XOFS)), HWY(MDY(WALL_TOP + 16)),
                          SPRITE_SIZE(2, 2),
                          TILE_ATTR_FULL(PAL2, 1, 0, 0, TILEA(GT_WALL)), si + 1);
        si++;
    } else {
        VDP_setSpriteFull(si, HWX(MDX(xPosScorpion + SPR_XOFS)), HWY(MDY(SCORP_TOP)),
                          SPRITE_SIZE(2, 2),
                          TILE_ATTR_FULL(PAL2, 1, 0, reflectScorpion,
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

    /* liana: per-line phase-accumulator walk, plotted into dynamic tiles
     * (the same walk runs in game.c to latch the grab collision) */
    if (lianaOn) {
        memset(lianaBuf, 0, sizeof lianaBuf);
        u16 sum = 0;
        u8 lx = LIANA_ANCHOR;
        u8 bottomLine = (u8)(110 - lianaBottom);
        u8 grp = 0xFF, baseX = 0;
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
        }
        si += grp + 1;
        VDP_loadTileData(lianaBuf, VT_LIANA, 44, DMA_QUEUE);
    }

    /* terminate the sprite link list and push the table */
    VDP_setSpriteFull(si, HWX(-32), HWY(-32), SPRITE_SIZE(1, 1),
                      TILE_ATTR_FULL(PAL0, 0, 0, 0, 0), 0);
    si++;
    VDP_updateSprites(si, DMA_QUEUE);

    /* flush dirty plane rows */
    for (u8 r = 0; r < 24; r++)
        if (dirtyRows & ((u32)1 << r))
            VDP_setTileMapDataRow(BG_A, mapBuf[r], r + 2, 0, 64, DMA_QUEUE);
    dirtyRows = 0;
}
