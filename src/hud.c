/* HUD: score (6 BCD digits), timer (M:SS with lives bars), copyright strip.
 * Digits are 2x2 tile cells on plane A; only redrawn on change. The
 * copyright strip is a sliding 8-line window over the banner bitmap, doubled
 * into 24 dynamic tiles (the death/attract scroll animation).
 */
#include "game.h"

#define HUD_COL   12         /* score/timer slots at tile cols 12..23 */
#define CR_ROW0   22

extern u16 vtCr(u8 slot, u8 idx);
extern void render_set_cell(u8 contentRow, u8 col, u16 attr);

static const u16 digitTile[10 + 2] = { 0 };  /* filled at init from defines */
static u16 dTile[12];
static u8  lastScore[3] = { 0xFF, 0xFF, 0xFF };
static u8  lastTimer[2] = { 0xFF, 0xFF };
static u8  lastLives = 0xFF;
static u8  lastCrY = 0xFF;
static u32 crBuf[24 * 8];

static void put_glyph(u8 slot, u8 row0, u16 tileBase)
{
    u8 x = HUD_COL + slot * 2;
    render_set_cell(row0,     x,     TILE_ATTR_FULL(PAL0, 0, 0, 0, TILE_USER_INDEX + tileBase));
    render_set_cell(row0,     x + 1, TILE_ATTR_FULL(PAL0, 0, 0, 0, TILE_USER_INDEX + tileBase + 1));
    render_set_cell(row0 + 1, x,     TILE_ATTR_FULL(PAL0, 0, 0, 0, TILE_USER_INDEX + tileBase + 2));
    render_set_cell(row0 + 1, x + 1, TILE_ATTR_FULL(PAL0, 0, 0, 0, TILE_USER_INDEX + tileBase + 3));
}

void hud_init(void)
{
    dTile[0] = GT_ZERO;  dTile[1] = GT_ONE;   dTile[2] = GT_TWO;
    dTile[3] = GT_THREE; dTile[4] = GT_FOUR;  dTile[5] = GT_FIVE;
    dTile[6] = GT_SIX;   dTile[7] = GT_SEVEN; dTile[8] = GT_EIGHT;
    dTile[9] = GT_NINE;  dTile[10] = GT_DOUBLEPOINT; dTile[11] = GT_SPACE;
    lastScore[0] = lastScore[1] = lastScore[2] = 0xFF;
    lastTimer[0] = lastTimer[1] = 0xFF;
    lastLives = lastCrY = 0xFF;
    (void)digitTile;
}

static void draw_score(void)
{
    u8 d[6] = { (u8)(scoreHi >> 4), (u8)(scoreHi & 15), (u8)(scoreMed >> 4),
                (u8)(scoreMed & 15), (u8)(scoreLo >> 4), (u8)(scoreLo & 15) };
    u8 blank = 1;
    for (u8 i = 0; i < 6; i++) {
        u8 t;
        if (blank && i < 5 && d[i] == 0)
            t = 11;                      /* leading zeros -> space */
        else {
            blank = 0;
            t = d[i];
        }
        put_glyph(i, 0, dTile[t]);
    }
}

static void draw_timer(void)
{
    u16 lv = (livesPat == 0xA0) ? GT_LIVES2 :
             (livesPat == 0x80) ? GT_LIVES1 : GT_LIVES0;
    put_glyph(0, 2, lv);
    put_glyph(1, 2, (timerHi >> 4) ? dTile[timerHi >> 4] : dTile[11]);
    put_glyph(2, 2, dTile[timerHi & 15]);
    put_glyph(3, 2, dTile[10]);          /* colon */
    put_glyph(4, 2, dTile[timerMed >> 4]);
    put_glyph(5, 2, dTile[timerMed & 15]);
}

/* copyright window: 8 rows starting at offset y within each slot's column of
 * the banner bitmap; glyph bytes are stored bottom-up */
static void draw_copyright(u8 y)
{
    for (u8 k = 0; k < 6; k++) {
        for (u8 r = 0; r < 16; r++) {            /* doubled rows */
            u8 b = crBytes[16 * k + y + (7 - (r >> 1))];
            u32 left = 0, right = 0;
            for (u8 bit = 0; bit < 4; bit++) {
                u8 on = (b >> (7 - bit)) & 1;
                left = (left << 8) | (on ? 0x88 : 0x55);
            }
            for (u8 bit = 4; bit < 8; bit++) {
                u8 on = (b >> (7 - bit)) & 1;
                right = (right << 8) | (on ? 0x88 : 0x55);
            }
            u8 t = (r < 8) ? 0 : 2;              /* TL/TR then BL/BR */
            crBuf[(k * 4 + t) * 8 + (r & 7)]     = left;
            crBuf[(k * 4 + t + 1) * 8 + (r & 7)] = right;
        }
    }
    VDP_loadTileData(crBuf, vtCr(0, 0), 24, DMA_QUEUE);
}

void hud_frame(void)
{
    if (lastScore[0] != scoreHi || lastScore[1] != scoreMed || lastScore[2] != scoreLo) {
        lastScore[0] = scoreHi; lastScore[1] = scoreMed; lastScore[2] = scoreLo;
        draw_score();
    }
    if (lastTimer[0] != timerHi || lastTimer[1] != timerMed || lastLives != livesPat) {
        lastTimer[0] = timerHi; lastTimer[1] = timerMed; lastLives = livesPat;
        draw_timer();
    }
    u8 a = soundIdx ? 0 : noGameScroll;
    a >>= 3;
    u8 y = (a >= 20) ? 8 : (a >= 12) ? (u8)(a - 12) : 0;
    if (y != lastCrY) {
        lastCrY = y;
        draw_copyright(y);
    }
}
