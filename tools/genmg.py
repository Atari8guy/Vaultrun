#!/usr/bin/env python3
"""Data for the two terminal minigames (src/mg.inc). Both run from main RAM $6100 after being copied out of
extended bank 0 (see src/game.cfg): a 1K-aligned charset page at $6000 (CHBAS) followed by the code.

  MG1 "memory keypad" (Simon): 4 pads, repeat a growing sequence of 5.
  MG2 "circuit patch": rotate wire pieces on a 6x4 grid until the power reaches the lamp.

Bank 0 layout (window addresses): rooms $4000-$747F, MG1 charset $7500, MG1 code $7600 (4 pages: keypad + boss door), MG2 charset $7A00, MG2 code $7B00.
"""
import random
import sys

MG1_CHARS, MG1_CODE = 0x7500, 0x7600
MG2_CHARS, MG2_CODE = 0x7A00, 0x7B00

# glyph ids shared by both: 0 empty, 1 brass/silver plate, 2 black, 3 green
EMPTY, PLATE, BLACK, GREEN = 0, 1, 2, 3
LAMP_OFF, LAMP_ON = 4, 5


def px(*rows):
    out = []
    for r in rows:
        v = 0
        for ch in r:
            v = v * 4 + int(ch)
        out.append(v)
    assert len(out) == 8
    return out


BASE = {
    EMPTY: [0] * 8, PLATE: [0xAA] * 8, BLACK: [0xFF] * 8, GREEN: [0x55] * 8,
    LAMP_OFF: px('2222', '2332', '3333', '3333', '3333', '3333', '2332', '2222'),
    LAMP_ON: px('2222', '2112', '1111', '1111', '1111', '1111', '2112', '2222'),
}
STEEL = 6                                    # solid, used with bit 7 (COLOR3)
BASE[STEEL] = [0xFF] * 8
SCREW = 7
BASE[SCREW] = px('2222', '2332', '2332', '2332', '2332', '2332', '2332', '2222')


def chars1():
    return base_bytes(8)


def base_bytes(n):
    out = bytearray()
    for i in range(n):
        out += bytes(BASE.get(i, [0] * 8))
    return bytes(out)


# ---- circuit patch glyphs: 8 ARM_H, 9 ARM_V, 10 NE, 11 ES, 12 SW, 13 WN; lit versions +6 (14-19); 20 SRC
ARM_H, ARM_V, C_NE, C_ES, C_SW, C_WN = 8, 9, 10, 11, 12, 13
LIT = 6
SRC = 20


def wire(w):
    """Wire pieces drawn with pixel value w on black (3)."""
    c = str(w)
    return {
        ARM_H: px(*['3333'] * 3, c * 4, c * 4, *['3333'] * 3),
        ARM_V: px(*['3' + c + c + '3'] * 8),
        C_NE: px(*['3' + c + c + '3'] * 3, '3' + c * 3, '3' + c * 3, *['3333'] * 3),
        C_ES: px(*['3333'] * 3, '3' + c * 3, '3' + c * 3, *['3' + c + c + '3'] * 3),
        C_SW: px(*['3333'] * 3, c * 3 + '3', c * 3 + '3', *['3' + c + c + '3'] * 3),
        C_WN: px(*['3' + c + c + '3'] * 3, c * 3 + '3', c * 3 + '3', *['3333'] * 3),
    }


def chars2():
    g = dict(BASE)
    for k, v in wire(2).items():
        g[k] = v
    for k, v in wire(1).items():
        g[k + LIT] = v
    g[SRC] = px('2222', '2112', '2112', '2112', '2112', '2112', '2112', '2222')
    out = bytearray()
    for i in range(32):
        out += bytes(g.get(i, [0] * 8))
    return bytes(out)


# ---- puzzles for the circuit patch: 6 columns x 4 rows, masks N=1 E=2 S=4 W=8
N, E, S, W = 1, 2, 4, 8
PIECES = [N | E, E | S, S | W, W | N, E | W, N | S]


def rot(m):
    return ((m << 1) | (m >> 3)) & 15


def trace(cells, rs):
    """(set of lit indexes, reached the goal edge, goal row)"""
    r, c, entry, lit = rs, 0, W, []
    while True:
        m = cells[r * 6 + c]
        if not m & entry:
            return lit, False
        lit.append(r * 6 + c)
        ex = m ^ entry
        if ex == E:
            c += 1
            if c == 6:
                return lit, r
            entry = W
        elif ex == N:
            r -= 1
            entry = S
            if r < 0:
                return lit, False
        elif ex == S:
            r += 1
            entry = N
            if r > 3:
                return lit, False
        else:
            c -= 1
            entry = E
            if c < 0:
                return lit, False


