#!/usr/bin/env python3
"""PCB-trace decoration for the room backgrounds (original generated art).

Black traces - horizontal and vertical runs, 45-degree runs, solid pads and
ring vias - are drawn at pixel level (1 pixel = 1 colour clock wide x 1
scanline tall) onto the empty background of every room, then sliced into
4x8 charset glyphs. Identical slices share a glyph, so the whole game needs
only a few dozen new glyphs.

Rules (checked again by tools/simtest.py):
  * traces only replace empty background cells (map id 0); ladders, shafts,
    rails, walls, chips and floors are never touched;
  * each storey (the wall panel between a floor and the ceiling or floor
    above it) leaves its bottom quarter clear, measured in scanlines, and
    the traces run up to the ceiling and stop there;
  * different traces never touch (one pixel of clearance);
  * pixels are value 3, i.e. COLOR2 (black), with the character-code
    colour bit clear.

The geometry is a lattice. A node sits at colour clock 4c+1, scanlines 8r+3
and 8r+4 of tile (c, r). A horizontal trace is 1 scanline thick, a vertical
one is 1 clock wide, and a diagonal step is 2 scanlines per clock, which
comes out close to 45 degrees on screen because a clock is wider than a line
is tall. Every edge joins two neighbouring nodes, so edges always meet.
"""
import random

W, H = 40, 24
FIRST_GLYPH = 34            # glyphs 0-33 are the fixed tiles (floor, ladder, digits, puzzle, padlock, terminal ...)
MAX_GLYPHS = 89             # glyphs 34-122; 123 is the pulsing floor tile (124-127: materializing chip, life icon)

# 8 directions, clockwise from east: E SE S SW W NW N NE
DIRS = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]
START_DIRS = [0, 0, 0, 4, 4, 4, 1, 3, 5, 7, 2, 6]       # favour horizontal runs

DIAGONALS = True            # 45-degree runs allowed (set per call of decorate)
LAST = {}                   # filled by decorate(), used by tools/pcbpreview.py


def storeys(floors, ceiling_row):
    """The wall panels, top to bottom, with the node rows each may use."""
    out = []
    first = ceiling_row + 1
    for floor in floors:
        top_line, floor_line = first * 8, floor * 8
        clear = (floor_line - top_line) // 4            # bottom quarter, in scanlines
        limit = floor_line - clear
        rows = [r for r in range(first, floor) if 8 * r + 3 < limit]
        pad_rows = [r for r in rows if 8 * r + 4 < limit]
        out.append(dict(first_row=first, floor_row=floor, rows=rows, pad_rows=pad_rows,
                        top_line=top_line, limit=limit))
        first = floor + 1
    return out


def node_px(c, r):
    return {(4 * c + 1, 8 * r + 3)}


def pad_px(c, r):                       # a small 3x3 pad centred on the node
    return {(x, y) for x in range(4 * c, 4 * c + 3) for y in range(8 * r + 2, 8 * r + 5)}


def via_px(c, r):                       # a ring: the pad with a hole
    return pad_px(c, r) - node_px(c, r)


def edge_px(c0, r0, c1, r1):
    x0, y0 = 4 * c0 + 1, 8 * r0 + 3
    x1, y1 = 4 * c1 + 1, 8 * r1 + 3
    px = set()
    if r0 == r1:
        for x in range(min(x0, x1), max(x0, x1) + 1):
            px.add((x, y0))
    elif c0 == c1:
        for y in range(min(y0, y1), max(y0, y1) + 1):
            px.add((x0, y))
    else:
        dc, dr = c1 - c0, r1 - r0
        assert abs(dc) == 1 and abs(dr) == 1
        for k in range(5):
            x, y = x0 + k * dc, y0 + 2 * k * dr
            px.add((x, y))
            if k < 4:
                px.add((x, y + dr))
    return px | node_px(c0, r0) | node_px(c1, r1)


