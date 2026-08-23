#include "game.h"

#undef PROPS
#undef GT_ZERO
#undef GT_ONE
#undef GT_TWO
#undef GT_THREE
#undef GT_FOUR
#undef GT_FIVE
#undef GT_SIX
#undef GT_SEVEN
#undef GT_EIGHT
#undef GT_NINE
#undef GT_DOUBLEPOINT
#undef GT_SPACE
#undef GT_LIVES2
#undef GT_LIVES1
#undef GT_LIVES0
#define PROPS 0
#define GT_ZERO origDigitTile[0]
#define GT_ONE origDigitTile[1]
#define GT_TWO origDigitTile[2]
#define GT_THREE origDigitTile[3]
#define GT_FOUR origDigitTile[4]
#define GT_FIVE origDigitTile[5]
#define GT_SIX origDigitTile[6]
#define GT_SEVEN origDigitTile[7]
#define GT_EIGHT origDigitTile[8]
#define GT_NINE origDigitTile[9]
#define GT_DOUBLEPOINT origDigitTile[10]
#define GT_SPACE origDigitTile[11]
#define GT_LIVES2 origLivesTile[0]
#define GT_LIVES1 origLivesTile[1]
#define GT_LIVES0 origLivesTile[2]
#define render_set_cell render_enhanced_set_cell
#define hud_invalidate hud_enhanced_invalidate
#define hud_init hud_enhanced_init
#define hud_frame hud_enhanced_frame

#include "hud_modern_impl.inc"
