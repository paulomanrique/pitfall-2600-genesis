/* Room generation: the bidirectional 8-bit LFSR and the room decode.
 * Behavior per the disassembly's LeftRandom/RightRandom/ContRandom:
 *   left:  random' = random >> 1 | (bit4 ^ bit5 ^ bit6 ^ bit0) << 7
 *   right: random' = random << 1 | (bit3 ^ bit4 ^ bit5 ^ bit7)
 * (verified inverse of each other; tests/test_lfsr.c cross-checks against
 * tools/lfsr_ref.py which ports the instruction sequence literally)
 *
 * Compiled for the host tests too: HOST_TEST builds only the LFSR part.
 */
#ifdef HOST_TEST
typedef unsigned char u8;
u8 randomv;
#else
#include "game.h"
#endif

void room_advance_left(u8 count)
{
    while (count--) {
        u8 r = randomv;
        u8 nb = (u8)((r >> 4) ^ (r >> 5) ^ (r >> 6) ^ r) & 1;
        randomv = (u8)((r >> 1) | (nb << 7));
    }
}

void room_advance_right(u8 count)
{
    while (count--) {
        u8 r = randomv;
        u8 nb = (u8)((r >> 3) ^ (r >> 4) ^ (r >> 5) ^ (r >> 7)) & 1;
        randomv = (u8)((r << 1) | nb);
    }
}

#ifndef HOST_TEST
void room_decode(void)
{
    xPosObject = 124;
    sceneType  = (randomv >> 3) & 7;
    treePat    = randomv >> 6;
    objectType = randomv & 7;
    xPosScorpion = SCREENW / 2 - 4;
    ladderFlag = 0;
    if (sceneType <= HOLE3_SCENE) {          /* holes scenes: ladder + wall */
        ladderFlag = 0xFF;
        xPosScorpion = (randomv & 0x80) ? 136 : 17;
    }
    if (crocoTab[sceneType])
        xPosObject = 60;
    roomDirty = 1;
}
#endif
