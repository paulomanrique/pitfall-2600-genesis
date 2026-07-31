/* Core game logic: one call of game_frame() == one 2600 frame, in the
 * original per-frame order (prep -> kernel/render -> overscan -> vblank).
 * Collision flags are latched during render and consumed the next section,
 * exactly like the TIA collision registers.
 */
#include "game.h"

/* ---- state ---- */
u8 livesPat, randomv, random2, joystick, fireButton;
u8 objectType, sceneType, treePat, ladderFlag, noGameScroll;
u8 frameCnt, nusize1;
u8 scoreHi, scoreMed, scoreLo, timerHi, timerMed, timerLo;
u8 hmblAdd, lianaDirRight, lianaPosHi, lianaPosLo, lianaBottom;
u8 soundIdx, soundDelay;
u8 xPosHarry, xPosObject, xPosScorpion;
u8 patIdHarry, reflectHarry, reflectScorpion;
u8 jumpIndex, oldJoystick, yPosHarry, atLiana, treasureCnt, climbPos;
u8 treasureBits[4];
u8 patOfsHarry, xPosQuickSand, jumpMode;

u8 dispObj, dispAlt, dispFrameId, logShift, lianaOn;
u8 pf2Rows[7], pf2QuickSand, pitBlack, roomDirty;
u8 cxHarryObj, hitLianaFlag, wallInScene, firePressed, tickNoise;

/* ---- BCD helpers (6507 decimal mode arithmetic) ---- */
static u8 bcd_dec8(u8 x)               /* x - 1, x > 0 */
{
    return (x & 0x0F) ? (u8)(x - 1) : (u8)(x - 7);
}

static void score_sub1(void)           /* DecScoreLo: score -= 1, clamp 0 */
{
    tickNoise = 1;                     /* AUDC1 = 7 for one frame */
    if (scoreLo)      scoreLo = bcd_dec8(scoreLo);
    else if (scoreMed) { scoreLo = 0x99; scoreMed = bcd_dec8(scoreMed); }
    else if (scoreHi)  { scoreLo = 0x99; scoreMed = 0x99; scoreHi = bcd_dec8(scoreHi); }
    else               { scoreLo = scoreMed = scoreHi = 0; }
}

static void score_sub100(void)         /* DecScoreHi(0): score -= 100, clamp 0 */
{
    if (scoreMed)     scoreMed = bcd_dec8(scoreMed);
    else if (scoreHi) { scoreMed = 0x99; scoreHi = bcd_dec8(scoreHi); }
    else              { scoreLo = scoreMed = scoreHi = 0; }
}

static void score_add_treasure(void)   /* 2000 + (objectType&3)*1000 */
{
    u16 s = (u16)scoreMed + (u16)((((objectType & 3) << 4) + 0x20));
    if ((s & 0x0F) > 9)  s += 6;
    if ((s & 0xF0) > 0x90) s += 0x60;
    scoreMed = (u8)s;
    if (s > 0xFF) {
        u8 h = (u8)(scoreHi + 1);
        if ((h & 0x0F) > 9) h += 6;
        scoreHi = h;
    }
}

/* ---- KilledHarry ---- */
static u8 harryKilled;                 /* aborts the rest of ProcessHarry */
static void killed_harry(void)
{
    soundIdx = SOUND_DEAD;
    noGameScroll = 0x84;               /* start copyright scroll animation */
    harryKilled = 1;
}

/* ---- treasure bookkeeping (CheckTreasures) ---- */
static u8 treasure_collected(void)     /* 1 = already taken in this room */
{
    return (treasureBits[randomv >> 6] & treasureMask[objectType & 7]) != 0;
}

static void collect_treasure(void)
{
    u8 x = randomv >> 6;
    u8 mask = treasureMask[objectType & 7];
    if (treasureBits[x] & mask)
        return;
    treasureBits[x] |= mask;
    treasureCnt--;
    if (treasureCnt & 0x80)            /* all 32 found: freeze the game */
        noGameScroll--;
    score_add_treasure();
    soundIdx = SOUND_TREASURE;
}

