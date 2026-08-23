#include "game.h"

void hud_original_init(void);
void hud_original_frame(void);
void hud_enhanced_init(void);
void hud_enhanced_frame(void);
void hud_remaster_init(void);
void hud_remaster_frame(void);

void hud_init(void)
{
    if (gameEdition == EDITION_ORIGINAL)
        hud_original_init();
    else if (gameEdition == EDITION_ENHANCED)
        hud_enhanced_init();
    else
        hud_remaster_init();
}

void hud_frame(void)
{
    if (gameEdition == EDITION_ORIGINAL)
        hud_original_frame();
    else if (gameEdition == EDITION_ENHANCED)
        hud_enhanced_frame();
    else
        hud_remaster_frame();
}
