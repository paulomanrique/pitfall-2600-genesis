/* Pitfall! -> Mega Drive: shared state and constants.
 *
 * Clean-room behavioral reimplementation of Pitfall! (Atari 2600, Activision
 * 1982), guided by Thomas Jentzsch's commented disassembly (romhacking.net
 * doc 521). Variable names follow the disassembly so behavior can be audited
 * against it. All game logic runs in original 2600 coordinates/counters;
 * only the renderer converts (x*2 horizontally, 1:1 scanlines).
 */
#ifndef GAME_H
#define GAME_H

#ifdef HOST_TEST
#include "host_stub.h"
#else
#include <genesis.h>
#endif
#include "gen/assets.h"

/* 2600 playfield coordinates */
#define SCREENW        160
#define XMIN_HARRY     8
#define XMAX_HARRY     148
#define JUNGLE_GROUND  32
#define UNDER_GROUND   86
#define LADDER_TOP     11
#define LADDER_BOTTOM  22
#define JUMP_LEN       32
#define HARRY_H        22

/* Harry pattern ids */
#define ID_KNEEING     0
#define ID_RUNNING4    4
#define ID_STANDING    5
#define ID_SWINGING    6
#define ID_CLIMBING    7

/* objectType ids */
#define ID_STATIONARY  4
#define ID_FIRE        6
#define ID_COBRA       7
#define ID_TREASURES   8
#define ID_NOTHING     12

/* sceneType */
#define HOLE1_SCENE    0
#define HOLE3_SCENE    1
#define CROCO_SCENE    4
#define TREASURE_SCENE 5

/* SoundTab entry points (1-based indices, 0 = silent) */
#define SOUND_TARZAN   0x01
#define SOUND_JUMP     0x20
#define SOUND_TREASURE 0x25
#define SOUND_DEAD     0x31
#define SOUND_FALLING  0x53

#define RAND_SEED      0xC4
#define STARTTIME      0x20
#define FRAMERATE      60

enum {
    EDITION_ORIGINAL = 0,
    EDITION_ENHANCED = 1,
    EDITION_REMASTER = 2
};

extern u8 gameEdition;

/* joystick, 2600 SWCHA>>4 polarity: bit clear = pressed
 * bit0 up, bit1 down, bit2 left, bit3 right */
#define JOY_B_UP     0x01
#define JOY_B_DOWN   0x02
#define JOY_B_LEFT   0x04
#define JOY_B_RIGHT  0x08
#define J_NONE       0x0F
#define J_RIGHT      0x07
#define J_LEFT       0x0B

/* vertical layout: 2600 content line (0..191) of each band.
 * MD line = content + 16 (192 lines centered in 224). */
#define LN_SCORE     0
#define LN_TIMER     16
#define LN_CANOPY    32
#define LN_SCALLOP   56
#define LN_AIR       64
#define LN_BRANCH    55
#define LN_GROUND    112   /* dirt band top (rows 14-15) */
#define LN_CEILING   128   /* underground ceiling (rows 16-17) */
#define LN_CAVE      144   /* rows 18-21 */
#define LN_COPYRIGHT 176   /* rows 22-23 */

#define HARRY_Y0     66    /* harry top line = HARRY_Y0 + yPosHarry (+kneel) */
#define OBJ_TOP      111   /* ground object band: 16 rows */
#define SCORP_TOP    159   /* K9 band start = HARRY_Y0+93: line-counted from
                            * the kernel and verified against the reference
                            * (wall spans lines 77-108 relative to K3) */
#define WALL_TOP     143   /* wall: 31 lines at HARRY_Y0+77.. (K8+K9) */
#define LIANA_TOP    32

#ifdef DEBUG_LOAD
extern u16 dbgV0, dbgV1, dbgN;    /* raster-line stopwatch for profiling */
#endif
#define LIANA_ANCHOR 78    /* ball x carried over from the ladder RESBL
                            * (cycle-derived); HMCLR holds it until the K1
                            * per-line walk starts */
#define LADDER_X     78    /* ball at 2600 x 78-81, cycle-derived from
                            * ContKernel (centered under Harry's climb x=76,
                            * sprite 76-83) */

/* ---- game state (names follow the disassembly) ---- */
extern u8 livesPat, randomv, random2, joystick, fireButton;
extern u8 objectType, sceneType, treePat, ladderFlag, noGameScroll;
extern u8 frameCnt, nusize1;
extern u8 scoreHi, scoreMed, scoreLo, timerHi, timerMed, timerLo;
extern u8 hmblAdd, lianaDirRight, lianaPosHi, lianaPosLo, lianaBottom;
extern u8 soundIdx, soundDelay;
extern u8 xPosHarry, xPosObject, xPosScorpion;
extern u8 patIdHarry, reflectHarry, reflectScorpion;
extern u8 jumpIndex, oldJoystick, yPosHarry, atLiana, treasureCnt, climbPos;
extern u8 treasureBits[4];
extern u8 patOfsHarry, xPosQuickSand, jumpMode;

/* displayable sprite frames (order matches the generator's tables) */
enum {
    OF_LOG0, OF_LOG1, OF_FIRE0, OF_FIRE1, OF_COBRA0, OF_COBRA1,
    OF_CROCO0, OF_CROCO1, OF_MONEY, OF_SILVER0, OF_SILVER1,
    OF_GOLD0, OF_GOLD1, OF_RING, OF_SCORP0, OF_SCORP1, OF_WALL,
    OF_NONE = 0xFF
};

/* per-frame derived display state */
extern u8 dispObj;        /* object frame family currently shown (obj id 0..12) */
extern u8 dispAlt;        /* alternate animation frame */
extern u8 dispFrameId;    /* OF_* frame of the ground object (OF_NONE = none) */
extern u8 logShift;       /* rolling log 1px bounce */
extern u8 lianaOn;        /* liana visible in this scene */
extern u8 pf2Rows[7];     /* current pit/hole PF2 pattern (index 0 = deepest) */
extern u8 pf2QuickSand;   /* underground ceiling PF2 row */
extern u8 pitBlack;       /* pit background: 1 = black, 0 = blue */
extern u8 roomDirty;      /* full background rebuild pending */

/* collision latches: computed by render (frame N), consumed frame N+1 --
 * mirrors the TIA collision registers being read after the kernel */
extern u8 cxHarryObj;     /* Harry vs object copies / scorpion / wall */
extern u8 hitLianaFlag;   /* Harry vs liana line */
extern u8 wallInScene;
extern u8 firePressed;
extern u8 tickNoise;      /* 1-frame channel-1 blip (log graze / wall thump) */

/* room.c */
void room_advance_left(u8 count);
void room_advance_right(u8 count);
void room_decode(void);

/* game.c */
void game_init(void);
void game_frame(void);

/* render.c */
void render_init(void);
void render_frame(void);

/* hud.c */
void hud_init(void);
void hud_frame(void);

/* sound.c */
void sound_frame(void);

/* title.c */
void title_select(u8 *edition);

#endif
