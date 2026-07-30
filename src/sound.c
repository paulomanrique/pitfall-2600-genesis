/* Sound: the original plays every effect on TIA channel 0 with the 4-bit
 * poly waveform (AUDC=1), stepping through one shared frequency table every
 * 4th frame. That waveform is a ~53%-duty pulse train -- effectively a rough
 * square -- so notes within PSG range play as a square tone (channel 2).
 * Notes below the PSG tone floor (the low death dirge) fall back to SN76489
 * periodic noise clocked by channel 2 (pitch = ch2/15), which reaches them
 * with a similar buzz. Channel 1 plays the 1-frame contact blips.
 */
#include "game.h"

#define VOL_MELODY 5      /* attenuation, 2 dB/step; tuned by ear vs the
                           * original (TIA volume 4/15) */
#define VOL_TICK   6

enum { SND_OFF, SND_TONE, SND_NOISE };

void sound_frame(void)
{
    u8 playing = 0;
    u8 note = 0;
    if (soundIdx) {
        u8 idx = soundIdx;                /* the note is read with the OLD
                                           * index (asm loads X before inc),
                                           * so a finished-tune index stays
                                           * visible to the death check for
                                           * one more cycle */
        soundDelay++;
        if ((soundDelay & 3) == 0)
            soundIdx++;                   /* next note every 4th frame */
        note = soundTab[idx - 1];
        if (note & 0x80)
            soundIdx = 0;                 /* end marker (still plays once) */
        playing = 1;
    }

    /* melody: square tone on channel 2 (all notes octave-folded in range) */
    static u8 wasPlaying;
    if (playing) {
        PSG_setTone(2, tia2psgTone[note & 0x1F]);
        if (!wasPlaying)
            PSG_setEnvelope(2, VOL_MELODY);
    } else if (wasPlaying) {
        PSG_setEnvelope(2, PSG_ENVELOPE_MIN);
    }
    wasPlaying = playing;

    /* 1-frame contact ticks, retriggered while contact lasts:
     *  1 = log graze: TIA AUDC1=7 is a 5-bit poly clocked at ~1.8 kHz
     *      (dark rattle) -> SN white noise at the fixed /2048 clock (1748 Hz)
     *  2 = wall thump: TIA AUDC1=1 buzz at clock/15 ~ 123 Hz -> low square */
    static u8 t1on, t3on;
    if (tickNoise == 1) {
        PSG_setNoise(PSG_NOISE_TYPE_WHITE, PSG_NOISE_FREQ_CLOCK8);
        PSG_setEnvelope(3, VOL_TICK);
        t3on = 1;
    } else if (t3on) {
        PSG_setEnvelope(3, PSG_ENVELOPE_MIN);
        t3on = 0;
    }
    if (tickNoise == 2) {
        PSG_setTone(1, 909);
        PSG_setEnvelope(1, VOL_TICK);
        t1on = 1;
    } else if (t1on) {
        PSG_setEnvelope(1, PSG_ENVELOPE_MIN);
        t1on = 0;
    }
    tickNoise = 0;
}
