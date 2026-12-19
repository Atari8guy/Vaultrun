#!/usr/bin/env python3
"""Generate src/shapes.inc: the hero's animation frames (original art).

Each frame is 8 pixels wide x 16 scanlines tall. Frames are drawn facing
right and mirrored to make the left-facing set.

Frame ids: 0 stand, 1-4 run cycle, 5-6 climb, 7-10 tuck-and-roll, 11 fall.
Left-facing frames are ids 12-23. The duck (crouching, stick down) is id 24, its mirror 25.
"""
import sys

# Athletic build: small head, broad shoulders, V-shaped torso, narrow waist,
# long legs. Rows 0-3 are the head (accent colour), rows 14-15 the boots.
STAND = [
    "...##...",
    "..####..",
    "..####..",
    "...##...",
    "########",
    "#.#ww#.#",
    "#.#w##.#",
    "..#w##..",
    "...##...",
    "..####..",
    "..#..#..",
    "..#..#..",
    "..#..#..",
    "..#..#..",
    ".##..##.",
    ".##..##.",
]

RUN_A = [   # contact: leaning in, arms pumping, long stride
    "....##..",
    "...####.",
    "...####.",
    "....##..",
    "..#####.",
    "#.##ww#.",
    "#..#w###",
    "...###.#",
    "....##..",
    "...####.",
    "..##..#.",
    ".##...#.",
    ".#....#.",
    "#.....##",
    "#.....##",
    "......##",
]

RUN_B = [   # passing: trailing knee drives through
    "....##..",
    "...####.",
    "...####.",
    "....##..",
    "..#####.",
    ".##ww##.",
    ".#.#w##.",
    "...###.#",
    "....##..",
    "...####.",
    "...###..",
    "...#.#..",
    "...#.##.",
    "...#..#.",
    "...#..#.",
    "..##.##.",
]

RUN_C = [   # contact, arms swapped
    "....##..",
    "...####.",
    "...####.",
    "....##..",
    "..#####.",
    "###ww##.",
    "#.#w##.#",
    "..####.#",
    "....##..",
    "...####.",
    "..##..#.",
    ".##...#.",
    ".#....#.",
    "#.....##",
    "#.....##",
    "......##",
]

RUN_D = [   # passing, other leg
    "....##..",
    "...####.",
    "...####.",
    "....##..",
    "..#####.",
    ".##ww##.",
    ".#.#w##.",
    "...###.#",
    "....##..",
    "...####.",
    "...###..",
    "..#.#...",
    ".##.#...",
    ".#..#...",
    ".#..##..",
    ".##.##..",
]

CLIMB_A = [   # left hand high, right leg raised
    "...##...",
    "..####..",
    "..####..",
    "...##...",
    "#######.",
    "#.#ww#.#",
    "..#w##.#",
    "..#w##..",
    "...##...",
    "..####..",
    "..#.##..",
    "..#..#..",
    "..#.....",
    "..#.....",
    ".##.....",
    ".##.....",
]

FALL = [      # arms up and wide, legs trailing
    "#..##..#",
    "#.####.#",
    "#.####.#",
    ".#.##.#.",
    "..#ww#..",
    "..#w##..",
    "...##...",
    "...##...",
    "..####..",
    "..#..#..",
    ".#....#.",
    ".#....#.",
    ".#....#.",
    ".#....#.",
    ".#....#.",
    "##....##",
]




JUMP_UP = [   # rising: arms stretched up, legs together
    "#..oo..#",
    "#.oooo.#",
    "#.oooo.#",
    ".#.oo.#.",
    "..####..",
    "..#ww#..",
    "..#ww#..",
    "...##...",
    "...##...",
    "...##...",
    "...##...",
    "...##...",
    "...##...",
    "..####..",
    "..####..",
    "........",
]

JUMP_DOWN = [   # falling out of a jump: reaching for the floor, legs splayed
    "...oo...",
    "..oooo..",
    "..oooo..",
    "...oo...",
    "########",
    "#.#ww#.#",
    "#.#w##.#",
    "..#w##..",
    "...##...",
    "..####..",
    "..#..#..",
    ".#....#.",
    ".#....#.",
    "#......#",
    "#......#",
    "##....##",
]