class Canvas:
    def __init__(self, grid):
        self.grid = grid
        self.owner = {}
        self.nets = {}
        self.next_net = 0

    def new_net(self):
        n = self.next_net
        self.next_net += 1
        self.nets[n] = set()
        return n

    def blocked(self, c, r):
        return not (0 <= c < W and 0 <= r < H) or self.grid[r][c] != 0

    def fits(self, px, net):
        for x, y in px:
            if self.blocked(x // 4, y // 8):
                return False
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    o = self.owner.get((x + dx, y + dy))
                    if o is not None and o != net:
                        return False
        return True

    def add(self, px, net):
        for p in px:
            self.owner[p] = net
        self.nets[net] |= px

    def drop(self, net):
        for p in self.nets.pop(net, ()):
            if self.owner.get(p) == net:
                del self.owner[p]


def walk(rng, cv, st, net, c, r, d, length, straight=False):
    """Extend a net from node (c, r) heading d; returns the visited nodes."""
    rows = set(st['rows'])
    path = [(c, r)]
    seen = {(c, r)}
    for _ in range(length):
        if straight:
            cands = [d]
        else:
            diag = DIAGONALS and (DIAGONALS is True or rng.random() < DIAGONALS)
            turns = [1, -1, 1, -1, 2, -2] if diag else [2, -2]        # mostly 45-degree bends
            rng.shuffle(turns)
            seq = [d] if rng.random() < 0.6 else []
            seq += [(d + t) % 8 for t in turns] + [d]
            cands = list(dict.fromkeys(seq))
            if not diag:
                cands = [x for x in cands if x % 2 == 0]
        for nd in cands:
            dc, dr = DIRS[nd]
            nc, nr = c + dc, r + dr
            if not (0 <= nc < W and nr in rows) or (nc, nr) in seen:
                continue
            px = edge_px(c, r, nc, nr)
            if cv.fits(px, net):
                cv.add(px, net)
                path.append((nc, nr))
                seen.add((nc, nr))
                c, r, d = nc, nr, nd
                break
        else:
            break
    return path


def end_pad(rng, cv, st, net, node, chance):
    c, r = node
    if r in st['pad_rows'] and rng.random() < chance:
        px = pad_px(c, r)
        if cv.fits(px, net):
            cv.add(px, net)


def make_net(rng, cv, st, d=None, start=None, length=None, pads=0.75):
    rows = st['rows']
    net = cv.new_net()
    for _ in range(1 if start else 30):
        c, r = start if start else (rng.randrange(W), rng.choice(rows))
        px0 = pad_px(c, r) if (r in st['pad_rows'] and rng.random() < pads) else node_px(c, r)
        if cv.fits(px0, net):
            break
    else:
        cv.drop(net)
        return False
    cv.add(px0, net)
    straight = d is not None
    if d is None:
        d = rng.choice(START_DIRS if DIAGONALS is True else [0, 0, 0, 4, 4, 4, 2, 6])
    path = walk(rng, cv, st, net, c, r, d, length or rng.randint(3, 13), straight)
    if len(path) < 2:
        cv.drop(net)
        return False
    end_pad(rng, cv, st, net, path[-1], pads + 0.05)
    if not straight and len(path) >= 5 and rng.random() < 0.4:      # a T-junction branch
        bc, br = path[rng.randrange(1, len(path) - 1)]
        branch = walk(rng, cv, st, net, bc, br, rng.randrange(8), rng.randint(2, 6))
        if len(branch) >= 2:
            end_pad(rng, cv, st, net, branch[-1], 0.8)
    return True


def make_bus(rng, cv, st):
    """2-3 parallel straight traces that start and end together."""
    rows = st['rows']
    n = min(rng.randint(2, 3), len(rows))
    r0 = rng.randrange(len(rows) - n + 1)
    length = rng.randint(4, 9)
    d = rng.choice([0, 4])
    c0 = rng.randrange(length, W) if d == 4 else rng.randrange(0, W - length)
    made = 0
    for k in range(n):
        made += make_net(rng, cv, st, d=d, start=(c0, rows[r0 + k]), length=length, pads=1.0)
    return made


def make_via(rng, cv, st):
    r = rng.choice(st['pad_rows'])
    c = rng.randrange(W)
    net = cv.new_net()
    px = via_px(c, r)
    if cv.fits(px, net):
        cv.add(px, net)
        return True
    cv.drop(net)
    return False


def decorate_room(rng, grid, sts, scale):
    cv = Canvas(grid)
    for st in sts:
        if not st['rows']:
            continue
        for _ in range(max(1, round(rng.randint(1, 2) * scale))):
            make_bus(rng, cv, st)
        singles = max(2, round(rng.randint(7, 11) * scale))
        for _ in range(singles * 3):
            if singles <= 0:
                break
            singles -= 1 if make_net(rng, cv, st) else 0
        vias = round(rng.randint(2, 5) * scale)
        for _ in range(vias * 4):
            if vias <= 0:
                break
            vias -= 1 if make_via(rng, cv, st) else 0
    return cv


def slice_into_glyphs(cv, glyph_ids, glyph_list):
    cells = {}
    for x, y in cv.owner:
        cells.setdefault((y // 8, x // 4), set()).add((x % 4, y % 8))
    for (r, c) in sorted(cells):
        assert cv.grid[r][c] == 0, ('trace over a used cell', c, r)
        pts = cells[(r, c)]
        rows8 = []
        for line in range(8):
            b = 0
            for k in range(4):
                if (k, line) in pts:
                    b |= 3 << (2 * (3 - k))
            rows8.append(b)
        key = tuple(rows8)
        if key not in glyph_ids:
            glyph_ids[key] = FIRST_GLYPH + len(glyph_list)
            glyph_list.append(key)
        cv.grid[r][c] = glyph_ids[key]


def decorate(grids, floors, ceiling_row=1, seed=26, max_glyphs=MAX_GLYPHS, diagonals=True):
    """Add traces to every grid in place; returns the list of new glyphs
    (8 bytes each, glyph id = FIRST_GLYPH + index). The density is eased
    off until the distinct glyphs fit the budget."""
    global DIAGONALS
    DIAGONALS = diagonals
    sts = storeys(floors, ceiling_row)
    scale = 1.0
    while True:
        work = [[row[:] for row in g] for g in grids]
        glyph_ids, glyph_list, canvases = {}, [], []
        for i, g in enumerate(work):
            cv = decorate_room(random.Random(seed * 1000 + i), g, sts, scale)
            canvases.append(cv)
            slice_into_glyphs(cv, glyph_ids, glyph_list)
        if len(glyph_list) <= max_glyphs:
            break
        scale *= 0.96
        assert scale > 0.15, 'cannot fit the traces into the glyph budget'
    for g, w in zip(grids, work):
        for r in range(H):
            g[r][:] = w[r]
    LAST.update(canvases=canvases, storeys=sts, scale=scale)
    return glyph_list


def write_inc(path, glyphs, level=0):
    sfx = '' if level == 0 else '2'
    lines = ['; GENERATED by tools/genpcb.py - do not edit by hand',
             f'PCB{sfx}_FIRST  = {FIRST_GLYPH}        ; first PCB trace glyph id',
             f'PCB{sfx}_GLYPHS = {len(glyphs)}']
    for i, g in enumerate(glyphs):
        lines.append('    .byte ' + ','.join(f'${b:02X}' for b in g) + f'   ; glyph {FIRST_GLYPH + i}')
    with open(path, 'w') as f:
        f.write('\n'.join(lines) + '\n')
