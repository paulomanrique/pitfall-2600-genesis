#ifdef PC_BUILD

#include "game.h"
#include "anim.h"

#undef main
#define SDL_MAIN_HANDLED
#include <SDL.h>
#include <stdio.h>
#include <stdlib.h>

#define SINFL_IMPLEMENTATION
#include "pc/sinfl.h"

#define PC_W 1280
#define PC_H 896
#define S4(v) ((s16)(v) * 4)
#define LOGIC_X(v) ((s16)(v) * 8)
#define HARRY_MD_H 32
#define HARRY_MD_XPIX (-4)

typedef struct PcAtlasFrame {
    u16 x, y, w, h;
    s16 anchorX, anchorY;
} PcAtlasFrame;

#include "atlas_pc_generated.h"

extern void render_md_init(void);
extern void render_md_frame(void);

static u32 framePixels[PC_W * PC_H];
static u32 *atlasPixels;
static s32 parallaxPx;
static u8 lastParallaxHarry;

static const u8 copyOffs[7][3] = {
    {0, 0xFF, 0xFF}, {0, 16, 0xFF}, {0, 32, 0xFF}, {0, 16, 32},
    {0, 0xFF, 0xFF}, {0, 0xFF, 0xFF}, {0, 32, 64},
};

static s16 anchor_top(s16 feetLine, u8 h)
{
    if (feetLine < 0 || feetLine > 191)
        return 224;
    return (s16)yMapTab[feetLine] - h + 1;
}

static int imod(int value, int modulus)
{
    int r = value % modulus;
    return r < 0 ? r + modulus : r;
}

static void blend_pixel(int x, int y, u32 source, u8 opacity)
{
    if ((unsigned)x >= PC_W || (unsigned)y >= PC_H)
        return;
    u32 sa = ((source >> 24) & 255u) * opacity / 255u;
    if (!sa)
        return;
    if (sa == 255u) {
        framePixels[y * PC_W + x] = source | 0xFF000000u;
        return;
    }
    u32 dest = framePixels[y * PC_W + x];
    u32 inv = 255u - sa;
    u32 r = (((source >> 16) & 255u) * sa + ((dest >> 16) & 255u) * inv + 127u) / 255u;
    u32 g = (((source >> 8) & 255u) * sa + ((dest >> 8) & 255u) * inv + 127u) / 255u;
    u32 b = ((source & 255u) * sa + (dest & 255u) * inv + 127u) / 255u;
    framePixels[y * PC_W + x] = 0xFF000000u | (r << 16) | (g << 8) | b;
}

static u32 atlas_sample(PcAtlasId id, int x, int y)
{
    const PcAtlasFrame *f = &pcAtlasFrames[id];
    x = imod(x, f->w);
    y = imod(y, f->h);
    return atlasPixels[(f->y + y) * PC_ATLAS_WIDTH + f->x + x];
}

static void tile_rect(PcAtlasId id, int x0, int y0, int x1, int y1,
                      int sourceX, int sourceY, u8 opacity)
{
    if (x0 < 0) x0 = 0;
    if (y0 < 0) y0 = 0;
    if (x1 > PC_W) x1 = PC_W;
    if (y1 > PC_H) y1 = PC_H;
    for (int y = y0; y < y1; y++)
        for (int x = x0; x < x1; x++)
            blend_pixel(x, y, atlas_sample(id, x + sourceX, y + sourceY), opacity);
}

static void blit(PcAtlasId id, int dx, int dy, int flipH, u8 opacity)
{
    const PcAtlasFrame *f = &pcAtlasFrames[id];
    dx -= f->anchorX;
    dy -= f->anchorY;
    for (int sy = 0; sy < f->h; sy++) {
        int py = dy + sy;
        if ((unsigned)py >= PC_H)
            continue;
        for (int sx = 0; sx < f->w; sx++) {
            int px = dx + sx;
            if ((unsigned)px >= PC_W)
                continue;
            int ax = flipH ? f->w - 1 - sx : sx;
            blend_pixel(px, py,
                        atlasPixels[(f->y + sy) * PC_ATLAS_WIDTH + f->x + ax],
                        opacity);
        }
    }
}

static void fill_circle(int cx, int cy, int radius, u32 color, u8 opacity)
{
    int rr = radius * radius;
    for (int y = -radius; y <= radius; y++)
        for (int x = -radius; x <= radius; x++)
            if (x * x + y * y <= rr)
                blend_pixel(cx + x, cy + y, color, opacity);
}