LAND = [   # the landing squash: head and shoulders dropped, knees bent
    "........",
    "........",
    "........",
    "...oo...",
    "..oooo..",
    "..oooo..",
    "...oo...",
    "########",
    "#.#ww#.#",
    "#.#w##.#",
    "..####..",
    ".##..##.",
    "##....##",
    "##....##",
    "##....##",
    "###..###",
]

CROUCH = [   # the duck: bending backward at the knees and waist, the way Neo dodges the bullets (a drone passes over it):
    # head back and low at the left, arched torso, hips and knees forward, feet planted
    "........",
    "........",
    "........",
    "........",
    "........",
    "........",
    "........",
    "........",
    "........",
    "....##..",
    "..######",
    ".#ww####",
    "oo#w##.#",
    "oo..##.#",
    "oo..#.##",
    "....####",
]


def mirror(frame):
    return [row[::-1] for row in frame]


def roll_frame(phase):
    """Tucked ball, 8x8, drawn in scanlines 5-12; a notch marks the spin."""
    ball = ["..####..", ".######.", "########", "########",
            "########", "########", ".######.", "..####.."]
    notches = [[(1, 2), (2, 2)], [(1, 5), (2, 5)], [(5, 5), (6, 5)], [(5, 2), (6, 2)]]
    g = [list(r) for r in ball]
    for r, c in notches[phase]:
        g[r][c] = 'o'               # the spin marker is drawn in the accent colour
    rows = [''.join(r) for r in g]
    return ['.' * 8] * 5 + rows + ['.' * 8] * 3


def colorize(frame):
    """The head (scanlines 0-3, with the raised hands of the fall frame) takes the accent colour (skin);
    the boots stay in the suit's grey."""
    out = []
    for i, row in enumerate(frame):
        out.append(row.replace('#', 'o') if i < 4 else row)
    return out


def shirt(frame, name):
    """The white shirt is missile 3, 4 clocks wide: the 'w' cells of a frame. The suit layer leaves them open,
    so the missile shows through; every other cell of the window on those rows must be suit.
    Returns (first row, rows, x offset of the window) - rows 0 = no shirt."""
    rows = [i for i, r in enumerate(frame) if 'w' in r]
    if not rows:
        return 0, 0, 0
    assert rows == list(range(rows[0], rows[-1] + 1)), (name, 'shirt rows must be contiguous')
    for s in range(5):
        if all(all(s <= c < s + 4 for c, ch in enumerate(frame[r]) if ch == 'w') and
               all(frame[r][c] in '#w' for c in range(s, s + 4)) for r in rows):
            return rows[0], len(rows), s
    raise AssertionError((name, 'no 4-wide window fits the shirt'))


def hair(frame, name):
    """The hair is missile 0 (the suit's navy), 2 clocks wide over the top row of the head: the first row that has head
    cells, where they include a run of exactly two. Returns (rows, x offset, row); rows 0 = no hair (the tucked ball)."""
    if name.startswith('tuck'):
        return 0, 0, 0
    for r, row in enumerate(frame):
        if 'o' in row:
            for s in range(7):
                if row[s:s + 2] == 'oo' and (s == 0 or row[s - 1] != 'o') and (s + 2 >= 8 or row[s + 2] != 'o'):
                    return 1, s, r
            return 0, 0, 0
    return 0, 0, 0


def down(frame):
    """The run's low point: the whole body one scanline lower, a row taken out of the legs (the feet stay on the floor)."""
    return ['........'] + frame[:11] + frame[12:]


_C = lambda f: colorize(f)
RIGHT = [_C(STAND), _C(RUN_A), down(_C(RUN_A)), _C(RUN_B), _C(RUN_C), down(_C(RUN_C)), _C(RUN_D),
         _C(CLIMB_A), _C(mirror(CLIMB_A)),
         roll_frame(0), roll_frame(1), roll_frame(2), roll_frame(3), _C(FALL), LAND]

CLIMB_M = [   # climbing, hands together at the shoulders: the in-between of the two hand-over-hand frames
    "...##...",
    "..####..",
    "..####..",
    "...##...",
    ".######.",
    "#.#ww#.#",
    "#.#w##.#",
    "..#w##..",
    "...##...",
    "..####..",
    "..#..#..",
    "..#..#..",
    "..#..#..",
    "..#..#..",
    ".##..##.",
    ".##..##.",
]

