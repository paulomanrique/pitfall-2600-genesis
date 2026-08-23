/* Expanded HUD (Enhanced / Remaster): score and timer glyphs float over the canopy — no
 * dedicated band, no bottom copyright strip. Glyph tiles carry the canopy
 * green as background so they read as transparent overlays. Cells are only
 * rewritten on change; rebuild_room calls hud_invalidate() after wiping the
 * canopy rows. */
#include "game.h"

#define HUD_COL   4          /* score/timer slots at tile cols 4..15 */

extern void render_set_cell(u8 row, u8 col, u16 attr);

static u16 dTile[12];
static u8  lastScore[3];
static u8  lastTimer[2];
static u8  lastLives;

void hud_invalidate(void)
{
    lastScore[0] = lastScore[1] = lastScore[2] = 0xFF;
    lastTimer[0] = lastTimer[1] = 0xFF;
    lastLives = 0xFF;
}

#if !PROPS
static void put_glyph(u8 slot, u8 row0, u16 tileBase)
{
    u8 x = HUD_COL + slot * 2;
    render_set_cell(row0, x,     TILE_ATTR_FULL(PAL0, 1, 0, 0, TILE_USER_INDEX + tileBase));
    render_set_cell(row0, x + 1, TILE_ATTR_FULL(PAL0, 1, 0, 0, TILE_USER_INDEX + tileBase + 1));
}
#endif

#if PROPS
/* font glyph: 8x16 = one column over two rows; d = 0..9, 10=':', 11=' ' */
static void put_font(u8 col, u8 row0, u8 d)
{
    /* font tiles live on PAL3 (the props palette): the measured background
     * palette has no white/grey ink colors */
    render_set_cell(row0,     col, TILE_ATTR_FULL(PAL3, 1, 0, 0,
                                   TILE_USER_INDEX + GT_FONT + d * 2));
    render_set_cell(row0 + 1, col, TILE_ATTR_FULL(PAL3, 1, 0, 0,
                                   TILE_USER_INDEX + GT_FONT + d * 2 + 1));
}

static void put_canopy_cell(u8 row, u8 col)   /* restore background cell */
{
    render_set_cell(row, col, TILE_ATTR_FULL(PAL0, 1, 0, 0,
                    TILE_USER_INDEX + GT_CANOPYT + (row & 3) * 4 + (col & 3)));
}

static void put_hat(u8 col, u8 row0, u8 on)
{
    for (u8 r = 0; r < 2; r++)
        for (u8 c = 0; c < 2; c++) {
            if (on)
                render_set_cell(row0 + r, col + c,
                    TILE_ATTR_FULL(PAL3, 1, 0, 0,
                                   TILE_USER_INDEX + GT_HATICON + r * 2 + c));
            else
                put_canopy_cell(row0 + r, col + c);
        }
}
#endif

void hud_init(void)
{
    dTile[0] = GT_ZERO;  dTile[1] = GT_ONE;   dTile[2] = GT_TWO;
    dTile[3] = GT_THREE; dTile[4] = GT_FOUR;  dTile[5] = GT_FIVE;
    dTile[6] = GT_SIX;   dTile[7] = GT_SEVEN; dTile[8] = GT_EIGHT;
    dTile[9] = GT_NINE;  dTile[10] = GT_DOUBLEPOINT; dTile[11] = GT_SPACE;
    hud_invalidate();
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
#if PROPS
        put_font(4 + i, 0, t);
#else
        put_glyph(i, 0, dTile[t]);
#endif
    }
}

static void draw_timer(void)
{
#if PROPS
    /* reserve lives as hat icons, then M:SS in the outline font */
    u8 hats = (livesPat == 0xA0) ? 2 : (livesPat == 0x80) ? 1 : 0;
    put_hat(4, 2, hats >= 1);
    put_hat(6, 2, hats >= 2);
    put_font(9, 2,  (timerHi >> 4) ? (timerHi >> 4) : 11);
    put_font(10, 2, timerHi & 15);
    put_font(11, 2, 10);                 /* colon */
    put_font(12, 2, timerMed >> 4);
    put_font(13, 2, timerMed & 15);
#else
    u16 lv = (livesPat == 0xA0) ? GT_LIVES2 :
             (livesPat == 0x80) ? GT_LIVES1 : GT_LIVES0;
    put_glyph(0, 2, lv);
    put_glyph(1, 2, (timerHi >> 4) ? dTile[timerHi >> 4] : dTile[11]);
    put_glyph(2, 2, dTile[timerHi & 15]);
    put_glyph(3, 2, dTile[10]);          /* colon */
    put_glyph(4, 2, dTile[timerMed >> 4]);
    put_glyph(5, 2, dTile[timerMed & 15]);
#endif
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
}
