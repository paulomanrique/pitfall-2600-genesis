#include "game.h"

#define render_set_cell render_remaster_set_cell
#define hud_invalidate hud_remaster_invalidate
#define hud_init hud_remaster_init
#define hud_frame hud_remaster_frame

#include "hud_modern_impl.inc"