static void thick_segment(int x0, int y0, int x1, int y1,
                          int radius, u32 color, u8 opacity)
{
    int dx = x1 - x0, dy = y1 - y0;
    int steps = abs(dx) > abs(dy) ? abs(dx) : abs(dy);
    if (!steps) {
        fill_circle(x0, y0, radius, color, opacity);
        return;
    }
    for (int i = 0; i <= steps; i++)
        fill_circle(x0 + dx * i / steps, y0 + dy * i / steps,
                    radius, color, opacity);
}

static void soft_shadow(int cx, int cy, int rx, int ry, u8 strength)
{
    if (rx < 1 || ry < 1)
        return;
    s32 rr = (s32)rx * rx * ry * ry;
    for (int y = -ry; y <= ry; y++) {
        for (int x = -rx; x <= rx; x++) {
            s32 d = (s32)x * x * ry * ry + (s32)y * y * rx * rx;
            if (d < rr) {
                u8 a = (u8)((s32)strength * (rr - d) / rr);
                blend_pixel(cx + x, cy + y, 0xFF071109u, a);
            }
        }
    }
}

static int is_trunk_col(u8 col)
{
    for (u8 i = 0; i < trunkColCnt[treePat]; i++)
        if (trunkCols[treePat][i] == col)
            return 1;
    return 0;
}

static void draw_far_background(void)
{
    u32 clear = 0xFF152A19u;
    for (int i = 0; i < PC_W * PC_H; i++)
        framePixels[i] = clear;

    tile_rect(PC_ATLAS_CANOPY_FILL, 0, 0, PC_W, 48 * 4, 0, 0, 255);
    tile_rect(PC_ATLAS_BG_MOUNTAINS, 0, 48 * 4, PC_W, 96 * 4,
              parallaxPx, -48 * 4, 255);
    tile_rect(PC_ATLAS_BG_TREELINE, 0, 96 * 4, PC_W, 120 * 4,
              parallaxPx, -96 * 4, 255);

    /* Trunks use the exact tile columns selected by the MD leaf pattern. */
    for (u8 i = 0; i < trunkColCnt[treePat]; i++) {
        int x = trunkCols[treePat][i] * 8 * 4;
        tile_rect(PC_ATLAS_TRUNK, x, 32 * 4, x + 8 * 4, 120 * 4,
                  -x, -32 * 4, 255);
    }

    tile_rect(PC_ATLAS_DIRT_TOP, 0, 120 * 4, PC_W, 136 * 4,
              0, -120 * 4, 255);
    tile_rect(PC_ATLAS_DIRT_STRATA, 0, 136 * 4, PC_W, 144 * 4,
              0, -136 * 4, 255);
    tile_rect(PC_ATLAS_CEILING, 0, 144 * 4, PC_W, 152 * 4,
              0, -144 * 4, 255);
    tile_rect(PC_ATLAS_CAVE_FILL, 0, 152 * 4, PC_W, 208 * 4,
              0, -152 * 4, 255);
    tile_rect(PC_ATLAS_CAVE_FLOOR, 0, 208 * 4, PC_W, PC_H,
              0, -208 * 4, 255);
}

static u8 pf2_col_bit(u8 pattern, u8 col)
{
    u8 j = (col < 20) ? (u8)(col - 12) : (u8)(27 - col);
    return (u8)((pattern >> j) & 1u);
}

static int pool_at_md_pixel(int mdX, int mdY)
{
    u8 col = (u8)(mdX >> 3);
    if (col < 12 || col > 27)
        return 0;
    if (mdY >= 120 && mdY < 128) {
        u8 k = 1;
        while (k < 8 && pf2_col_bit(pf2Rows[7 - k], col)) k++;
        return (mdY & 7) >= k;
    }
    if (mdY >= 128 && mdY < 136) {
        u8 g = 0;
        while (g < 8 && !pf2_col_bit(pf2Rows[(g < 7) ? g : 6], col)) g++;
        return (mdY & 7) < g;
    }
    if (mdY >= 136 && mdY < 152)
        return !pf2_col_bit(pf2QuickSand, col);
    return 0;
}

