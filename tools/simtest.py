import os
#!/usr/bin/env python3
"""Headless test of vaultrun.xex on a py65 6502 with 130XE bank emulation.

Emulated: 64K main RAM, four 16K extended banks behind the $4000 window
(PORTB bit4 = 0), the 60 Hz frame clock at RTCLOK+2, STICK0/STRIG0 as
scripted per frame. Everything else (ANTIC, GTIA, OS ROM) is just RAM.
"""
import re
import sys
from py65.devices.mpu6502 import MPU

XEX, LBL = sys.argv[1], sys.argv[2]
CYCLES_PER_FRAME = 29830        # NTSC: 114 cycles x 262 lines

UP, DOWN, LEFT, RIGHT = 1, 2, 4, 8


class Mem:
    def __init__(self):
        self.ram = bytearray(65536)
        self.ext = [bytearray(0x4000) for _ in range(4)]
        self.portb = 0xFF
        self.log = None         # when a list: records writes to COLPM0-2 and WSYNC
        self.cyc = None         # when a list: the CPU cycle count of each logged write

    def _win(self, a):
        return 0x4000 <= a < 0x8000 and not (self.portb & 0x10)

    def __getitem__(self, a):
        if self._win(a):
            return self.ext[(self.portb >> 2) & 3][a - 0x4000]
        return self.ram[a]

    def __setitem__(self, a, v):
        if self.log is not None and a in (0xD012, 0xD013, 0xD014, 0xD016, 0xD017, 0xD018, 0xD019, 0xD01A, 0xD40A):
            self.log.append((a, v))
            if self.cyc is not None:
                self.cyc.append(mpu.processorCycles)
        if a == 0xD301:
            self.portb = v
        if self._win(a):
            self.ext[(self.portb >> 2) & 3][a - 0x4000] = v
        else:
            self.ram[a] = v


labels = {}
for line in open(LBL):
    m = re.match(r'al\s+([0-9A-F]+)\s+\.(\S+)', line)
    if m:
        labels[m.group(2)] = int(m.group(1), 16)

mem = Mem()
PCB1 = 34
_src = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src')
NPCB = int(re.search(r'PCB_GLYPHS = (\d+)', open(os.path.join(_src, 'pcb.inc')).read()).group(1))
NPCB2 = int(re.search(r'PCB2_GLYPHS = (\d+)', open(os.path.join(_src, 'pcb2.inc')).read()).group(1))
d = open(XEX, 'rb').read()
i = 2
runad = None
while i < len(d):
    a = d[i] | d[i + 1] << 8
    if a == 0xFFFF:
        i += 2
        continue
    b = d[i + 2] | d[i + 3] << 8
    i += 4
    n = b - a + 1
    if a == 0x02E0:
        runad = d[i] | d[i + 1] << 8
    elif a == 0x02E2:
        # INIT block: the DOS loader calls the routine before reading the next block.
        # The routine opens an extended bank; the following blocks are then written
        # through the window, like the real loader does.
        init = d[i] | d[i + 1] << 8
        mpu0 = MPU(memory=mem)
        mem.ram[0x1FF] = 0x12               # return address - 1 = $1234: lands on a marker
        mem.ram[0x1FE] = 0x33
        mpu0.sp = 0xFD
        mpu0.pc = init
        steps = 0
        while mpu0.pc != 0x1234 and steps < 100:
            mpu0.step()
            steps += 1
        assert mpu0.pc == 0x1234, 'INIT routine did not return'
    else:
        for k in range(n):
            mem[a + k] = d[i + k]
    i += n

mpu = MPU(memory=mem)
DEATH_ORIG = mem.ram[labels['death_anim']]
mem.ram[labels['death_anim']] = 0x60      # the death animation (tested on its own in simtest) is skipped: a hit restarts the room at once
mpu.pc = runad
mpu.sp = 0xFF
mem.ram[0x0278] = 0x0F
mem.ram[0x0284] = 1

frame_no = 0
next_frame = CYCLES_PER_FRAME


def zp(name):
    return mem.ram[labels[name]]


def setzp(name, v):
    mem.ram[labels[name]] = v & 255


auto_title = True        # while the title picture is up, let go of the trigger and press it, so a test goes on


def through_title():
    """After a restart: run until the title has come and gone and the game screen is on."""
    for _ in range(80):
        run(1)
        if not title_up() and mem.ram[0x022F] == 0x3E and mem.ram[0x0231] == 0x84:
            break


def title_up():
    return mem.ram[labels['cs_s']] == 2 and mem.ram[0x022F] == 0x22


auto_brief = True        # likewise for the lock briefing (scene 3)


auto_over = True         # and for the game over screen (scene 6)


def over_up():
    return mem.ram[labels['cs_s']] == 6 and mem.ram[0x022F] == 0x22


def brief_up():
    return mem.ram[labels['cs_s']] == 3 and mem.ram[0x022F] == 0x22


def through_brief():
    """The lock briefing comes first: run until it is gone and the mini game's screen is on."""
    for _ in range(80):
        run(1)
        if mem.ram[0x0231] == 0x8C and mem.ram[0x02F4] == 0x60 and mem.ram[0x022F] == 0x3E:
            break


def frame(stick=0, trig=False, hook=None):
    """Run one video frame with the given joystick state."""
    global frame_no, next_frame
    if mem.ram[0x022F] == 0x22:                       # the raster routine syncs on VCOUNT
        mem.ram[0xD40B] = (15, 15, 22, 23, 23, 23, 23, 15)[mem.ram[labels['cs_s']]]
        if (auto_title and title_up()) or (auto_brief and brief_up()) or (auto_over and over_up()):
            trig = (frame_no % 4 == 3)
    mem.ram[0x0278] = (~stick) & 0x0F | 0xF0
    mem.ram[0x0284] = 0 if trig else 1
    mem.ram[0xD01F] = console                        # console keys (7 = none pressed)
    mem.ram[0x14] = (mem.ram[0x14] + 1) & 255   # vblank: RTCLOK+2
    frame_no += 1
    target = mpu.processorCycles + CYCLES_PER_FRAME
    while mpu.processorCycles < target:
        mpu.step()
        if hook and mpu.pc == labels.get('wait_frame'):
            pass


keep_limp = False        # the other tests do not want the limp a long fall now causes (it is cleared every frame)


console = 7


def run(n, stick=0, trig=False, freeze_robot=True):
    for _ in range(n):
        if not keep_limp:
            mem.ram[0x7F8B] = 0
        if freeze_robot:
            setzp('rob_x', 0)
            setzp('rob_y', 0)
        frame(stick, trig)


fails = 0


def check(name, cond, detail=''):
    global fails
    print(('PASS ' if cond else 'FAIL ') + name + (f'  [{detail}]' if detail else ''))
    if not cond:
        fails += 1


def state():
    return dict(x=zp('hero_x'), y=zp('hero_y'), st=zp('hstate'),
                room=zp('room'), chips=zp('chips'))


def tile(col, row):
    return mem.ram[0x8000 + row * 40 + col]


# frame ids: 0 stand, 1-6 run, 7-8 climb, 9 up, 10-11 tuck, 12 reach, 13 fall, 14 land; +15 facing left; 30/31 crouch
FRAME_BY_ADDR = {}
for _i in range(15):
    FRAME_BY_ADDR[labels[f'f{_i}']] = _i
    FRAME_BY_ADDR[labels[f'g{_i}']] = _i + 15
FRAME_BY_ADDR[labels['f15']] = 30
FRAME_BY_ADDR[labels['g15']] = 31
for _k in range(5):
    FRAME_BY_ADDR[labels[f'e{_k}']] = 32 + 2 * _k
    FRAME_BY_ADDR[labels[f'h{_k}']] = 33 + 2 * _k


def fid():
    p = mem.ram[labels['shape']] | mem.ram[labels['shape'] + 1] << 8
    return FRAME_BY_ADDR.get(p, -1)


def pmg_matches(prev_id, prev_y):
    """Suit layer in player 0 memory and accent layer in player 2 memory."""
    base = [k for k, v in FRAME_BY_ADDR.items() if v == prev_id][0]
    suit = bytes(mem.ram[base:base + 16])
    accent = bytes(mem.ram[base + 16:base + 32])
    got0 = bytes(mem.ram[0x9400 + 32 + prev_y: 0x9400 + 32 + prev_y + 16])
    got2 = bytes(mem.ram[0x9600 + 32 + prev_y: 0x9600 + 32 + prev_y + 16])
    return suit == got0 and accent == got2


def secs_left():
    return (zp('m1') * 10 + zp('m0')) * 60 + zp('s1') * 10 + zp('s0')


def row0(a, b):
    return [mem.ram[0x8000 + c] for c in range(a, b)]


# ---- loading screen: shown by the first INIT block, before the game's own code has even run ----------------
import genearly
_full, _ecols, _ = genearly.build()
_ebm = a8img_pack = None
import a8img as _a8
_ebm = _a8.pack(_full)
check('loading: the static picture (178 lines, "LOADING..." band) sits at $8010 as loaded, outside the bank window',
      all(mem.ram[0x8010 + i] == b for i, b in enumerate(_ebm)
          if not (0x8500 <= 0x8010 + i < 0x8800 or 0x9800 <= 0x8010 + i < 0x9C00 or 0x9000 <= 0x8010 + i < 0x9300)))   # (the hero frames load over two stretches of it afterwards)
check('loading: the INIT routine has switched the screen on with its own display list at $0600 and its colours',
      mem.ram[0x022F] == 0x22 and (mem.ram[0x0230], mem.ram[0x0231]) == (0x00, 0x06)
      and (mem.ram[0x02C8], mem.ram[0x02C4], mem.ram[0x02C5], mem.ram[0x02C6]) == tuple(_ecols),
      (hex(mem.ram[0x022F]), hex(mem.ram[0x0231])))
_dl = bytes(mem.ram[0x0600:0x0600 + 5 + 3 + 101 + 3 + 75 + 3])
check('loading: its display list = 38 blank scanlines, LMS $8010, 101 more lines, LMS $9000, 75 lines, jump back',
      _dl[:8] == bytes([0x70, 0x70, 0x70, 0x70, 0x50, 0x4E, 0x10, 0x80]) and _dl[8:109] == bytes([0x0E]) * 101
      and _dl[109:112] == bytes([0x4E, 0x00, 0x90]) and _dl[112:187] == bytes([0x0E]) * 75
      and _dl[187:] == bytes([0x41, 0x00, 0x06]))

# ---- 0. the title screen -----------------------------------------------------------------
import gencut, a8img
auto_title = False
for _ in range(40):
    run(1)
    if title_up():
        break
run(2)
_tbm, _ttab, _tbg, _ = gencut.title_parts()
check('title: the game opens on the title picture (scene 2, screen on, game not started)',
      title_up() and zp('room') == 0 and zp('chips') == 0 and mem.ram[0x022F] == 0x22, hex(mem.ram[0x022F]))
check('title: its 178 lines of bitmap are at $4010 and its colour tables at $8800/$8900/$8A00, background in $8B00',
      bytes(mem.ram[0x4010:0x4010 + 178 * 40]) == _tbm
      and bytes(mem.ram[0x8800:0x8A00]) == _ttab[:0x200] and bytes(mem.ram[0x8A00:0x8A00 + 167]) == _ttab[0x200:0x200 + 167]
      and mem.ram[0x8B00] == _tbg == mem.ram[0x02C8])
_dl = bytes(mem.ram[0x8C00:0x8C00 + 192])
check('title: display list = 16 blank lines, 2 text lines (the credits), 6 blank lines, LMS $4010, 101 lines, LMS $5000, 75 lines, jump back',
      _dl[:3] == bytes([0x70, 0x70, 0x42]) and (_dl[3] | _dl[4] << 8) == labels['credits'] and _dl[5:7] == bytes([2, 0x50])
      and _dl[7:10] == bytes([0x4E, 0x10, 0x40])
      and _dl[10:111] == bytes([0x0E] * 101) and _dl[111:114] == bytes([0x4E, 0x00, 0x50])
      and _dl[114:189] == bytes([0x0E] * 75) and _dl[189:192] == bytes([0x41, 0x00, 0x8C]), list(_dl[:12]))
check('title: the text lines use the OS font and a wall-coloured band with white letters',
      mem.ram[0x02F4] == 0xE0 and mem.ram[0x02C5] == 0x0E and mem.ram[0x02C6] == _tbg, (hex(mem.ram[0x02F4]), hex(mem.ram[0x02C5]), hex(mem.ram[0x02C6])))
mem.log, mem.cyc = [], []
run(1)
_l, _c = mem.log, mem.cyc
mem.log = mem.cyc = None
_ws = [i for i, (a, v) in enumerate(_l) if a == 0xD40A]
_ok = len(_ws) == 179
for n in range(178):
    w = [v for a, v in _l[_ws[n + 1] + 1:_ws[n + 1] + 4]]
    want = [_ttab[0x100 * k + n] for k in range(3)]
    if n >= 167:                                 # the lettering lines: COLPF2 flashes white / background
        want[2] = w[2] if w[2] in (0x0E, _tbg) else -1
    _ok = _ok and w == want
check('title: the raster routine does 178 + 1 WSYNCs per frame and writes the tables line by line '
      '(the lettering lines flash)', _ok, len(_ws))
_seen = set()
run(4, 0, freeze_robot=False)
for _ in range(80):
    run(1)
    _seen.add(mem.ram[0x8A00 + 170])
check('title: PRESS FIRE flashes (its colour alternates between white and the background)',
      _seen == {0x0E, _tbg}, sorted(_seen))
run(10)
check('title: it stays while nothing is pressed', title_up() and zp('chips') == 0)
run(2, 0, trig=True)
for _ in range(30):
    run(1)
    if not title_up() and mem.ram[0x022F] == 0x3E:
        break
check('title: released earlier, then pressed -> the game starts (room 0, screen back to the game display)',
      not title_up() and mem.ram[0x022F] == 0x3E and zp('room') == 0, hex(mem.ram[0x022F]))
auto_title = True

# ---- 1. boot ------------------------------------------------------------
run(30)        # boot copies every pristine room over its live copy (13 rooms)
s = state()
check('boot: hero at room-0 start', (s['x'], s['y'], s['room']) == (8, 168, 0), s)
check('boot: display list built',
      mem.ram[0x8403] == 0x44 and mem.ram[0x8405] == 0x80 and mem.ram[0x841D] == 0x80 and mem.ram[0x841E] == 0x41,
      f"{mem.ram[0x8403]:02X} {mem.ram[0x8405]:02X} {mem.ram[0x841D]:02X} {mem.ram[0x841E]:02X}")
# rooms are loaded straight into the banks by the XEX; slot of room i = (bank, offset)
import genrooms as _gr
RPB = _gr.ROOMS_PER_BANK


def slot(i):
    return i // RPB, (i % RPB) * 960


def room_bytes(i):
    b, o = slot(i)
    return bytes(mem.ext[b][o:o + 960])


check('the XEX loaded no room data into main RAM $4000-$7FFF (the window is hidden)',
      all(v == 0 for v in mem.ram[0x5D00:0x6000]) and all(v == 0 for v in mem.ram[0x7600:0x7F00]) and all(v == 0 for v in mem.ram[0x7FA6:0x7FB9]) and all(v == 0 for v in mem.ram[0x7FBB:0x8000]))   # (the dart, boss and shooter state at $7F01-88 is set by the game; the title picture was unpacked to $4000-$5CFF through the scratch pages $6000-$75FF)
check('room tables: bank port and window address match the layout',
      all(mem.ram[labels['bankport'] + i] == 0xE3 | (slot(i)[0] << 2) and
          (mem.ram[labels['rm_wlo'] + i] | mem.ram[labels['rm_whi'] + i] << 8) == 0x4000 + slot(i)[1]
          for i in range(len(_gr.ROOMS))))
check('room labels point at their window slots',
      all(labels['room%d' % i] == 0x4000 + slot(i)[1] for i in range(len(_gr.ROOMS))))
check('banks: room 1 and room 2 each start with the ceiling row of their own map',
      all(room_bytes(i)[40:80] == bytes([3] * 40) for i in range(len(_gr.ROOMS)) if 'up' not in _gr.ROOMS[i]))
