/* HUD (remaster): score and timer glyphs float over the canopy — no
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

static void put_glyph(u8 slot, u8 row0, u16 tileBase)
{
    u8 x = HUD_COL + slot * 2;
    render_set_cell(row0, x,     TILE_ATTR_FULL(PAL0, 1, 0, 0, TILE_USER_INDEX + tileBase));
    render_set_cell(row0, x + 1, TILE_ATTR_FULL(PAL0, 1, 0, 0, TILE_USER_INDEX + tileBase + 1));
}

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
