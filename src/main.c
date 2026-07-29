#include "game.h"

int main(bool hardReset)
{
    (void)hardReset;
    render_init();
    hud_init();
    game_init();
    while (TRUE) {
        game_frame();
        SYS_doVBlankProcess();
    }
    return 0;
}
