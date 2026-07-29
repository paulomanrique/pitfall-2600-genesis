/* Sound: the original plays every effect on TIA channel 0 with the buzzy
 * 4-bit poly waveform (AUDC=1), stepping through one shared frequency table
 * every 4th frame. The SN76489's periodic noise (15-stage) is the same kind
 * of timbre AND reaches the low pitches the death dirge needs, so:
 *   - channel 2 (tone, muted) clocks the noise channel (PSG_NOISE_FREQ_TONE3)
 *   - tia2psg[] maps each TIA divider to the ch2 tone value with matching
 *     fundamental (31399.5/(f+1) Hz)
 * Channel 1 plays the 1-frame contact blips (log graze / wall thump).
 */
#include "game.h"

#define VOL_MELODY 6      /* attenuation; TIA plays these at volume 4/15 */
#define VOL_TICK   8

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
    static u8 wasPlaying;
    if (playing) {
        PSG_setTone(2, tia2psg[note & 0x1F]);
        if (!wasPlaying) {
            /* write the noise control only on the silence->sound edge:
             * rewriting it resets the noise shift register and buzzes */
            PSG_setEnvelope(2, PSG_ENVELOPE_MIN);      /* clock only */
            PSG_setNoise(PSG_NOISE_TYPE_PERIODIC, PSG_NOISE_FREQ_TONE3);
            PSG_setEnvelope(3, VOL_MELODY);
        }
    } else if (wasPlaying) {
        PSG_setEnvelope(3, PSG_ENVELOPE_MIN);
    }
    wasPlaying = playing;

    if (tickNoise) {
        tickNoise = 0;
        PSG_setTone(1, 61);               /* ~120 Hz rattle, one frame */
        PSG_setEnvelope(1, VOL_TICK);
    } else {
        PSG_setEnvelope(1, PSG_ENVELOPE_MIN);
    }
}
