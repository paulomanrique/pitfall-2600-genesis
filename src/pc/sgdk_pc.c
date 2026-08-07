#define SDL_MAIN_HANDLED
#include <SDL.h>

#include "sgdk_pc.h"

#include <stdio.h>
#include <stdlib.h>

#define SCREEN_W 320
#define SCREEN_H 224
#define PLANE_W 64
#define PLANE_H 32
#define TILE_COUNT 2048
#define MAX_SPRITES 80

typedef struct {
    s16 x;
    s16 y;
    u8 size;
    u16 attr;
    u16 link;
} PcSprite;

static SDL_Window *window;
static SDL_Renderer *renderer;
static SDL_Texture *texture;
static u32 pixels[SCREEN_W * SCREEN_H];

static u32 vram[TILE_COUNT][8];
static u16 cram[64];
static u16 planes[2][PLANE_H][PLANE_W];
static s16 hscroll[2][PLANE_H];
static PcSprite spriteWork[MAX_SPRITES];
static PcSprite sprites[MAX_SPRITES];
static u16 spriteCount;
static u8 backdropIndex;

static int running = 1;
static int frameLimit;
static int frameNumber;
static const char *screenshotPath;
static uint64_t nextFrame;
static uint64_t perfFrequency;
static uint64_t frameRemainder;

static u32 color_from_cram(u16 color)
{
    u8 r = (u8)((color >> 1) & 7u);
    u8 g = (u8)((color >> 5) & 7u);
    u8 b = (u8)((color >> 9) & 7u);
    r = (u8)((r * 255u + 3u) / 7u);
    g = (u8)((g * 255u + 3u) / 7u);
    b = (u8)((b * 255u + 3u) / 7u);
    return 0xFF000000u | ((u32)r << 16) | ((u32)g << 8) | b;
}

static u8 tile_pixel(u16 attr, u8 x, u8 y)
{
    u16 tile = attr & 0x07FFu;
    if (attr & 0x0800u)
        x = (u8)(7u - x);
    if (attr & 0x1000u)
        y = (u8)(7u - y);
    return (u8)((vram[tile][y] >> (28u - (u32)x * 4u)) & 0x0Fu);
}

static void draw_plane(VDPPlane plane, int highPriority)
{
    for (int y = 0; y < SCREEN_H; y++) {
        int sourceXBase = -hscroll[plane][y >> 3];
        for (int x = 0; x < SCREEN_W; x++) {
            int sourceX = (x + sourceXBase) & (PLANE_W * 8 - 1);
            u16 attr = planes[plane][y >> 3][sourceX >> 3];
            if (((attr & TILE_ATTR_PRIORITY_MASK) != 0) != highPriority)
                continue;
            u8 color = tile_pixel(attr, (u8)(sourceX & 7), (u8)(y & 7));
            if (color != 0) {
                u8 palette = (u8)((attr >> 13) & 3u);
                pixels[y * SCREEN_W + x] = color_from_cram(cram[palette * 16u + color]);
            }
        }
    }
}

static int sprite_order(u16 *order)
{
    if (spriteCount == 0)
        return 0;

    u8 seen[MAX_SPRITES] = {0};
    u16 index = 0;
    int count = 0;
    while (index < spriteCount && index < MAX_SPRITES && !seen[index]) {
        seen[index] = 1;
        order[count++] = index;
        if (sprites[index].link == 0)
            break;
        index = sprites[index].link;
    }
    return count;
}

static void draw_sprites(int highPriority)
{
    u16 order[MAX_SPRITES];
    int count = sprite_order(order);

    /* Earlier entries in the linked SAT have priority over later entries. */
    for (int oi = count - 1; oi >= 0; oi--) {
        PcSprite *sprite = &sprites[order[oi]];
        if (((sprite->attr & TILE_ATTR_PRIORITY_MASK) != 0) != highPriority)
            continue;

        int widthCells = ((sprite->size >> 2) & 3) + 1;
        int heightCells = (sprite->size & 3) + 1;
        int width = widthCells * 8;
        int height = heightCells * 8;
        int x0 = sprite->x < 0 ? 0 : sprite->x;
        int y0 = sprite->y < 0 ? 0 : sprite->y;
        int x1 = sprite->x + width > SCREEN_W ? SCREEN_W : sprite->x + width;
        int y1 = sprite->y + height > SCREEN_H ? SCREEN_H : sprite->y + height;
        u16 baseTile = sprite->attr & 0x07FFu;
        u8 palette = (u8)((sprite->attr >> 13) & 3u);

        for (int y = y0; y < y1; y++) {
            int sy = y - sprite->y;
            if (sprite->attr & 0x1000u)
                sy = height - 1 - sy;
            for (int x = x0; x < x1; x++) {
                int sx = x - sprite->x;
                if (sprite->attr & 0x0800u)
                    sx = width - 1 - sx;
                u16 tile = (u16)(baseTile + (sx >> 3) * heightCells + (sy >> 3));
                if (tile >= TILE_COUNT)
                    continue;
                u8 color = (u8)((vram[tile][sy & 7] >>
                                 (28u - (u32)(sx & 7) * 4u)) & 0x0Fu);
                if (color != 0)
                    pixels[y * SCREEN_W + x] = color_from_cram(cram[palette * 16u + color]);
            }
        }
    }
}

