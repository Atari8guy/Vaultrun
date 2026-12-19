#!/usr/bin/env python3
"""Text preview of the PCB traces for one room: python3 tools/pcbpreview.py [room]

One character covers 2 colour clocks x 2 scanlines; '#' is a trace, other
characters are the room's own tiles for orientation. Only the wall panels
(floor to ceiling) are shown."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import genpcb
import genrooms


def main():
    which = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    grids = [genrooms.build(s) for s in genrooms.ROOMS]
    base = [[row[:] for row in g] for g in grids]
    glyphs = genpcb.decorate(grids, genrooms.STOPS)
    owner = genpcb.LAST['canvases'][which].owner
    print(f'room {which}: {len(glyphs)} glyphs in total, density scale {genpcb.LAST["scale"]:.2f}, '
          f'{len(owner)} trace pixels')
    for st in genpcb.LAST['storeys']:
        for y in range(st['first_row'] * 8, st['floor_row'] * 8, 2):
            line = []
            for x in range(0, 160, 2):
                if any((x + dx, y + dy) in owner for dx in (0, 1) for dy in (0, 1)):
                    line.append('#')
                else:
                    t = base[which][y // 8][x // 4]
                    line.append(' ' if t == 0 else genrooms.GLYPH.get(t, '?'))
            print(''.join(line))
        print('-' * 80)


if __name__ == '__main__':
    main()
