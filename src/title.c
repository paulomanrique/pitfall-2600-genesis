#include "game.h"

#define TITLE_OPTION_X 11u
#define TITLE_ORIGINAL_Y 13u
#define TITLE_ENHANCED_Y 16u
#define TITLE_REMASTER_Y 19u

static u16 centered_x(const char *text)
{
    u16 length = 0;
    while (text[length] != '\0')
        length++;
    return length < 40u ? (u16)((40u - length) / 2u) : 0u;
}

static void draw_centered(const char *text, u16 y, u16 palette)
{
    VDP_setTextPalette(palette);
    VDP_drawText(text, centered_x(text), y);
}

static void draw_option(const char *label, u16 y, u8 selected)
{
    VDP_setTextPalette(selected ? PAL2 : PAL1);
    VDP_drawText(selected ? ">" : " ", TITLE_OPTION_X, y);
    VDP_drawText(label, TITLE_OPTION_X + 2u, y);
}

static void draw_menu(u8 selected)
{
    draw_option("ORIGINAL", TITLE_ORIGINAL_Y,
                selected == EDITION_ORIGINAL);
    draw_option("ENHANCED", TITLE_ENHANCED_Y,
                selected == EDITION_ENHANCED);
    draw_option("REMASTER", TITLE_REMASTER_Y,
                selected == EDITION_REMASTER);
}

void title_select(u8 *edition)
{
    u8 selected = edition != 0 ? *edition : EDITION_ORIGINAL;
    u16 previous;

    if (selected > EDITION_REMASTER)
        selected = EDITION_ORIGINAL;

    VDP_setEnable(FALSE);
    VDP_setScreenWidth320();
    VDP_setScreenHeight224();
    VDP_setPlaneSize(64u, 32u, TRUE);
    VDP_setScrollingMode(HSCROLL_PLANE, VSCROLL_PLANE);
    VDP_clearPlane(BG_A, TRUE);
    VDP_clearPlane(BG_B, TRUE);
    VDP_setHorizontalScroll(BG_A, 0);
    VDP_setHorizontalScroll(BG_B, 0);
    VDP_setVerticalScroll(BG_A, 0);
    VDP_setVerticalScroll(BG_B, 0);
    VDP_resetSprites();
    VDP_updateSprites(1u, CPU);
    VDP_setBackgroundColor(0u);
    PAL_setColor(0u, RGB8_8_8_TO_VDPCOLOR(6u, 20u, 10u));
    PAL_setColor(31u, RGB8_8_8_TO_VDPCOLOR(226u, 216u, 160u));
    PAL_setColor(47u, RGB8_8_8_TO_VDPCOLOR(240u, 184u, 64u));

    draw_centered("PITFALL!", 5u, PAL2);
    draw_centered("ATARI 2600 TO MEGA DRIVE", 8u, PAL1);
    draw_menu(selected);
    draw_centered("UP/DOWN   A OR START", 25u, PAL1);
    VDP_setEnable(TRUE);

    previous = JOY_readJoypad(JOY_1);
    for (;;) {
        u16 current;
        u16 pressed;

        SYS_doVBlankProcess();
        current = JOY_readJoypad(JOY_1);
        pressed = (u16)(current & (u16)~previous);
        previous = current;

        if ((pressed & BUTTON_UP) != 0u) {
            selected = selected == EDITION_ORIGINAL
                ? EDITION_REMASTER
                : (u8)(selected - 1u);
            draw_menu(selected);
        } else if ((pressed & BUTTON_DOWN) != 0u) {
            selected = selected == EDITION_REMASTER
                ? EDITION_ORIGINAL
                : (u8)(selected + 1u);
            draw_menu(selected);
        }

        if ((pressed & (BUTTON_A | BUTTON_START)) != 0u)
            break;
    }

    if (edition != 0)
        *edition = selected;
    VDP_setEnable(FALSE);
    VDP_clearPlane(BG_A, TRUE);
    VDP_clearPlane(BG_B, TRUE);
    VDP_resetSprites();
    VDP_updateSprites(1u, CPU);
}
