#!/usr/bin/env python3
"""Generate src/rooms.inc: the original 40x24 tile rooms plus per-room tables.

Rooms 0-3 are level 0 (room 3 is the vault door). Rooms 4-12 are level 1: a 3x3 grid
(room = 4 + 3*row + col) reached through the door; its rooms connect left/right through the
screen edges and up/down through ladders (see GRID_LINK).

Tiles: 0 empty, 1 floor, 2 ladder, 3 wall, 4 (reserved: lift), 5 chip.
Row 0 is the HUD row (chip icons), row 1 is a solid ceiling.
"""
import os
import sys

import genpcb  # PCB-trace decoration, tools/genpcb.py
import genspy  # the spy of room 12 and her speech bubble, tools/genspy.py

W, H = 40, 24
RESERVED = 0xFD                    # keeps traces off a cell for now; becomes empty (0) after decorating
E, F, L, WL, RAIL_L, CH, RAIL_R = 0, 1, 2, 3, 4, 5, 17
SW_OFF, SW_ON, GATE = 19, 20, 21   # puzzle tiles: terminal monitor top-left (off / on) and gate
SW_OFF_R, SW_ON_R, DESK_L, DESK_R = 29, 30, 31, 32   # monitor top-right (off / on), the desk below (left, right)
PLATE = 33                         # pressure plate (a floor-row tile)
LOCK_T, LOCK_B = 25, 26            # padlock on the last room's exit (closed)
SHAFT = 18                        # shaft backdrop: glyph 18 in COLOR2 (black); COLOR3 is the circuit traces' (bit 7 set) so the beams can turn only those green
GLYPH = {PLATE: '_', E: '.', F: '=', L: 'H', WL: '#', RAIL_L: '[', CH: '*', RAIL_R: ']', SHAFT: ':',
         SW_OFF: 's', SW_ON: 'S', SW_OFF_R: 's', SW_ON_R: 'S', DESK_L: 'd', DESK_R: 'd', GATE: '|', LOCK_T: 'o', LOCK_B: 'O'}
FLOORS = [23, 17, 11, 6]
STOPS = [6, 11, 17, 23]          # floor rows top to bottom; stop index 0 is the top floor
FLOOR_Y = [r * 8 for r in STOPS]  # platform top (scanline) when level with each floor
LIFT_W = 4                        # shaft width in tiles (platform is 16 clocks wide)

