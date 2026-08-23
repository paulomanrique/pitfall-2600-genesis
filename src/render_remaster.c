#include "game.h"

#define render_init render_remaster_init
#define render_frame render_remaster_frame
#define render_set_cell render_remaster_set_cell
#define hud_invalidate hud_remaster_invalidate
#ifdef DEBUG_LOAD
#define dbgV0 render_remaster_dbgV0
#define dbgV1 render_remaster_dbgV1
#define dbgN render_remaster_dbgN
#endif

#include "render_modern_impl.inc"