static void draw_pool_range(int y0, int y1)
{
    int oily = pitBlack && sceneType > HOLE3_SCENE;
    PcAtlasId surface = oily ? PC_ATLAS_OIL : PC_ATLAS_WATER;
    u8 alpha = oily ? 174 : 150;
    for (int y = y0; y < y1; y++) {
        int mdY = y >> 2;
        for (int x = 12 * 8 * 4; x < 28 * 8 * 4; x++) {
            if (!pool_at_md_pixel(x >> 2, mdY))
                continue;
            if (pitBlack && !oily) {
                u32 cave = atlas_sample(PC_ATLAS_CAVE_FILL, x, y - 152 * 4);
                blend_pixel(x, y, cave, 255);
            } else {
                u32 liquid = atlas_sample(surface, x, y - 120 * 4);
                blend_pixel(x, y, liquid, alpha);
            }
        }
    }
}

static void redraw_high_ground(void)
{
    /* Row 16 is always priority; rows 17-18 are priority without a ladder. */
    tile_rect(PC_ATLAS_DIRT_TOP, 0, 128 * 4, PC_W, 136 * 4,
              0, -120 * 4, 255);
    draw_pool_range(128 * 4, 136 * 4);
    if (!ladderFlag) {
        tile_rect(PC_ATLAS_DIRT_STRATA, 0, 136 * 4, PC_W, 144 * 4,
                  0, -136 * 4, 255);
        tile_rect(PC_ATLAS_CEILING, 0, 144 * 4, PC_W, 152 * 4,
                  0, -144 * 4, 255);
        draw_pool_range(136 * 4, 152 * 4);
    }
}

static void draw_foreground_canopy(void)
{
    tile_rect(PC_ATLAS_CANOPY_FILL, 0, 0, PC_W, 32 * 4, 0, 0, 255);
    for (int y = 32 * 4; y < 48 * 4; y++) {
        int group = ((y >> 2) - 32) >> 2;
        for (int x = 0; x < PC_W; x++) {
            u8 col = (u8)(x / (8 * 4));
            int leaf = (leafMask[treePat][col] >> group) & 1;
            if (leaf) {
                blend_pixel(x, y, atlas_sample(PC_ATLAS_CANOPY_FILL, x, y), 255);
            } else if (is_trunk_col(col)) {
                blend_pixel(x, y, atlas_sample(PC_ATLAS_TRUNK,
                            x - col * 8 * 4, y - 32 * 4), 255);
            }
        }
    }
}

static void draw_branches(void)
{
    for (u8 i = 0; i < trunkColCnt[treePat]; i++) {
        int x = S4((s16)trunkCols[treePat][i] * 8 - 4);
        int y = S4(yMapTab[LN_BRANCH]);
        thick_segment(x + 31, y + 62, x + 12, y + 25, 6, 0xFF4B2C12u, 255);
        thick_segment(x + 19, y + 40, x + 4, y + 21, 4, 0xFF75451Fu, 255);
        thick_segment(x + 18, y + 39, x + 38, y + 17, 4, 0xFF75451Fu, 255);
        thick_segment(x + 14, y + 24, x + 5, y + 18, 1, 0xFFC18A43u, 230);
    }
}

static void draw_liana(void)
{
    if (!lianaOn)
        return;
    int pointsX[128], pointsY[128], count = 0;
    u16 sum = 0;
    u8 lx = LIANA_ANCHOR;
    u8 bottomLine = (u8)(110 - lianaBottom);
    s16 previousScreen = -1;
    for (u8 line = LIANA_TOP; line <= bottomLine; line++) {
        sum += hmblAdd;
        if (sum > 0xFF) {
            sum &= 0xFF;
            lx += lianaDirRight ? 1 : (u8)-1;
        }
        s16 screen = yMapTab[line];
        for (s16 sy = previousScreen < 0 ? screen : previousScreen + 1;
             sy <= screen && count < 128; sy++) {
            pointsX[count] = LOGIC_X(lx);
            pointsY[count] = S4(sy);
            count++;
        }
        previousScreen = screen;
    }
    for (int i = 1; i < count; i++)
        thick_segment(pointsX[i - 1], pointsY[i - 1], pointsX[i], pointsY[i],
                      8, 0xFF3B2411u, 255);
    for (int i = 1; i < count; i++)
        thick_segment(pointsX[i - 1] - 1, pointsY[i - 1],
                      pointsX[i] - 1, pointsY[i], 5, 0xFF98602Bu, 255);
    for (int i = 1; i < count; i++)
        thick_segment(pointsX[i - 1] - 3, pointsY[i - 1],
                      pointsX[i] - 3, pointsY[i], 2, 0xFFD5A252u, 220);
}