ROOMS = [
    dict(  # room 0: first vault
        ladders=[(30, 17, 22), (10, 11, 16), (20, 6, 10)],
        walls=[],
        chips=[(20, 22), (5, 16), (33, 10), (6, 5), (14, 5)],
        robot=dict(floor=23, lo=60, hi=124),
        plate=dict(col=10, row=23, chip=(26, 10)),   # trap: a plate on the bottom floor drops a chip on floor 11
        lift=dict(col=24, top=2, bot=3),     # floor 23 <-> floor 17
    ),
    dict(  # room 1: low walls to jump
        ladders=[(6, 17, 22), (34, 11, 16), (14, 6, 10)],
        walls=[(20, 22, 22), (25, 16, 16)],
        chips=[(30, 22), (10, 16), (26, 10), (4, 5), (30, 5)],
        switch=(37, 9),                      # puzzle: the terminal (2x2 tiles, top-left corner): touching it opens the gates
        gate=[(22, 2, 5), (34, 2, 5)],       # col, first row, last row (floor 6 to the ceiling): one each side of the chip
        robot=dict(floor=11, lo=40, hi=100),
        lift=dict(col=28, top=1, bot=2),     # floor 17 <-> floor 11
    ),
    dict(  # room 2: the long climb
        ladders=[(30, 17, 22), (8, 11, 16)],
        walls=[(14, 22, 22)],
        chips=[(35, 22), (20, 16), (5, 10), (20, 5), (36, 5)],
        robot=dict(floor=17, lo=24, hi=104),
        plate=dict(col=28, row=11, chip=(24, 22)),   # trap: a plate on floor 11 drops a chip on the bottom floor
        switch=(34, 15),                     # terminal on floor 17 opens the two gates round the chip on the top floor
        gate=[(19, 2, 5), (23, 2, 5)],
        lift=dict(col=14, top=0, bot=2),     # floor 17 <-> floor 11 <-> floor 6 (floor 11 <-> 6 by lift only)
    ),
    dict(  # room 3: the vault door - its only exit is the lock on the bottom floor, right edge
        ladders=[(34, 17, 22), (26, 6, 10)],
        walls=[(16, 22, 22), (30, 16, 16)],
        chips=[],                            # the 15 chips of rooms 0-2 are what opens the lock
        lock=(39, 21),                       # padlock tiles: col 39, rows 21 and 22
        robot=dict(floor=17, lo=30, hi=110),
        lift=dict(col=14, top=1, bot=2),     # floor 11 <-> floor 17
    ),

    # ---- level 1: the 3x3 grid beyond the lock (rooms 4-12) --------------------
    dict(  # (0,0) room 4
        ladders=[(8, 17, 22), (34, 6, 10)],
        walls=[(14, 22, 22), (26, 16, 16)],
        chips=[(18, 22), (10, 16), (24, 5)],
        robot=dict(floor=11, lo=88, hi=120),
        lift=dict(col=12, top=0, bot=2),
    ),
    dict(  # (0,1) room 5
        ladders=[(24, 17, 22), (30, 6, 10)],
        walls=[(18, 22, 22), (10, 22, 22)],
        chips=[(22, 22), (22, 10), (34, 5)],
        robot=dict(floor=17, lo=112, hi=128),
        lift=dict(col=16, top=1, bot=2),
    ),
    dict(  # (0,2) room 6
        ladders=[(30, 17, 22), (16, 11, 16)],
        walls=[(14, 22, 22), (26, 16, 16)],
        chips=[(18, 22), (22, 16), (28, 10)],
        robot=dict(floor=17, lo=48, hi=88),
        call=[(12, 4), (11, 21)],     # half-width call terminals on the top and bottom floors: touching one brings the lift there
        lift=dict(col=6, top=0, bot=3),
    ),
    dict(  # (1,0) room 7: where the vault door leads
        ladders=[(10, 17, 22), (34, 11, 16), (16, 6, 10)],
        walls=[(26, 22, 22)],
        chips=[(14, 22), (20, 16), (8, 5)],
        robot=dict(floor=11, lo=16, hi=92),
        lift=dict(col=26, top=1, bot=2),
    ),
    dict(  # (1,1) room 8
        ladders=[(24, 17, 22), (22, 6, 10)],
        walls=[(16, 22, 22), (20, 16, 16)],
        chips=[(12, 22), (26, 16), (18, 10)],
        robot=dict(floor=17, lo=8, hi=68),
        plate=dict(col=14, row=11, dart=True),       # trap: a plate on floor 11 shoots a dart across it (duck!)
        lift=dict(col=30, top=0, bot=2),
    ),
    dict(  # (1,2) room 9
        ladders=[(30, 17, 22), (14, 11, 16), (10, 6, 10)],
        walls=[(20, 22, 22), (18, 16, 16)],
        chips=[(14, 22), (26, 16), (26, 5)],
        robot=dict(floor=11, lo=112, hi=128),
        switch=(34, 15),                     # terminal on floor 17: the chip on the top floor is shut in by two gates
        gate=[(23, 2, 5), (30, 2, 5)],
        lift=dict(col=20, top=1, bot=2),
    ),
    dict(  # (2,0) room 10
        ladders=[(26, 11, 16), (14, 6, 10)],
        walls=[(16, 22, 22), (20, 16, 16)],
        chips=[(12, 22), (10, 16), (18, 5)],
        robot=dict(floor=17, lo=48, hi=60),
        call=[(26, 4), (26, 21)],     # half-width call terminals on the top and bottom floors: touching one brings the lift there
        lift=dict(col=30, top=0, bot=3),
    ),
    dict(  # (2,1) room 11
        ladders=[(24, 17, 22), (16, 6, 10)],
        walls=[(14, 22, 22), (20, 16, 16)],
        chips=[(18, 22), (12, 16), (22, 10)],
        robot=dict(floor=23, lo=104, hi=128),
        switch=(34, 15),                     # terminal on floor 17: the chip on floor 11 is shut in by two gates
        gate=[(19, 7, 10), (26, 7, 10)],
        lift=dict(col=28, top=1, bot=2),
    ),
    dict(  # (2,2) room 12: the spy waits at the bottom right instead of a robot
        ladders=[(12, 11, 16)],       # no ladder to the bottom floor: only the lift goes down
        walls=[(21, 22, 22), (26, 16, 16)],
        chips=[(24, 22), (28, 10), (30, 5)],
        robot=None, spy=True,
        call=[(12, 4), (10, 21)],     # half-width call terminals on the top and bottom floors: touching one brings the lift there
        lift=dict(col=16, top=0, bot=3),
    ),
    dict(  # room 13 (BOSS_ROOM): the arena above room 6, behind the boss door. THE CORE fills the right-hand wall
        ladders=[(34, 17, 22), (10, 11, 16), (26, 6, 10)],       # (cols 36-39) and fires darts along whichever floor the
        walls=[],                                                # hero is on; three terminals (floors 23, 11, 6) overload it
        chips=[],
        terms=[(8, 21), (16, 9), (14, 4)],                       # terminals (top-left tile): each is touched once
        core=dict(cols=(36, 39), rows=(2, 22), panels=[(37, 3), (37, 9), (37, 15)]),   # panels light as it overloads
        robot=dict(floor=17, lo=24, hi=80),                      # (hidden by the boss code: the arena has no patrol)
        lift=dict(col=28, top=1, bot=2),
    ),
]