NB = slot(len(_gr.ROOMS) - 1)[0] + 1      # live banks in this layout
check('banks: pristine copies sit in the banks after the two live ones, equal at boot',
      all(bytes(mem.ext[b + 2][:960 * min(RPB, len(_gr.ROOMS))]) == bytes(mem.ext[b][:960 * min(RPB, len(_gr.ROOMS))]) for b in range(NB)))
check('banks: banks that hold neither rooms nor the cut-scene art stay empty',
      all(not any(mem.ext[b]) for b in range(4) if b not in [x for k in range(NB) for x in (k, k + 2)] + [1, 3]))
check('every map cell in every room is a known tile id (0-5, 17, shaft 18, or a PCB glyph)',
      all(set(room_bytes(i)[40:960]) <= set(range(0, 34)) | {18} | set(range(PCB1, PCB1 + max(NPCB, NPCB2))) | set(range(PCB1 | 0x80, (PCB1 | 0x80) + max(NPCB, NPCB2)))
          for i in range(len(_gr.ROOMS))))
# --- PCB traces: regenerate the plain maps and compare with what was built ---
import genpcb, genrooms
NR = len(genrooms.ROOMS)
_plain = [genrooms.build(s) for s in genrooms.ROOMS]
_deco = [[r[:] for r in g] for g in _plain]
_lv, _cv = genrooms.decorate_all(_deco)
_glyphs = _lv[0][0]
_glyphs2 = _lv[1][0]
_lvl = [genrooms.level_of(i) for i in range(NR)]
check('pcb: glyph counts match the generated includes', (len(_glyphs), len(_glyphs2)) == (NPCB, NPCB2))
check('pcb: bank contents equal the generator output',
      all(room_bytes(i) == bytes(v & 255 for row in _deco[i] for v in row) for i in range(NR)))
check('pcb: charset holds the level-0 glyphs (from PCB_FIRST on)',
      all(bytes(mem.ram[labels['charset'] + (PCB1 + k) * 8:][:8]) == bytes(g)
          for k, g in enumerate(_glyphs)))
check('pcb: charset_b holds the level-1 glyphs (from PCB_FIRST on)',
      all(bytes(mem.ram[labels['charset_b'] + (PCB1 + k) * 8:][:8]) == bytes(g)
          for k, g in enumerate(_glyphs2)))
check('charsets: both share the fixed glyphs 0-32 and are 1K aligned',
      bytes(mem.ram[labels['charset']:labels['charset'] + 34 * 8]) ==
      bytes(mem.ram[labels['charset_b']:labels['charset_b'] + 34 * 8]) and
      labels['charset'] % 1024 == 0 and labels['charset_b'] % 1024 == 0)