SKID = [      # turning round on the run: leaning back, arm flung out, feet braced out in front
    "..##....",
    ".####...",
    ".####...",
    "..##....",
    ".######.",
    "#.#ww##.",
    "..#w##.#",
    "..#w##..",
    "...##...",
    "..####..",
    "..#..##.",
    ".#....##",
    ".#.....#",
    "##.....#",
    "##....##",
    "##....##",
]

HIT_A = [     # struck: thrown back, arms up
    "#..##..#",
    "#.####.#",
    "#.####.#",
    ".#.##.#.",
    "..#ww#..",
    "..#w##..",
    "...##...",
    "...##...",
    "..####..",
    "..##.#..",
    "..#...#.",
    "...#..#.",
    "...#...#",
    "..#....#",
    "..#....#",
    ".##....#",
]

HIT_B = [     # ... and flailing the other way
    "...##...",
    "..####..",
    "..####..",
    "#..##..#",
    ".#ww##.#",
    ".#w###.#",
    "..####..",
    "...##...",
    "...##...",
    "..####..",
    ".#....#.",
    "#......#",
    "#......#",
    ".#....#.",
    ".#....#.",
    ".##..##.",
]

EXTRA_NAMES = ['cmid', 'skid', 'breath', 'hit0', 'hit1']
EXTRA = [_C(CLIMB_M), _C(SKID), down(_C(STAND)), _C(HIT_A), _C(HIT_B)]
# ids 32 + 2k (right) and 33 + 2k (left): climb-mid, skid, breathing idle, hit A, hit B


# 3x5 digit font for the timer, drawn in colour 3 (white) so the screen
# code is glyph | $80. Glyph ids: 6-15 = '0'-'9', 16 = ':'.
FONT = {
    '0': ["111", "101", "101", "101", "111"],
    '1': ["010", "110", "010", "010", "111"],
    '2': ["111", "001", "111", "100", "111"],
    '3': ["111", "001", "111", "001", "111"],
    '4': ["101", "101", "111", "001", "001"],
    '5': ["111", "100", "111", "001", "111"],
    '6': ["111", "100", "111", "101", "111"],
    '7': ["111", "001", "001", "010", "010"],
    '8': ["111", "101", "111", "101", "111"],
    '9': ["111", "101", "111", "001", "111"],
    ':': ["000", "010", "000", "010", "000"],
}


def font_lines():
    out = ['; GENERATED by tools/genshapes.py - do not edit by hand',
           '; glyph ids 6-15 = digits 0-9, 16 = colon (4 px wide, 2 bits per pixel)']
    for ch in "0123456789:":
        rows = [0] * 8
        for i, bits in enumerate(FONT[ch]):
            v = 0
            for b in bits:
                v = (v << 2) | (3 if b == '1' else 0)
            rows[i + 1] = v << 2            # 3 pixels + 1 blank pixel
        out.append('    .byte ' + ','.join(f'${v:02X}' for v in rows) + f'   ; {ch}')
    return out
NAMES = ['stand', 'run0', 'run1', 'run2', 'run3', 'run4', 'run5', 'climb0', 'climb1',
         'roll0', 'roll1', 'roll2', 'roll3', 'fall', 'land']


def check(frame, name):
    assert len(frame) == 16, (name, len(frame))
    for row in frame:
        assert len(row) == 8 and set(row) <= set('.#ow'), (name, row)


def emit(label, frame, name, out):
    """32 bytes per frame: 16 for player 0 ('#' = suit), then 16 for player 2
    ('o' = accent). The two layers never overlap."""
    check(frame, name)
    out.append(f'{label}:   ; {name}: suit layer (player 0), then accent layer (player 2)')
    for row in frame:
        out.append('    .byte %' + row.replace('#', '1').replace('.', '0').replace('o', '0').replace('w', '0') + f'   ; {row}')
    for row in frame:
        out.append('    .byte %' + row.replace('o', '1').replace('.', '0').replace('#', '0').replace('w', '0') + f'   ; {row}')