def make_puzzle(rng):
    while True:
        rs = rng.randrange(4)
        r = rs
        moves = []
        for c in range(6):
            dv = rng.choice([-2, -1, 0, 0, 1, 2])
            nr = r + dv
            if not 0 <= nr <= 3:
                dv = 0
                nr = r
            moves += ['S' if dv > 0 else 'N'] * abs(dv)
            moves.append('E')
            r = nr
        rg = r
        cells = [rng.choice(PIECES) for _ in range(24)]
        pr, pc, entry = rs, 0, W
        ok = True
        for mv in moves:
            bit = {'N': N, 'E': E, 'S': S, 'W': W}[mv]
            cells[pr * 6 + pc] = entry | bit
            if mv == 'N': pr -= 1; entry = S
            elif mv == 'S': pr += 1; entry = N
            elif mv == 'E':
                pc += 1; entry = W
        solved = list(cells)
        assert trace(solved, rs) == (list(trace(solved, rs)[0]), rg), (rs, rg)
        for i in range(24):
            for _ in range(rng.randrange(4)):
                cells[i] = rot(cells[i])
        lit, reached = trace(cells, rs)
        if reached is False and len(lit) <= 3:
            return rs, rg, cells, solved


def puzzles(n=8):
    rng = random.Random(1983)
    return [make_puzzle(rng) for _ in range(n)]


# digits: 3x5 font, big (each pixel 2x1 tiles), 5 bytes per digit with 3 bits per row
FONT = {
    0: ['111', '101', '101', '101', '111'], 1: ['010', '110', '010', '010', '111'],
    2: ['111', '001', '111', '100', '111'], 3: ['111', '001', '111', '001', '111'],
    4: ['101', '101', '111', '001', '001'], 5: ['111', '100', '111', '001', '111'],
    6: ['111', '100', '111', '101', '111'], 7: ['111', '001', '001', '010', '010'],
    8: ['111', '101', '111', '101', '111'], 9: ['111', '101', '111', '001', '111'],
}


def blob(lines, data, label=None):
    if label:
        lines.append(f'{label}:')
    for i in range(0, len(data), 16):
        lines.append('    .byte ' + ','.join(f'${b:02X}' for b in data[i:i + 16]))


def main(path):
    L = ['; GENERATED by tools/genmg.py - do not edit by hand', '',
         '; Bank 0, after the rooms: INIT (open bank 0), then charset + code blocks of both minigames.',
         '.segment "BIN6"', '    .word $02E2, $02E3, bank0sel2',
         '.segment "BHD6"', f'    .word ${MG1_CHARS:04X}, ${MG1_CHARS + 255:04X}',
         '.segment "BANK6"', 'mg1_chars:']
    blob(L, chars1().ljust(256, b'\0'))
    L += ['.segment "BHD7"', f'    .word ${MG1_CODE:04X}, __MG1C_LOAD__ + __MG1C_SIZE__ - 1',
          '.segment "BHD8"', f'    .word ${MG2_CHARS:04X}, ${MG2_CHARS + 255:04X}',
          '.segment "BANK8"', 'mg2_chars:']
    blob(L, chars2())
    L += ['.segment "BHD9"', f'    .word ${MG2_CODE:04X}, __MG2C_LOAD__ + __MG2C_SIZE__ - 1']
    L += ['', '.segment "RODATA"', 'bank0sel2: lda #$E3', '    sta $D301', '    rts']
    L += ['; (the boss door code is random for every game: code_dig in RAM, see atari.inc and new_game)']
    L += ['mg_src: .byte >$%04X, >$%04X' % (MG1_CHARS, MG2_CHARS)]
    # big digit font: 5 rows x 3 bits
    L.append('mg_font:')
    for d in range(10):
        L.append('    .byte ' + ','.join(str(int(r, 2)) for r in FONT[d]))
    L += ['', '.segment "MG2C"', 'mg2_puzzles:']
    for rs, rg, cells, solved in puzzles():
        L.append(f'    .byte {rs},{rg}')
        L.append('    .byte ' + ','.join(map(str, cells)))
    L.append('MG2_NPUZ = %d' % len(puzzles()))
    with open(path, 'w') as f:
        f.write('\n'.join(L) + '\n')
    print(f'wrote {path}')


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'src/mg.inc')
