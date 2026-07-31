#include "game.h"

int main(bool hardReset)
{
    (void)hardReset;
    render_init();
    hud_init();
    game_init();
    while (TRUE) {
#ifdef DEBUG_LOAD
        /* headless profiling: unfreeze the boot like a first input would,
         * then show CPU load% in the score digits (own counter: frameCnt
         * is frozen until the game starts) */
        {
            static u16 dbgT;
            static u16 dbgMin = 99;
            u16 lv = (u16)((dbgV1 - dbgV0 + 262) % 262);
            if (lv < dbgMin) dbgMin = lv;
            dbgT++;
            if (dbgT == 50)
                noGameScroll = 0;
            if ((dbgT & 63) == 0) {
                /* score = MIN walk raster lines (2 digits) : plot count (3)
                 * (min filters out frames where the vint landed inside the
                 * stopwatch window and inflated it) */
                scoreHi  = (u8)((((dbgMin / 10) % 10) << 4) | (dbgMin % 10));
                scoreMed = (u8)((((dbgN / 100) % 10) << 4) | ((dbgN / 10) % 10));
                scoreLo  = (u8)((dbgN % 10) << 4);
                dbgMin = 99;
            }
        }
#endif
        game_frame();
        SYS_doVBlankProcess();
    }
    return 0;
}
