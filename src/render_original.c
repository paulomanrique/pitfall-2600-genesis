#include "game.h"

#undef GT_BRANCH
#define GT_BRANCH GT_ORIG_BRANCH
#define pal_full pal_original
#define harryFrameTile origHarryFrameTile
#define objFrameTile objFrameTileOriginal
#define render_init render_original_init
#define render_frame render_original_frame
#define render_set_cell render_original_set_cell
#define vtCr render_original_vtCr

#include "render_original_impl.inc"