static void compose_frame(void)
{
    u32 backdrop = color_from_cram(cram[backdropIndex & 63u]);
    for (int i = 0; i < SCREEN_W * SCREEN_H; i++)
        pixels[i] = backdrop;

    draw_plane(BG_B, 0);
    draw_plane(BG_A, 0);
    draw_sprites(0);
    draw_plane(BG_B, 1);
    draw_plane(BG_A, 1);
    draw_sprites(1);
}

static void shutdown_pc(void)
{
    if (texture)
        SDL_DestroyTexture(texture);
    if (renderer)
        SDL_DestroyRenderer(renderer);
    if (window)
        SDL_DestroyWindow(window);
    texture = NULL;
    renderer = NULL;
    window = NULL;
    SDL_Quit();
}

static void poll_events(void)
{
    SDL_Event event;
    while (SDL_PollEvent(&event)) {
        if (event.type == SDL_QUIT)
            running = 0;
        else if (event.type == SDL_KEYDOWN && event.key.keysym.scancode == SDL_SCANCODE_ESCAPE)
            running = 0;
    }
}

static int save_screenshot(const char *path)
{
    SDL_Surface *surface = SDL_CreateRGBSurfaceWithFormatFrom(
        pixels, SCREEN_W, SCREEN_H, 32, SCREEN_W * (int)sizeof(u32),
        SDL_PIXELFORMAT_ARGB8888);
    if (!surface) {
        fprintf(stderr, "Could not create screenshot surface: %s\n", SDL_GetError());
        return 0;
    }
    if (SDL_SaveBMP(surface, path) != 0) {
        fprintf(stderr, "Could not save screenshot '%s': %s\n", path, SDL_GetError());
        SDL_FreeSurface(surface);
        return 0;
    }
    SDL_FreeSurface(surface);
    return 1;
}

int SGDK_PC_init(int argc, char **argv)
{
    int scale = 4;
    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "--scale") == 0 && i + 1 < argc) {
            scale = atoi(argv[++i]);
            if (scale != 3 && scale != 4) {
                fprintf(stderr, "--scale must be 3 or 4\n");
                return 0;
            }
        } else if (strcmp(argv[i], "--screenshot") == 0 && i + 1 < argc) {
            screenshotPath = argv[++i];
        } else if (strcmp(argv[i], "--frames") == 0 && i + 1 < argc) {
            frameLimit = atoi(argv[++i]);
            if (frameLimit < 1) {
                fprintf(stderr, "--frames must be at least 1\n");
                return 0;
            }
        } else {
            fprintf(stderr, "Usage: pitfall.exe [--scale 3|4] [--screenshot file.bmp] [--frames n]\n");
            return 0;
        }
    }
    if (screenshotPath && frameLimit == 0)
        frameLimit = 2;

    SDL_SetHint(SDL_HINT_RENDER_SCALE_QUALITY, "0");
    window = SDL_CreateWindow("Pitfall! - SGDK/SDL2",
                              SDL_WINDOWPOS_CENTERED, SDL_WINDOWPOS_CENTERED,
                              SCREEN_W * scale, SCREEN_H * scale,
                              SDL_WINDOW_SHOWN);
    if (!window) {
        fprintf(stderr, "SDL_CreateWindow failed: %s\n", SDL_GetError());
        return 0;
    }
    renderer = SDL_CreateRenderer(window, -1, SDL_RENDERER_ACCELERATED);
    if (!renderer)
        renderer = SDL_CreateRenderer(window, -1, SDL_RENDERER_SOFTWARE);
    if (!renderer) {
        fprintf(stderr, "SDL_CreateRenderer failed: %s\n", SDL_GetError());
        return 0;
    }
    SDL_RenderSetLogicalSize(renderer, SCREEN_W, SCREEN_H);
    texture = SDL_CreateTexture(renderer, SDL_PIXELFORMAT_ARGB8888,
                                SDL_TEXTUREACCESS_STREAMING, SCREEN_W, SCREEN_H);
    if (!texture) {
        fprintf(stderr, "SDL_CreateTexture failed: %s\n", SDL_GetError());
        return 0;
    }

    perfFrequency = SDL_GetPerformanceFrequency();
    nextFrame = SDL_GetPerformanceCounter();
    atexit(shutdown_pc);
    return 1;
}

void VDP_setScreenWidth320(void)
{
}

void VDP_setBackgroundColor(u8 index)
{
    backdropIndex = index & 63u;
}

void VDP_loadTileData(const u32 *data, u16 index, u16 num, TransferMethod tm)
{
    (void)tm;
    if (index >= TILE_COUNT)
        return;
    if ((u32)index + num > TILE_COUNT)
        num = (u16)(TILE_COUNT - index);
    memcpy(&vram[index][0], data, (size_t)num * 8u * sizeof(u32));
}