/* =================== prep (MainLoop before the kernel) =================== */
static void prep_frame(void)
{
    pitBlack = (ladderTab[sceneType] & 0x80) != 0;
    wallInScene = (ladderFlag != 0);

    u8 gt = groundTypeTab[sceneType];
    if (gt & 0x80) {                   /* animated quicksand/tar/swamp */
        u8 anim = 1;
        if (yPosHarry < 55 && yPosHarry >= JUNGLE_GROUND + 1)
            anim = 0;                  /* frozen while Harry falls in */
        if (noGameScroll)
            anim = 0;
        if (!anim)
            return;                    /* keep previous pattern and bounds */
        u8 xi  = (frameCnt >> 6) & 3;
        u8 val = (u8)(((frameCnt >> 2) & quickSandTab[xi + 2]) ^ quickSandTab[xi]);
        /* beyond-table reads in the original land in a color table (~210):
         * bounds can never match, i.e. the closing pit is safe */
        xPosQuickSand = (val < 5) ? quickSandSize[val] : 210;
        gt = (u8)(val + 16);
    } else {
        xPosQuickSand = 0;
    }
    for (u8 i = 0; i < 7; i++)
        pf2Rows[i] = pf2PatTab[gt + i];
    pf2QuickSand = pf2Rows[0] | (ladderFlag ? 0x00 : 0xFF);
}

/* =================== collision latch (TIA registers analog) ===================
 * Latched at the render point of the frame, from positions as drawn, and
 * consumed by the following overscan/vblank logic -- same ordering as the
 * hardware collision registers read after the kernel. */
static const u8 copyOffsL[7][3] = {
    {0, 0xFF, 0xFF}, {0, 16, 0xFF}, {0, 32, 0xFF}, {0, 16, 32},
    {0, 0xFF, 0xFF}, {0, 0xFF, 0xFF}, {0, 32, 64},
};

static u8 box_hit(s16 ax0, s16 ax1, s16 ay0, s16 ay1,
                  s16 bx0, s16 bx1, s16 by0, s16 by1)
{
    return ax0 <= bx1 && bx0 <= ax1 && ay0 <= by1 && by0 <= ay1;
}

/* TIA-style pixel collision: AND the actual sprite pattern rows, line by
 * line (patterns are stored bottom-up, bit7 = leftmost pixel) */
static u8 pat_hit(const u8 *hp, s16 hTop, s16 hx,
                  const u8 *op, u8 oh, s16 oTop, s16 ox)
{
    s16 dx = ox - hx;
    if (dx <= -8 || dx >= 8)
        return 0;
    for (u8 r = 0; r < HARRY_H; r++) {
        u8 hb = hp[r];
        if (!hb)
            continue;
        s16 line = hTop + (HARRY_H - 1) - r;
        s16 q = oTop + oh - 1 - line;
        if (q < 0 || q >= oh)
            continue;
        u8 ob = op[q];
        if (!ob)
            continue;
        u16 A = (u16)hb << 4;
        u16 B = (dx >= 0) ? (((u16)ob << 4) >> dx) : (((u16)ob << 4) << -dx);
        if (A & B)
            return 1;
    }
    return 0;
}

