/* Frame-accurate host simulation of the game logic (no rendering).
 * Verifies behavior the milestones call for: freeze at boot, run speed,
 * jump profile against the jump table, hole falls, deaths and respawns,
 * treasures, timer cadence, croco bounds, room transitions.
 *
 * Build (from repo root):
 *   clang -DHOST_TEST -Isrc -Itests -o tests/out/host_sim ^
 *         tests/host_sim.c src/game.c src/room.c src/sound.c src/gen/assets.c
 */
#include <stdio.h>
#include <string.h>
#include "game.h"

extern void game_refresh_objects(void);

u16 hostPad;

static int failures, checks;
#define CHECK(cond, msg) do { \
    checks++; \
    if (!(cond)) { failures++; printf("FAIL: %s (line %d)\n", msg, __LINE__); } \
} while (0)

static void frames(int n)
{
    while (n--)
        game_frame();
}

static void start_game(void)
{
    game_init();
    hostPad = BUTTON_RIGHT;   /* any direction starts the game */
    game_frame();
    hostPad = 0;
}

int main(void)
{
    /* ---- boot: frozen until first input ---- */
    game_init();
    hostPad = 0;
    frames(120);
    CHECK(timerHi == 0x20 && timerMed == 0x00, "timer frozen at 20:00");
    CHECK(frameCnt == 0, "frameCnt frozen before start");
    CHECK(xPosHarry == 16 && yPosHarry == JUNGLE_GROUND, "Harry at start position");
    CHECK(sceneType == 0 && ladderFlag && xPosScorpion == 136,
          "seed room: single hole, right wall");

    /* ---- start + timer cadence ---- */
    start_game();
    CHECK(noGameScroll == 0, "game running after input");
    frames(60);
    CHECK(timerHi == 0x19 && timerMed == 0x59, "20:00 -> 19:59 after 60 frames");

    /* ---- run speed: 1 px per 2 frames ---- */
    {
        u8 x0 = xPosHarry;
        hostPad = BUTTON_RIGHT;
        frames(40);
        hostPad = 0;
        CHECK(xPosHarry == (u8)(x0 + 20), "runs 20 px in 40 frames");
        CHECK(reflectHarry == 0, "facing right");
    }

    /* ---- jump: y follows the jump table, 32 steps ---- */
    {
        start_game();
        frames(4);
        hostPad = BUTTON_A;
        game_frame();                    /* fire edge starts the jump */
        CHECK(jumpIndex == 1 && yPosHarry == JUNGLE_GROUND - 1, "jump started");
        hostPad = 0;
        u8 minY = yPosHarry;
        int n = 0;
        while (jumpIndex && n < 40) {
            game_frame();
            if (yPosHarry < minY) minY = yPosHarry;
            n++;
        }
        CHECK(minY == 21, "jump apex 11 px above ground");
        CHECK(yPosHarry == JUNGLE_GROUND && jumpIndex == 0, "landed");
        /* jumpTab sums to 0 over 32 entries; the final pixel comes from the
         * clamped index -- 33 frames total, exactly like the original */
        CHECK(n == 33, "airborne for 33 further frames");
    }

    /* ---- room transition: left border advances the LFSR inverse once
     * (walking right from the start would drop into the hole) ---- */
    {
        start_game();
        u8 seedRoom = randomv;
        hostPad = BUTTON_LEFT;
        int n = 0;
        while (xPosHarry != XMAX_HARRY && n < 100) { game_frame(); n++; }
        hostPad = 0;
        CHECK(n < 100, "reached left border");
        u8 expect;
        {   /* one left step of the LFSR */
            u8 r = seedRoom;
            expect = (u8)((r >> 1) |
                          (((u8)((r >> 4) ^ (r >> 5) ^ (r >> 6) ^ r) & 1) << 7));
        }
        CHECK(randomv == expect, "left border advances LFSR inverse by one");
        CHECK(reflectHarry == 1, "facing left");
    }

    /* ---- fall into the hole -> underground, -100 points ---- */
    {
        start_game();                    /* scene 0: hole at 72..79 */
        u8 sHi = scoreHi, sMed = scoreMed;
        xPosHarry = 76;
        frames(2);
        CHECK(jumpIndex == JUMP_LEN && yPosHarry > JUNGLE_GROUND, "falling into hole");
        int n = 0;
        while (yPosHarry != UNDER_GROUND && n < 90) { frames(1); n++; }
        CHECK(yPosHarry == UNDER_GROUND, "landed underground");
        CHECK(scoreMed == 0x19 && sHi == scoreHi, "fall costs 100 points (BCD)");
        (void)sMed;
    }

    /* ---- wall bounce underground ---- */
    {
        start_game();
        xPosHarry = 76; frames(2);                   /* into the hole */
        int n = 0;
        while (yPosHarry != UNDER_GROUND && n < 90) { frames(1); n++; }
        hostPad = BUTTON_RIGHT;                       /* run into right wall */
        n = 0;
        while (n < 400 && oldJoystick != J_LEFT) { game_frame(); n++; }
        hostPad = 0;
        CHECK(oldJoystick == J_LEFT, "bounced off the wall");
        CHECK(livesPat == 0xA0, "wall bounce is not lethal");
    }

    /* ---- death by fire, respawn, lives ---- */
    {
        game_init();
        noGameScroll = 0;
        randomv = 0x16;                  /* scene 2 (tar pit), objectType 6 = fire */
        room_decode();
        game_refresh_objects();
        timerHi = 0x19;                  /* keep the start gate closed */
        xPosHarry = 124; yPosHarry = JUNGLE_GROUND;
        int k = 0;
        while (k < 10 && noGameScroll == 0) { frames(1); k++; }
        CHECK(noGameScroll >= 0x80, "fire kill starts the death freeze");
        int n = 0;
        while (n < 300 && livesPat == 0xA0) { frames(1); n++; }
        CHECK(livesPat == 0x80, "life lost after dead tune");
        CHECK(xPosHarry == 20, "respawn at x=20");
        CHECK(yPosHarry > 200, "respawn drops in from above");
        n = 0;
        while (n < 200 && yPosHarry != JUNGLE_GROUND) { frames(1); n++; }
        CHECK(yPosHarry == JUNGLE_GROUND, "respawn landed");
    }

    /* ---- treasure pickup ---- */
    {
        game_init();
        noGameScroll = 0;
        randomv = 0x29;                  /* scene 5, objectType 1 -> silver bar */
        room_decode();
        game_refresh_objects();
        timerHi = 0x19;
        xPosHarry = 124; yPosHarry = JUNGLE_GROUND;
        u8 tc = treasureCnt;
        frames(3);
        CHECK(scoreMed == 0x50, "silver bar: 2000+3000 on 002000 start");
        CHECK(treasureCnt == (u8)(tc - 1), "treasure count decremented");
        frames(1);
        CHECK(dispObj == ID_NOTHING, "treasure gone from the room");
        CHECK(livesPat == 0xA0, "treasure not lethal");
    }

    /* ---- jump clearance: tight pixel boxes let Harry clear a log ---- */
    {
        game_init();
        noGameScroll = 0;
        randomv = 0x12;                  /* scene 2, objectType 2: rolling logs */
        room_decode();
        game_refresh_objects();
        timerHi = 0x19;
        xPosHarry = 124; yPosHarry = 24; /* mid-jump over the log */
        patIdHarry = ID_KNEEING;         /* airborne pose: blank bottom rows */
        jumpIndex = 10;
        u8 sLo = scoreLo;
        game_frame();
        CHECK(patOfsHarry == 0 && scoreLo == sLo, "clears the log mid-jump");
        yPosHarry = 31;                  /* barely off the ground: must hit */
        jumpIndex = 10;
        game_frame();
        CHECK(patOfsHarry == 5, "grazing the log at low height still hits");
    }

    /* ---- jump clearance underground: apex clears the scorpion ---- */
    {
        game_init();
        noGameScroll = 0;
        randomv = 0x16;                  /* scene 2: no ladder -> scorpion */
        room_decode();
        game_refresh_objects();
        timerHi = 0x19;
        xPosHarry = 76; xPosScorpion = 76;
        yPosHarry = 78;                  /* mid-jump, above the scorpion */
        patIdHarry = ID_KNEEING;
        jumpIndex = 10;
        game_frame();
        CHECK(livesPat == 0xA0 && noGameScroll == 0, "clears the scorpion mid-jump");
        yPosHarry = 84; jumpIndex = 10;  /* grazing its claws: must die */
        game_frame();
        CHECK(noGameScroll >= 0x80, "grazing the scorpion is lethal");
    }

    /* ---- croco bounds: open vs closed jaws ---- */
    {
        game_init();
        noGameScroll = 0;
        randomv = 0x22;                  /* scene 4 (crocos), objectType 2 */
        room_decode();
        timerHi = 0x19;
        xPosHarry = 58; yPosHarry = JUNGLE_GROUND;
        frameCnt = 0x80;                 /* jaws closed: head is safe */
        game_frame();
        CHECK(jumpIndex == 0, "standing on croco head, jaws closed");
        game_init();
        noGameScroll = 0;
        randomv = 0x22; room_decode(); timerHi = 0x19;
        xPosHarry = 58; yPosHarry = JUNGLE_GROUND;
        frameCnt = 0x00;                 /* jaws open: same spot is lethal */
        game_frame();
        CHECK(jumpIndex == JUMP_LEN, "fell when jaws open");
    }

    printf("%d checks, %d failures\n", checks, failures);
    return failures ? 1 : 0;
}