void VDP_setTileMapDataRow(VDPPlane plane, const u16 *row, u16 rowIdx,
                           u16 x, u16 len, TransferMethod tm)
{
    (void)tm;
    if (plane > BG_B || rowIdx >= PLANE_H || x >= PLANE_W)
        return;
    if ((u32)x + len > PLANE_W)
        len = (u16)(PLANE_W - x);
    memcpy(&planes[plane][rowIdx][x], row, (size_t)len * sizeof(u16));
}

void VDP_fillTileMapRect(VDPPlane plane, u16 attr, u16 x, u16 y, u16 w, u16 h)
{
    if (plane > BG_B)
        return;
    for (u16 row = 0; row < h && y + row < PLANE_H; row++)
        for (u16 col = 0; col < w && x + col < PLANE_W; col++)
            planes[plane][y + row][x + col] = attr;
}

void VDP_setSpriteFull(u16 index, s16 x, s16 y, u8 size, u16 attr, u16 link)
{
    if (index >= MAX_SPRITES)
        return;
    spriteWork[index].x = x;
    spriteWork[index].y = y;
    spriteWork[index].size = size;
    spriteWork[index].attr = attr;
    spriteWork[index].link = link;
}

void VDP_updateSprites(u16 num, TransferMethod tm)
{
    (void)tm;
    if (num > MAX_SPRITES)
        num = MAX_SPRITES;
    memcpy(sprites, spriteWork, (size_t)num * sizeof(PcSprite));
    spriteCount = num;
}

void VDP_setScrollingMode(u16 h, u16 v)
{
    (void)h;
    (void)v;
}

void VDP_setHorizontalScrollTile(VDPPlane plane, u16 tile, s16 *values,
                                 u16 len, TransferMethod tm)
{
    (void)tm;
    if (plane > BG_B || tile >= PLANE_H)
        return;
    if ((u32)tile + len > PLANE_H)
        len = (u16)(PLANE_H - tile);
    memcpy(&hscroll[plane][tile], values, (size_t)len * sizeof(s16));
}

void PAL_setColors(u16 index, const u16 *pal, u16 count, TransferMethod tm)
{
    (void)tm;
    if (index >= 64)
        return;
    if ((u32)index + count > 64)
        count = (u16)(64 - index);
    memcpy(&cram[index], pal, (size_t)count * sizeof(u16));
}

u16 JOY_readJoypad(u16 joy)
{
    (void)joy;
    poll_events();
    SDL_PumpEvents();
    const Uint8 *keys = SDL_GetKeyboardState(NULL);
    u16 state = 0;
    if (keys[SDL_SCANCODE_UP])     state |= BUTTON_UP;
    if (keys[SDL_SCANCODE_DOWN])   state |= BUTTON_DOWN;
    if (keys[SDL_SCANCODE_LEFT])   state |= BUTTON_LEFT;
    if (keys[SDL_SCANCODE_RIGHT])  state |= BUTTON_RIGHT;
    if (keys[SDL_SCANCODE_Z])      state |= BUTTON_A;
    if (keys[SDL_SCANCODE_X])      state |= BUTTON_B;
    if (keys[SDL_SCANCODE_C])      state |= BUTTON_C;
    if (keys[SDL_SCANCODE_RETURN]) state |= BUTTON_START;
    return state;
}

void SYS_doVBlankProcess(void)
{
    compose_frame();
    SDL_UpdateTexture(texture, NULL, pixels, SCREEN_W * (int)sizeof(u32));
    SDL_RenderClear(renderer);
    SDL_RenderCopy(renderer, texture, NULL, NULL);
    SDL_RenderPresent(renderer);

    frameNumber++;
    if (frameLimit && frameNumber >= frameLimit) {
        int ok = !screenshotPath || save_screenshot(screenshotPath);
        exit(ok ? 0 : 1);
    }

    poll_events();
    if (!running)
        exit(0);

    /* Rational 60 Hz deadline: carry the division remainder to avoid drift. */
    nextFrame += perfFrequency / 60u;
    frameRemainder += perfFrequency % 60u;
    if (frameRemainder >= 60u) {
        nextFrame++;
        frameRemainder -= 60u;
    }
    for (;;) {
        uint64_t now = SDL_GetPerformanceCounter();
        if (now >= nextFrame)
            break;
        uint64_t remainingMs = (nextFrame - now) * 1000u / perfFrequency;
        if (remainingMs > 1u)
            SDL_Delay((Uint32)(remainingMs - 1u));
        else
            SDL_Delay(0);
    }
}

u16 SGDK_PC_getVCounter(void)
{
    if (!perfFrequency)
        return 0;
    uint64_t elapsed = SDL_GetPerformanceCounter() - (nextFrame - perfFrequency / 60u);
    return (u16)((elapsed * 262u * 60u / perfFrequency) % 262u);
}