static void latch_collisions(void)
{
    /* per-pixel like the TIA: e.g. Harry's airborne pose has 5 blank bottom
     * rows and the rolling log tapers at the top -- this is what makes
     * jumping over obstacles possible, exactly as in the original */
    s16 harryTop = (s16)HARRY_Y0 + yPosHarry + patOfsHarry;
    const u8 *hp = reflectHarry ? harryPatR[patIdHarry] : harryPat[patIdHarry];

    cxHarryObj = 0;
    if (dispFrameId != OF_NONE) {
        s16 objY = OBJ_TOP + (logShift ? 1 : 0);
        const u8 *offs = copyOffsL[nusize1 < 7 ? nusize1 : 0];
        for (u8 i = 0; i < 3 && offs[i] != 0xFF; i++) {
            s16 ox = (u8)(xPosObject + offs[i]);
            if (pat_hit(hp, harryTop, xPosHarry,
                        objPat[dispFrameId], 16, objY, ox))
                cxHarryObj = 1;
        }
    }
    if (wallInScene) {
        const u8 *wb = objBoxTab[OF_WALL];    /* solid column, box is exact */
        s16 hb0 = 0, hb1 = 0;
        for (u8 r = 0; r < HARRY_H; r++)
            if (hp[r]) { hb0 = harryTop + HARRY_H - 1 - r; if (!hb1) hb1 = hb0; }
        /* hb0 = topmost drawn line, hb1 = bottom drawn line */
        if (box_hit(xPosHarry, xPosHarry + 7, hb0, hb1,
                    xPosScorpion + wb[0], xPosScorpion + wb[1],
                    WALL_TOP + wb[2], WALL_TOP + 16 + wb[3]))
            cxHarryObj = 1;
    } else {
        u8 sf = OF_SCORP0 + (xPosScorpion & 1);
        if (pat_hit(hp, harryTop, xPosHarry,
                    reflectScorpion ? objPatR[sf] : objPat[sf], 16,
                    SCORP_TOP, xPosScorpion))
            cxHarryObj = 1;
    }

    /* liana grab: does Harry touch the rope line (same walk the renderer
     * draws)? */
    hitLianaFlag = 0;
    if (lianaOn) {
        u16 sum = 0;
        u8 lx = LIANA_ANCHOR;
        u8 bottomLine = (u8)(110 - lianaBottom);
        for (u8 line = LIANA_TOP; line <= bottomLine; line++) {
            sum += hmblAdd;
            if (sum > 0xFF) {
                sum &= 0xFF;
                lx += lianaDirRight ? 1 : (u8)-1;
            }
            if (line >= harryTop && line < harryTop + HARRY_H) {
                u8 r = (u8)(harryTop + HARRY_H - 1 - line);
                s16 p = (s16)lx - xPosHarry;
                if (p >= 0 && p <= 7 && ((hp[r] >> (7 - p)) & 1))
                    hitLianaFlag = 1;
            }
        }
    }
}

/* =================== overscan (post-kernel checks) =================== */
static void post_kernel(void)
{
    /* copyright scroll counter (0x84 after death; 0xff = frozen forever) */
    if (noGameScroll) {
        noGameScroll--;
        if (noGameScroll == 0)
            noGameScroll = 0xFF;
    }

    /* Harry loses a life when the dead tune finishes */
    if (soundIdx == SOUND_FALLING - 1) {
        if (livesPat) {
#if !INFINITE_LIVES
            livesPat <<= 2;
#endif
            reflectHarry = 0;
            noGameScroll = 0;
            cxHarryObj = 0;              /* asm writes CXCLR here: without it
                                          * the pre-respawn contact kills
                                          * Harry again the same frame */
            hitLianaFlag = 0;
            oldJoystick = 0xD0 | J_NONE;
            xPosHarry = 20;
            u8 ny = 0xDF;              /* surface respawn: falls in from above */
            if (yPosHarry >= 71) {     /* underground: short drop */
                ny = 64;
                xPosScorpion = SCREENW / 2 - 4;
            }
            jumpIndex = JUMP_LEN;
            yPosHarry = ny;
        }
    }

    sound_frame();

    /* falling into holes/pits (bounds vs xPosHarry) */
    if (climbPos == 0 && yPosHarry == JUNGLE_GROUND) {
        u8 sc = sceneType;
        if (sc == CROCO_SCENE) {
            if (frameCnt & 0x80)       /* bit7 set: jaws closed */
                sc = CROCO_SCENE - 1;  /* row 3: closed-jaws bounds */
        } else if (sc >= HOLE3_SCENE + 2) {
            sc = HOLE3_SCENE + 1;      /* row 2: full pit */
        }
        const u8 *b = &holeBoundsTab[sc << 3];
        for (u8 i = 0; i < 4; i++, b += 2) {
            if (b[0] == 0)
                break;
            if ((u8)(b[0] + xPosQuickSand) >= xPosHarry)
                continue;
            if ((u8)(b[1] - xPosQuickSand) >= xPosHarry) {
                yPosHarry++;           /* start falling */
                jumpIndex = JUMP_LEN;
                oldJoystick = JUMP_LEN - 1;   /* $1f: no direction */
                break;
            }
        }
    }

    /* grabbing the liana mid-jump */
    if (jumpMode == 0 && hitLianaFlag && jumpIndex != 0 && atLiana == 0) {
        jumpIndex = 0;
        atLiana = 1;
        soundIdx = SOUND_TARZAN;
    }
}

