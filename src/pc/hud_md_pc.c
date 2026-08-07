/* Compile the unchanged Mega Drive HUD under private entry points. */
#ifdef PC_BUILD
#define hud_init hud_md_init
#define hud_frame hud_md_frame
#define hud_invalidate hud_md_invalidate
#define render_set_cell render_md_set_cell
#include "../hud.c"
#endif