# ---- level structure ---------------------------------------------------------
GRID_FIRST = 4                      # first room of the 3x3 grid (level 1)
GRID_ENTRY = GRID_FIRST + 3         # where the vault door leads: row 1, column 0
LOCK_ROOM = 3
BOSS_ROOM = 13                      # above room 6, behind the boss door (needs every chip and the code)
BOSS_LINK = 6
NONE, LOCKED, DOORED = 0xFF, 0xFE, 0xFD   # neighbour table codes: no exit / the vault door / the boss door
# column of the ladder pair that links grid row r to row r+1, per grid column
LINK_COLS = {(0, 0): 30, (0, 1): 12, (0, 2): 24, (1, 0): 22, (1, 1): 34, (1, 2): 8}
BOSS_COL = 20                       # the ladder from room 6's top floor through the ceiling, and room 13's hole
ROOMS[BOSS_LINK]['up'] = BOSS_COL
ROOMS[BOSS_ROOM]['down'] = BOSS_COL
for _r in range(3):
    for _c in range(3):
        _spec = ROOMS[GRID_FIRST + 3 * _r + _c]
        if _r < 2:
            _spec['down'] = LINK_COLS[(_r, _c)]
        if _r > 0:
            _spec['up'] = LINK_COLS[(_r - 1, _c)]


def level_of(i):
    return 0 if i < GRID_FIRST else 1


def neighbours(i):
    """(left, right, up, down) room numbers for room i."""
    if i < GRID_FIRST:                                # the chain 0-1-2-3
        return (i - 1 if i > 0 else NONE, i + 1 if i < LOCK_ROOM else LOCKED, NONE, NONE)
    if i == BOSS_ROOM:
        return NONE, NONE, NONE, BOSS_LINK
    r, c = divmod(i - GRID_FIRST, 3)
    left = i - 1 if c > 0 else (LOCK_ROOM if i == GRID_ENTRY else NONE)
    right = i + 1 if c < 2 else NONE
    up = i - 3 if r > 0 else (DOORED if i == BOSS_LINK else NONE)
    down = i + 3 if r < 2 else NONE
    return left, right, up, down