_ok_cells = _ok_zone = _ok_apart = True
for i in range(NR):
    for r in range(24):
        for c in range(40):
            if PCB1 <= _deco[i][r][c] < PCB1 + (NPCB, NPCB2)[_lvl[i]] and _plain[i][r][c] != 0:
                _ok_cells = False
    for (x, y), net in _cv[i].owner.items():
        if _plain[i][y // 8][x // 4] != 0:
            _ok_cells = False
        for st in genpcb.storeys(genrooms.STOPS, 1):
            if st['top_line'] <= y < st['floor_row'] * 8:
                if y >= st['limit']:
                    _ok_zone = False
                break
        else:
            _ok_zone = False
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                o = _cv[i].owner.get((x + dx, y + dy))
                if o is not None and o != net:
                    _ok_apart = False
check('pcb: traces only on empty background cells', _ok_cells)
check('pcb: every trace pixel is inside a storey, above its bottom quarter, below the ceiling', _ok_zone)
check('pcb: separate traces never touch', _ok_apart)
check('pcb: trace pixels are COLOR2 only (value 3, nothing else)',
      all(set(((b >> s) & 3) for b in g for s in (0, 2, 4, 6)) <= {0, 3} for g in _glyphs + _glyphs2))
check('pcb: fits the charsets', max(len(_glyphs), len(_glyphs2)) <= 128 - PCB1)
_sts = genpcb.storeys(genrooms.STOPS, 1)
check('pcb: every room has traces on every storey',
      all(any(st['top_line'] <= y < st['floor_row'] * 8 for (x, y) in _cv[i].owner)
          for i in range(NR) for st in _sts))
check('pcb: rooms differ from each other', len({tuple(map(tuple, d)) for d in _deco}) == len(_deco))
check('load_room: ROOMBUF row 23 is floor (and room 0 has its pressure plate at col 10)', all(tile(c, 23) == (33 if c == 10 else 1) for c in range(40)))
check('boot: main RAM $4000 window closed', mem.portb == 0xFF, hex(mem.portb))
check('boot: PMG base / display on (DL + missile + player DMA, single-line)',
      mem.ram[0xD407] == 0x90 and mem.ram[0x022F] == 0x3E)

# ---- 1b. attract mode -----------------------------------------------------
mem.ram[0x4D] = 200
run(1)
check('attract mode timer is held at 0', mem.ram[0x4D] == 0, mem.ram[0x4D])
check('idle hero uses the stand frame', fid() == 0, fid())

# ---- 1c. timer and info row ------------------------------------------------
check('timer starts at 15:00', (zp('m1'), zp('m0'), zp('s1'), zp('s0')) == (1, 5, 0, 0)
      or secs_left() in (900, 899), secs_left())
check('info row shows MM:SS (digit codes 6+n, colon 16; no bit 7, so black on the grey)',
      row0(1, 6) in ([0x07, 0x0B, 0x10, 0x06, 0x06], [0x07, 0x0A, 0x10, 0x0B, 0x0F]), [hex(v) for v in row0(1, 6)])
t0 = secs_left()
run(60)
check('60 video frames take exactly one second off the clock', secs_left() == t0 - 1, (t0, secs_left()))
run(60 * 3)
check('three more seconds', secs_left() == t0 - 4, (t0, secs_left()))
check('hero accent colour / HPOS wired up',
      mem.ram[0x02C2] == 0x2C and mem.ram[0x02C0] == 0x94)
check('player 2 sits on player 0', mem.ram[0xD002] == mem.ram[0xD000] and mem.ram[0xD000] >= 48,
      (mem.ram[0xD000], mem.ram[0xD002]))

# ---- 1d. palette ------------------------------------------------------------
check('colours: grey background (bgcol), black floors, dark-grey shaft, dark border (COLOR4), PCB-green COLOR0',
      (mem.ram[labels['bgcol']], mem.ram[0x02C6], mem.ram[0x02C7], mem.ram[0x02C8], mem.ram[0x02C4]) == (0x08, 0x00, 0x00, 0x02, 0x26),
      [hex(mem.ram[a]) for a in (0x02C8, 0x02C6, 0x02C7, 0x02C4)])
cs = labels['charset']
check('floor glyph is solid pixel value 11 (COLOR2, black); shaft glyph 18 is solid too',
      bytes(mem.ram[cs + 8:cs + 16]) == bytes([0xFF] * 8)
      and bytes(mem.ram[cs + 18 * 8:cs + 19 * 8]) == bytes([0xFF] * 8))
check('info-row digits have bit 7 clear (COLOR2), not the shaft grey',
      all(v < 0x80 for v in row0(1, 6)), [hex(v) for v in row0(1, 6)])
check('tile flags: shaft backdrop (id 18) is non-solid, not a ladder, not an item',
      mem.ram[labels['tileflags'] + 18] == 0, mem.ram[labels['tileflags'] + 18])

# ---- 1e. scanner lights (missiles) -------------------------------------------
FLOOR_ROWS = [6, 11, 17, 23]
HPOSM = [0xD004, 0xD005, 0xD006, 0xD007]


def largest_run(room, row):
    """Independent re-derivation from the room source data: longest run of
    floor tiles (id 1) on this row, leftmost on a tie -> (lo, hi) in clocks."""
    rb = room_bytes(room)
    base = row * 40
    best_len, best_start, c = 0, 0, 0
    while c < 40:
        if rb[base + c] in (1, 33):
            s = c
            while c < 40 and rb[base + c] in (1, 33):
                c += 1
            if c - s > best_len:
                best_len, best_start = c - s, s
        else:
            c += 1
    return best_start * 4, (best_start + best_len - 1) * 4


NF = 3          # scanner floors: the top three; the bottom floor has no bar
expect = [[largest_run(r, FLOOR_ROWS[f]) for f in range(NF)] for r in range(3)]
got = [[(mem.ram[labels['sc_lo'] + r * NF + f], mem.ram[labels['sc_hi'] + r * NF + f])
        for f in range(NF)] for r in range(3)]
check("scanner limits are each floor's largest uninterrupted run, all 3 rooms",
      got == expect, (got, expect))
check('missiles: double width, GRACTL enables missiles and players',
      mem.ram[0xD00C] == 0x54 and mem.ram[0xD01D] == 3, (hex(mem.ram[0xD00C]), mem.ram[0xD01D]))
bars = {i - 32: mem.ram[0x9300 + i] for i in range(256) if mem.ram[0x9300 + i]}
check('missile memory holds only the hero: the hair (missile 0, the head\'s top row) and the shirt (no scanner bars any more)',
      {k: v & 0x3F for k, v in bars.items() if v & 0x3F} == {168: 0x03}
      and mem.ram[0xD004] == 8 + 3 + 48, ({k: v for k, v in bars.items() if v & 0x3F}, hex(mem.ram[0xD004])))
check('the stand frame shows the shirt: missile 3 bits (7-6) on hero rows 5-7, window at x+2, white (colour of player 3)',
      all(bars.get(168 + r, 0) & 0xC0 == 0xC0 for r in (5, 6, 7)) and not any(bars.get(168 + r, 0) & 0xC0 for r in range(16) if r not in (5, 6, 7))
      and mem.ram[0xD007] == 8 + 2 + 48 and mem.ram[0x02C3] == 0x0C, (sorted(bars), mem.ram[0xD007]))

# display list interrupts: wiring, then the handler's exact register writes
ZONES = [(17, 72), (73, 120), (121, 160)]
run(2)
dl_ops = [i for i in [2, 3] + list(range(6, 30)) if mem.ram[0x8400 + i] & 0x80]
check('display list: DLI flags on the last top blank line, one in each beam\'s zone of mode lines, and the single blank scanline under the last mode line',
      len(dl_ops) == 5 and dl_ops[0] == 2 and dl_ops[4] == 29 and mem.ram[0x8400 + 29] == 0x80 and mem.ram[0x8400 + 28] == 0x04
      and all(((lo - 1) >> 3) + 4 <= dl_ops[1 + k] <= ((hi - 1) >> 3) + 4 for k, (lo, hi) in enumerate(ZONES)), dl_ops)
check('DLI vector points at the handler and DLIs are enabled in NMIEN',
      (mem.ram[0x0200] | mem.ram[0x0201] << 8) == labels['dli'] and mem.ram[0xD40E] == 0xC0,
      (hex(mem.ram[0x0200] | mem.ram[0x0201] << 8), hex(mem.ram[0xD40E])))
check('robot colour (player 1, hence the middle bar) is crimson $44', mem.ram[0x02C1] == 0x44,
      hex(mem.ram[0x02C1]))
W = (0xD40A, None)
COLBK_ = 0xD01A


def run_dli(index):
    """Run the handler once as the NMI would: returns its logged register
    writes (WSYNC values dropped) and whether A, X, Y, SP and the return
    address all came back intact."""
    saved = (mpu.pc, mpu.sp, mpu.a, mpu.x, mpu.y, mpu.p)
    mem.ram[labels['dli_n']] = index
    sp0, ret = mpu.sp, 0x1234
    sp = sp0
    for byte in (ret >> 8, ret & 255, 0x20):        # pushed in RTI's pull order
        mem.ram[0x100 + sp] = byte
        sp = (sp - 1) & 255
    mpu.sp = sp
    mpu.a, mpu.x, mpu.y = 0x11, 0x22, 0x33
    mpu.pc = labels['dli']
    mem.log = []
    steps = 0
    while mpu.pc != ret and steps < 200:
        mpu.step()
        steps += 1
    log = [(a, None) if a == 0xD40A else (a, v) for a, v in mem.log]
    mem.log = None
    intact = (mpu.pc, mpu.sp, mpu.a, mpu.x, mpu.y) == (ret, sp0, 0x11, 0x22, 0x33)
    mpu.pc, mpu.sp, mpu.a, mpu.x, mpu.y, mpu.p = saved
    return log, intact


mem.ram[0x7F8E] = 3                     # beam_l[0]
log, intact = run_dli(1)
check('DLI handler (a beam): 1 + 3 WSYNCs, COLOR3 (the traces\' black) green ($CA, the title lettering\'s) for 3 scanlines, black back',
      log == [W] * 4 + [(0xD019, 0xCA), W, W, W, (0xD019, mem.ram[0x02C7])], log)
check('DLI handler leaves A, X, Y, the stack and the return address intact, and counts itself',
      intact and mem.ram[labels['dli_n']] == 2, (intact, mem.ram[labels['dli_n']]))
log, intact = run_dli(6)
check('a seventh interrupt in one frame is ignored (no WSYNC, no colour writes)',
      log == [] and intact, log)
mem.ram[labels['spy_on']] = 0
mem.ram[labels['bgcol']] = 0x08
log, intact = run_dli(0)
check('top DLI: one WSYNC, then COLBK = background grey', log == [W, (COLBK_, 0x08)] and intact, log)
log, intact = run_dli(4)
check('bottom DLI: one WSYNC, then COLBK = very dark border', log == [W, (COLBK_, 0x02)] and intact, log)
mem.ram[labels['spy_on']] = 1
log, intact = run_dli(4)
check('in the spy room interrupt 4 turns the ladder colour register (COLPF1) crimson, from her first row down',
      log == [(0xD017, 0x44)] and intact, log)
log, intact = run_dli(5)
check('in the spy room interrupt 5 is the bottom one (border)', log == [W, (COLBK_, 0x02)] and intact, log)
mem.ram[labels['spy_on']] = 0
run(1)
check('the per-frame interrupt counter is cleared at vertical blank', mem.ram[labels['dli_n']] == 0,
      mem.ram[labels['dli_n']])


def sweep(frames, limits):
    """Run idle frames, sampling the four missile positions every frame."""
    seen = [[] for _ in range(NF)]
    off = []
    for _ in range(frames):
        run(1)
        for f in range(NF):
            x = mem.ram[labels['scan_x'] + f]
            seen[f].append(x)
    reach = [(min(s), max(s)) for s in seen]
    steps = [max(abs(b - a) for a, b in zip(s, s[1:])) for s in seen]
    bad_turn = []
    for f, s in enumerate(seen):
        lo, hi = limits[f]
        last = 0
        for a, b in zip(s, s[1:]):
            if b == a:
                continue
            sign = 1 if b > a else -1
            if last and sign != last and a not in (lo, hi):
                bad_turn.append((f, a))
            last = sign
    return seen, off, reach, steps, bad_turn


def moves(s):
    return [i for i in range(1, len(s)) if s[i] != s[i - 1]]


def gaps_bad(seen):
    """Frames between successive position changes must be a multiple of 4 (and
    at least 4): the bars step once every fourth frame."""
    bad = []
    for f, s in enumerate(seen):
        ch = moves(s)
        bad += [(f, b - a) for a, b in zip(ch, ch[1:]) if (b - a) % 4 or b - a < 4]
    return bad


# At 1 clock per 4 frames, touching both ends of the longest run (156 clocks) from any
# starting phase takes up to (2 * 156 + 2) * 4 = 1256 frames, so watch 1300.
seen, off, reach, steps, bad_turn = sweep(1300, ZONES)
check('room 0: the beams stay inside their zones for 1300 frames',
      all(ZONES[f][0] <= x <= ZONES[f][1] for f in range(NF) for x in seen[f]))
check('room 0: each beam sweeps its whole zone, end to end', reach == ZONES, (reach, ZONES))
check('beams move 1 scanline every 4th frame', max(steps) == 1 and not gaps_bad(seen), (steps, gaps_bad(seen)[:4]))
check('over 1300 frames each beam makes about 325 steps (a few fewer for the pauses at turns)',
      all(310 <= len(moves(s)) <= 325 for s in seen), [len(moves(s)) for s in seen])
check('bars only turn round at the ends of their run', not bad_turn, bad_turn[:4])
check('the three beams are out of step with each other',
      len({seen[f][0] - ZONES[f][0] for f in range(NF)}) >= 2,
      [seen[f][0] - ZONES[f][0] for f in range(NF)])


# ---- 2. walking ------------------------------------------------------------
seen = []
for _ in range(30):
    run(1, RIGHT)
    seen.append(fid())
check('walk right 30 frames', zp('hero_x') == 38, state())
# the free-running counter isn't aligned to the start of the walk, so the first
# group may be short; after that every frame lasts 3 video frames, in order 1..6
groups = []
for s in seen:
    if groups and groups[-1][0] == s:
        groups[-1][1] += 1
    else:
        groups.append([s, 1])
full = groups[1:-1]
check('running right cycles all six run frames in order, 3 frames each',
      set(seen) == {1, 2, 3, 4, 5, 6} and all(n == 3 for _, n in full)
      and all(b[0] == a[0] % 6 + 1 for a, b in zip(groups, groups[1:])), groups)
prev_id, prev_y = fid(), zp('hero_y')
run(1, RIGHT)
check('PMG memory holds the suit layer (P0) and accent layer (P2)', pmg_matches(prev_id, prev_y))
seen = []
for _ in range(10):
    run(1, LEFT)
    seen.append(fid())
check('walk left 10 frames', zp('hero_x') == 29, state())   # 39 after the extra step right
check('turning round on the run: 5 frames of skid (35, facing left), then the mirrored (left-facing) run frames',
      seen[:5] == [35] * 5 and all(16 <= x <= 21 for x in seen[5:]) and zp('hero_dir') == 1, seen)
run(3)
check('stopping returns to stand, still facing left', fid() == 15, fid())

# ---- 3. jump ------------------------------------------------------------
ys = []
air_frames = []
for f in range(40):
    run(1, 0, trig=(f < 2))
    ys.append(zp('hero_y'))
    if zp('hstate') == 1:
        air_frames.append(fid())
check('jump apex clipped to 24 px by the floor above', min(ys) == 144, f'min y {min(ys)}')
check('jump lands back on floor, grounded',
      zp('hero_y') == 168 and zp('hstate') == 0, state())
roll_ids = {s for s in air_frames if s is not None}
check('jump plays all four tuck-and-roll frames (left-facing set)',
      roll_ids == {24, 25, 26, 27}, sorted(roll_ids))
check('roll frames advance in a repeating cycle',
      air_frames[:12] == [air_frames[0]] * 3 + [air_frames[3]] * 3
      + [air_frames[6]] * 3 + [air_frames[9]] * 3, air_frames[:14])
check('landing returns to stand', fid() == 15 and zp('jmode') == 0, (fid(), zp('jmode')))

# falling without a jump (walking off an edge) uses the fall pose
setzp('hero_y', 100)
setzp('hstate', 1)
setzp('jcnt', 0)
setzp('jmode', 0)
run(2)
check('falling (not jumping) uses the fall pose', fid() == 28, fid())
run(60)
check('fall ends on the floor', (zp('hero_y'), zp('hstate')) == (120, 0) or zp('hstate') == 0, state())
setzp('hero_y', 168)
setzp('hstate', 0)
run(3)

# ---- 4. ladders: floor 23 -> 17 -> 11 -> 6 --------------------------------
setzp('hero_x', 120)
run(2)
climb_ids = []
for _ in range(30):
    run(1, UP)
    if zp('hstate') == 2:
        climb_ids.append(fid())
check('ladder A up to floor 17', (zp('hero_y'), zp('hstate')) == (120, 0), state())
check('climbing cycles four frames: hand, together, other hand, together',
      set(climb_ids) == {22, 23, 33}, sorted(set(climb_ids)))
check('climb frames advance every 4 frames of movement: 22, 33, 23, 33',
      climb_ids[:16] == [22] * 4 + [33] * 4 + [23] * 4 + [33] * 4 or climb_ids[:16] == [33] * 4 + [23] * 4 + [33] * 4 + [22] * 4
      or climb_ids[:16] == [23] * 4 + [33] * 4 + [22] * 4 + [33] * 4 or climb_ids[:16] == [33] * 4 + [22] * 4 + [33] * 4 + [23] * 4,
      climb_ids[:18])
run(1)
setzp('hero_x', 40)
run(2)
run(30, UP)
check('ladder B up to floor 11', (zp('hero_y'), zp('hstate')) == (72, 0), state())
setzp('hero_x', 80)
run(2)
run(30, UP)
check('ladder C up to floor 6', (zp('hero_y'), zp('hstate')) == (32, 0), state())

# ---- 5. chips on the top floor ---------------------------------------------
run(80, LEFT)
s = state()
check('collected 2 chips walking the top floor', s['chips'] == 2 and s['x'] == 0 or s['chips'] == 2, s)
check('info row shows one chip icon and the number still to collect (17 - 2 = 15) after the clock',
      tile(9, 0) == 5 and tile(10, 0) == 6 + 1 and tile(11, 0) == 6 + 5 and tile(12, 0) == 0 and 6 <= tile(1, 0) <= 16,
      [tile(c, 0) for c in range(9, 13)])
check('chip tiles removed from map', tile(6, 5) == 0 and tile(14, 5) == 0)

# ---- 6. climb down ------------------------------------------------------------
setzp('hero_x', 80)
run(2)
run(30, DOWN)
check('climb down ladder C to floor 11', (zp('hero_y'), zp('hstate')) == (72, 0), state())

# ---- 7. room change, wall block, jump over, persistence ------------------
setzp('hero_x', 76)
setzp('hero_y', 168)
setzp('hstate', 0)
run(2)
run(8, RIGHT)                                   # chip at col 20 (room 0 floor)
c_before = zp('chips')
check('picked up floor chip', c_before == 3, c_before)
run(90, RIGHT)
s = state()
check('walked off right edge into room 1', s['room'] == 1, s)
check('room 1 loaded (wall at col 20 row 22)', tile(20, 22) == 3)
check('entering room 1 starts the beams inside their zones',
      all((mem.ram[labels['scan_lo_c'] + f], mem.ram[labels['scan_hi_c'] + f]) == ZONES[f]
          and ZONES[f][0] <= mem.ram[labels['scan_x'] + f] <= ZONES[f][1]
          for f in range(NF)),
      [(mem.ram[labels['scan_lo_c'] + f], mem.ram[labels['scan_hi_c'] + f],
        mem.ram[labels['scan_x'] + f]) for f in range(NF)])
seen1, off1, reach1, steps1, bad1 = sweep(1300, ZONES)
check('room 1: beams sweep their zones end to end and turn only at the ends',
      reach1 == ZONES and not bad1 and max(steps1) == 1, (reach1, ZONES, bad1[:3]))
run(100, RIGHT)
check('wall blocks walking at x=72', zp('hero_x') == 72, state())
for f in range(60):
    run(1, RIGHT, trig=(f == 0 or f == 1))
check('jumped over the wall', zp('hero_x') > 80, state())
run(60, LEFT)                                   # stops against the wall's right side
check('wall also blocks walking left', zp('hero_x') == 84, state())
for f in range(60):
    run(1, LEFT, trig=(f == 0 or f == 1))       # jump back over it
run(200, LEFT)
s = state()
check('walked back to room 0', s['room'] == 0, s)
check('room 0 remembered the picked-up chip (bank write-back)', tile(20, 22) == 0)
check('chip count kept across room changes (3 in room 0 + 1 in room 1)', zp('chips') == 4, zp('chips'))

# ---- 8. robot hit sends hero to the start ------------------------------------
setzp('hero_x', 70)
setzp('hero_y', 168)
setzp('hstate', 0)
setzp('rob_x', 70)
setzp('rob_y', 168)
run(3, 0, freeze_robot=False)
s = state()
check('robot contact respawns hero', (s['x'], s['y']) == (8, 168), s)

# idle breathing: after about 100 frames standing still the hero heaves 1 scanline lower for half of every 64 frames
setzp('hero_x', 8); setzp('hero_y', 168); setzp('hstate', 0); setzp('hero_dir', 0); setzp('rob_x', 200)
mem.ram[0x7F9A] = 0
run(10)
_b = []
for _ in range(180):
    run(1)
    _b.append(fid())
check('idle: standing still long enough alternates the stand frame (0) and the breathing frame (36)',
      {0, 36} == set(_b[:]) or {0, 36} <= set(_b), sorted(set(_b)))
check('idle: it starts only after a while (the first 85 frames are plain stand)', all(v == 0 for v in _b[:85]), _b[:85])
# the space bar pauses (key code $21 in the OS shadow CH; SKSTAT bit 2 high = key up)
setzp('hero_x', 8); setzp('hero_y', 168); setzp('hstate', 0); setzp('hero_dir', 0)
run(3)
_bg = zp('bgcol')
_sec = lambda: (zp('m0') * 600 + zp('s1') * 10 + zp('s0'), zp('tick'))
mem.ram[0xD20F] = 0xFF
mem.ram[0x02FC] = 0x21
run(4)
_t1 = _sec(); _x1 = zp('hero_x')
run(90, RIGHT)
check('pause: space pauses: the background goes dark grey, he does not move and the clock stands still for 90 frames, the effects channel is silent',
      zp('bgcol') == 0x04 and zp('hero_x') == _x1 and _sec() == _t1 and mem.ram[0xD201] == 0, (hex(zp('bgcol')), zp('hero_x'), _x1, _sec(), _t1))
mem.ram[0x02FC] = 0x21
run(4)
_t2 = _sec()
run(30, RIGHT)
check('pause: space again resumes: the colour is back, he walks, and the 90 paused frames were not counted',
      zp('bgcol') == _bg and zp('hero_x') > _x1 + 10 and 0 <= (_t1[0] - _sec()[0]) <= 1, (hex(zp('bgcol')), zp('hero_x'), _t1, _sec()))
mem.ram[0xD20F] = 3
setzp('hero_x', 8); run(3)

# limping (a fall of more than a level): half speed must not flicker between the run and the stand frames
keep_limp = True
mem.ram[0x7F8B] = 1
_lx0 = zp('hero_x')
_lf = []; _lxs = []
for _ in range(40):
    run(1, RIGHT)
    _lf.append(fid()); _lxs.append((zp('hero_x'), mem.ram[0x7F8B], zp('hstate')))
check('limp: walking on one leg shows only run frames after the first step (no flicker to the stand frame)', all(v != 0 for v in _lf[4:]), _lf)
check('limp: and the hero really moves at half speed (about 20 px in 40 frames)', 14 <= zp('hero_x') - _lx0 <= 24, (_lx0, zp('hero_x'), mem.ram[0x7F8B], _lxs[:14]))
keep_limp = False
mem.ram[0x7F8B] = 0; setzp('hero_x', 8); run(3)

# the tune: stabs on channel 2, bass on channel 3, drums on channel 4, a step every 7 frames
run(1)
_t = []
for _ in range(140):
    run(1)
    _t.append((mem.ram[0x7F9E], mem.ram[0x7F9F], mem.ram[0xD202], mem.ram[0xD203], mem.ram[0xD204], mem.ram[0xD205], mem.ram[0xD206], mem.ram[0xD207]))
_tm = [mem.ram[labels['tune_m'] + k] for k in range(128)]
_tb = [mem.ram[labels['tune_b'] + k] for k in range(128)]
check('tune: channel 2 plays the stab of the step (or rests), channel 3 the bass note (or rests), quietly',
      all(((f2 == _tm[i] and c2 >> 4 == 0xA and 1 <= (c2 & 15) <= 6) if _tm[i] else c2 == 0)
          and ((f3 == _tb[i] and c3 == 0xA5) if _tb[i] else c3 == 0)
          for i, f, f2, c2, f3, c3, f4, c4 in _t), _t[:9])
check('tune: the kick on every beat (steps 0 of 4: a tone dropping in pitch), the hat on the offbeats (steps 2 of 4: noise), silence between',
      all((c4 >> 4 == 0xA and f4 == [52, 97, 142, 187, 232][f] if (i % 4 == 0 and f < 5) else
           c4 >> 4 == 8 if (i % 4 == 2 and f < 2) else c4 == 0)
          for i, f, f2, c2, f3, c3, f4, c4 in _t), [t for t in _t if t[0] % 4 == 0][:6])
_steps = [t[0] for t in _t]
check('tune: it advances one step every 7 frames (140 frames = 20 steps)', (_steps[-1] - _steps[0]) % 128 in (19, 20) and all((b - a) % 128 in (0, 1) for a, b in zip(_steps, _steps[1:])), (_steps[0], _steps[-1]))
console = 5
run(2)
console = 7
run(2)
check('tune: SELECT switches it off (both channels silent) ...', mem.ram[0x7FA0] == 1 and mem.ram[0xD203] == 0 and mem.ram[0xD205] == 0 and mem.ram[0xD207] == 0, (mem.ram[0x7FA0], mem.ram[0xD203], mem.ram[0xD205]))
console = 5
run(2)
console = 7
run(8)
check('tune: ... and on again', mem.ram[0x7FA0] == 0 and mem.ram[0xD205] in (0, 0xA5), (mem.ram[0x7FA0], mem.ram[0xD205]))
run(1, RIGHT)
check('idle: moving ends it at once', fid() != 36 and zp('hero_x') > 8, (fid(), zp('hero_x')))
setzp('hero_x', 8); run(3)
check('lives: a robot hit costs one life (5 -> 4) and the little hero icons in the top right corner show it',
      mem.ram[0x7F00] == 4 and [tile(c, 0) for c in range(35, 40)] == [127, 127, 127, 127, 0], (mem.ram[0x7F00], [tile(c, 0) for c in range(35, 40)]))
for _dy, _hit in ((12, False), (11, True)):       # the robot is 12 scanlines tall: a jump of 12 clears it
    setzp('hero_x', 70); setzp('hero_y', 168 - _dy); setzp('hstate', 1); setzp('jmode', 0)
    setzp('rob_x', 70); setzp('rob_y', 168)
    mem.ram[labels['hero_y']] = 168 - _dy
    _saved = (mpu.pc, mpu.sp, mpu.a, mpu.x, mpu.y, mpu.p)
    mpu.pc = labels['check_hit']; sp0 = mpu.sp
    mpu.memory[0x100 + sp0] = (0x1233 >> 8); mpu.memory[0x100 + ((sp0 - 1) & 255)] = 0x1233 & 255
    mpu.sp = (sp0 - 2) & 255
    steps = 0
    while mpu.pc != 0x1234 and steps < 400:
        mpu.step(); steps += 1
    mpu.pc, mpu.sp, mpu.a, mpu.x, mpu.y, mpu.p = _saved
    check(f'robot: hero {_dy} scanlines above it is ' + ('hit' if _hit else 'clear'), (zp('hero_y') == 168) == _hit, zp('hero_y'))
setzp('hero_x', 8); setzp('hero_y', 168); setzp('hstate', 0)
setzp('rob_x', 60)
for _ in range(400):
    frame()
check('robot patrols within its limits',
      zp('rob_min') <= zp('rob_x') <= zp('rob_max'), (zp('rob_x'), zp('rob_min'), zp('rob_max')))

# ---- 8a. the duck, and the drone of the second floor from the top ------------------------------
def call_check_hit():
    _saved = (mpu.pc, mpu.sp, mpu.a, mpu.x, mpu.y, mpu.p)
    mpu.pc = labels['check_hit']; sp0 = mpu.sp
    mpu.memory[0x100 + sp0] = (0x1233 >> 8); mpu.memory[0x100 + ((sp0 - 1) & 255)] = 0x1233 & 255
    mpu.sp = (sp0 - 2) & 255
    steps = 0
    while mpu.pc != 0x1234 and steps < 400:
        mpu.step(); steps += 1
    mpu.pc, mpu.sp, mpu.a, mpu.x, mpu.y, mpu.p = _saved


setzp('hero_x', 8); setzp('hero_y', 168); setzp('hstate', 0); setzp('rob_x', 120); setzp('hero_dir', 0)
run(5, 0)
run(6, DOWN)
check('duck: crouch frame 30 while the stick is down, hero stays at x 8', fid() == 30 and zp('jmode') == 2 and zp('hero_x') == 8 and zp('hero_y') == 168,
      (fid(), zp('hero_x'), zp('hero_y')))
run(1, 0)
check('duck: letting go springs up: a little hop (air, arms wide fall frame 13, jmode 0)', zp('jmode') == 0 and zp('hstate') == 1 and fid() == 13, (zp('jmode'), zp('hstate'), fid()))
run(20, 0)
check('duck: ... and lands standing (back on the floor)', zp('hstate') == 0 and zp('hero_y') == 168 and fid() == 0, (zp('hstate'), zp('hero_y'), fid()))
run(3, LEFT); run(3, DOWN)
check('duck: facing left uses the mirrored crouch (31)', fid() == 31, fid())
run(3, 0)
run(20, 0)
check('duck: crouch is single width, normal x', mem.ram[0xD008] == 0 and mem.ram[0xD00A] == 0, (mem.ram[0xD008], mem.ram[0xD00A]))
check('duck: crouch pose lives in the lower 8 scanlines (suit rows 0-7 empty, head low and back in the accent layer)',
      all(mem.ram[labels['f15'] + r] == 0 for r in range(8)) and any(mem.ram[labels['f15'] + 16 + r] for r in range(8, 16)))
# drone hit rules (rob_y = 72 marks the drone's floor); drives check_hit directly
setzp('hero_x', 70); setzp('rob_x', 70); setzp('rob_y', 72)
_lives = mem.ram[0x7F00]
for _name, _hy, _jm, _hit in (('standing', 72, 0, True), ('ducking', 72, 2, False),
                              ('a jump of 12 (not enough for a drone)', 60, 0, True),
                              ('a jump of 13', 59, 0, True), ('a jump of 14', 58, 0, False)):
    setzp('hero_x', 70); setzp('hero_y', _hy); setzp('jmode', _jm); setzp('hstate', 0)
    mem.ram[0x7F00] = 5
    call_check_hit()
    check(f'drone: {_name} is ' + ('hit' if _hit else 'clear'), (mem.ram[0x7F00] == 4) == _hit, mem.ram[0x7F00])
mem.ram[0x7F00] = _lives
# the same ducking hero is still hit by a ground robot (rob_y 168)
setzp('rob_y', 168); setzp('hero_y', 168); setzp('jmode', 2); setzp('hstate', 0); setzp('hero_x', 70); setzp('rob_x', 70)
mem.ram[0x7F00] = 5
call_check_hit()
check('robot: a ducking hero is still hit by a ground robot', mem.ram[0x7F00] == 4, mem.ram[0x7F00])
mem.ram[0x7F00] = _lives
setzp('jmode', 0); setzp('hero_x', 8); setzp('hero_y', 168); setzp('rob_x', 120)
# drone look: in a drone room the player-1 shape alternates between two rotor frames
setzp('rob_y', 72); setzp('rob_min', 20); setzp('rob_max', 220); mem.ram[0x7FBA] = 0
_seen = set()
run(4, 0, freeze_robot=False)
for _ in range(20):
    run(1, 0, freeze_robot=False)
    _seen.add(bytes(mem.ram[0x9500 + 32 + 72:0x9500 + 32 + 88]))
check('drone: two animated frames (rotor) in player 1 memory', len(_seen) == 2, len(_seen))
check('drone: it is drawn in rows 1-8 (rows 3-8 always filled; tilted: the tail end a scanline higher, the nose end one lower)',
      all(all(f[r] == 0 for r in (0, 9, 10, 11, 12, 13, 14, 15)) and all(f[r] for r in range(3, 9)) for f in _seen))
def _ends(f):
    # (first row, last row) of the tail-end pixels and of the nose-end pixels of a flying-right drone
    lo = [r for r in range(16) if f[r] & 0xC0]
    hi = [r for r in range(16) if f[r] & 0x03]
    return lo, hi
_dx = zp('rob_dx')
_pl = [bytes(mem.ram[0x9500 + 32 + 72:0x9500 + 32 + 88])]
if _dx == 1:
    check('drone: flying right, the nose (right end) sits lower than the tail (left end)', all(max(_ends(f)[1]) > max(_ends(f)[0]) and min(_ends(f)[1]) > min(_ends(f)[0]) for f in _seen), [_ends(f) for f in _seen])
else:
    check('drone: flying left, the nose (left end) sits lower than the tail (right end)', all(max(_ends(f)[0]) > max(_ends(f)[1]) and min(_ends(f)[0]) > min(_ends(f)[1]) for f in _seen), [_ends(f) for f in _seen])
# drone pause: at the end of its path the drone hovers level for a moment before it turns (no tilt), then flies back tilted
setzp('rob_y', 72); setzp('rob_min', 40); setzp('rob_max', 100); setzp('rob_x', 98); setzp('rob_dx', 1)
mem.ram[0x7FBA] = 0
_xs, _lv, _tl = [], [], []
for _ in range(120):
    run(1, 0, freeze_robot=False)
    _xs.append(zp('rob_x'))
    _f = bytes(mem.ram[0x9500 + 32 + 72:0x9500 + 32 + 88])
    _lo = [r for r in range(16) if _f[r] & 0xC0]; _hi = [r for r in range(16) if _f[r] & 0x03]
    _lv.append(mem.ram[0x7FBA] > 0)
    _tl.append(_lo == _hi)
_p0 = _lv.index(True)
_p1 = len(_lv) - _lv[::-1].index(True)
check('drone pause: at the end of its path it hovers for about 40 frames (position still) ...', 38 <= _p1 - _p0 <= 42 and len(set(_xs[_p0:_p1])) == 1, (_p0, _p1, _xs[_p0:_p1][:3]))
check('drone pause: ... with the level (untilted) shape ...', all(_tl[_p0 + 3:_p1 - 1]), _tl[_p0:_p1])  # (a frame or two behind at each end)
check('drone pause: ... then turns and flies back, tilted', zp('rob_dx') == 0xFF and _xs[-1] < _xs[_p1] and not _tl[-1], (zp('rob_dx'), _xs[_p1], _xs[-1]))
setzp('rob_y', 168)
run(3)

# ---- 8b. clock borrow, time up, restart ---------------------------------------
setzp('m1', 1); setzp('m0', 0); setzp('s1', 0); setzp('s0', 0); setzp('tick', 1)
run(1)
check('10:00 borrows down to 09:59',
      (zp('m1'), zp('m0'), zp('s1'), zp('s0')) == (0, 9, 5, 9), (zp('m1'), zp('m0'), zp('s1'), zp('s0')))
check('info row redrawn after the borrow', row0(1, 6) == [0x06, 0x0F, 0x10, 0x0B, 0x0F],
      [hex(v) for v in row0(1, 6)])
check('time up not triggered early', zp('timeup') == 0)
setzp('m1', 0); setzp('m0', 0); setzp('s1', 0); setzp('s0', 1); setzp('tick', 1)
run(1)
check('00:01 -> 00:00 sets time up', secs_left() == 0 and zp('timeup') == 1, (secs_left(), zp('timeup')))
bg = set()
for _ in range(50):
    run(1)
    bg.add(mem.ram[0x02C8])
check('time up flashes the background dark red', {0x00, 0x40} <= bg, sorted(bg))
run(6, 0, trig=True)
through_title()
run(10)
check('trigger restarts a fresh game: 15:00-ish, no chips, room 0',
      zp('chips') == 0 and zp('room') == 0 and secs_left() >= 898 and zp('timeup') == 0,
      (zp('chips'), zp('room'), secs_left(), zp('timeup')))

check('lives: a fresh game starts with 5 lives, shown as 5 hero icons at the top right', mem.ram[0x7F00] == 5 and [tile(c, 0) for c in range(35, 40)] == [127] * 5)
keep_limp = True
mem.ram[0x7F8B] = 1              # limping: the game over and the new game after it must clear that
setzp('hero_x', 70); setzp('hero_y', 168); setzp('hstate', 0)
setzp('rob_x', 70); setzp('rob_y', 168)
mem.ram[0x7F00] = 2
run(3, 0, freeze_robot=False)
check('lives: the second-to-last robot hit leaves 1 life and the game goes on',
      mem.ram[0x7F00] == 1 and zp('room') == 0 and mem.ram[0x022F] == 0x3E and mem.ram[0x0231] == 0x84)
setzp('hero_x', 70); setzp('hero_y', 168); setzp('hstate', 0)
setzp('rob_x', 70); setzp('rob_y', 168)
run(3, 0, freeze_robot=False)
bg = set()
for _ in range(50):
    run(1)
    bg.add(mem.ram[0x02C8])
check('lives: losing the last life ends the game (flashing red like time up), no icons left',
      mem.ram[0x7F00] == 0 and {0x00, 0x40} <= bg and tile(39, 0) == 0, (mem.ram[0x7F00], sorted(bg)))
auto_over = False
run(520)                        # 50 + 520 frames: still flashing (10 s = 600 frames)
check('game over: still flashing after 9.5 s, no game over screen yet', not over_up() and mem.ram[0x0231] == 0x84)
run(100)                        # 620 frames in all
import gengameover, a8img as _a8g
_gi, _gt, _gb = gengameover.build()
check('game over: after the ten seconds of flashing the GAME OVER screen comes up (scene 6, mode E)', over_up(), (mem.ram[labels['cs_s']], hex(mem.ram[0x022F])))
check('game over: its unpacked bitmap sits at $4010 (16 pad bytes first) and its colour tables at $8800',
      bytes(mem.ram[0x4010:0x4010 + 6000]) == _a8g.pack(_gi) and
      [bytes(mem.ram[0x8800 + 0x100 * k:0x8800 + 0x100 * k + 150]) for k in range(3)] == [bytes(t) for t in _gt] and mem.ram[0x8B00] == _gb,
      (hex(mem.ram[0x4010]),))
check('game over: its display list has 3 + 2 blank-line instructions ($70) above the picture, like the briefings (so the raster colours line up)',
      bytes(mem.ram[0x8C00:0x8C06]) == bytes([0x70] * 5 + [0x4E]), bytes(mem.ram[0x8C00:0x8C06]).hex())
run(40)
check('game over: it stays until fire', over_up())
auto_over = True
run(30)
through_title()
run(10)
keep_limp = False
check('lives: after the title a new game has 5 lives again (and full walking speed)', mem.ram[0x7F00] == 5 and zp('timeup') == 0 and mem.ram[0x7F8B] == 0)

# ---- 8b2. traps: pressure plates (two drop a chip, one shoots a dart) ----------------------------
def call_sub(label, a=0, x=0, y=0):
    _saved = (mpu.pc, mpu.sp, mpu.a, mpu.x, mpu.y, mpu.p)
    mpu.pc = labels[label]; sp0 = mpu.sp; mpu.a, mpu.x, mpu.y = a, x, y
    mpu.memory[0x100 + sp0] = (0x1233 >> 8); mpu.memory[0x100 + ((sp0 - 1) & 255)] = 0x1233 & 255
    mpu.sp = (sp0 - 2) & 255
    steps = 0
    while mpu.pc != 0x1234 and steps < 200000:
        mpu.step(); steps += 1
    mpu.pc, mpu.sp, mpu.a, mpu.x, mpu.y, mpu.p = _saved


def plates():
    return [mem.ram[labels['rm_plate'] + i] for i in range(NR)], \
        [mem.ram[labels['rm_pcol'] + i] for i in range(NR)], [mem.ram[labels['rm_prow'] + i] for i in range(NR)]


_pk, _pc, _pr = plates()
check('plates: rooms 0 and 2 drop a chip (kind 1) at their tables\' spot, room 8 shoots a dart (kind 2), no other room has one',
      [i for i in range(NR) if _pk[i]] == [0, 2, 8] and _pk[0] == 1 and _pk[2] == 1 and _pk[8] == 2
      and (_pc[0], _pr[0]) == (26, 10) and (_pc[2], _pr[2]) == (24, 22))
check('plates: room 0 has the plate in its bottom floor (col 10), none of its chips there yet',
      tile(10, 23) == 33 and tile(26, 10) == 0)
setzp('hero_x', 36); setzp('hero_y', 168); setzp('hstate', 0); setzp('rob_x', 100)
run(2)
check('plates: standing on it uses it up (plain floor) and a chip starts to materialize on floor 11 (stage glyph 124); the hero is not hurt',
      tile(10, 23) == 1 and tile(26, 10) == 124 and mem.ram[0x7F00] == 5 and zp('chips') == 0, (tile(10, 23), tile(26, 10)))
check('plates: the chip blip plays', mem.ram[0xD201] == 0xA8 or zp('snd_t') > 0, hex(mem.ram[0xD201]))
_seq = []
for _ in range(40):
    run(1)
    if not _seq or _seq[-1] != tile(26, 10):
        _seq.append(tile(26, 10))
check('plates: it condenses through stages 124, 125, 126 into the chip (5), each about 9 frames, and is not collectible before', _seq == [124, 125, 126, 5], _seq)
check('plates: it only works once and the chip stays', tile(10, 23) == 1 and tile(26, 10) == 5)
# leaving the room in the middle of it (change_room calls finish_mat): the chip is complete, not stuck half way
mem.ram[0x8000 + 10 * 40 + 26] = 125
mem.ram[0x7F89] = 2; mem.ram[0x7F8A] = 5
call_sub('finish_mat')
check('plates: leaving mid-way completes the chip (finish_mat)', tile(26, 10) == 5 and mem.ram[0x7F89] == 0, (tile(26, 10), mem.ram[0x7F89]))
check('plates: the total of chips needed counts the two released ones (15 + 2)', mem.ram[labels['TOTAL_CHIPS']] == 17 if 'TOTAL_CHIPS' in labels else True)

# the dart, in room 8 (plate col 14 on floor 11)
setzp('hero_x', 4); setzp('hero_y', 72); setzp('hstate', 0)
call_sub('change_room', a=8)
setzp('rob_x', 40); setzp('rob_y', 120)
mem.ram[0x7F00] = 5
check('dart: room 8 has the plate at (14, 11)', zp('room') == 8 and tile(14, 11) == 33, (zp('room'), tile(14, 11)))
setzp('hero_x', 52); setzp('hero_y', 72); setzp('hstate', 0)
run(1, DOWN)
check('dart: the plate shoots it from the right edge; the bar of floor 11 is hidden',
      mem.ram[0x7F01] in (153, 150, 156) and mem.ram[0x9300 + 32 + 76] & 0x0C == 0x0C and mem.ram[0x9300 + 32 + 77] & 0x0C == 0x0C
      and mem.ram[0x9300 + 32 + 95] & 0x0C == 0, (mem.ram[0x7F01], hex(mem.ram[0x9300 + 32 + 95])))
_sn0 = (mem.ram[0xD200], mem.ram[0xD201])
_sn = []
_xs = []
for _ in range(45):
    run(1, DOWN)
    _xs.append(mem.ram[0x7F01])
    _sn.append((mem.ram[0xD200], mem.ram[0xD201]))
check('dart: the shot is a laser: a tone (AUDC $AC) sweeping down in pitch, AUDF +7 every frame for 10 frames, then silent',
      all(v[1] == 0xAC and v[0] == 13 + 7 * (i + 1) for i, v in enumerate(_sn[:8])) and _sn0 == (13, 0xAC) and _sn[8][1] == 0 and _sn[8][0] == 76,
      [_sn0] + _sn[:10])
check('dart: it flies left 3 clocks per frame and never touches a ducking hero',
      _xs[0] < 156 and all(_xs[i] - _xs[i + 1] == 3 for i in range(10) if _xs[i + 1]) and mem.ram[0x7F00] == 5
      and zp('hero_x') == 52, (_xs[:6], mem.ram[0x7F00]))
run(14, DOWN)
check('dart: it is gone at the other edge, rows cleared, the bar is back (missile 1 bits 3-2 at row 95)',
      mem.ram[0x7F01] == 0 and mem.ram[0x9300 + 32 + 76] & 0x0C == 0 and mem.ram[0x9300 + 32 + 77] & 0x0C == 0
      and mem.ram[0x9300 + 32 + 95] & 0x0C == 0x0C, (mem.ram[0x7F01], hex(mem.ram[0x9300 + 32 + 95])))
# standing up in its way costs a life
mem.ram[0x8000 + 11 * 40 + 14] = 33
setzp('hero_x', 52); setzp('hero_y', 72); setzp('hstate', 0)
run(2)
for _ in range(45):
    run(1)
check('dart: it hits a standing hero (one life lost, back at the room start, dart gone)',
      mem.ram[0x7F00] == 4 and mem.ram[0x7F01] == 0 and (zp('hero_x'), zp('hero_y')) == (8, 168), (mem.ram[0x7F00], state()))
# leaving the room mid-flight cancels it
mem.ram[0x8000 + 11 * 40 + 14] = 33
setzp('hero_x', 52); setzp('hero_y', 72); setzp('hstate', 0)
run(2, DOWN)
call_sub('change_room', a=9)
check('dart: changing room cancels a dart in flight and puts the bar back',
      mem.ram[0x7F01] == 0 and mem.ram[0x9300 + 32 + 76] & 0x0C == 0 and mem.ram[0x9300 + 32 + 95] & 0x0C == 0x0C)
setzp('hero_x', 8); setzp('hero_y', 168); setzp('hstate', 0)
call_sub('change_room', a=0)
mem.ram[0x7F00] = 5

# ---- 8b2b. a fall of more than a level: half speed and a grunt ----------------------------------------------------
def fall_from(y, x=70, fy=None):
    """Put the hero in the air at y on room 0 (floor 23 is y 168) with nothing below until the floor, let him land."""
    setzp('hero_x', x); setzp('hero_y', y); setzp('hstate', 1); setzp('jcnt', 0); setzp('jmode', 0)
    mem.ram[0x7F8C] = y if fy is None else fy
    for _ in range(80):
        run(1)
        if zp('hstate') == 0:
            break
    return zp('hero_y')

keep_limp = True
_sv = {n: zp(n) for n in ('hero_x', 'hero_y', 'hero_dir', 'hstate', 'jmode', 'jcnt', 'rob_x', 'rob_y', 'anim')}
mem.ram[0x7F8B] = 0
_ly = fall_from(120)
check('fall: dropping one level (48 scanlines) does nothing', mem.ram[0x7F8B] == 0 and _ly == 168, (mem.ram[0x7F8B], _ly))
_saved_tiles = {}
for _r in (6, 11, 17):                    # open the floors under column 17 so there is a drop of several levels
    for _c in range(15, 22):
        _saved_tiles[(_r, _c)] = mem.ram[0x8000 + _r * 40 + _c]
        mem.ram[0x8000 + _r * 40 + _c] = 0
mem.ram[0x7F8B] = 0
_ly = fall_from(28)
check('fall: dropping several levels limps him and grunts (low noise)',
      mem.ram[0x7F8B] == 1 and _ly == 168 and mem.ram[0xD201] == 0x8B and mem.ram[0xD200] == 0xF8, (mem.ram[0x7F8B], _ly, hex(mem.ram[0xD200]), hex(mem.ram[0xD201])))
mem.ram[0x7F8B] = 0
_ly = fall_from(150, fy=200)             # landing higher than the take-off (on top of a block)
check('fall: landing higher than the take-off (jumping up onto a block) does not limp', mem.ram[0x7F8B] == 0, (mem.ram[0x7F8B], _ly))
mem.ram[0x7F8B] = 1
setzp('hero_x', 20); setzp('hero_y', 168); setzp('hstate', 0)
run(2)
_x0 = zp('hero_x')
run(40, RIGHT)
_dx = zp('hero_x') - _x0
check('fall: limping he walks at half speed (20 pixels in 40 frames)', 18 <= _dx <= 22, _dx)
mem.ram[0x7F8B] = 0
setzp('hero_x', 20); run(2)
_x0 = zp('hero_x')
run(40, RIGHT)
check('fall: normal speed is 40 pixels in 40 frames', zp('hero_x') - _x0 == 40, zp('hero_x') - _x0)
mem.ram[0x7F8B] = 1
call_sub('respawn_hero')
check('fall: losing a life (respawn) clears the limp', mem.ram[0x7F8B] == 0, mem.ram[0x7F8B])
for (_r, _c), _v in _saved_tiles.items():
    mem.ram[0x8000 + _r * 40 + _c] = _v
for _n, _v in _sv.items():
    setzp(_n, _v)
keep_limp = False
mem.ram[0x7F8B] = 0

# ---- 8b3. the shooting enemies of rooms 5, 9 and 11: two shots per visit, along their own floor towards the hero ----------
def shots_in(frames, hero_x, hero_y):
    """Run with the enemy moving; count the shots that start (dart_x goes 0 -> something) and note their direction."""
    n, last, dirs = 0, 0, []
    for _ in range(frames):
        setzp('hero_x', hero_x); setzp('hero_y', hero_y); setzp('hstate', 0); setzp('jmode', 0)
        run(1, freeze_robot=False)
        x = mem.ram[0x7F01]
        if x and not last:
            n += 1
            dirs.append(mem.ram[0x7F04])
        last = x
    return n, dirs


for _room, _floor_y in ((5, 120), (6, 120), (9, 72), (11, 168)):
    call_sub('change_room', a=_room)
    mem.ram[0x7F00] = 5
    # the hero on another floor (never hit), left of the enemy: both shots fly left
    _hy = 168 if _floor_y != 168 else 120
    _n, _d = shots_in(700, 10, _hy)
    if _room in (6, 9):                              # room 9's drone and room 6's robot never run out of shots
        check(f'shooters: room {_room}: it keeps firing (4 or more shots in 700 frames, all flying left, at its normal pace)',
              _n >= 4 and all(v == 0xFD for v in _d) and mem.ram[0x7F00] == 5 and mem.ram[0x7F87] == 0xFF, (_n, _d, mem.ram[0x7F87]))
        _n2, _ = shots_in(700, 10, _hy)
        check(f'shooters: room {_room}: ... and still firing 700 frames later', _n2 >= 4, _n2)
        call_sub('change_room', a=0)
        run(3)
        call_sub('change_room', a=_room)
        _n3, _d3 = shots_in(700, 150, _hy)
        check(f'shooters: room {_room}: coming back it fires again, flying right at a hero on its right', _n3 >= 4 and all(v == 3 for v in _d3), (_n3, _d3))
        continue
    check(f'shooters: room {_room}: the enemy fires exactly twice per visit, flying left at a hero on its left',
          _n == 2 and _d == [0xFD, 0xFD] and mem.ram[0x7F00] == 5, (_n, _d, mem.ram[0x7F00]))
    _n2, _ = shots_in(300, 10, _hy)
    check(f'shooters: room {_room}: and no more after that', _n2 == 0, _n2)
    # leaving and coming back deals two shots again; a hero on its right gets them flying right
    call_sub('change_room', a=0)
    run(3)
    call_sub('change_room', a=_room)
    _n3, _d3 = shots_in(700, 150, _hy)
    check(f'shooters: room {_room}: coming back, two more shots, flying right at a hero on its right',
          _n3 == 2 and _d3 == [3, 3], (_n3, _d3))
# the shot hits a standing hero on the enemy's floor, not one who ducks or jumps
call_sub('change_room', a=5)
mem.ram[0x7F00] = 5
setzp('rob_x', 120)
_n, _ = shots_in(400, 20, 120)
check('shooters: a standing hero on the enemy\'s floor is hit (a life lost)', mem.ram[0x7F00] < 5, mem.ram[0x7F00])
call_sub('change_room', a=0); run(3); call_sub('change_room', a=5)
mem.ram[0x7F00] = 5
_hit = False
for _ in range(500):
    setzp('hero_x', 20); setzp('hero_y', 120); setzp('hstate', 0)
    run(1, DOWN, freeze_robot=False)
check('shooters: a ducking hero is not hit', mem.ram[0x7F00] == 5, mem.ram[0x7F00])
call_sub('change_room', a=3)
mem.ram[0x7F00] = 5
_n, _ = shots_in(700, 10, 120)
check('shooters: room 3 (not a shooter) never fires', _n == 0, _n)
call_sub('change_room', a=0)
mem.ram[0x7F00] = 5

# the lift-only floors, and the extra terminals
R_ = lambda i: bytes(mem.ext[i // RPB][(i % RPB) * 960:(i % RPB) * 960 + 960])
def ladder_at(i, col, r0, r1):
    rb = R_(i)
    return all(rb[r * 40 + col] == 2 for r in range(r0, r1 + 1))
check('layout: ladders removed where the lift covers the same floors (rooms 2,3,4,5,6,8,10,11,12)',
      not ladder_at(2, 24, 6, 10) and not ladder_at(3, 8, 11, 16) and not ladder_at(4, 20, 11, 16)
      and not ladder_at(5, 6, 11, 16) and not ladder_at(6, 20, 6, 10) and not ladder_at(8, 8, 11, 16)
      and not ladder_at(10, 8, 17, 22) and not ladder_at(11, 8, 11, 16) and not ladder_at(12, 22, 6, 10))
check('layout: ladders elsewhere kept (room 0 p2, room 1 p1, room 6 p1)',
      ladder_at(0, 30, 17, 22) and ladder_at(1, 34, 11, 16) and ladder_at(6, 16, 11, 16))
check('layout: rm_call marks exactly rooms 6, 10 and 12, and each has a terminal on the top and one on the bottom floor, the lift reaching stop 0 above',
      [i for i in range(NR) if mem.ram[labels['rm_call'] + i]] == [6, 10, 12]
      and all(R_(i)[40 * 4 + c] == 19 and R_(i)[40 * 5 + c] == 31 and R_(i)[40 * 6 + c] == 1 for i, c in ((6, 12), (10, 26), (12, 12)))
      and all(R_(i)[40 * 21 + c] == 19 and R_(i)[40 * 22 + c] == 31 and R_(i)[40 * 23 + c] == 1 for i, c in ((6, 11), (10, 26), (12, 10)))
      and all(mem.ram[labels['rm_lhi'] + i] == 0 for i in (6, 10, 12)))
def has(i, tid):
    return sum(R_(i)[40 + k] == tid for k in range(920))
check('layout: terminals (monitor tile 19) with two gate columns in rooms 1, 2, 9, 11 (plus two half-width call terminals each in rooms 6, 10 and 12) and nowhere else',
      all(has(i, 19) == {1: 1, 2: 1, 9: 1, 11: 1, 6: 2, 10: 2, 12: 2}.get(i, 0) for i in range(NR) if i != 13)
      and all(has(i, 21) + has(i, 22) >= 8 for i in (1, 2, 9, 11)))

# ---- 8c. lifts ---------------------------------------------------------------
def p3_rows(y):
    return bytes(mem.ram[0x9700 + 32 + y: 0x9700 + 32 + y + 4])


def lift():
    return dict(x=zp('lift_x'), y=zp('lift_y'), idx=zp('lift_idx'), tgt=zp('lift_tgt'))


run(2)
check('room 0 lift starts at the bottom stop (x=96, y=184, stop 3)',
      (zp('lift_x'), zp('lift_y'), zp('lift_idx')) == (96, 184, 3), lift())
check('shaft: hole in floor 17, floor 23 whole, rails on both sides',
      tile(24, 17) == 18 and tile(27, 17) == 18 and tile(23, 17) == 1 and tile(28, 17) == 1
      and tile(23, 18) == 4 and tile(28, 18) == 17 and all(tile(c, 23) in (1, 33) for c in range(40)))
check('room 0 shaft interior is all dark backdrop (18), rows 17-22 x cols 24-27',
      all(tile(c, r) == 18 for r in range(17, 23) for c in range(24, 28)))
check('shaft backdrop stops at the floor below and at the rails',
      all(tile(c, 23) == 1 for c in range(24, 28)) and tile(23, 20) == 4 and tile(28, 20) == 17)
check('lift drawn on player 3: HPOS, double width, colour, shape',
      mem.ram[0xD003] == 144 and mem.ram[0xD00B] == 1 and mem.ram[0x02C3] == 0x0C
      and p3_rows(184) == bytes([0xFF, 0xFF, 0x7E, 0x3C]),
      (mem.ram[0xD003], mem.ram[0xD00B], p3_rows(184).hex()))

setzp('hero_x', 100); setzp('hero_y', 168); setzp('hstate', 0)
run(3)
check('standing on the lift at the bottom stop is steady', (zp('hero_y'), zp('hstate')) == (168, 0), state())
run(40, UP)
check('up: lift rises to the floor-17 stop carrying the hero',
      (zp('lift_y'), zp('hero_y'), zp('hstate'), zp('lift_idx')) == (136, 120, 0, 2),
      (lift(), state()))
check('old platform rows erased, new ones drawn',
      p3_rows(184) == bytes(4) and p3_rows(136) == bytes([0xFF, 0xFF, 0x7E, 0x3C]))
run(10, UP)
check('already at the top stop: up does nothing', (zp('lift_y'), zp('hero_y')) == (136, 120), (lift(), state()))
run(40, RIGHT)
check('hero walks off the lift onto floor 17', (zp('hero_x'), zp('hero_y'), zp('hstate')) == (140, 120, 0), state())
check('lift stays where it was left', zp('lift_y') == 136, lift())
run(36, LEFT)
check('hero walks back over the hole and is held up by the platform',
      (zp('hero_x'), zp('hero_y'), zp('hstate')) == (104, 120, 0), state())
run(40, DOWN)
check('down: lift returns to the bottom stop with the hero',
      (zp('lift_y'), zp('hero_y'), zp('lift_idx')) == (184, 168, 3), (lift(), state()))

# a falling hero lands on a lift that is flush with the floor above the hole
setzp('lift_y', 136); setzp('lift_idx', 2); setzp('lift_tgt', 2)
setzp('hero_x', 100); setzp('hero_y', 118); setzp('hstate', 1); setzp('jcnt', 0); setzp('jmode', 0)
run(3)
check('falling hero lands on the lift', (zp('hero_y'), zp('hstate')) == (120, 0), state())
setzp('hero_y', 119); setzp('hstate', 1); setzp('jcnt', 0)
run(3)
check('feet 1 scanline into the platform snap the hero up onto it',
      (zp('hero_y'), zp('hstate')) == (120, 0), state())

# with the lift away, the open hole drops the hero to the bottom floor
setzp('lift_y', 184); setzp('lift_idx', 3); setzp('lift_tgt', 3)
setzp('hero_x', 100); setzp('hero_y', 120); setzp('hstate', 0)
run(40)
check('hero over an empty shaft falls to the bottom', (zp('hero_y'), zp('hstate')) == (168, 0), state())

# only the rider can call the lift
setzp('lift_y', 136); setzp('lift_idx', 2); setzp('lift_tgt', 2)
setzp('hero_x', 20); setzp('hero_y', 168); setzp('hstate', 0)
run(10, UP)
check('lift ignores up when nobody is riding it', zp('lift_y') == 136, lift())

# room 1: its own shaft (floor 17 <-> floor 11)
setzp('hero_x', 140); setzp('hero_y', 168); setzp('hstate', 0)
run(30, RIGHT)
run(2)
check('walked into room 1', zp('room') == 1, state())
check('room 1 lift initialised (x=112, bottom stop 2 at y=136, HPOS)',
      (zp('lift_x'), zp('lift_y'), zp('lift_idx'), mem.ram[0xD003]) == (112, 136, 2, 160), lift())
check('room 1 shaft: hole in floor 11, rails beside it',
      tile(28, 11) == 18 and tile(31, 11) == 18 and tile(27, 12) == 4 and tile(32, 12) == 17
      and tile(27, 11) == 1 and tile(32, 11) == 1)
setzp('hero_x', 116); setzp('hero_y', 120); setzp('hstate', 0)
run(2)
run(40, UP)
check('room 1 ride up to floor 11', (zp('lift_y'), zp('hero_y'), zp('lift_idx')) == (88, 72, 1), (lift(), state()))

# room 2: a long shaft with three stops (floors 17, 11, 6)
run(2)
setzp('hero_x', 140)
run(30, RIGHT)
run(2)
check('walked into room 2 on floor 11', (zp('room'), zp('hero_y')) == (2, 72), state())
check('room 2 lift: x=56, stops 0-2, starts at 2 (y=136)',
      (zp('lift_x'), zp('lift_hi'), zp('lift_lo'), zp('lift_y')) == (56, 0, 2, 136), lift())
check('room 2 shaft cut through floors 6 and 11',
      all(tile(c, 6) == 18 and tile(c, 11) == 18 for c in range(14, 18)) and tile(14, 17) == 1
      and all(tile(c, r) == 18 for r in range(6, 17) for c in range(14, 18)))
setzp('hero_x', 60)
run(30)
check('hero drops down the open shaft onto the lift', (zp('hero_y'), zp('hstate')) == (120, 0), state())
run(100, UP)
check('holding up rides through floor 11 to floor 6',
      (zp('lift_y'), zp('hero_y'), zp('lift_idx')) == (48, 32, 0), (lift(), state()))
run(10, UP)
check('top stop reached: lift stops', zp('lift_y') == 48, lift())
run(120, DOWN)
check('holding down rides all the way back to the bottom',
      (zp('lift_y'), zp('hero_y'), zp('lift_idx')) == (136, 120, 2), (lift(), state()))

# ---- 8d. lifts go back to the bottom stop when you leave -------------------------------
run(100, UP)
check('room 2 lift sent to the top stop (setup)', (zp('lift_idx'), zp('lift_y'), zp('hero_y')) == (0, 48, 32), (lift(), state()))
run(70, LEFT)
run(2)
check('walked back to room 1', zp('room') == 1, state())
check('room 1 lift is at its bottom stop (floor 17, y=136)',
      (zp('lift_idx'), zp('lift_y')) == (2, 136), lift())
run(16, RIGHT)
run(2)
check('back in room 2', zp('room') == 2, state())
check('room 2 lift went back to its bottom stop (y=136) while we were away, so it can never be stranded up there',
      (zp('lift_idx'), zp('lift_y'), mem.ram[0xD003]) == (2, 136, 104), lift())
# dying also puts the lift back
setzp('hero_x', 60); setzp('hero_y', 32); setzp('hstate', 0)
run(3)
setzp('lift_tgt', 0); setzp('lift_idx', 0); setzp('lift_y', 48)
setzp('hero_x', 70); setzp('hero_y', 136 - 16); setzp('hstate', 0)
setzp('rob_x', 70); setzp('rob_y', 120)
mem.ram[labels['rm_ry'] + 2] = 120
run(3, 0, freeze_robot=False)
check('dying puts the room\'s lift back at its bottom stop',
      (zp('lift_idx'), zp('lift_tgt'), zp('lift_y')) == (2, 2, 136), lift())

# ---- 9. all chips collected ---------------------------------------------------------------
mem.ram[0x8000 + 22 * 40 + 20] = 5              # put a chip back
setzp('chips', 16)
setzp('hero_x', 76)
setzp('hero_y', 168)
setzp('hstate', 0)
setzp('rob_x', 0)
setzp('rob_y', 0)
mem.ram[0x02C8] = 0
run(12, RIGHT)
bg = set()
for _ in range(20):
    run(1)
    bg.add(mem.ram[0x02C8])
check('collecting the last chip no longer ends the game (it unlocks the lock instead)',
      zp('chips') == 17 and bg == {0}, (zp('chips'), sorted(bg)[:6]))

# ---- 9. switch and gate puzzle (room 1) --------------------------------------------
def restart_game():
    setzp('m1', 0); setzp('m0', 0); setzp('s1', 0); setzp('s0', 1); setzp('tick', 1)
    run(60)
    run(6, 0, trig=True)
    through_title()
    run(40)                 # new game copies all 13 pristine rooms back first


def enter_room_1():
    setzp('hero_x', 140); setzp('hero_y', 168); setzp('hstate', 0)
    run(30, RIGHT)
    run(2)


GATE_CELLS = [(c, r) for c in (22, 34) for r in range(2, 6)]
TERM = [(37, 9), (38, 9), (37, 10), (38, 10)]      # the terminal: monitor above, keyboard and desk below
restart_game()
check('puzzle: restart gives room 0 again', zp('room') == 0, state())
enter_room_1()
check('puzzle: in room 1 two gates stand on cols 22 and 34 (rows 2-5), one each side of the chip, '
      'and the terminal (off) at cols 37-38, rows 9-10',
      zp('room') == 1 and all(tile(c, r) == 21 for c, r in GATE_CELLS) and [tile(c, r) for c, r in TERM] == [19, 29, 31, 32],
      [tile(c, r) for c, r in TERM])
check('puzzle: the chip between the gates (30,5) is still there, closed in',
      tile(30, 5) == 5)
check('puzzle: the gate is solid, the switch is an item, trace glyphs have no flags',
      mem.ram[labels['tileflags'] + 21] == 1 and mem.ram[labels['tileflags'] + 22] == 1
      and mem.ram[labels['tileflags'] + 23] == 0 and mem.ram[labels['tileflags'] + 24] == 0
      and mem.ram[labels['tileflags'] + 19] == 8 and mem.ram[labels['tileflags'] + 20] == 0
      and mem.ram[labels['tileflags'] + 29] == 8 and mem.ram[labels['tileflags'] + 30] == 0
      and mem.ram[labels['tileflags'] + 31] == 0 and mem.ram[labels['tileflags'] + 32] == 0)
setzp('hero_x', 70); setzp('hero_y', 32); setzp('hstate', 0)
run(60, RIGHT)
check('puzzle: the closed gate stops the hero (he stays left of col 22)',
      70 < zp('hero_x') <= 80, state())
setzp('hero_x', 148); setzp('hero_y', 32); setzp('hstate', 0)
run(60, LEFT)
check('puzzle: coming from the right, the second gate (col 34) stops him on the top floor',
      140 <= zp('hero_x') <= 150, state())
setzp('hero_x', 148); setzp('hero_y', 72); setzp('hstate', 0)
run(2)
check('puzzle: touching the terminal lights its monitor and starts the fade of both gates (still solid for now)',
      [tile(c, r) for c, r in TERM] == [20, 30, 31, 32] and zp('gate_i') >= 1 and all(tile(c, r) in (21, 22) for c, r in GATE_CELLS),
      [tile(c, r) for c, r in TERM] + [zp('gate_i')])
seen = set()
zaps = []
import random as _rnd
_rnd.seed(5)
for _ in range(90):
    mem.ram[0xD20A] = _rnd.randrange(256)       # POKEY RANDOM
    run(1)
    seen |= {tile(c, r) for c in (22, 34) for r in range(2, 6)}
    zaps.append((mem.ram[0xD201], mem.ram[0xD200]))
check('puzzle: the gate phases out through the fading glyphs 22, 23 and 24 before it is gone',
      {21, 22, 23, 24, 0} <= seen | {21}, sorted(seen))
_live = [z for z in zaps[:50] if z[0]]
check('sound: crackle while the gate fades - noise/buzz distortion, audible, random pitch >= 8',
      len(_live) >= 45 and all((c & 0xE0) in (0x80, 0xC0) and 0 < (c & 15) <= 11 and f >= 8 for c, f in _live)
      and len({f for c, f in _live}) > 10 and {c & 0xE0 for c, f in _live} == {0x80, 0xC0},
      _live[:6])
_vols = [c & 15 for c, f in zaps if c]
check('sound: volume dies away as the fade goes on', _vols[0] > _vols[-1] and _vols[-1] <= 4, (_vols[0], _vols[-1]))
check('sound: silent once the gate is gone', zaps[-1][0] == 0 and mem.ram[0xD201] == 0, hex(mem.ram[0xD201]))
check('sound: POKEY initialised (SKCTL 3, AUDCTL 0)', mem.ram[0xD20F] == 3 and mem.ram[0xD208] == 0)
check('puzzle: after the fade every gate tile is gone and the fade has ended',
      all(tile(c, r) == 0 for c, r in GATE_CELLS) and zp('gate_i') == 0
      and sum(1 for i in range(960) if 21 <= mem.ram[0x8000 + i] <= 24) == 0)
setzp('hero_x', 70); setzp('hero_y', 32); setzp('hstate', 0)
run(60, RIGHT)
check('puzzle: with the gate open the hero walks through', zp('hero_x') > 100, state())
setzp('hero_x', 148); setzp('hero_y', 32); setzp('hstate', 0)
run(80, LEFT)
check('puzzle: and from the right through the second gate to the chip', zp('hero_x') < 130, state())
setzp('hero_x', 2); setzp('hero_y', 168); setzp('hstate', 0)
run(20, LEFT)
run(2)
check('puzzle: left the room (to room 0)', zp('room') == 0, state())
enter_room_1()
check('puzzle: the open gate and the lit switch are remembered when returning',
      zp('room') == 1 and [tile(c, r) for c, r in TERM] == [20, 30, 31, 32] and all(tile(c, r) == 0 for c, r in GATE_CELLS),
      [tile(c, r) for c, r in GATE_CELLS] + [tile(38, 10)])
# leaving in the middle of a fade finishes it, so the saved map has no half-gate
restart_game()
enter_room_1()
setzp('hero_x', 148); setzp('hero_y', 72); setzp('hstate', 0)
run(14)
check('sound: crackling mid-fade', mem.ram[0xD201] & 0xE0 in (0x80, 0xC0) and mem.ram[0xD201] & 15 > 0, hex(mem.ram[0xD201]))
check('puzzle: mid-fade the gate is a fading tile', 22 <= tile(22, 3) <= 24 or tile(22, 3) == 21, tile(22, 3))
setzp('hero_x', 2); setzp('hero_y', 168); setzp('hstate', 0)
run(20, LEFT)
run(2)
enter_room_1()
check('sound: leaving the room mid-fade silences it', mem.ram[0xD201] == 0, hex(mem.ram[0xD201]))
check('puzzle: leaving mid-fade finishes it (gate gone when coming back, none left half-faded)',
      all(tile(c, r) == 0 for c, r in GATE_CELLS) and zp('gate_i') == 0,
      [tile(c, r) for c, r in GATE_CELLS])
restart_game()
enter_room_1()
check('puzzle: a new game closes the gate and resets the switch from the pristine copy',
      zp('room') == 1 and [tile(c, r) for c, r in TERM] == [19, 29, 31, 32] and all(tile(c, r) == 21 for c, r in GATE_CELLS),
      [tile(c, r) for c, r in GATE_CELLS] + [tile(38, 10)])
check('puzzle: a new game also restores collected chips in the maps',
      sum(1 for i in range(40, 960) if mem.ram[0x8000 + i] == 5) == 5)      # (the info row, row 0, holds the chip icon)

DL_LO, DL_HI = 0x00, 0x84
# ---- 10. room 3: the vault door and the lock-picking mini game ----------------------
restart_game()
check('lock: a new game starts with the exit locked and level 0', zp('lock_st') == 0 and zp('level') == 0)


def enter_room_3():
    for r in (1, 2, 3):
        setzp('hero_x', 140); setzp('hero_y', 168); setzp('hstate', 0)
        run(30, RIGHT)
        run(2)
    assert zp('room') == 3, state()


enter_room_3()
check('room 3: padlock tiles on the exit (col 39, rows 21-22), no chips, bottom floor whole',
      tile(39, 21) == 25 and tile(39, 22) == 26 and sum(1 for i in range(40, 960) if mem.ram[0x8000 + i] == 5) == 0
      and all(tile(c, 23) == 1 for c in range(40)), (tile(39, 21), tile(39, 22)))
check('room 3: padlock tiles are plain background for the engine (no flags)',
      all(mem.ram[labels['tileflags'] + i] == 0 for i in (25, 26, 27, 28)))
check('room 3: its scanner runs and robot exist (tables cover 4 rooms)',
      mem.ram[labels['rm_ry'] + 3] == 17 * 8 - 16 and mem.ram[labels['rm_lon'] + 3] == 1)

# locked: without all chips the exit stays shut, only a buzz
setzp('chips', 16)
setzp('hero_x', 151); setzp('hero_y', 168); setzp('hstate', 0)
run(4, RIGHT)
check('lock: with 16 of 17 chips pressing into the exit only buzzes (no mini game)',
      mem.ram[0x022F] == 0x3E and zp('room') == 3 and mem.ram[0xD201] == 0xAA
      and mem.ram[0xD200] == 0xF0 and zp('snd_t') > 0,
      (hex(mem.ram[0x022F]), hex(mem.ram[0xD201]), zp('snd_t')))
run(20)
check('lock: the buzz stops by itself and the hero stays in the room', mem.ram[0xD201] == 0 and zp('room') == 3)
setzp('hero_x', 151); setzp('hero_y', 120); setzp('hstate', 0)
setzp('chips', 17)
run(4, RIGHT)
check('lock: on an upper floor the right edge is just a wall (no mini game even with all chips)',
      mem.ram[0x022F] == 0x3E and mem.ram[0x0231] == 0x84, hex(mem.ram[0x0231]))

# --- open the mini game with all chips on the bottom floor
setzp('hero_x', 151); setzp('hero_y', 168); setzp('hstate', 0)
auto_brief = False
run(10, RIGHT)
run(10)
_bbm, _btab, _bbg, _ = gencut.brief_parts()
check('lock briefing: scene 3 is up before the mini game (screen on, 150 lines at $4010, tables and background in $8800-$8B00)',
      brief_up() and bytes(mem.ram[0x4010:0x4010 + 150 * 40]) == _bbm[16:]
      and bytes(mem.ram[0x8800:0x8800 + 150]) == _btab[0:150] and bytes(mem.ram[0x8900:0x8900 + 150]) == _btab[0x100:0x100 + 150]
      and bytes(mem.ram[0x8A00:0x8A00 + 150]) == _btab[0x200:0x200 + 150] and mem.ram[0x8B00] == _bbg,
      (brief_up(), hex(mem.ram[0x022F])))
_dl = bytes(mem.ram[0x8C00:0x8C00 + 8])
check('lock briefing: display list = 3 blanks + 16 extra blank lines, LMS $4010 ...',
      _dl == bytes([0x70, 0x70, 0x70, 0x70, 0x70, 0x4E, 0x10, 0x40]), _dl.hex())
run(30)
check('lock briefing: it stays up while fire is not pressed', brief_up() and mem.ram[0x0231] == 0x8C and mem.ram[0x02F4] != 0x60)
auto_brief = True
through_brief()
check('lock: all chips + bottom-floor edge starts the mini game (own display list and charset)',
      mem.ram[0x0230] == 0x00 and mem.ram[0x0231] == 0x8C and mem.ram[0x02F4] == 0x60,
      (hex(mem.ram[0x0230]), hex(mem.ram[0x0231]), hex(mem.ram[0x02F4])))
check('lock: shadow colours set for the mini game (green, brass, black, steel, background)',
      (mem.ram[0x02C4], mem.ram[0x02C5], mem.ram[0x02C6], mem.ram[0x02C7], mem.ram[0x02C8]) ==
      (0xC8, 0x08, 0x00, 0x0E, 0x02))
msc = bytes(mem.ram[0x8800:0x8800 + 960])
open(os.path.join(os.path.dirname(XEX), 'lock_screen.bin'), 'wb').write(
    msc + bytes(mem.ram[0x6000:0x6400]) + bytes([mem.ram[a] for a in (0x02C4, 0x02C5, 0x02C6, 0x02C7, 0x02C8)]))
check('lock: mini screen has the brass body, the five pin slots and the track',
      all(msc[2 * 40 + c] in (1, 5, 12 | 0x80) for c in range(4, 36)) and msc[4 * 40 + 6] == 4 and msc[17 * 40 + 4] in (2, 3)
      and all(msc[3 * 40 + 6 + 6 * i] == 6 for i in range(5)) and msc[9 * 40 + 6] == 0x88 and msc[9 * 40 + 7] == 0x89)
check('lock: room players and scanner bars hidden (HPOS 0), needle is missile 3 (rows 128-167)',
      all(mem.ram[a] == 0 for a in (0xD000, 0xD001, 0xD002, 0xD003, 0xD004, 0xD005, 0xD006))
      and all(mem.ram[0x9300 + 32 + y] & 0xC0 == 0xC0 for y in range(128, 168))
      and mem.ram[0x9300 + 32 + 127] & 0xC0 == 0 and mem.ram[0x9300 + 32 + 168] & 0xC0 == 0
      and mem.ram[0xD01D] == 3 and mem.ram[0x022F] == 0x3E)   # (players and missiles enabled: the needle shows)

# the trigger is still held from the jump key: a held trigger must not count
t0 = zp('lk_pin')
run(10, 0, trig=True)
check('lock: a trigger held since before the mini game does not count as a press',
      zp('lk_pin') == 0 and zp('lk_x') > 0 and mem.ram[0xD007] == 64 + zp('lk_x'),
      (zp('lk_pin'), zp('lk_x')))
run(2)


def zone():
    return zp('lk_zlo'), zp('lk_zhi')


def sweep_check():
    xs = []
    for _ in range(300):
        run(1)
        xs.append(zp('lk_x'))
    return xs


xs = sweep_check()
check('lock: the needle sweeps the whole track and turns round at both ends (0..126)',
      min(xs) == 0 and max(xs) == 126 and len(set(xs)) > 60, (min(xs), max(xs)))
step = [abs(xs[i + 1] - xs[i]) for i in range(len(xs) - 1)]
check('lock: pin 1 needle speed is 2 clocks per frame', set(step) <= {0, 2}, sorted(set(step)))
lo, hi = zone()
check('lock: pin 1 zone is 5 tiles wide, inside the track, drawn in green on the mini screen',
      hi - lo == 5 * 4 - 2 and 0 <= lo and hi <= 126
      and all(mem.ram[0x8800 + 17 * 40 + 4 + lo // 4 + k] == 3 for k in range(5))
      and mem.ram[0x8800 + 17 * 40 + 4 + lo // 4 - 1] in (2,) if lo >= 4 else True, (lo, hi))


def press_when(cond, limit=400):
    """Hold the trigger off, then press it for one frame on the first frame
    where cond() says so. Returns the needle position at the press."""
    for _ in range(limit):
        run(1)
        if cond():
            x = zp('lk_x')
            run(1, 0, trig=True)
            run(1)
            return x
    raise AssertionError('condition never met')


def in_zone():
    # the needle moves before the press registers: leave a frame of margin
    lo, hi = zone()
    s = zp('lk_spd')
    nxt = zp('lk_x') + (s if zp('lk_dir') == 0 else -s)
    return lo <= nxt <= hi and 0 < nxt < 126


def out_zone():
    lo, hi = zone()
    return zp('lk_x') > hi + 20 or zp('lk_x') + 20 < lo


run(1)
press_when(in_zone)
check('lock: a press inside the zone sets pin 1 (lamp lit, block green, next zone, click)',
      zp('lk_pin') == 1 and mem.ram[0x8800 + 3 * 40 + 6] == 7 and mem.ram[0x8800 + 5 * 40 + 6] == 10
      and mem.ram[0x8800 + 9 * 40 + 6] == 2, (zp('lk_pin'), mem.ram[0x8800 + 3 * 40 + 6]))
run(8)
check('lock: pin 2 has a 4-tile zone at 2 clocks/frame', zp('lk_spd') == 2
      and zone()[1] - zone()[0] == 4 * 4 - 2, (zp('lk_spd'), zone()))
run(6)
# miss on purpose
press_when(out_zone)
run(25)
check('lock: a miss drops every pin (lamps off, blocks back at rest) and restarts at pin 1',
      zp('lk_pin') == 0 and all(mem.ram[0x8800 + 3 * 40 + 6 + 6 * i] == 6 for i in range(5))
      and all(mem.ram[0x8800 + 9 * 40 + 6 + 6 * i] == 0x88 for i in range(5)) and zp('lk_spd') == 2,
      (zp('lk_pin'), zp('lk_spd')))
run(20)
check('lock: the red flash is over and the buzz stopped after a miss',
      mem.ram[0x02C8] == 0x02 and mem.ram[0xD201] == 0, (hex(mem.ram[0x02C8]), hex(mem.ram[0xD201])))
speeds = []
for k in range(5):
    speeds.append(zp('lk_spd'))
    run(8)
    press_when(in_zone, 800)
    run(30 if k < 4 else 0)
check('lock: five accurate presses pick the lock; speeds per pin were 2,2,3,3,4',
      speeds == [2, 2, 3, 3, 4], speeds)
run(70)
check('lock: success returns to the room: game display list, charset, colours and sprites restored',
      (mem.ram[0x0230], mem.ram[0x0231]) == (DL_LO, DL_HI) and mem.ram[0x02F4] == labels['charset'] >> 8
      and mem.ram[0x022F] == 0x3E and mem.ram[0x02C4] == 0x26 and mem.ram[0x02C5] == 0x96
      and mem.ram[0x02C6] == 0x00 and mem.ram[0x02C7] == 0x00 and mem.ram[0x02C8] == 0x02
      and mem.ram[0x02C3] == 0x0C and mem.ram[0xD00C] == 0x54 and mem.ram[0xD201] == 0,
      [hex(mem.ram[a]) for a in (0x0230, 0x0231, 0x02F4, 0x022F, 0x02C4, 0x02C5, 0x02C6, 0x02C7, 0x02C8)])
check('lock: the exit padlock opens, chips reset to 0, level advances, lock stays open',
      tile(39, 21) == 27 and tile(39, 22) == 28 and zp('chips') == 0 and zp('level') == 1 and zp('lock_st') == 1,
      (tile(39, 21), zp('chips'), zp('level'), zp('lock_st')))
check('lock: missile 3 needle bits cleared again from missile memory',
      all(mem.ram[0x9300 + 32 + y] & 0xC0 == 0 for y in range(128, 168)))
check('lock: the info row counts again for the new stage: the chip icon and 27 still to collect',
      [tile(9, 0), tile(10, 0), tile(11, 0)] == [5, 6 + 2, 6 + 7] and sum(1 for c in range(40) if tile(c, 0) == 5) == 1, [tile(c, 0) for c in range(9, 13)])
setzp('hero_x', 151); setzp('hero_y', 168); setzp('hstate', 0)
run(5, RIGHT)
check('lock: once open, the exit does not start the mini game again', mem.ram[0x0230] == DL_LO)

# giving up with the stick down returns without opening it
restart_game()
enter_room_3()
setzp('chips', 17)
setzp('hero_x', 151); setzp('hero_y', 168); setzp('hstate', 0)
run(10, RIGHT)
through_brief()
check('lock: new game, mini game starts again', mem.ram[0x0231] == 0x8C)
run(5, DOWN)
run(5)
check('lock: stick down gives up: back in the room, lock still shut, hero stepped back from the edge',
      mem.ram[0x0231] == DL_HI and zp('lock_st') == 0 and tile(39, 21) == 25 and zp('hero_x') < 151
      and zp('chips') == 17, (hex(mem.ram[0x0231]), zp('lock_st'), zp('hero_x'), zp('chips')))


# ---- 11. the grid beyond the lock (rooms 4-12) -----------------------------------------
CS0, CS1 = labels['charset'] >> 8, labels['charset_b'] >> 8
R = genrooms.ROOMS


def to_room_7():
    restart_game()
    enter_room_3()
    setzp('lock_st', 1); setzp('level', 1); setzp('chips', 0)
    setzp('hero_x', 151); setzp('hero_y', 168); setzp('hstate', 0)
    run(6, RIGHT)
    run(4)


to_room_7()
check('grid: the open lock leads into room 7 at its left edge, drawn with the level-1 charset',
      zp('room') == 7 and zp('hero_x') <= 6 and zp('hero_y') == 168 and mem.ram[0x02F4] == CS1, state())
check('grid: room 7 is loaded (its own map is on screen)',
      all(tile(c, r) == room_bytes(7)[r * 40 + c] for r in (1, 6, 23) for c in range(0, 40, 3)))
setzp('hero_x', 151); setzp('hero_y', 168); setzp('hstate', 0)
run(6, RIGHT); run(3)
check('grid: right from room 7 is room 8', zp('room') == 8 and zp('hero_x') <= 5, state())
setzp('hero_x', 151); setzp('hero_y', 168); setzp('hstate', 0)
run(6, RIGHT); run(3)
check('grid: right again is room 9', zp('room') == 9, state())
setzp('hero_x', 151); setzp('hero_y', 168); setzp('hstate', 0)
run(6, RIGHT); run(3)
check('grid: the right edge of room 9 is a wall (no room beyond)', zp('room') == 9 and zp('hero_x') == 152, state())
setzp('hero_x', 0); setzp('hero_y', 168); setzp('hstate', 0)
run(5, LEFT); run(3)
check('grid: left from room 9 is room 8, arriving at its right edge', zp('room') == 8 and zp('hero_x') >= 146, state())
setzp('hero_x', 0); setzp('hero_y', 168); setzp('hstate', 0)
run(5, LEFT); run(3)
setzp('hero_x', 0); setzp('hero_y', 168); setzp('hstate', 0)
run(5, LEFT); run(3)
check('grid: left from room 7 goes back to the vault room 3 with the level-0 charset',
      zp('room') == 3 and mem.ram[0x02F4] == CS0 and zp('hero_x') >= 146, state())
# a collected chip stays collected across the level change
setzp('hero_x', 151); setzp('hero_y', 168); setzp('hstate', 0)
run(6, RIGHT); run(3)
check('grid: and in again', zp('room') == 7 and mem.ram[0x02F4] == CS1, state())

# up the ladder in the ceiling of room 7 -> room 4, then back down
ucol = R[7]['up']
setzp('hero_x', 4 * ucol); setzp('hero_y', 32); setzp('hstate', 0)
for _ in range(120):
    run(1, UP)
    if zp('room') != 7:
        break
run(3)                  # the room copy can spill over the end of the frame
check('grid: climbing out of the top of room 7 arrives in room 4 at its bottom',
      zp('room') == 4 and 160 <= zp('hero_y') <= 176, state())
check('grid: the arrival room has its down ladder under the hero',
      tile(R[4]['down'], 23) == 2 and tile(R[4]['down'] + 1, 23) == 2, [tile(c, 23) for c in range(R[4]['down'] - 1, R[4]['down'] + 3)])
for _ in range(120):
    run(1, DOWN)
    if zp('room') != 4:
        break
run(3)
check('grid: climbing down through the floor of room 4 returns to room 7 at the top',
      zp('room') == 7 and zp('hero_y') <= 24, state())
# the edge of the grid: no room above room 4 and the corner walls hold
check('grid: every room in the table has consistent neighbours (left/right, up/down are inverse)',
      all((mem.ram[labels['rm_nr'] + i] in (0xFE, 0xFF) or mem.ram[labels['rm_nl'] + mem.ram[labels['rm_nr'] + i]] == i)
          for i in range(NR))
      and all(mem.ram[labels['rm_nd'] + i] == 0xFF or mem.ram[labels['rm_nu'] + mem.ram[labels['rm_nd'] + i]] == i
              or (i == 13 and mem.ram[labels['rm_nu'] + 6] == 0xFD)       # the boss door
              for i in range(NR)))

# collecting every chip no longer ends the game: it opens the boss door, and The Core ends it (tools/mgtest.py)
setzp('chips', 27)
bg = set()
for _ in range(30):
    run(1)
    bg.add(mem.ram[0x02C8])
check('grid: collecting all 27 grid chips does not end the game (it only opens the way to the boss)', len(bg) <= 2, sorted(bg)[:6])
run(6, 0, trig=True)
through_title()
run(60)


# ---- 12. the spy in room 12 ---------------------------------------------------------------
_run_plain = run


def run(n, stick=0, trig=False, freeze_robot=True):
    """As before, but the spy (who is not a patrolling robot) is never frozen to x=0."""
    for _ in range(n):
        _run_plain(1, stick, trig, freeze_robot=freeze_robot and not zp('spy_on'))


import gencut, genspy
import a8img
_cfr = gencut.build()
_tb, _tt, _tg, _ = gencut.title_parts()
_stg = gencut.staged_parts(_cfr)
_b3, _pg = gencut.bank3_layout(_stg)
check('spy: extended bank 1 holds the kiss (bitmap, colour tables, background) and bank 3 the packed embrace, title and win pictures',
      bytes(mem.ext[1][:0x2301]) == gencut.bank_image(_cfr[0][1], _cfr[0][2], _cfr[0][3])
      and bytes(mem.ext[3][:len(_b3)]) == _b3 and not any(mem.ext[3][len(_b3):]) and len(_b3) <= 0x4000
      and not any(mem.ext[1][0x2301:0x2800]))
_bb, _bt, _bg2, _ = gencut.brief_parts()
check('briefing: bitmap (after 16 pad bytes) in bank 1 at $2800, its colour tables and background in bank 2 at $3500, nothing else near',
      bytes(mem.ext[1][0x2800:0x2800 + len(_bb)]) == _bb and not any(mem.ext[1][0x2800 + len(_bb):])
      and bytes(mem.ext[2][0x3500:0x3500 + len(_bt)]) == _bt and not any(mem.ext[2][0x3480:0x3500])
      and not any(mem.ext[2][0x3500 + len(_bt):0x3A00]) and any(mem.ext[2][0x3A00:0x3A00 + 0x3F4]))
_sid = genspy.layout()[2]
_r12 = room_bytes(12)
check('spy: room 12 holds her four tiles at (34,21) and keeps the bubble area empty',
      [_r12[21 * 40 + 34], _r12[21 * 40 + 35], _r12[22 * 40 + 34], _r12[22 * 40 + 35]] ==
      [_sid['spy0'], _sid['spy1'], _sid['spy2'], _sid['spy3']]
      and all(_r12[r * 40 + c] == 0 for r in range(18, 21) for c in range(24, 36)))
check('spy: only room 12 has a spy, and its slot holds her fixed position',
      [mem.ram[labels['rm_spy'] + i] for i in range(NR)] == [0] * 12 + [1, 0]
      and mem.ram[labels['rm_rlo'] + 12] == 136 and mem.ram[labels['rm_rhi'] + 12] == 136
      and mem.ram[labels['rm_ry'] + 12] == 168)
check('spy: her player shape and the bubble tiles are in the program',
      bytes(mem.ram[labels['spy_shape']:labels['spy_shape'] + 16]) == bytes(genspy.spy_player()))
check('spy: level-1 PCB glyphs stop below the spy glyphs (no overlap)', 34 + NPCB2 <= genspy.layout()[2]['spy0'])
check('spy: spy glyphs are in the level-1 charset only',
      all(bytes(mem.ram[labels['charset_b'] + g * 8:][:8]) == bytes(genspy.layout()[1][n])
          for n, g in genspy.layout()[2].items())
      and all(bytes(mem.ram[labels['charset'] + g * 8:][:8]) != bytes(genspy.layout()[1][n])
              for n, g in genspy.layout()[2].items() if n.startswith('spy')))

# walk to room 12: the vault door, rooms 7, 8, 9, then down the ladder
to_room_7()
for _ in range(2):
    setzp('hero_x', 151); setzp('hero_y', 168); setzp('hstate', 0)
    run(6, RIGHT); run(3)
dcol = R[9]['down']
setzp('hero_x', 4 * dcol); setzp('hero_y', 168); setzp('hstate', 0)
for _ in range(80):
    run(1, DOWN)
    if zp('room') != 9:
        break
run(3)
check('spy: climbing down from room 9 arrives in room 12', zp('room') == 12 and zp('spy_on') == 1, state())
_sc = lambda c, r: tile(c, r)
check('spy: in her room the ladder colour stays blue and mode line 20 carries the DLI that makes rows 21-22 red; '
      'no ladder reaches those rows',
      mem.ram[0x02C5] == 0x96 and mem.ram[0x8400 + 24] == 0x84 and mem.ram[0x02C1] == 0x2C
      and all(tile(c, r) != 2 for c in range(40) for r in (21, 22)), (hex(mem.ram[0x02C5]), hex(mem.ram[0x8418])))
check('spy: the bubble says HEY THERE! (tiles written on arrival), above her',
      [_sc(c, 19) for c in range(24, 36)] == genspy.layout()[3][1]
      and [_sc(c, 18) for c in range(24, 36)] == genspy.layout()[3][0]
      and zp('bub_t') > 100,
      ([_sc(c, 19) for c in range(24, 36)], zp('bub_t')))
run(2)
check('spy: she stands on player 1 at her spot with her own shape, and does not move',
      mem.ram[0xD001] == 136 + 48 and zp('rob_y') == 168
      and bytes(mem.ram[0x9500 + 32 + 168:0x9500 + 32 + 184]) == bytes(genspy.spy_player()),
      (mem.ram[0xD001], zp('rob_x')))
_x0 = zp('rob_x')
run(60)
check('spy: still in the same place a second later', zp('rob_x') == _x0 == 136)
run(100)
check('spy: the bubble goes down again after a couple of seconds',
      zp('bub_t') == 0 and all(_sc(c, r) == 0 for r in range(18, 21) for c in range(24, 36)), zp('bub_t'))
# the half-width call terminal on the top floor of her room
check('call terminal: one tile wide, monitor over desk at column 12 on the top floor',
      [tile(12, 4), tile(12, 5), tile(12, 6)] == [19, 31, 1], [tile(12, 4), tile(12, 5), tile(12, 6)])
setzp('lift_y', 184); setzp('lift_idx', 3); setzp('lift_tgt', 3)
run(2)
setzp('hero_x', 20); setzp('hero_y', 32); setzp('hstate', 0)
run(2)
check('call terminal: the lift waits at the bottom while the hero is away from the terminal', zp('lift_tgt') == 3, lift())
run(30, RIGHT)
check('call terminal: touching it sends the lift to the top floor', zp('lift_tgt') == 0 and zp('room') == 12, (lift(), zp('hero_x'), zp('room')))
run(120)
check('call terminal: ... and the lift arrives at the top stop', (zp('lift_idx'), zp('lift_y')) == (0, 48), lift())
setzp('hero_x', 24); setzp('hero_y', 168); setzp('hstate', 0)
run(2)
check('call terminal (bottom): the lift is still at the top while the hero is away from the terminal', zp('lift_tgt') == 0, lift())
run(30, RIGHT)
check('call terminal (bottom): touching the one on the bottom floor (column 10) sends the lift to the bottom stop', zp('lift_tgt') == 3 and zp('room') == 12, (lift(), zp('hero_x'), zp('room')))
run(160)
check('call terminal (bottom): ... and the lift arrives at the bottom', (zp('lift_idx'), zp('lift_y')) == (3, 184), lift())
setzp('hero_x', 4); setzp('hero_y', 168); setzp('hstate', 0)
run(3)
# leaving while the bubble is up must not save it into the room
setzp('hero_x', 0); setzp('hero_y', 168); setzp('hstate', 0)
run(5, LEFT); run(3)
setzp('hero_x', 151); setzp('hero_y', 168); setzp('hstate', 0)
run(6, RIGHT); run(3)
check('spy: back in room 12 the bubble shows again on arrival',
      zp('room') == 12 and _sc(25, 19) == _sid['H'] and zp('bub_t') > 100, (zp('room'), _sc(25, 19), zp('bub_t')))
setzp('hero_x', 0); setzp('hero_y', 168); setzp('hstate', 0)
run(5, LEFT); run(3)
check('spy: the bubble was taken down before leaving (room 12 in its bank is clean)',
      zp('room') == 11 and all(room_bytes(12)[r * 40 + c] == 0 for r in range(18, 21) for c in range(24, 36)), state())
# --- her kiss
setzp('hero_x', 151); setzp('hero_y', 168); setzp('hstate', 0)
run(6, RIGHT); run(3)
setzp('hero_x', 100); setzp('hero_y', 168); setzp('hstate', 0)
run(10)
check('spy: standing well away from her is safe', zp('room') == 12 and mem.ram[0x0231] == DL_HI, state())
setzp('hero_x', 131); setzp('hero_y', 168); setzp('hstate', 0)
run(14)
check('spy: touching her starts the cut scene (own display list, screen on)',
      mem.ram[0x0230] == 0x00 and mem.ram[0x0231] == 0x8C and mem.ram[0x7F00] == 5,   # fatal with all 5 lives left
      (hex(mem.ram[0x0230]), hex(mem.ram[0x0231])))
check('spy: the display list interrupts are off during the cut scene (NMIEN $40: vertical blank only)', mem.ram[0xD40E] == 0x40, hex(mem.ram[0xD40E]))
mem.ram[0xD40B] = 15                    # VCOUNT: the raster routine's sync point (the simulator has no ANTIC)
_cf = gencut.build()
_bm = [a8img.pack(f[1]) for f in _cf]
for _ in range(60):
    run(1)
    if mem.ram[0x022F] == 0x22 and mem.ram[0x0231] == 0x8C:
        break
run(2)
check('spy: frame 1 (the kiss): bitmap at $4010, colour tables at $8800, background colour, screen on',
      bytes(mem.ram[0x4010:0x4010 + 7680]) == _bm[0]
      and all(bytes(mem.ram[0x8800 + 0x100 * k:0x8800 + 0x100 * k + 192]) == bytes(_cf[0][2][k]) for k in range(3))
      and mem.ram[0x8B00] == _cf[0][3] and mem.ram[0x02C8] == _cf[0][3] and mem.ram[0x022F] == 0x22 and mem.portb == 0xFF,
      (hex(mem.ram[0x8B00]), hex(mem.ram[0x022F]), hex(mem.portb)))
_dl = bytes(mem.ram[0x8C00:0x8C00 + 202])
check('spy: the display list is 3 blank lines, 192 mode E lines (LMS $4010 and $5000) and a jump back',
      _dl[:3] == bytes([0x70] * 3) and _dl[3:6] == bytes([0x4E, 0x10, 0x40]) and _dl[6:107] == bytes([0x0E] * 101)
      and _dl[107:110] == bytes([0x4E, 0x00, 0x50]) and _dl[110:199] == bytes([0x0E] * 89)
      and _dl[199:202] == bytes([0x41, 0x00, 0x8C]))
check('spy: the 4K boundary falls between two lines (line 102 starts exactly at $5000)', 0x4010 + 102 * 40 == 0x5000)
check('spy: the hero and robot players are parked off screen', all(mem.ram[a] == 0 for a in range(0xD000, 0xD008)))
# the raster routine: per scanline three colour stores, in time
mem.log, mem.cyc = [], []
run(1)
_log, _cyc = mem.log, mem.cyc
mem.log = mem.cyc = None
_ws = [i for i, (a, v) in enumerate(_log) if a == 0xD40A]
check('spy: one frame of the raster routine does 193 WSYNCs (one to align, 192 picture lines)', len(_ws) == 193, len(_ws))
_ok, _gaps, _spans = True, [], []
for n in range(192):
    i = _ws[n + 1]
    w = _log[i + 1:i + 4]
    if [a for a, v in w] != [0xD016, 0xD017, 0xD018] or [v for a, v in w] != [_cf[0][2][k][n] for k in range(3)]:
        _ok = False
    _spans.append(_cyc[i + 3] - _cyc[i])
    if n:
        _gaps.append(_cyc[i] - _cyc[_ws[n]])
check('spy: line n gets exactly COLPF0, COLPF1, COLPF2 = tables[n] right after its WSYNC', _ok)
check('spy: the three stores take place within 16 cycles of the WSYNC wake-up (inside the horizontal blank)',
      max(_spans) <= 16, max(_spans))
check('spy: a line of code takes 50-51 cycles (51 when the loop branch crosses a page), inside the ~64 the CPU gets '
      'per scanline beside ANTIC (~50 stolen)',
      set(_gaps) <= {50, 51}, sorted(set(_gaps)))
for _ in range(60):
    run(1)
    if mem.ram[0xD201] == 0xA6:
        break
check('spy: the kiss chirp plays', mem.ram[0xD201] in (0xA6, 0xA5, 0xA4))
for _ in range(250):
    run(1)
    if mem.ram[0x022F] == 0x22 and bytes(mem.ram[0x4010:0x4010 + 7680]) == _bm[1]:
        break
run(2)
check('spy: frame 2 (the embrace, from bank 3): its bitmap, tables, background and colour',
      bytes(mem.ram[0x4010:0x4010 + 7680]) == _bm[1]
      and all(bytes(mem.ram[0x8800 + 0x100 * k:0x8800 + 0x100 * k + 192]) == bytes(_cf[1][2][k]) for k in range(3))
      and mem.ram[0x8B00] == _cf[1][3] and mem.ram[0x02C8] == _cf[1][3])
for _ in range(40):
    run(1)
    if mem.ram[0xD201] & 0xF0 == 0x80:
        break
check('spy: the stab sound is a noise burst', mem.ram[0xD201] & 0xF0 == 0x80, hex(mem.ram[0xD201]))
for _ in range(500):
    run(1)
    if mem.ram[0x0231] == DL_HI and zp('room') == 0:
        break
run(30)
check('spy: afterwards the game restarts: room 0, no chips, hero at the start, normal display',
      zp('room') == 0 and zp('chips') == 0 and zp('level') == 0 and zp('hero_x') >= 8 and zp('spy_on') == 0
      and (mem.ram[0x0230], mem.ram[0x0231]) == (DL_LO, DL_HI) and mem.ram[0x022F] == 0x3E, state())
check('spy: and the screen colours are the game\'s again', mem.ram[0x02C4] == 0x26 and mem.ram[0x02C8] == 0x02)

check('spy: ... and the display list interrupts are on again for the game screen (NMIEN $C0)', mem.ram[0xD40E] == 0xC0, hex(mem.ram[0xD40E]))
# the death animation (switched off for all the other tests): knocked up, flailing, then falling out of the bottom
mem.ram[labels['death_anim']] = DEATH_ORIG
setzp('hero_x', 70); setzp('hero_y', 168); setzp('hstate', 0); setzp('hero_dir', 0)
setzp('rob_x', 70); setzp('rob_y', 168); setzp('room', 0)
_lv = mem.ram[0x7F00]
_ys, _ids, _bz = [], [], []
for _ in range(70):
    run(1, 0, freeze_robot=False)
    _ys.append(zp('hero_y')); _ids.append(fid())
    _bz.append((mem.ram[0xD200], mem.ram[0xD201], mem.ram[0xD202], mem.ram[0xD203], mem.ram[0xD204], mem.ram[0xD205]))
_hit = [i for i, v in enumerate(_ys) if v != 168 or _ids[i] in (38, 40)]
check('death: the hero is knocked up (to 24 scanlines above the floor) ...', min(_ys) == 168 - 24, min(_ys))
check('death: ... flails with the two hit poses (38 and 40) ...', {38, 40} <= set(_ids), sorted(set(_ids)))
check('death: ... falls out of the bottom of the screen without leaving the sprite memory (y < 208) ...',
      max(_ys) >= 190 and max(_ys) < 208, max(_ys))
_bzf = [i for i, b in enumerate(_bz) if b == (236, 0xAF, 230, 0xAF, 223, 0xAD)]
check('death: ... a wrong-answer buzzer sounds for 36 frames (three low tones a hair apart, full volume), then stops',
      len(_bzf) == 36 and _bzf[-1] - _bzf[0] == 35 and _bz[_bzf[-1] + 1][1] == 0 and _bz[_bzf[-1] + 1][3] == 0 and _bz[_bzf[-1] + 1][5] == 0, (len(_bzf), _bzf[:3], _bz[_bzf[-1] + 1] if _bzf else None))
check('death: ... and only then loses the life and restarts the room',
      (zp('hero_x'), zp('hero_y')) == (8, 168) and mem.ram[0x7F00] == _lv - 1, (state(), mem.ram[0x7F00], _lv))
mem.ram[labels['death_anim']] = 0x60
run(3)

# the win screen: after the flash the picture (scene 7) comes up with a tune that gets faster
mpu.pc = labels['win']
run(95)
_w_up = mem.ram[labels['cs_s']] == 7 and mem.ram[0x022F] == 0x22
_wl, _wi, _wf, _wn, _wb = [], None, 0, [], []
for _ in range(400):
    run(1)
    i = mem.ram[0x7FA8]
    if i != _wi:
        if _wi is not None:
            _wl.append(_wf)
        _wi, _wf = i, 0
    _wf += 1
    _wn.append((mem.ram[0xD202], mem.ram[0xD203] & 15, mem.ram[0xD204], mem.ram[0xD205]))
_w_up = mem.ram[labels['cs_s']] == 7 and mem.ram[0x022F] == 0x22
check('win: the win screen (scene 7) comes up after the flashing', _w_up, (mem.ram[labels['cs_s']], hex(mem.ram[0x022F])))
check('win: its tune starts at 10 frames per note ...', _wl[1:4] == [10, 10, 10], _wl[:8])
check('win: ... gets faster (one frame less every four notes) ...', 9 in _wl and 5 in _wl and _wl[-1] == 2 and _wl == sorted(_wl, reverse=True)[:len(_wl)] or (_wl[1:] == sorted(_wl[1:], reverse=True) and _wl[-1] == 2), _wl)
check('win: ... on channel 2 (rising arpeggio) over a channel 3 bass, and does not stop while the picture waits',
      {96, 80, 60, 48, 40, 29} <= {n[0] for n in _wn} and {243, 182, 163} <= {n[2] for n in _wn} and all(n[3] == 0xA5 for n in _wn[-20:]) and mem.ram[labels['cs_s']] == 7, sorted({n[0] for n in _wn}))


# the win tune stops after 10 seconds (600 frames from its first note; 228 notes)
run(40)
check('win: the tune is still playing a while before the 10 seconds are up ...', mem.ram[0xD205] == 0xA5, hex(mem.ram[0xD205]))
run(190)
check('win: ... and silent from 10 seconds on (all three channels), the picture waiting on', (mem.ram[0xD203], mem.ram[0xD205], mem.ram[0xD207]) == (0, 0, 0) and mem.ram[labels['cs_s']] == 7 and mem.ram[0x7FAB] == 228, (mem.ram[0xD203], mem.ram[0xD205], mem.ram[0xD207], mem.ram[0x7FAB]))

# the music's pace: 7 frames to a step, double (3 and 4 by turns) in the arena
_pace = {}
for _rm in (0, 5, 12, 13):
    setzp('room', _rm)
    _pace[_rm] = []
    for _mi in (0, 1):
        mem.ram[0x7F9E] = _mi
        call_sub('mus_pace')
        _pace[_rm].append(mem.ram[0x7FB9])
check('music: 7 frames to a step on every board but the last ...', _pace[0] == _pace[5] == _pace[12] == [7, 7], _pace)
check('music: ... and 3 and 4 by turns (double pace) in the arena', _pace[13] == [3, 4], _pace)

# the title's credits: two rows of text in a rewritten display list, the picture still 38 lines down
for _i in range(8):
    mem.ram[0x8C00 + _i] = 0
mem.ram[labels['cs_s']] = 2
mem.ram[0x8C00:0x8C03] = [0x70, 0x70, 0x70]
_t = bytearray(mem.ram[labels['credits']:labels['credits'] + 80])
def _scr(txt):
    return bytes((ord(c) - 32 if 32 <= ord(c) < 96 else ord(c)) for c in txt)
call_sub('title_top')
_dl = list(mem.ram[0x8C00:0x8C07])
_lines = 8 + 8 + 6 + 8 + 8
check('title: the display list has 22 blank lines, then two mode 2 text lines from the credits (38 lines above the picture in all)',
      _dl[:3] == [0x70, 0x70, 0x42] and _dl[3] | _dl[4] << 8 == labels['credits'] and _dl[5:7] == [2, 0x50] and _lines == 38, [hex(b) for b in _dl])
check('title: the credits read Game Design - Atari8guy / Code - Sonnet 5.5 / Art - ChatGPT (40 columns, two rows)',
      _scr('Game Design - Atari8guy') in bytes(_t[:40]) and _scr('Code - Sonnet 5.5') in bytes(_t[40:]) and _scr('Art - ChatGPT') in bytes(_t[40:]), bytes(_t))

# (hidden) CTRL-L: endless lives, the men in COLOR0 (orange-brown)
_cs = labels['charset'] + 127 * 8
mem.ram[0x7F00] = 3
mem.ram[0x02FC] = 0x80          # CH: CTRL-L
call_sub('cheat_key')
check('cheat: CTRL-L gives five lives and recolours the little men', mem.ram[0x7F00] == 5 and mem.ram[_cs] == 0x14, (mem.ram[0x7F00], hex(mem.ram[_cs])))
call_sub('life_lost')
check('cheat: a life lost no longer counts', mem.ram[0x7F00] == 5, mem.ram[0x7F00])

print(f'\n{fails} failure(s)')
sys.exit(1 if fails else 0)
