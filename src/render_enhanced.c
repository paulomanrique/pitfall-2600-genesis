#include "game.h"

#undef HARRY_PNG
#undef BGSKIN
#undef PROPS
#undef OBJSKIN
#undef PARALLAX2
#undef MIST
#undef LIANA_PAL_IDX
#undef LIANA_PAL_DARK
#undef GT_BRANCH
#define HARRY_PNG 0
#define BGSKIN 0
#define PROPS 0
#define OBJSKIN 0
#define PARALLAX2 0
#define MIST 0
#define LIANA_PAL_IDX 5
#define LIANA_PAL_DARK 5
#define GT_BRANCH GT_ORIG_BRANCH
#define pal_full pal_original
#define harryFrameTile origHarryFrameTile
#define objFrameTile objFrameTileOriginal
#define render_init render_enhanced_init
#define render_frame render_enhanced_frame
#define render_set_cell render_enhanced_set_cell
#define hud_invalidate hud_enhanced_invalidate
#ifdef DEBUG_LOAD
#define dbgV0 render_enhanced_dbgV0
#define dbgV1 render_enhanced_dbgV1
#define dbgN render_enhanced_dbgN
#endif

#include "render_modern_impl.inc"