def build(spec):
    g = [[E] * W for _ in range(H)]
    for c in range(W):
        g[1][c] = WL
    for r in FLOORS:
        for c in range(W):
            g[r][c] = F
    for col, r0, r1 in spec['ladders']:
        for r in range(r0, r1 + 1):
            for dc in (0, 1):
                g[r][col + dc] = L
    for col, r0, r1 in spec['walls']:
        for r in range(r0, r1 + 1):
            g[r][col] = WL
    if 'core' in spec:                               # the boss machine: a solid block with three dark panels
        c0_, c1_ = spec['core']['cols']
        r0_, r1_ = spec['core']['rows']
        for r in range(r0_, r1_ + 1):
            for c in range(c0_, c1_ + 1):
                g[r][c] = WL
        for pc_, pr_ in spec['core']['panels']:
            g[pr_][pc_], g[pr_][pc_ + 1], g[pr_ + 1][pc_], g[pr_ + 1][pc_ + 1] = SW_OFF, SW_OFF_R, DESK_L, DESK_R
    for tc_, tr_ in spec.get('terms', []):           # stand-alone terminals (no gates): the boss arena's three
        for c in (tc_, tc_ + 1):
            assert g[tr_ + 2][c] == F, ('the terminal needs a floor under its desk', c, tr_)
            for r in (tr_, tr_ + 1):
                assert g[r][c] == E, ('the terminal needs open air', c, r)
        g[tr_][tc_], g[tr_][tc_ + 1], g[tr_ + 1][tc_], g[tr_ + 1][tc_ + 1] = SW_OFF, SW_OFF_R, DESK_L, DESK_R
    if 'call' in spec:                               # half a terminal (one tile wide): monitor over desk
        for cc_, cr_ in spec['call']:
            assert g[cr_ + 2][cc_] == F and g[cr_][cc_] == E and g[cr_ + 1][cc_] == E, ('the call terminal needs a floor and open air', (cc_, cr_))
            g[cr_][cc_], g[cr_ + 1][cc_] = SW_OFF, DESK_L
    for col, row in spec['chips']:
        assert g[row][col] == E, (col, row)
        g[row][col] = CH
    if 'plate' in spec:
        pl = spec['plate']
        assert g[pl['row']][pl['col']] == F, ('plate needs plain floor', pl)
        g[pl['row']][pl['col']] = PLATE
        if 'chip' in pl:
            cc_, cr_ = pl['chip']
            assert g[cr_][cc_] == E and cr_ + 1 in FLOORS, ('hidden chip needs open air on a floor', pl)
    if spec.get('spy'):
        ident = genspy.layout()[2]
        for k, name in enumerate(('spy0', 'spy1', 'spy2', 'spy3')):
            r, c = genspy.SPY_ROW + k // 2, genspy.SPY_COL + k % 2
            assert g[r][c] == E, ('spy needs open air', c, r)
            g[r][c] = ident[name]
        for r in range(genspy.BUBBLE_ROW, genspy.BUBBLE_ROW + genspy.BUBBLE_ROWS):
            for c in range(genspy.BUBBLE_COL, genspy.BUBBLE_COL + genspy.BUBBLE_W):
                assert g[r][c] == E, ('the speech bubble needs open air', c, r)
                g[r][c] = RESERVED
    if 'switch' in spec:
        sc, sr = spec['switch']
        for c in (sc, sc + 1):
            assert g[sr + 2][c] == F, ('the terminal needs a floor under its desk', c, sr)
            for r in (sr, sr + 1):
                assert g[r][c] == E, ('the terminal needs open air', c, r)
        g[sr][sc], g[sr][sc + 1], g[sr + 1][sc], g[sr + 1][sc + 1] = SW_OFF, SW_OFF_R, DESK_L, DESK_R
        gates = spec['gate'] if isinstance(spec['gate'], list) else [spec['gate']]
        for gc, gr0, gr1 in gates:
            for r in range(gr0, gr1 + 1):
                assert g[r][gc] == E, ('gate blocked', gc, r)
                g[r][gc] = GATE
    if 'lock' in spec:
        lc, lr = spec['lock']
        assert g[lr][lc] == E and g[lr + 1][lc] == E, 'lock tiles need open air'
        g[lr][lc], g[lr + 1][lc] = LOCK_T, LOCK_B
    for key in ('up', 'down'):
        col = spec.get(key)
        if col is None:
            continue
        # up: a ladder from the top floor to the ceiling (the floor row stays solid, so the
        # hero grabs it by pressing up); down: the last floor tile at the exit is a ladder top
        rows = range(1, 6) if key == 'up' else [23]
        for r in rows:
            for dc in (0, 1):
                assert g[r][col + dc] in (E, WL, F), (key, col + dc, r, g[r][col + dc])
                g[r][col + dc] = L
    lf = spec['lift']
    top_row, bot_row = STOPS[lf['top']], STOPS[lf['bot']]
    # the shaft interior may only contain empty space or floor tiles we are about to cut
    for r in range(top_row, bot_row):
        for c in range(lf['col'], lf['col'] + LIFT_W):
            assert g[r][c] in (E, F), ('shaft blocked', c, r, g[r][c])
    # floors above the bottom stop get a hole; the bottom floor stays whole so the
    # platform sits flush on its surface at the bottom stop
    for i in range(lf['top'], lf['bot']):
        for c in range(lf['col'], lf['col'] + LIFT_W):
            g[STOPS[i]][c] = E
    # the whole shaft interior (hole rows included) gets the dark backdrop
    for r in range(top_row, bot_row):
        for c in range(lf['col'], lf['col'] + LIFT_W):
            g[r][c] = SHAFT
    # guide rails on both sides of the shaft, skipping the floor rows
    for r in range(top_row, bot_row):
        for c, tile in ((lf['col'] - 1, RAIL_L), (lf['col'] + LIFT_W, RAIL_R)):
            assert g[r][c] in (E, F), ('rail blocked', c, r, g[r][c])
            if g[r][c] == E:
                g[r][c] = tile
    return g