def main(path):
    out = ['; GENERATED by tools/genshapes.py - do not edit by hand', '',
           '.import __FRMR_LOAD__, __FRMR_SIZE__, __FRML_LOAD__, __FRML_SIZE__',
           '.segment "FRRH"', '    .word $9800, __FRMR_LOAD__ + __FRMR_SIZE__ - 1',
           '.segment "FRLH"', '    .word $8500, __FRML_LOAD__ + __FRML_SIZE__ - 1']
    out.append('.segment "FRMR"')
    for i, fr in enumerate(RIGHT):
        emit(f'f{i}', fr, NAMES[i] + ' (right)', out)
    n = len(RIGHT)
    emit(f'f{n}', CROUCH, 'crouch (right)', out)
    out.append('.segment "FRML"')
    for i, fr in enumerate(RIGHT):
        emit(f'g{i}', mirror(fr), NAMES[i] + ' (left)', out)
    emit(f'g{n}', mirror(CROUCH), 'crouch (left)', out)
    out.append('.segment "RODATA"')
    out.append('.segment "FRMR"')
    for k, fr in enumerate(EXTRA):
        emit(f'e{k}', fr, EXTRA_NAMES[k] + ' (right)', out)
    out.append('.segment "FRML"')
    for k, fr in enumerate(EXTRA):
        emit(f'h{k}', mirror(fr), EXTRA_NAMES[k] + ' (left)', out)
    out.append('.segment "RODATA"')
    names = ','.join([f'f{i}' for i in range(n)] + [f'g{i}' for i in range(n)] + [f'f{n}', f'g{n}']
                     + [f'{c}{k}' for k in range(len(EXTRA)) for c in 'eh'])
    out.append(f'fr_lo: .lobytes {names}')
    out.append(f'fr_hi: .hibytes {names}')
    sh = [shirt(fr, NAMES[i]) for i, fr in enumerate(RIGHT)] + \
         [shirt(mirror(fr), NAMES[i] + ' (left)') for i, fr in enumerate(RIGHT)] + \
         [shirt(CROUCH, 'crouch'), shirt(mirror(CROUCH), 'crouch (left)')] + \
         [shirt(f if c == 'e' else mirror(f), EXTRA_NAMES[k]) for k, f in enumerate(EXTRA) for c in 'eh']
    out.append('; the white shirt (missile 3): first row, number of rows (0 = none), x offset of its 2-clock window, row of the frame')
    out.append('fr_sr: .byte ' + ','.join(str(s[0]) for s in sh))
    out.append('fr_sn: .byte ' + ','.join(str(s[1]) for s in sh))
    out.append('fr_sx: .byte ' + ','.join(str(s[2]) for s in sh))
    hh = [hair(fr, NAMES[i]) for i, fr in enumerate(RIGHT)] + \
         [hair(mirror(fr), NAMES[i] + ' (left)') for i, fr in enumerate(RIGHT)] + [hair(CROUCH, 'crouch'), hair(mirror(CROUCH), 'crouch')] + \
         [hair(f if c == 'e' else mirror(f), EXTRA_NAMES[k]) for k, f in enumerate(EXTRA) for c in 'eh']
    out.append('; the hair (missile 0): number of rows (0 = none), x offset of its 2-clock window, row of the frame')
    out.append('fr_hn: .byte ' + ','.join(str(h[0]) for h in hh))
    out.append('fr_hx: .byte ' + ','.join(str(h[1]) for h in hh))
    out.append('fr_hr: .byte ' + ','.join(str(h[2]) for h in hh))
    out.append('')
    with open(path, 'w') as f:
        f.write('\n'.join(out))
    font_path = path.rsplit('/', 1)[0] + '/font.inc' if '/' in path else 'font.inc'
    with open(font_path, 'w') as f:
        f.write('\n'.join(font_lines()) + '\n')
    print(f'wrote {path}: {2 * n} frames, and {font_path}')
    # contact sheet
    for lo in range(0, n, 6):
        grp = list(range(lo, min(lo + 6, n)))
        print('  '.join(f'{NAMES[i]:<8}' for i in grp))
        for r in range(16):
            print('  '.join(RIGHT[i][r].replace('.', ' ').replace('#', '█').replace('o', '░').replace('w', '▒') + '    ' for i in grp))
        print()


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'src/shapes.inc')
