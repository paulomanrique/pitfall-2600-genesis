/* Sound: the original plays every effect on TIA channel 0 with the 4-bit
 * poly waveform (AUDC=1), stepping through one shared frequency table every
 * 4th frame. That waveform is a ~53%-duty pulse train -- effectively a rough
 * square -- so notes within PSG range play as a square tone (channel 2).
 * Notes below the PSG tone floor (the low death dirge) fall back to SN76489
 * periodic noise clocked by channel 2 (pitch = ch2/15), which reaches them
 * with a similar buzz. Channel 1 plays the 1-frame contact blips.
 */
#include "game.h"

#define VOL_MELODY 6      /* attenuation; TIA plays these at volume 4/15 */
#define VOL_TICK   8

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

    static u8 mode;
    u8 want = SND_OFF;
    u16 tone = 0;
    if (playing) {
        tone = tia2psgTone[note & 0x1F];
        want = tone ? SND_TONE : SND_NOISE;
    }
    if (want == SND_TONE) {
        PSG_setTone(2, tone);
        if (mode != SND_TONE) {
            PSG_setEnvelope(3, PSG_ENVELOPE_MIN);
            PSG_setEnvelope(2, VOL_MELODY);
        }
    } else if (want == SND_NOISE) {
        PSG_setTone(2, tia2psg[note & 0x1F]);
        if (mode != SND_NOISE) {
            /* write the noise control only on mode edges: rewriting it
             * resets the noise shift register and buzzes at 60 Hz */
            PSG_setEnvelope(2, PSG_ENVELOPE_MIN);
            PSG_setNoise(PSG_NOISE_TYPE_PERIODIC, PSG_NOISE_FREQ_TONE3);
            PSG_setEnvelope(3, VOL_MELODY);
        }
    } else if (mode != SND_OFF) {
        PSG_setEnvelope(2, PSG_ENVELOPE_MIN);
        PSG_setEnvelope(3, PSG_ENVELOPE_MIN);
    }
    mode = want;

    if (tickNoise) {
        tickNoise = 0;
        PSG_setTone(1, 61);               /* ~120 Hz rattle, one frame */
        PSG_setEnvelope(1, VOL_TICK);
    } else {
        PSG_setEnvelope(1, PSG_ENVELOPE_MIN);
    }
}
