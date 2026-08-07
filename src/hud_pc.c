#ifdef PC_BUILD

#include "game.h"

extern void hud_md_init(void);
extern void hud_md_frame(void);

void hud_init(void)
{
    if (SGDK_PC_is_md())
        hud_md_init();
}

void hud_frame(void)
{
    if (SGDK_PC_is_md())
        hud_md_frame();
}

#endif