static PcAtlasId object_frame(u8 frameId)
{
    static const PcAtlasId map[] = {
        PC_ATLAS_LOG0, PC_ATLAS_LOG1, PC_ATLAS_FIRE0, PC_ATLAS_FIRE1,
        PC_ATLAS_COBRA0, PC_ATLAS_COBRA1, PC_ATLAS_CROC0, PC_ATLAS_CROC1,
        PC_ATLAS_MONEYBAG, PC_ATLAS_SILVERBAR, PC_ATLAS_SILVERBAR,
        PC_ATLAS_GOLDBAR, PC_ATLAS_GOLDBAR, PC_ATLAS_RING,
        PC_ATLAS_SCORPION0, PC_ATLAS_SCORPION1, PC_ATLAS_WALL,
    };
    return map[frameId < sizeof map / sizeof map[0] ? frameId : 0];
}

static void draw_harry_shadow(void)
{
    s16 feet = (s16)HARRY_Y0 + yPosHarry + patOfsHarry + HARRY_H - 1;
    if (feet >= 0 && feet <= 191)
        soft_shadow(LOGIC_X(xPosHarry) + 8 * 4, S4(yMapTab[feet]) + 2,
                    28, 8, 70);
}

static void draw_harry(u8 visualFrame)
{
    s16 top = anchor_top((s16)HARRY_Y0 + yPosHarry + patOfsHarry + HARRY_H - 1,
                         HARRY_MD_H);
    blit((PcAtlasId)(PC_ATLAS_RUN0 + visualFrame),
         S4((s16)xPosHarry * 2 + HARRY_MD_XPIX), S4(top), reflectHarry, 255);
}

static void draw_ground_objects(int shadowsOnly)
{
    if (dispFrameId == OF_NONE)
        return;
    PcAtlasId id = object_frame(dispFrameId);
    int objectH = 16;
    int objectX = 0;
    if (dispFrameId == OF_FIRE0 || dispFrameId == OF_FIRE1) {
        id = (PcAtlasId)(PC_ATLAS_FIRE0 + ((frameCnt >> 2) & 3));
        objectH = 24;
    } else if (dispFrameId == OF_LOG0 || dispFrameId == OF_LOG1) {
        id = (PcAtlasId)(PC_ATLAS_LOG0 + ((xPosObject >> 1) & 3));
    } else if (dispFrameId == OF_CROCO0 || dispFrameId == OF_CROCO1) {
        objectX = -8;
    }
    s16 top = anchor_top(OBJ_TOP + 15 + (logShift ? 1 : 0), (u8)objectH);
    const u8 *offs = copyOffs[nusize1 < 7 ? nusize1 : 0];
    for (u8 i = 0; i < 3 && offs[i] != 0xFF; i++) {
        int x = LOGIC_X((u8)(xPosObject + offs[i])) + S4(objectX);
        if (shadowsOnly) {
            int width = pcAtlasFrames[id].w;
            soft_shadow(x + width / 2, S4(top + objectH) - 2,
                        width / 3, 7, 62);
        } else {
            blit(id, x, S4(top), 0, 255);
        }
    }
}

static void draw_underground(int shadowsOnly)
{
    if (wallInScene) {
        if (shadowsOnly)
            return;
        s16 bottom = yMapTab[WALL_TOP + 31];
        for (u8 k = 0; k < 2; k++)
            blit(PC_ATLAS_WALL, LOGIC_X(xPosScorpion),
                 S4(bottom - 32 * (2 - k) + 1), 0, 255);
    } else {
        PcAtlasId id = (xPosScorpion & 1) ? PC_ATLAS_SCORPION1
                                          : PC_ATLAS_SCORPION0;
        s16 top = anchor_top(SCORP_TOP + 15, 16);
        int x = LOGIC_X(xPosScorpion);
        if (shadowsOnly)
            soft_shadow(x + 32, S4(top + 16) - 2, 23, 6, 58);
        else
            blit(id, x, S4(top), reflectScorpion, 255);
    }
}

static const u8 font5x7[12][7] = {
    {14,17,19,21,25,17,14}, {4,12,4,4,4,4,14},
    {14,17,1,2,4,8,31}, {30,1,1,14,1,1,30},
    {2,6,10,18,31,2,2}, {31,16,16,30,1,1,30},
    {14,16,16,30,17,17,14}, {31,1,2,4,8,8,8},
    {14,17,17,14,17,17,14}, {14,17,17,15,1,1,14},
    {0,4,4,0,4,4,0}, {0,0,0,0,0,0,0},
};

