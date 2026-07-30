/* Host-build replacement for genesis.h: just the types and SGDK bits the
 * game logic touches. Rendering/HUD are excluded on host builds. */
#ifndef HOST_STUB_H
#define HOST_STUB_H

#include <stdint.h>

typedef uint8_t  u8;
typedef uint16_t u16;
typedef uint32_t u32;
typedef int8_t   s8;
typedef int16_t  s16;
typedef int32_t  s32;

#define TRUE  1
#define FALSE 0

/* joypad: values are arbitrary on host; the sim uses these same macros */
#define BUTTON_UP    0x0001
#define BUTTON_DOWN  0x0002
#define BUTTON_LEFT  0x0004
#define BUTTON_RIGHT 0x0008
#define BUTTON_A     0x0040
#define BUTTON_B     0x0010
#define BUTTON_C     0x0020
#define BUTTON_START 0x0080
#define JOY_1        0

extern u16 hostPad;
#define JOY_readJoypad(j) (hostPad)

/* PSG: register writes are irrelevant on host (sequencing stays in sound.c) */
#define PSG_setTone(c, v)     ((void)0)
#define PSG_setEnvelope(c, v) ((void)0)
#define PSG_setNoise(t, f)    ((void)0)
#define PSG_NOISE_TYPE_PERIODIC 0
#define PSG_NOISE_TYPE_WHITE    1
#define PSG_NOISE_FREQ_CLOCK8   2
#define PSG_NOISE_FREQ_TONE3    3
#define PSG_ENVELOPE_MIN        15

#endif