SCAN_FLOORS = 3          # scanner lights on the top three floors only


def scan_runs(g):
    """Per floor (top to bottom): the longest unbroken run of floor tiles on that
    floor's row, as (lo, hi) colour clocks for the scanner bar's left edge.
    Ladders and lift shafts break a run; ties go to the leftmost run."""
    out = []
    for row in STOPS[:SCAN_FLOORS]:
        best_len, best_start, c = 0, 0, 0
        while c < W:
            if g[row][c] in (F, PLATE):
                s = c
                while c < W and g[row][c] in (F, PLATE):
                    c += 1
                if c - s > best_len:
                    best_len, best_start = c - s, s
            else:
                c += 1
        assert best_len >= 3, ('floor run too short for a 4-clock bar', row, best_len)
        out.append((best_start * 4, (best_start + best_len - 1) * 4))
    return out


def floors_connected(spec):
    """Union-find over the four floors: ladders and the lift join floors."""
    rows = {23: 0, 17: 1, 11: 2, 6: 3}
    parent = list(range(4))

    def find(x):
        while parent[x] != x:
            x = parent[x]
        return x
    for col, r0, r1 in spec['ladders']:
        parent[find(rows[r0])] = find(rows[r1 + 1])
    lf = spec['lift']
    for i in range(lf['top'], lf['bot']):
        parent[find(rows[STOPS[i]])] = find(rows[STOPS[i + 1]])
    return len({find(x) for x in range(4)}) == 1, find, rows


