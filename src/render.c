#include "game.h"

void render_original_init(void);
void render_original_frame(void);
void render_enhanced_init(void);
void render_enhanced_frame(void);
void render_remaster_init(void);
void render_remaster_frame(void);

#ifdef DEBUG_LOAD
u16 dbgV0, dbgV1, dbgN;
extern u16 render_enhanced_dbgV0, render_enhanced_dbgV1, render_enhanced_dbgN;
extern u16 render_remaster_dbgV0, render_remaster_dbgV1, render_remaster_dbgN;
#endif

void render_init(void)
{
    if (gameEdition == EDITION_ORIGINAL)
        render_original_init();
    else if (gameEdition == EDITION_ENHANCED)
        render_enhanced_init();
    else
        render_remaster_init();
}

void render_frame(void)
{
    if (gameEdition == EDITION_ORIGINAL) {
        render_original_frame();
#ifdef DEBUG_LOAD
        dbgV0 = dbgV1 = dbgN = 0;
#endif
    } else if (gameEdition == EDITION_ENHANCED) {
        render_enhanced_frame();
#ifdef DEBUG_LOAD
        dbgV0 = render_enhanced_dbgV0;
        dbgV1 = render_enhanced_dbgV1;
        dbgN = render_enhanced_dbgN;
#endif
    } else {
        render_remaster_frame();
#ifdef DEBUG_LOAD
        dbgV0 = render_remaster_dbgV0;
        dbgV1 = render_remaster_dbgV1;
        dbgN = render_remaster_dbgN;
#endif
    }
}
