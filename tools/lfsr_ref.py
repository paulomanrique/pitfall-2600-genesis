#!/usr/bin/env python3
"""Reference implementation of the room LFSR, ported operation-by-operation
from the disassembly's LeftRandom/RightRandom (6502 flag semantics included).
Prints the room sequences; tests/test_lfsr.c must produce identical output.
"""
SEED = 0xC4

def left(r):
    # lda r / asl / eor r / asl / eor r / asl / asl / rol / eor r / lsr / ror r
    a = (r << 1) & 0xFF
    a ^= r
    a = (a << 1) & 0xFF
    a ^= r
    c = a >> 7; a = (a << 1) & 0xFF          # asl
    c2 = a >> 7; a = (a << 1) & 0xFF         # asl (carry -> c2)
    a = ((a << 1) | c2) & 0xFF               # rol (uses carry from prior asl)
    a ^= r
    c = a & 1                                 # lsr -> carry
    return ((c << 7) | (r >> 1)) & 0xFF      # ror r

def right(r):
    # lda r / asl / eor r / asl / eor r / asl / asl / eor r / asl / rol r
    a = (r << 1) & 0xFF
    a ^= r
    a = (a << 1) & 0xFF
    a ^= r
    a = (a << 1) & 0xFF
    a = (a << 1) & 0xFF
    a ^= r
    c = a >> 7                                # asl -> carry
    return ((r << 1) | c) & 0xFF             # rol r

def check_formulas():
    for r in range(256):
        nb_l = ((r >> 4) ^ (r >> 5) ^ (r >> 6) ^ r) & 1
        assert left(r) == ((r >> 1) | (nb_l << 7)), f"left mismatch at {r:02x}"
        nb_r = ((r >> 3) ^ (r >> 4) ^ (r >> 5) ^ (r >> 7)) & 1
        assert right(r) == ((r << 1) | nb_r) & 0xFF, f"right mismatch at {r:02x}"
        assert left(right(r)) == r, f"not bidirectional at {r:02x}"

if __name__ == "__main__":
    check_formulas()
    r = SEED
    for _ in range(255):
        r = right(r)
        print(f"R {r:02x}")
    r = SEED
    for _ in range(255):
        r = left(r)
        print(f"L {r:02x}")
    r = SEED
    for _ in range(85):
        for _ in range(3):
            r = right(r)
        print(f"3 {r:02x}")
