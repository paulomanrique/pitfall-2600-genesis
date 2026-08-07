#ifdef PC_BUILD
#define SDL_MAIN_HANDLED
#include <SDL.h>
#include <stdio.h>

#include "sgdk_pc.h"

#undef main
extern int sgdk_game_main(bool hardReset);

int main(int argc, char **argv)
{
    SDL_SetMainReady();
    if (SDL_Init(SDL_INIT_VIDEO | SDL_INIT_EVENTS | SDL_INIT_TIMER) != 0) {
        fprintf(stderr, "SDL_Init failed: %s\n", SDL_GetError());
        return 1;
    }
    if (!SGDK_PC_init(argc, argv)) {
        SDL_Quit();
        return 1;
    }
    return sgdk_game_main(TRUE);
}
#endif
