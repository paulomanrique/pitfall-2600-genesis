/* Host-side check of the room LFSR against tools/lfsr_ref.py.
 * Build:  clang -DLFSR_ONLY -o tests/out/test_lfsr tests/test_lfsr.c
 * Run:    ./tests/out/test_lfsr > out/rooms_c.txt ; diff with lfsr_ref.py.
 */
#include <stdio.h>
#include "../src/room.c"

int main(void)
{
    int i, j;
    randomv = 0xC4;
    for (i = 0; i < 255; i++) {
        room_advance_right(1);
        printf("R %02x\n", randomv);
    }
    randomv = 0xC4;
    for (i = 0; i < 255; i++) {
        room_advance_left(1);
        printf("L %02x\n", randomv);
    }
    randomv = 0xC4;
    for (i = 0; i < 85; i++) {
        for (j = 0; j < 3; j++)
            room_advance_right(1);
        printf("3 %02x\n", randomv);
    }
    return 0;
}
