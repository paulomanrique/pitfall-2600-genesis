/* Unit test for the software SN76489 (src/pc/psg_pc.*).
 *
 * Drives PSG_setTone / PSG_setEnvelope with known 10-bit periods, renders
 * one second of mono audio at 44100 Hz, and checks that the dominant
 * frequency (zero-crossing count / 2) matches CLOCK/(32*period) within 2%.
 *
 * Build (from repo root):
 *   clang -O2 -Wall -Wextra -o tests/out/psg_tone_test \
 *       tests/psg_tone_test.c src/pc/psg_pc.c
 * Run:
 *   ./tests/out/psg_tone_test
 */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>

#include "../src/pc/psg_pc.h"

#define SECONDS     1
#define NFRAMES     (PSG_PC_SAMPLE_RATE * SECONDS)
#define TOLERANCE   0.02   /* 2% */

static int count_zero_crossings(const s16 *buf, int n)
{
    int i, zc = 0;
    for (i = 1; i < n; i++) {
        /* Crossing or touch-through zero, ignore pure zeros holding. */
        if ((buf[i - 1] < 0 && buf[i] >= 0) ||
            (buf[i - 1] > 0 && buf[i] <= 0))
            zc++;
    }
    return zc;
}

/* Expected tone frequency from the SN76489 formula. */
static double expected_hz(u16 period)
{
    u16 n = period ? period : 1024;
    return (double)PSG_PC_CLOCK_HZ / (32.0 * (double)n);
}

static int test_tone(u8 channel, u16 period, const char *label)
{
    s16 *buf;
    int zc;
    double measured, expect, err;
    int ok;

    buf = (s16 *)calloc((size_t)NFRAMES, sizeof(s16));
    if (!buf) {
        fprintf(stderr, "OOM\n");
        return 0;
    }

    psg_pc_init();

    /* Silence everything, then arm one square tone. */
    PSG_setEnvelope(0, PSG_ENVELOPE_MIN);
    PSG_setEnvelope(1, PSG_ENVELOPE_MIN);
    PSG_setEnvelope(2, PSG_ENVELOPE_MIN);
    PSG_setEnvelope(3, PSG_ENVELOPE_MIN);

    PSG_setTone(channel, period);
    PSG_setEnvelope(channel, 0);   /* full volume */

    psg_pc_render(buf, NFRAMES);
    psg_pc_shutdown();

    zc = count_zero_crossings(buf, NFRAMES);
    /* Square wave: two zero-crossings per cycle. */
    measured = (double)zc / (2.0 * (double)SECONDS);
    expect   = expected_hz(period);
    err      = fabs(measured - expect) / expect;
    ok       = err <= TOLERANCE;

    printf("%s: period=%u  expect=%.2f Hz  measured=%.2f Hz  "
           "err=%.3f%%  zc=%d  %s\n",
           label, (unsigned)period, expect, measured,
           err * 100.0, zc, ok ? "PASS" : "FAIL");

    free(buf);
    return ok;
}

/* Sanity: silent channels produce no energy (all zeros after mix of muted). */
static int test_silence(void)
{
    s16 *buf;
    int i, non_zero = 0;
    int ok;

    buf = (s16 *)calloc((size_t)NFRAMES, sizeof(s16));
    if (!buf)
        return 0;

    psg_pc_init();
    /* Default envelopes are already MIN (silent). Render. */
    psg_pc_render(buf, NFRAMES);
    psg_pc_shutdown();

    for (i = 0; i < NFRAMES; i++) {
        if (buf[i] != 0)
            non_zero++;
    }
    /* Muted channels still swing ±0 because vol_table[15]==0 → exact silence. */
    ok = (non_zero == 0);
    printf("silence: non_zero_samples=%d  %s\n", non_zero, ok ? "PASS" : "FAIL");
    free(buf);
    return ok;
}

/* White-noise path should produce a non-trivial zero-crossing rate (not a
 * pure tone assertion — just prove the LFSR is live and envelope works). */
static int test_noise_active(void)
{
    s16 *buf;
    int zc;
    int ok;

    buf = (s16 *)calloc((size_t)NFRAMES, sizeof(s16));
    if (!buf)
        return 0;

    psg_pc_init();
    PSG_setEnvelope(0, PSG_ENVELOPE_MIN);
    PSG_setEnvelope(1, PSG_ENVELOPE_MIN);
    PSG_setEnvelope(2, PSG_ENVELOPE_MIN);
    PSG_setNoise(PSG_NOISE_TYPE_WHITE, PSG_NOISE_FREQ_CLOCK8);
    PSG_setEnvelope(3, 0);
    psg_pc_render(buf, NFRAMES);
    psg_pc_shutdown();

    zc = count_zero_crossings(buf, NFRAMES);
    /* /2048 noise clocks at ~1748 Hz; white LFSR toggles often enough that
     * we expect thousands of crossings in one second. */
    ok = zc > 500;
    printf("noise white/2048: zc=%d  %s\n", zc, ok ? "PASS" : "FAIL");
    free(buf);
    return ok;
}

int main(void)
{
    int pass = 0, total = 0;

    printf("PSG PC tone test  (CLOCK=%d  rate=%d  tol=%.0f%%)\n",
           PSG_PC_CLOCK_HZ, PSG_PC_SAMPLE_RATE, TOLERANCE * 100.0);
    printf("formula: f = CLOCK / (32 * period)\n\n");

    /* ~440.3 Hz — near concert A (period 254). */
    total++; pass += test_tone(0, 254, "ch0 A4-ish");
    /* ~254.25 Hz */
    total++; pass += test_tone(1, 440, "ch1 mid");
    /* ~998.75 Hz — near 1 kHz */
    total++; pass += test_tone(2, 112, "ch2 ~1kHz");
    /* Low note: period 909 as used by the wall-thump tick in sound.c
     * → 3579545/(32*909) ≈ 123.1 Hz */
    total++; pass += test_tone(1, 909, "ch1 wall-thump");
    /* High-ish: period 56 → ~1997.5 Hz */
    total++; pass += test_tone(0, 56,  "ch0 ~2kHz");

    total++; pass += test_silence();
    total++; pass += test_noise_active();

    printf("\n%d / %d passed\n", pass, total);
    return pass == total ? 0 : 1;
}
