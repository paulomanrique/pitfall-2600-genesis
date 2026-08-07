/* Compile the unchanged Mega Drive renderer under private entry points.
 * render_pc.c dispatches here only for the --md parity mode. */
#ifdef PC_BUILD
#define render_init render_md_init
#define render_frame render_md_frame
#define render_set_cell render_md_set_cell
#define hud_invalidate hud_md_invalidate
#include "../render.c"
#endif