static void draw_digit(int col, int row, u8 digit)
{
    int x0 = col * 8 * 4 + 6;
    int y0 = row * 8 * 4 + 4;
    if (digit > 11) digit = 11;
    for (int gy = 0; gy < 7; gy++)
        for (int gx = 0; gx < 5; gx++)
            if (font5x7[digit][gy] & (1 << (4 - gx)))
                for (int yy = 0; yy < 7; yy++)
                    for (int xx = 0; xx < 4; xx++) {
                        blend_pixel(x0 + gx * 4 + xx + 2, y0 + gy * 7 + yy + 2,
                                    0xFF102014u, 155);
                        blend_pixel(x0 + gx * 4 + xx, y0 + gy * 7 + yy,
                                    0xFFF4E8B0u, 255);
                    }
}

static void draw_hud(void)
{
    u8 score[6] = {(u8)(scoreHi >> 4), (u8)(scoreHi & 15),
                   (u8)(scoreMed >> 4), (u8)(scoreMed & 15),
                   (u8)(scoreLo >> 4), (u8)(scoreLo & 15)};
    u8 blank = 1;
    for (u8 i = 0; i < 6; i++) {
        u8 d = score[i];
        if (blank && i < 5 && d == 0) d = 11;
        else blank = 0;
        draw_digit(4 + i, 0, d);
    }
    u8 hats = livesPat == 0xA0 ? 2 : livesPat == 0x80 ? 1 : 0;
    if (hats >= 1) blit(PC_ATLAS_HAT, 4 * 8 * 4, 2 * 8 * 4, 0, 255);
    if (hats >= 2) blit(PC_ATLAS_HAT, 6 * 8 * 4, 2 * 8 * 4, 0, 255);
    draw_digit(9, 2, (timerHi >> 4) ? (u8)(timerHi >> 4) : 11);
    draw_digit(10, 2, timerHi & 15);
    draw_digit(11, 2, 10);
    draw_digit(12, 2, timerMed >> 4);
    draw_digit(13, 2, timerMed & 15);
}

static void load_atlas(void)
{
    size_t expected = (size_t)PC_ATLAS_WIDTH * PC_ATLAS_HEIGHT * sizeof(u32);
    if (expected != PC_ATLAS_RAW_SIZE) {
        fprintf(stderr, "Embedded PC atlas dimensions are inconsistent\n");
        exit(1);
    }
    atlasPixels = (u32 *)malloc(expected);
    if (!atlasPixels) {
        fprintf(stderr, "Could not allocate PC atlas pixels\n");
        exit(1);
    }
    int result = zsinflate(atlasPixels, (int)expected,
                           pcAtlasCompressed, (int)PC_ATLAS_COMPRESSED_SIZE);
    if (result != (int)expected) {
        fprintf(stderr, "Could not decompress embedded PC atlas (%d of %zu bytes)\n",
                result, expected);
        free(atlasPixels);
        atlasPixels = NULL;
        exit(1);
    }
}

void render_init(void)
{
    if (SGDK_PC_is_md()) {
        render_md_init();
        return;
    }
    load_atlas();
    SGDK_PC_set_fullcolor_frame(framePixels, PC_W, PC_H);
}

void render_frame(void)
{
    if (SGDK_PC_is_md()) {
        render_md_frame();
        return;
    }

    s16 delta = (s16)xPosHarry - (s16)lastParallaxHarry;
    lastParallaxHarry = xPosHarry;
    if (delta >= -4 && delta <= 4)
        parallaxPx += delta * 2; /* quarter-speed, at native 4x precision */

    u8 visualFrame = anim_harry_frame();
    u8 sinking = yPosHarry > JUNGLE_GROUND && yPosHarry < UNDER_GROUND;

    draw_far_background();
    draw_pool_range(120 * 4, 152 * 4);
    if (ladderFlag) {
        int ladderX = S4((s16)LADDER_X * 2 - 4);
        tile_rect(PC_ATLAS_LADDER, ladderX, 136 * 4,
                  ladderX + 16 * 4, 216 * 4, -ladderX, -136 * 4, 255);
    }
    draw_branches();
    draw_liana();

    if (sinking) {
        draw_harry_shadow();
        draw_harry(visualFrame);
    }
    draw_foreground_canopy();
    redraw_high_ground();

    draw_ground_objects(1);
    draw_underground(1);
    if (!sinking)
        draw_harry_shadow();
    draw_ground_objects(0);
    draw_underground(0);
    if (!sinking)
        draw_harry(visualFrame);
    draw_hud();

    roomDirty = 0;
    SGDK_PC_set_fullcolor_frame(framePixels, PC_W, PC_H);
}

#endif