/* =================== ProcessHarry =================== */
static void process_harry(void)
{
    frameCnt++;

    /* random2: object flicker LFSR */
    random2 = (u8)((random2 << 1) | ((u8)((random2 << 1) ^ random2) >> 7));

    /* continue an active jump / fall */
    if (climbPos == 0 && jumpIndex != 0) {
        yPosHarry = (u8)(yPosHarry - jumpTab[jumpIndex - 1]);
        jumpIndex++;
        if (jumpIndex > JUMP_LEN)
            jumpIndex = JUMP_LEN;
        u8 y = yPosHarry;
        if (y == JUNGLE_GROUND) {
            jumpIndex = 0;
            jumpMode = 0;
        } else {
            if (ladderFlag && y == JUNGLE_GROUND + 2) {
                soundIdx = SOUND_FALLING;   /* fell into a hole: -100 pts */
                score_sub100();
            }
            if (y == UNDER_GROUND) {
                jumpIndex = 0;
                jumpMode = 0;
            } else if (y == 54 && !ladderFlag) {
                killed_harry();             /* pit / swamp / croco water */
                return;
            }
        }
    }

    /* timer countdown (20:00, one tick per 60 frames) */
    timerLo--;
    if (timerLo & 0x80) {
        timerLo = FRAMERATE - 1;
        if (timerMed == 0) {
            timerMed = 0x59;
            timerHi = bcd_dec8(timerHi);
        } else {
            timerMed = bcd_dec8(timerMed);
        }
        if (timerHi == 0 && timerMed == 0)
            noGameScroll--;                 /* time out: freeze forever */
    }

    /* collisions latched by the previous frame's render */
    if (!cxHarryObj) {
        patOfsHarry = 0;
    } else if (yPosHarry >= 64) {           /* underground */
        if (!wallInScene) {
            killed_harry();                 /* scorpion */
            return;
        }
        tickNoise = 2;                      /* wall thump (TIA AUDC1=1) */
        u8 x = xPosHarry;
        u8 fromLeft;
        if (x >= 140)      fromLeft = 0;
        else if (x < 13)   fromLeft = 1;
        else               fromLeft = (x >= 80);
        if (fromLeft) { xPosHarry--; oldJoystick = J_LEFT; }
        else          { xPosHarry++; oldJoystick = J_RIGHT; }
    } else if (!atLiana) {
        if (sceneType == CROCO_SCENE) {
            /* standing on croco heads: handled by the bounds check */
        } else if (sceneType == TREASURE_SCENE) {
            collect_treasure();
        } else if (objectType >= ID_FIRE) {
            killed_harry();                 /* fire or cobra */
            return;
        } else {                            /* logs */
            if (climbPos) {
                climbPos++;                 /* pushed down the ladder */
                score_sub1();
            } else if (yPosHarry <= JUNGLE_GROUND) {
                patOfsHarry = 5;            /* kneeing */
                if (!(objectType & 4))
                    joystick = J_NONE;      /* rolling logs stop Harry */
                score_sub1();
            }
        }
    }

    /* liana swing: triangle-wave phase accumulator (8-bit overflow IS the
     * physics; see the disassembly's .swingLiana) */
    {
        u8 a = (u8)((lianaPosHi << 1) | (lianaPosLo >> 7));
        if (a & 0x80)
            a ^= 0xFF;
        hmblAdd = a;
        lianaDirRight = (lianaPosHi & 0x80) != 0;
        u16 sum = (u16)lianaPosLo + (u8)(143 - hmblAdd);
        lianaPosLo = (u8)sum;
        if (sum > 0xFF)
            lianaPosHi += 4;
        u8 ab = hmblAdd >> 3;
        lianaBottom = (ab >= 5) ? (u8)(ab + 5) : 10;
    }

    /* new jump */
    {
        u8 saveDir = 0;
        if (jumpIndex != 0) {
            if (jumpIndex < 3)
                saveDir = 1;                /* keep jump direction updatable */
        } else if ((climbPos | patOfsHarry | atLiana) == 0) {
            u8 fb = firePressed ? 0x00 : 0x80;
            u8 prev = fireButton;
            fireButton = fb;
            if (fb != prev && !(fb & 0x80)) {
                jumpIndex = 1;
                soundIdx = SOUND_JUMP;
                yPosHarry--;
                saveDir = 1;
            }
        }
        if (saveDir)
            oldJoystick = joystick;
    }

    /* jumping off the liana (down) */
    if (atLiana && !(joystick & JOY_B_DOWN)) {
        atLiana = 0;
        jumpIndex = JUMP_LEN / 2;
        jumpMode  = JUMP_LEN / 2;
        oldJoystick = lianaDirRight ? J_RIGHT : J_LEFT;
    }

    /* start climbing the ladder */
    if (climbPos == 0 && ladderFlag && (u8)(xPosHarry - 68) < 15) {
        if (yPosHarry >= 84) {
            if (!(joystick & JOY_B_UP)) {
                climbPos = LADDER_BOTTOM - 1;
                xPosHarry = SCREENW / 2 - 4;
            }
        } else if (yPosHarry == JUNGLE_GROUND && !(joystick & JOY_B_DOWN)) {
            climbPos = LADDER_TOP + 1;
            xPosHarry = SCREENW / 2 - 4;
        }
    }

    /* Harry swinging: position follows the pendulum */
    if (atLiana) {
        u8 q = hmblAdd >> 2;
        xPosHarry = lianaDirRight ? (u8)(75 + q) : (u8)(75 - q);
        yPosHarry = (u8)(0x29 - lianaBottom);
    }

    /* climbing the ladder */
    if (climbPos) {
        jumpIndex = 0;
        if ((frameCnt & 7) == 0) {
            if (!(joystick & JOY_B_UP))   climbPos--;
            if (!(joystick & JOY_B_DOWN)) climbPos++;
            u8 cp = climbPos;
            if (cp < LADDER_TOP) {
                oldJoystick = J_NONE;
                cp = LADDER_TOP;
            }
            if (cp >= LADDER_BOTTOM) {    /* stepped off at the bottom */
                cp = 0;
                patIdHarry = ID_STANDING;
                yPosHarry = SCREENW / 2 + 6;   /* = 86 */
            }
            climbPos = cp;
        }
        if (climbPos)
            yPosHarry = (u8)(climbPos * 4 + 2);
    }

    /* run animation + horizontal movement (2 of every 4 frames) */
    if (!atLiana && climbPos <= LADDER_TOP) {
        u8 f = frameCnt & 3;
        if (!(f & 1)) {
            u8 j = jumpIndex ? oldJoystick : joystick;
            if (!(j & JOY_B_LEFT)) {
                xPosHarry--;
                reflectHarry = 1;
                if (f == 0) patIdHarry--;
            } else if (!(j & JOY_B_RIGHT)) {
                xPosHarry++;
                reflectHarry = 0;
                if (f == 0) patIdHarry--;
            }
        }
    }

    /* scene border: surface moves 1 room, underground moves 3 */
    {
        u8 steps = (yPosHarry >= 64) ? 3 : 1;
        if (xPosHarry < XMIN_HARRY) {
            room_advance_left(steps);
            room_decode();
            xPosHarry = XMAX_HARRY;
        } else if (xPosHarry > XMAX_HARRY) {
            room_advance_right(steps);
            room_decode();
            xPosHarry = XMIN_HARRY;
        }
    }
    if (patIdHarry & 0x80)
        patIdHarry = ID_RUNNING4;          /* wrap the run cycle */

    /* scorpion walks toward Harry (every 8th frame) */
    if (!ladderFlag) {
        if (xPosHarry != xPosScorpion) {
            reflectScorpion = (xPosHarry < xPosScorpion);
            if ((frameCnt & 7) == 0)
                xPosScorpion += (xPosHarry > xPosScorpion) ? 1 : (u8)-1;
        }
    }

    /* stepping off the ladder top */
    if (climbPos == LADDER_TOP &&
        (joystick & (JOY_B_LEFT | JOY_B_RIGHT)) != (JOY_B_LEFT | JOY_B_RIGHT)) {
        oldJoystick = joystick;
        jumpIndex = 1;
        climbPos = 0;
        yPosHarry = 31;                    /* marks "jumping off the top" */
    }

    /* select Harry's pattern */
    {
        u8 x = patIdHarry;
        if ((joystick & (JOY_B_LEFT | JOY_B_RIGHT)) == (JOY_B_LEFT | JOY_B_RIGHT))
            x = ID_STANDING;
        u8 y = yPosHarry;
        if (y == 31) {
            x = 3;
        } else if (y != UNDER_GROUND && y != JUNGLE_GROUND) {
            /* asm loads ID_KNEEING before branching: the airborne
             * legs-apart pose applies both above ground (y<32) and on
             * underground jumps (y>=60); only the hole-fall range 33..59
             * shows the standing shape */
            x = ID_KNEEING;
            if (y > JUNGLE_GROUND && y < 60 && climbPos == 0)
                x = ID_STANDING;
        }
        if (atLiana)  x = ID_SWINGING;
        if (climbPos) x = (u8)(ID_CLIMBING + (climbPos & 1));
        if (patOfsHarry) x = ID_KNEEING;
        patIdHarry = x;
    }
}