def check_rooms(grids):
    """Static sanity checks on the plain maps (before the PCB traces go on)."""
    for i, (spec, g) in enumerate(zip(ROOMS, grids)):
        ok, find, rows = floors_connected(spec)
        assert ok, ('floors of room %d are not all connected' % i)
        # edge columns stay free so the hero can arrive at either side on any floor
        for r in range(2, 23):
            if r in FLOORS:
                continue
            for c in (0, 1, 2, 37, 38, 39):
                if 'core' in spec and c >= 37:
                    continue
                if 'lock' in spec and c == 39 and r in (21, 22):
                    continue
                assert g[r][c] in (E, SW_OFF, SW_OFF_R, DESK_L, DESK_R), ('room %d: edge column blocked' % i, c, r, g[r][c])
        # robot range: solid floor underneath, nothing solid in its body rows
        rb = spec['robot'] or dict(floor=23, lo=genspy.SPY_X, hi=genspy.SPY_X)
        row = rb['floor']
        for c in range(rb['lo'] // 4, (rb['hi'] + 8) // 4 + 1):
            assert g[row][c] in (F, PLATE) and not (g[row][c] == PLATE and spec['robot']), ('room %d: robot walks over a hole/ladder/plate' % i, c)
            if spec['robot']:
                for rr in (row - 1, row - 2):
                    assert g[rr][c] in (E, L, CH, RAIL_L, RAIL_R, SHAFT), ('room %d: robot blocked' % i, c, rr)
        # chips stand on a floor the hero can reach (all floors are connected) and are not floating
        for col, crow in spec['chips']:
            assert crow + 1 in FLOORS, ('room %d: chip not on a floor' % i, col, crow)
        # exits line up with the room next door
        l, r_, u, d = neighbours(i)
        if u not in (NONE, LOCKED, DOORED):
            assert ROOMS[u].get('down') == spec.get('up') is not None, ('up/down mismatch', i)
        if d not in (NONE, LOCKED):
            assert ROOMS[d].get('up') == spec.get('down') is not None, ('down/up mismatch', i)
        assert (u != NONE) == ('up' in spec), ('room %d up exit' % i)
        assert (d != NONE) == ('down' in spec), ('room %d down exit' % i)
    # every room can be reached from room 0
    seen, todo = {0}, [0]
    while todo:
        i = todo.pop()
        for j in neighbours(i):
            if j not in (NONE, LOCKED, DOORED) and j not in seen:
                seen.add(j)
                todo.append(j)
    seen.add(BOSS_ROOM)                                 # through the boss door
    todo = [BOSS_ROOM]
    while todo:
        i = todo.pop()
        for j in neighbours(i):
            if j not in (NONE, LOCKED, DOORED) and j not in seen:
                seen.add(j)
                todo.append(j)
    seen.add(GRID_ENTRY)                                # through the vault door
    todo = [GRID_ENTRY]
    while todo:
        i = todo.pop()
        for j in neighbours(i):
            if j not in (NONE, LOCKED, DOORED) and j not in seen:
                seen.add(j)
                todo.append(j)
    assert seen == set(range(len(ROOMS))), ('unreachable rooms', set(range(len(ROOMS))) - seen)

LEVEL1_DIAGONALS = float(os.environ.get('VAULT_DIAG', 0.25))   # share of bends that may be 45 degrees on level 1


SEEDS = int(os.environ.get('VAULT_SEEDS', 24))      # trace layouts tried per level


def decorate_all(grids):
    """PCB traces per level (each level has its own charset, so its own glyph budget).
    Returns ([glyphs level 0, glyphs level 1], canvases per room)."""
    out, canvases = [], [None] * len(grids)
    for lvl, seed in ((0, 26), (1, 27)):
        idx = [i for i in range(len(grids)) if level_of(i) == lvl]
        budget = genpcb.MAX_GLYPHS if lvl == 0 else 123 - len(genspy.layout()[0]) - genpcb.FIRST_GLYPH
        diag = True if lvl == 0 else LEVEL1_DIAGONALS
        best = (-1, seed)                    # the glyph budget eases the density by steps: look for the seed
        for s in range(seed, seed + SEEDS):  # whose pictures need the fewest cuts
            trial = [[row[:] for row in grids[i]] for i in idx]
            try:
                genpcb.decorate(trial, STOPS, seed=s, max_glyphs=budget, diagonals=diag)
            except AssertionError:
                continue
            if genpcb.LAST['scale'] > best[0] + 1e-9:
                best = (genpcb.LAST['scale'], s)
        glyphs = genpcb.decorate([grids[i] for i in idx], STOPS, seed=best[1], max_glyphs=budget, diagonals=diag)
        for i, cv in zip(idx, genpcb.LAST['canvases']):
            canvases[i] = cv
        out.append((glyphs, genpcb.LAST['scale']))
    for g in grids:                                  # cells kept clear for the speech bubble
        for row in g:
            for c in range(W):
                if row[c] == RESERVED:
                    row[c] = 0
    for i, g in enumerate(grids):                    # the traces are drawn in COLOR3 (map code | $80): the beams recolour only that
        n_tr = len(out[level_of(i)][0])
        for row in g:
            for c in range(W):
                if genpcb.FIRST_GLYPH <= row[c] < genpcb.FIRST_GLYPH + n_tr:
                    row[c] |= 0x80
    return out, canvases


ROOMS_PER_BANK = int(os.environ.get('VAULT_RPB', 17))   # 17 x 960 bytes fit a 16K bank


def main(out):
    lines = ['; GENERATED by tools/genrooms.py - do not edit by hand', '']
    grids = [build(spec) for spec in ROOMS]
    check_rooms(grids)
    runs = [scan_runs(g) for g in grids]          # from the plain maps, before decoration
    (glyphs0, scale0), (glyphs1, scale1) = decorate_all(grids)[0]   # PCB traces on the empty background
    outdir = os.path.dirname(out) or '.'
    genpcb.write_inc(os.path.join(outdir, 'pcb.inc'), glyphs0)
    genpcb.write_inc(os.path.join(outdir, 'pcb2.inc'), glyphs1, level=1)
    genspy.main(os.path.join(outdir, 'spy.inc'))
    glyphs = glyphs0 + glyphs1
    total_chips = sum(len(spec['chips']) + ('chip' in spec.get('plate', {})) for i, spec in enumerate(ROOMS) if level_of(i) == 0)
    total_chips2 = sum(len(spec['chips']) + ('chip' in spec.get('plate', {})) for i, spec in enumerate(ROOMS) if level_of(i) == 1)
    total_door = total_chips2 - len(ROOMS[BOSS_ROOM]['chips'])    # the boss door wants every chip of the grid
    n = len(ROOMS)
    rpb = ROOMS_PER_BANK
    stubs = []
    nb = (n + rpb - 1) // rpb
    assert nb <= 2, 'rooms take 2 banks at most: each needs a pristine copy for new games'
    # live banks 0..nb-1, then pristine copies (never modified) in banks 2..2+nb-1
    for b, pristine in [(b, False) for b in range(nb)] + [(b + 2, True) for b in range(nb)]:
        first = (b - (2 if pristine else 0)) * rpb
        mine = list(range(first, min(n, first + rpb)))
        # XEX blocks for this bank: an INIT block that opens the bank, then the rooms
        # loaded straight into the $4000 window (see src/game.cfg)
        lines.append(f'.segment "BIN{b}"')
        lines.append(f'    .word $02E2, $02E3, bank{b}sel')
        lines.append(f'.segment "BHD{b}"')
        lines.append(f'    .word $4000, ${0x4000 + len(mine) * 960 - 1:04X}')
        lines.append(f'.segment "BANK{b}"')
        stubs.append(f'bank{b}sel: lda #${0xE3 | (b << 2):02X}\n    sta $D301\n    rts')
        for i in mine:
            g = grids[i]
            pre = 'p' if pristine else ''
            lines.append(f'{pre}room{i}:                      ; bank {b}{" (pristine copy)" if pristine else ""}, window ${0x4000 + (i % rpb) * 960:04X}')
            for r in range(H):
                assert len(g[r]) == W
                vals = ','.join(str(v) for v in g[r])
                art = ''.join(GLYPH.get(v, '+') for v in g[r])
                lines.append(f'    .byte {vals}   ; {r:2d} {art}')
            lines.append('')
    lines.append(f'NUM_ROOMS   = {n}')
    lines.append(f'TOTAL_CHIPS = {total_chips}            ; chips in rooms 0-3: they open the vault door')
    lines.append(f'TOTAL_CHIPS2 = {total_chips2}           ; chips in the grid rooms: the end of level 1')
    lines.append(f'TOTAL_CHIPS_DOOR = {total_door}           ; ... the grid rooms alone: what the boss door wants')
    lines.append(f'BOSS_ROOM = {BOSS_ROOM}')
    lines.append(f'GRID_ENTRY = {GRID_ENTRY}')
    lines.append('')
    lines.append('.segment "RODATA"')
    lines += stubs                                 # INIT routines, run by the loader
    lines.append(f'ROOMS_PER_BANK = {rpb}')
    # XE bank values: $E3 | (bank << 2); room i sits in bank i // rpb at window slot i % rpb
    lines.append('bankport: .byte ' + ','.join(f'${0xE3 | ((i // rpb) << 2):02X}' for i in range(n)))
    lines.append('pbankport: .byte ' + ','.join(f'${0xE3 | (((i // rpb) + 2) << 2):02X}' for i in range(n)))
    wins = [0x4000 + (i % rpb) * 960 for i in range(n)]
    lines.append('rm_wlo: .byte ' + ','.join(f'${w & 255:02X}' for w in wins))
    lines.append('rm_whi: .byte ' + ','.join(f'${w >> 8:02X}' for w in wins))
    lines.append('rm_cs: .byte ' + ','.join('>charset' if level_of(i) == 0 else '>charset_b' for i in range(n)))
    nb_ = [neighbours(i) for i in range(n)]
    for k, nm in enumerate(('rm_nl', 'rm_nr', 'rm_nu', 'rm_nd')):
        lines.append(nm + ': .byte ' + ','.join(f'${nb[k]:02X}' for nb in nb_))
    lines.append('rm_hx: .byte ' + ','.join('8' for _ in ROOMS))
    lines.append('rm_hy: .byte ' + ','.join(str(23 * 8 - 16) for _ in ROOMS))
    # a room with the spy has no robot: its "robot" slot holds her fixed position
    rbs = [s['robot'] or dict(lo=genspy.SPY_X, hi=genspy.SPY_X, floor=genspy.SPY_Y // 8 + 2) for s in ROOMS]
    lines.append('rm_rlo: .byte ' + ','.join(str(r['lo']) for r in rbs))
    lines.append('rm_rhi: .byte ' + ','.join(str(r['hi']) for r in rbs))
    lines.append('rm_ry: .byte ' + ','.join(str(r['floor'] * 8 - 16) for r in rbs))
    lines.append('rm_spy: .byte ' + ','.join('1' if s.get('spy') else '0' for s in ROOMS))
    lines.append('rm_call: .byte ' + ','.join('1' if 'call' in s else '0' for s in ROOMS))
    pls = [s.get('plate') for s in ROOMS]
    lines.append('rm_plate: .byte ' + ','.join('0' if p is None else ('2' if p.get('dart') else '1') for p in pls))
    lines.append('rm_pcol: .byte ' + ','.join(str(p['chip'][0]) if p and 'chip' in p else '0' for p in pls))
    lines.append('rm_prow: .byte ' + ','.join(str(p['chip'][1]) if p and 'chip' in p else '0' for p in pls))
    # terminals: 0 opens at once, 1 memory keypad, 2 circuit patch; a solved one shows a digit of the boss code
    TERM = {2: (1, 0), 9: (1, 1), 11: (2, 2), BOSS_ROOM: (3, 0)}   # room: (game: 3 = the boss's overload terminals; digit slot)
    lines.append('rm_term: .byte ' + ','.join(str(TERM[i][0] | TERM[i][1] << 2) if i in TERM else '0' for i in range(n)))
    lines.append('floor_y: .byte ' + ','.join(str(y) for y in FLOOR_Y))
    lines.append('rm_lon: .byte ' + ','.join('1' for _ in ROOMS))
    lines.append('rm_lx: .byte ' + ','.join(str(s['lift']['col'] * 4) for s in ROOMS))
    lines.append('rm_lhi: .byte ' + ','.join(str(s['lift']['top']) for s in ROOMS))
    lines.append('rm_llo: .byte ' + ','.join(str(s['lift']['bot']) for s in ROOMS))
    # scanner limits, index = room * SCAN_FLOORS + floor (floor 0 = top)
    lines.append('sc_lo: .byte ' + ','.join(str(lo) for r in runs for lo, hi in r))
    lines.append('sc_hi: .byte ' + ','.join(str(hi) for r in runs for lo, hi in r))
    with open(out, 'w') as f:
        f.write('\n'.join(lines) + '\n')
    # the boss code's data: where the arena's terminals and the Core's panels are (top-left tile, ROOMBUF address)
    boss = ROOMS[BOSS_ROOM]
    bl = ['; GENERATED by tools/genrooms.py - do not edit by hand', '.segment "BOSS"']
    for name, lst in (('bt', boss['terms']), ('bp', boss['core']['panels'])):
        adr = [f'ROOMBUF + {r * 40 + c}' for c, r in lst]
        bl.append(f'{name}_lo: .byte ' + ','.join(f'<({a})' for a in adr))
        bl.append(f'{name}_hi: .byte ' + ','.join(f'>({a})' for a in adr))
    with open(os.path.join(outdir, 'bossdata.inc'), 'w') as f:
        f.write('\n'.join(bl) + '\n')
    print(f'wrote {out}: {n} rooms, {total_chips}+{total_chips2} chips, PCB glyphs '
          f'{len(glyphs0)} (level 0, density {scale0:.2f}) and {len(glyphs1)} (level 1, density {scale1:.2f})')
    for i, r in enumerate(runs):
        print(f'  room {i} scanner runs, floors top to bottom (lo..hi clocks):',
              '  '.join(f'{lo}..{hi}' for lo, hi in r))


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'src/rooms.inc')
