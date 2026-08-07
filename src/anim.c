#include "anim.h"

u8 anim_harry_frame(void)
{
    static u8 lastX, runHold, landTimer, wasAir;
    static u8 climbAnim, lastClimb;
    u8 vis;
    u8 air = (jumpIndex != 0) ||
             (yPosHarry != JUNGLE_GROUND && yPosHarry != UNDER_GROUND &&
              climbPos == 0 && atLiana == 0);

    if (xPosHarry != lastX) {
        lastX = xPosHarry;
        runHold = 6;
    } else if (runHold) {
        runHold--;
    }

    if (climbPos) {
        /* Advance one phase per actual movement step, in either direction. */
        if (climbPos != lastClimb) {
            climbAnim++;
            lastClimb = climbPos;
        }
        vis = (u8)(17 + (climbAnim & 3));
    } else if (atLiana) {
        vis = lianaDirRight ? 15 : 16;
    } else if (patOfsHarry) {
        vis = 14;
    } else if (air) {
        wasAir = 1;
        vis = (jumpIndex && jumpIndex < 12) ? 10
            : (jumpIndex && jumpIndex <= 20) ? 11
            : 12;
    } else {
        if (wasAir) {
            wasAir = 0;
            landTimer = 6;
        }
        if (landTimer) {
            landTimer--;
            vis = 13;
        } else if (runHold) {
            vis = (u8)((frameCnt >> 1) & 7);
        } else {
            vis = (u8)(8 + ((frameCnt >> 5) & 1));
        }
    }
    return vis;
}