/* =================== ProcessObjects =================== */
static void process_objects(void)
{
    u8 x = objectType;
    lianaOn = (lianaTab[sceneType] & 2) != 0;
    if (sceneType == TREASURE_SCENE)
        x = treasure_collected() ? ID_NOTHING : (u8)((objectType & 3) | 8);

    dispObj = x;
    dispAlt = (x <= 12 && (animateTab[x] & random2)) ? 1 : 0;
    nusize1 = (x < 12) ? nusizTab[x] : 0;
    logShift = 0;

    if (crocoTab[sceneType]) {
        dispAlt = (frameCnt & 0x80) ? 1 : 0;   /* bit7 set: jaws closed */
        lianaOn = (objectType & 2) != 0;       /* some croco rooms have a vine */
        nusize1 = 3;                           /* three heads */
        dispFrameId = OF_CROCO0 + dispAlt;
        return;
    } else if (noGameScroll == 0 && sceneType != TREASURE_SCENE) {
        /* rolling logs: animation cycle + bounce driven by x position */
        u8 t = (u8)(xPosObject << 3) & 0x30;
        dispAlt = (t & 0x10) ? 1 : 0;
        logShift = (t == 0x30) ? 1 : 0;
        if (!(frameCnt & 1) && objectType < ID_STATIONARY) {
            if (xPosObject == 0)
                xPosObject = SCREENW;
            xPosObject--;
        }
    }

    switch (dispObj) {
    case 0: case 1: case 2: case 3: case 4: case 5:
        dispFrameId = OF_LOG0 + dispAlt; break;
    case ID_FIRE:  dispFrameId = OF_FIRE0 + dispAlt; break;
    case ID_COBRA: dispFrameId = OF_COBRA0 + dispAlt; break;
    case 8:  dispFrameId = OF_MONEY; break;
    case 9:  dispFrameId = OF_SILVER0 + dispAlt; break;
    case 10: dispFrameId = OF_GOLD0 + dispAlt; break;
    case 11: dispFrameId = OF_RING; break;
    default: dispFrameId = OF_NONE; break;
    }
}

/* =================== vblank (input + logic) =================== */
static void vblank_logic(void)
{
    u16 pad = JOY_readJoypad(JOY_1);
    joystick = J_NONE;
    if (pad & BUTTON_UP)    joystick &= (u8)~JOY_B_UP;
    if (pad & BUTTON_DOWN)  joystick &= (u8)~JOY_B_DOWN;
    if (pad & BUTTON_LEFT)  joystick &= (u8)~JOY_B_LEFT;
    if (pad & BUTTON_RIGHT) joystick &= (u8)~JOY_B_RIGHT;
    firePressed = (pad & (BUTTON_A | BUTTON_B | BUTTON_C)) != 0;

    if (pad & BUTTON_START) {              /* console RESET */
        game_init();
        return;
    }

    /* first input starts the game (only while the timer still reads 20:00) */
    if (joystick != J_NONE && timerHi == STARTTIME)
        noGameScroll = 0;

    harryKilled = 0;
    if (noGameScroll == 0)
        process_harry();
    process_objects();
}

/* =================== init & frame =================== */
#ifdef HOST_TEST
void game_refresh_objects(void) { process_objects(); }
#endif

void game_init(void)
{
    /* power-on RAM clear */
    livesPat = random2 = joystick = fireButton = 0;
    objectType = sceneType = treePat = ladderFlag = noGameScroll = 0;
    frameCnt = nusize1 = 0;
    scoreHi = scoreMed = scoreLo = timerHi = timerMed = timerLo = 0;
    hmblAdd = lianaDirRight = lianaPosHi = lianaPosLo = lianaBottom = 0;
    soundIdx = soundDelay = 0;
    xPosObject = xPosScorpion = 0;
    reflectHarry = reflectScorpion = 0;
    jumpIndex = oldJoystick = atLiana = climbPos = 0;
    treasureBits[0] = treasureBits[1] = treasureBits[2] = treasureBits[3] = 0;
    patOfsHarry = xPosQuickSand = jumpMode = 0;
    cxHarryObj = hitLianaFlag = tickNoise = 0;

    /* InitGame */
    random2 = 1;
    noGameScroll = 0xFF;                   /* frozen until first input */
    xPosHarry = 16;
    yPosHarry = JUNGLE_GROUND;
    scoreMed = 0x20;                       /* score 2000 */
    timerHi = STARTTIME;                   /* 20:00 */
    timerLo = FRAMERATE - 1;
    treasureCnt = 31;
    livesPat = 0xA0;                       /* 3 lives */
    patIdHarry = ID_STANDING;
    randomv = RAND_SEED;
#ifdef TESTROOM_SEED
    randomv = TESTROOM_SEED;   /* debug builds: boot straight into a room */
#endif
    room_decode();
    prep_frame();
    process_objects();
}

void game_frame(void)
{
    prep_frame();        /* quicksand animation, pit patterns */
    latch_collisions();  /* what the kernel would have latched */
#ifndef HOST_TEST
    hud_frame();
    render_frame();
#endif
    post_kernel();       /* scroll counter, death, sound, falls, liana grab */
    vblank_logic();      /* input, ProcessHarry, ProcessObjects */
}
