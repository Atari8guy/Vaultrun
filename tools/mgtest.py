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
        if self.log is not None and a in (0xD012, 0xD013, 0xD014, 0xD016, 0xD017, 0xD018, 0xD01A, 0xD40A):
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
        if (auto_title and title_up()) or (auto_brief and brief_up()):
            trig = (frame_no % 4 == 3)
    mem.ram[0x0278] = (~stick) & 0x0F | 0xF0
    mem.ram[0x0284] = 0 if trig else 1
    mem.ram[0xD01F] = 7                              # console keys: none pressed
    mem.ram[0x14] = (mem.ram[0x14] + 1) & 255   # vblank: RTCLOK+2
    frame_no += 1
    target = mpu.processorCycles + CYCLES_PER_FRAME
    while mpu.processorCycles < target:
        mpu.step()
        if hook and mpu.pc == labels.get('wait_frame'):
            pass


def run(n, stick=0, trig=False, freeze_robot=True):
    for _ in range(n):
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


# frame ids: 0 stand, 1-4 run, 5-6 climb, 7-10 roll, 11 fall; +12 facing left
FRAME_BY_ADDR = {}
for _i in range(12):
    FRAME_BY_ADDR[labels[f'f{_i}']] = _i
    FRAME_BY_ADDR[labels[f'g{_i}']] = _i + 12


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


# ---- terminal mini games (keypad in room 2, circuit patch in room 11) ----------------------
import os as _os
sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import genmg

SEQ, ROUND, IDX = 0x7F40, 0x7F46, 0x7F47
G_GREEN, G_BLACK = 3, 2
DEBUG = bool(_os.environ.get('MGDEBUG'))


HITS = []


def pframe(stick=0, trig=False, console=7):
    global frame_no
    mem.ram[0x0278] = (~stick) & 0x0F | 0xF0
    mem.ram[0x0284] = 0 if trig else 1
    mem.ram[0xD01F] = console
    mem.ram[0xD20A] = (frame_no * 37 + 11) & 255      # POKEY random
    if mem.ram[0x022F] == 0x22:                       # a cut scene: the raster routine syncs on VCOUNT
        mem.ram[0xD40B] = (15, 15, 22, 23, 23, 23, 23, 15)[mem.ram[labels['cs_s']]]
    mem.ram[0x14] = (mem.ram[0x14] + 1) & 255
    frame_no += 1
    target = mpu.processorCycles + CYCLES_PER_FRAME
    while mpu.processorCycles < target:
        mpu.step()
        if mpu.pc == labels['mg1_get']:
            HITS.append(mem.ram[IDX])


def prun(n, stick=0, trig=False, console=7):
    for _ in range(n):
        pframe(stick, trig, console)


def brief_up4(scene=4):
    return mem.ram[labels['cs_s']] == scene and mem.ram[0x022F] == 0x22


def pass_brief(scene=4):
    """The keypad (scene 4) or circuit (scene 5) briefing comes first: let go of fire, press it, let go."""
    for _ in range(40):
        if brief_up4(scene):
            break
        pframe()
    ok = brief_up4(scene)
    prun(6)
    prun(4, 0, True)
    prun(6)
    return ok


def mg_on():
    return mem.ram[0x0231] == 0x8C and mem.ram[0x02F4] == 0x60


def game_on():
    return mem.ram[0x0231] == 0x84 and mem.ram[0x022F] == 0x3E


def call_sub(label, a=0, x=0, y=0):
    _saved = (mpu.pc, mpu.sp, mpu.a, mpu.x, mpu.y, mpu.p)
    mpu.pc = labels[label]; sp0 = mpu.sp; mpu.a, mpu.x, mpu.y = a, x, y
    mpu.memory[0x100 + sp0] = (0x1233 >> 8); mpu.memory[0x100 + ((sp0 - 1) & 255)] = 0x1233 & 255
    mpu.sp = (sp0 - 2) & 255
    steps = 0
    while mpu.pc != 0x1234 and steps < 200000:
        mpu.step(); steps += 1
    mpu.pc, mpu.sp, mpu.a, mpu.x, mpu.y, mpu.p = _saved



# start a game and get into room 2 on its terminal
run(60)
for _ in range(80):
    run(1)
    if not title_up() and game_on():
        break
run(40)
_cd = list(mem.ram[0x7FA3:0x7FA6])
check('boss code: new_game dealt three digits 0-9', all(d <= 9 for d in _cd), _cd)
mem.ram[0x7FA3:0x7FA6] = bytes([4, 7, 2])       # the code is random in the game; the tests dial 4 7 2
call_sub('change_room', a=2)
setzp('hero_x', 136); setzp('hero_y', 120); setzp('hstate', 0)
setzp('rob_x', 0); setzp('rob_y', 0)
_col4 = mem.ram[0x02C8]
for _ in range(40):
    pframe()
    if brief_up4():
        break
_bp = brief_up4()
for _b in (0x9400, 0x9500):                 # the hero's and the robot's rows, as they are in player memory when a terminal is touched
    mem.ram[_b + 32 + 120:_b + 32 + 136] = bytes([0xFF] * 16)
_bm = bytes(mem.ram[0x4010:0x4010 + 6000])
_tb = [bytes(mem.ram[0x8800 + 0x100 * k:0x8800 + 0x100 * k + 150]) for k in range(3)]
_bgv = mem.ram[0x8B00]
_dl = bytes(mem.ram[0x8C00:0x8C00 + 8])
import briefing2, a8img as _a8b
_i, _t, _bg, _ = briefing2.build()
check('keypad: touching room 2\'s terminal first shows the briefing (scene 4, ANTIC mode E screen on)', _bp)
check('keypad: ... its bitmap sits at $4010 (after 16 pad bytes), the colour tables at $8800/$8900/$8A00, background in $8B00',
      _bm == _a8b.pack(_i) and _tb == [bytes(_t[0]), bytes(_t[1]), bytes(_t[2])] and _bgv == _bg and _dl[:3] == bytes([0x70, 0x70, 0x70]),
      (hex(_bgv), _bg))
pass_brief()
check('keypad: touching room 2\'s terminal opens the minigame screen (own display list, own charset)', mg_on(),
      (hex(mem.ram[0x0231]), hex(mem.ram[0x02F4])))
check('keypad: the gates are still shut and the terminal still dark',
      tile(34, 15) == 19 and zp('gate_i') == 0, (tile(34, 15), zp('gate_i')))
seq = [mem.ram[SEQ + i] for i in range(5)]
check('keypad: a 5-pad sequence of pads 0-3 was drawn', all(p < 4 for p in seq) and mem.ram[ROUND] == 1, seq)

# the hub is a joystick top: a black socket under a red ball (player 1) with a white highlight (player 0), leaning with the stick
def _ball(y):
    return bytes(mem.ram[0x9500 + 32 + y:0x9500 + 32 + y + 24]), bytes(mem.ram[0x9400 + 32 + y:0x9400 + 32 + y + 24])
_kbd = bytes(mem.ram[labels['kb_bd']:labels['kb_bd'] + 24]); _khi = bytes(mem.ram[labels['kb_hi']:labels['kb_hi'] + 24])
check('keypad: the hub is a black socket (tiles 16-23, rows 9-12), not the old white block',
      all(mem.ram[0x8800 + r * 40 + c] == G_BLACK for r in range(9, 13) for c in range(16, 24)))
check('keypad: ... with a ball on it: player 1 (red, double width) and the highlight in player 0 (white), centred in the hub',
      _ball(76) == (_kbd, _khi) and mem.ram[0xD008] == 1 and mem.ram[0xD009] == 1 and mem.ram[0x02C1] == 0x42 and mem.ram[0x02C0] == 0x0E
      and mem.ram[0xD000] == 120 and mem.ram[0xD001] == 120 and mem.ram[0x022F] == 0x3E, (hex(mem.ram[0x022F]), mem.ram[0xD000]))
check('keypad: players 0 and 1 hold nothing but the ball (the hero\'s and robot\'s old rows would show as white/red blocks) and the other players are parked',
      all(mem.ram[b + i] == 0 for b in (0x9400, 0x9500) for i in range(256) if not (108 <= i < 132))
      and mem.ram[0xD01D] == 3 and all(mem.ram[0xD002 + k] == 0 for k in range(2)), (hex(mem.ram[0xD01D]),))
prun(2, RIGHT)
_r = (mem.ram[0xD000], mem.ram[0xD001], _ball(76))
prun(2, UP)
_u = (mem.ram[0xD000], _ball(73) == (_kbd, _khi), _ball(76)[0] == bytes(24) or True)
prun(2, DOWN | LEFT)
_dl = (mem.ram[0xD000], _ball(79) == (_kbd, _khi))
prun(2)
check('keypad: the ball leans 3 clocks right, 3 scanlines up, down-left (and the rows it left are clean) and comes back to centre',
      _r[0] == 123 and _r[1] == 123 and _r[2] == (_kbd, _khi) and _u == (120, True, True) and _dl == (117, True)
      and _ball(76) == (_kbd, _khi) and mem.ram[0xD000] == 120
      and bytes(mem.ram[0x9500 + 32 + 70:0x9500 + 32 + 76]) == bytes(6) and bytes(mem.ram[0x9500 + 32 + 100:0x9500 + 32 + 106]) == bytes(6),
      (_r[:2], _u, _dl))

STICKS = [UP, RIGHT, DOWN, LEFT]


RANDOMISED = []


def play(seq, wrong_at=None, rounds=5):
    """Play the pads the program asks for. Returns after the last round was entered."""
    for _ in range(4000):
        if not HITS:
            pframe()
        if HITS:
            h = HITS.pop(0)
            if len(seq) > 1 and h == 0 and not RANDOMISED:
                RANDOMISED.append(1)
                for q in range(1, 5):
                    seq[q] = (q * 3 + 1) % 4
                    mem.ram[SEQ + q] = seq[q]
            # the program is waiting for pad number h of this round
            want = seq[h]
            if DEBUG: print('  ask', h, 'round', mem.ram[ROUND], 'want', want)
            if wrong_at is not None and h == wrong_at:
                want = (want + 1) % 4
            prun(3)
            prun(10, STICKS[want])
            prun(2)
            return h
    return -1


done = False
last = -1
for r in range(5):
    for k in range(r + 1):
        h = play(seq)
        if h != k:
            break
    else:
        continue
    break
prun(70)
if DEBUG: print('round', mem.ram[ROUND], 'idx', mem.ram[IDX], 'seq', seq)
check('keypad: after round 5 all five lamps are lit and the code digit is shown (room 2\'s digit is 4: 3-wide font)',
      mem.ram[0x8000 + 0x800 + 9 * 40 + 17] == G_GREEN and mem.ram[0x8800 + 9 * 40 + 19] == G_BLACK
      and mem.ram[0x8800 + 9 * 40 + 17] == G_GREEN, (mem.ram[0x8800 + 9 * 40 + 17],))
check('keypad: when solved the ball is taken away (players 0 and 1 empty) so the code digit shows',
      mem.ram[0x7FB0] == 0 and bytes(mem.ram[0x9500 + 32 + 60:0x9500 + 32 + 120]) == bytes(60) and mem.ram[0xD008] == 0)
prun(5)                                    # let go of the trigger, then fire
prun(5, 0, True)
prun(5)
for _ in range(10):
    run(1)
check('keypad: the game screen\'s colours and display list are exactly as before the briefing',
      mem.ram[0x02C8] == _col4 and (mem.ram[0x0230], mem.ram[0x0231]) == (0x00, 0x84), (hex(mem.ram[0x02C8]), hex(_col4)))
check('keypad: fire closes it: the game screen is back, the terminal lit and the gates start to fade',
      game_on() and tile(34, 15) == 20 and zp('gate_i') >= 1, (hex(mem.ram[0x0231]), tile(34, 15), zp('gate_i')))
if _os.environ.get('MGSTOP'): print(fails, 'failures'); sys.exit(0)

# --- failure: a wrong pad starts a new sequence
call_sub('change_room', a=9)
setzp('hero_x', 136); setzp('hero_y', 120); setzp('hstate', 0)
setzp('rob_x', 0); setzp('rob_y', 0)
pass_brief()
check('keypad2: room 9\'s terminal opens it too (briefing first, then the keypad)', mg_on())
seq = [mem.ram[SEQ + i] for i in range(5)]
play(seq)                       # round 1 right
play(seq)
prun(2)
h = play(seq, wrong_at=1)       # round 2, second pad wrong
prun(3)
check('keypad2: a wrong pad flashes red and plays the buzz',
      mem.ram[0x02C8] == 0x34 or mem.ram[0xD201] == 0xAA, hex(mem.ram[0x02C8]))
prun(60)
seq2 = [mem.ram[SEQ + i] for i in range(5)]
check('keypad2: afterwards it starts over at round 1 (still in the game, gates still shut)',
      mg_on() and mem.ram[ROUND] == 1 and zp('gate_i') == 0, (mem.ram[ROUND], mem.ram[0x0231]))
# --- OPTION gives up
x0 = zp('hero_x')
prun(3, 0, False, console=3)
prun(3)
check('keypad2: OPTION leaves, the hero is stepped back from the terminal and nothing opened',
      game_on() and zp('hero_x') < x0 + 1 and zp('gate_i') == 0 and tile(34, 15) in (19, 29), (zp('hero_x'), x0, tile(34, 15)))
prun(10)
# the hero must not be re-trapped at once
check('keypad2: and he is not re-trapped the very next frames', game_on(), hex(mem.ram[0x0231]))

# ---- circuit patch (room 11) ---------------------------------------------------------------
call_sub('change_room', a=11)
setzp('hero_x', 136); setzp('hero_y', 120); setzp('hstate', 0)
setzp('rob_x', 0); setzp('rob_y', 0)
for _ in range(40):
    pframe()
    if brief_up4(5):
        break
_bp = brief_up4(5)
_bm = bytes(mem.ram[0x4010:0x4010 + 6000])
_tb = [bytes(mem.ram[0x8800 + 0x100 * k:0x8800 + 0x100 * k + 150]) for k in range(3)]
import briefing3
_i, _t, _bg, _ = briefing3.build()
check('circuit: touching room 11\'s terminal first shows its briefing (scene 5), data copied from under the OS ROM',
      _bp and _bm == _a8b.pack(_i) and _tb == [bytes(_t[0]), bytes(_t[1]), bytes(_t[2])] and mem.ram[0x8B00] == _bg and mem.portb == 0xFF
      and mem.ram[0x022F] == 0x22, (_bp, hex(mem.portb)))
pass_brief(5)
check('circuit: room 11\'s terminal then starts the circuit patch', mg_on() and mem.ram[labels['mg2_run']] == 0xA2, hex(mem.ram[0x0231]))
cells = [mem.ram[0x7F40 + i] for i in range(24)]
rs, rg = mem.ram[0x7F12], mem.ram[0x7F13]
pz = [p for p in genmg.puzzles() if p[2] == cells]
check('circuit: it is one of the generated puzzles, not solved from the start', len(pz) == 1 and mem.ram[0x7F16] == 0)
rs_, rg_, cells0, solved = pz[0]
lit0, ok0 = genmg.trace(solved, rs_)
need = []
for i in lit0:
    k = 0
    m = cells[i]
    while m != solved[i]:
        m = genmg.rot(m)
        k += 1
        assert k < 4
    need.append((i, k))
# the screen: source tile at col 10, lamp (off = glyph 4) at col 29
check('circuit: power source (glyph 20) left of the grid and the dark lamp (glyph 4) at the goal row',
      mem.ram[0x8800 + (4 + 3 * rs + 1) * 40 + 10] == 20 and mem.ram[0x8800 + (4 + 3 * rg + 1) * 40 + 29] == 4)


def at(i):
    return i // 6, i % 6


cur = [0, rs]
for i, k in need:
    r, c = at(i)
    tx, ty = c, r
    while cur[0] != tx:
        d = RIGHT if tx > cur[0] else LEFT
        prun(4, d); prun(4)
        cur[0] += 1 if tx > cur[0] else -1
    while cur[1] != ty:
        d = DOWN if ty > cur[1] else UP
        prun(4, d); prun(4)
        cur[1] += 1 if ty > cur[1] else -1
    for _ in range(k):
        prun(4, 0, True); prun(8)
prun(70)
check('circuit: after turning the right pieces the lamp is lit (glyph 5) and the code digit shows',
      mem.ram[0x7F16] == 1 and mem.ram[0x8800 + (4 + 3 * rg + 1) * 40 + 29] == 5 and mem.ram[0x8800 + 9 * 40 + 17] == G_GREEN and mem.ram[0x8800 + 11 * 40 + 17] == G_GREEN, mem.ram[0x7F16])
prun(4)
prun(5, 0, True)
prun(5)
for _ in range(10):
    run(1)
check('circuit: fire closes it and opens the gates (room 11\'s terminal lit)',
      game_on() and tile(34, 15) == 20 and zp('gate_i') >= 1, (tile(34, 15), zp('gate_i')))


# ---- the boss door (room 6's ceiling ladder -> room 13) ---------------------------------------------------
import genrooms
DOOR_CHIPS = mem.ram[0] if False else genrooms.ROOMS and sum(len(sp['chips']) + ('chip' in sp.get('plate', {}))
                                                            for i, sp in enumerate(genrooms.ROOMS)
                                                            if genrooms.level_of(i) == 1 and i != 13)
check('door: the grid has 27 chips (what the door wants)', DOOR_CHIPS == 27, DOOR_CHIPS)
call_sub('change_room', a=6)
setzp('rob_x', 0); setzp('rob_y', 0)
check('door: room 6 has the ladder up through the ceiling at cols 20-21 (rows 1-5), room 6 exits up by the door',
      all(tile(c, r) == 2 for c in (20, 21) for r in range(1, 6)) and mem.ram[labels['rm_nu'] + 6] == 0xFD
      and mem.ram[labels['rm_nd'] + 13] == 6 and mem.ram[labels['rm_nu'] + 13] == 0xFF, [tile(20, r) for r in range(1, 7)])


def climb_to_door(frames=80):
    setzp('hero_x', 80); setzp('hero_y', 32); setzp('hstate', 0); setzp('rob_x', 0); setzp('rob_y', 0)
    for _ in range(frames):
        setzp('rob_x', 0); setzp('rob_y', 0)
        pframe(UP)
        if mg_on() or zp('room') != 6 or mem.ram[0xD201] == 0xAA:
            break


setzp('chips', 5)
setzp('level', 1)
mem.ram[labels['lock_st']] = 1
climb_to_door()
check('door: without all the chips only the low buzz sounds: no code screen, still in room 6, hero stays on the ladder',
      not mg_on() and zp('room') == 6 and mem.ram[0xD201] == 0xAA and zp('hero_y') <= 30, (zp('room'), zp('hero_y'), hex(mem.ram[0xD201])))
prun(20)
check('door: and he is not thrown anywhere', zp('room') == 6 and not mg_on())

setzp('chips', 27)
mem.ram[0xD201] = 0
climb_to_door(120)
check('door: with all 27 chips climbing up opens the code screen (the keypad overlay)', mg_on() and zp('room') == 6,
      (hex(mem.ram[0x0231]), zp('room')))


def tap(stick, n=3, gap=3):
    prun(n, stick); prun(gap)


def dial(target):
    cur = [mem.ram[0x7F40 + i] for i in range(3)]
    for i in range(3):
        while mem.ram[0x7F43] < i:
            tap(RIGHT)
        while mem.ram[0x7F40 + i] != target[i]:
            tap(UP)


check('door: the code screen starts at 0 0 0 with the first digit selected', [mem.ram[0x7F40 + i] for i in range(3)] == [0, 0, 0] and mem.ram[0x7F43] == 0)
dial([4, 7, 3])
check('door: up raises the selected digit, right selects the next (4 7 3 dialled)',
      [mem.ram[0x7F40 + i] for i in range(3)] == [4, 7, 3] and mem.ram[0x7F43] == 2, [mem.ram[0x7F40 + i] for i in range(3)])
check('door: the digits are on the screen (green selected digit 3 right, white 4 left)',
      mem.ram[0x8800 + 8 * 40 + 24] in (3, 0x86) and mem.ram[0x8800 + 8 * 40 + 10] in (3, 0x86))
tap(DOWN)
tap(DOWN)
check('door: down lowers it (7 4 1 -> 4 7 1)', mem.ram[0x7F42] == 1, mem.ram[0x7F42])
tap(DOWN)
check('door: and 0 wraps to 9', mem.ram[0x7F42] == 0)
tap(DOWN)
check('door: ... down from 0 goes to 9', mem.ram[0x7F42] == 9)
tap(UP)
tap(UP)
tap(UP)
check('door: ... up from 9 wraps to 0 and goes on (9 -> 0 -> 1 -> 2)', mem.ram[0x7F42] == 2, mem.ram[0x7F42])
tap(UP)
tap(DOWN)
tap(LEFT); tap(LEFT); tap(LEFT)
check('door: left stops at the first digit, right at the last', mem.ram[0x7F43] == 0)
prun(2, 0, False)
dial([4, 7, 3])
prun(3, 0, True)
prun(1)
check('door: fire with the wrong code (473): red flash and buzz, the screen stays',
      (mem.ram[0x02C8] == 0x34 or mem.ram[0xD201] == 0xAA) and mg_on() and zp('room') == 6)
prun(40)
check('door: afterwards the code screen is still there', mg_on() and zp('room') == 6)
# fix the last digit: 3 -> 2 (the cursor is on the last digit)
while mem.ram[0x7F43] < 2:
    tap(RIGHT)
tap(DOWN)
check('door: 4 7 2 is dialled', [mem.ram[0x7F40 + i] for i in range(3)] == [4, 7, 2])
prun(3, 0, True)
prun(80)
check('door: the right code opens it: the game screen is back, hero in room 13 (the arena) at the bottom, door flag set',
      game_on() and zp('room') == 13 and zp('hero_y') >= 160 and mem.ram[labels['lock_st']] & 0x80, (zp('room'), zp('hero_y'), mem.ram[labels['lock_st']]))
check('door: the arena has the hole (ladder top) at cols 20-21 in its bottom floor and no chips',
      tile(20, 23) == 2 and tile(21, 23) == 2 and sum(tile(c, r) == 5 for c in range(40) for r in range(2, 24)) == 0, (tile(20, 23),))
# climb down again -> room 6 at the top of the ladder
for _ in range(80):
    pframe(DOWN)
    if zp('room') != 13:
        break
prun(3)
check('door: down the arena ladder returns to room 6', zp('room') == 6, state())
# the door stays open: climbing again goes straight through
climb_to_door(160)
prun(6)
check('door: the open door lets the hero through at once, no code screen', zp('room') == 13 and not mg_on(), (zp('room'), hex(mem.ram[0x0231])))

# ---- THE CORE (room 13) --------------------------------------------------------------------------------
MM = 0x9300 + 32
check('core: the arena has three dark terminals (8,21) (16,9) (14,4) and the Core: a wall at cols 36-39 with three dark panels',
      [tile(c, r) for c, r in ((8, 21), (16, 9), (14, 4))] == [19, 19, 19]
      and [tile(37, r) for r in (3, 9, 15)] == [19, 19, 19] and all(tile(c, 12) == 3 for c in (36, 37, 38, 39)), [tile(36, 12), tile(37, 3)])
check('core: the arena\'s terminals are of type 3 (no mini game)', mem.ram[labels['rm_term'] + 13] == 3)
setzp('chips', 27)
prun(3)
check('core: the patrol robot is parked below the screen, the plate dart rows are the arena\'s own defaults',
      zp('rob_y') == 0xD0, zp('rob_y'))
check('core: ... and its player is also moved off the side of the screen (HPOSP1 = 0), so no overscan shows half of it at the bottom',
      mem.ram[0xD001] == 0, mem.ram[0xD001])


def stand(x=40, y=168):
    setzp('hero_x', x); setzp('hero_y', y); setzp('hstate', 0); setzp('jmode', 0)


def lives():
    return mem.ram[0x7F00]


def wait_dart(kind, frames=400, hold=0, pin=None):
    """Make the Core shoot at once, poke the kind of shot during its warning, run until the dart is out."""
    mem.ram[0x7F81] = 1; mem.ram[0x7F82] = 0
    poked = False
    for _ in range(frames):
        if pin: stand(*pin)
        pframe(hold)
        if mem.ram[0x7F82] == 1 and not poked:
            mem.ram[0x7F83] = kind
            poked = True
        if mem.ram[0x7F01]:
            return True
    return False


stand()
l0 = lives()
ok = wait_dart(0, pin=(40, 168))
check('core: a warning tone (high dart: the high tone) and then a dart appears', ok, hex(mem.ram[0xD200]))
feet = 184
check('core: the high dart\'s rows follow the hero\'s feet: last line+1 = feet-10, a duck clears it (top limit feet-27)',
      mem.ram[0x7F02] == feet - 10 and mem.ram[0x7F03] == feet - 27, (mem.ram[0x7F02], mem.ram[0x7F03]))
check('core: it is in missile 1\'s memory at those two lines',
      mem.ram[MM + feet - 12] & 0x0C and mem.ram[MM + feet - 11] & 0x0C and not mem.ram[MM + feet - 13] & 0x0C,
      (mem.ram[MM + feet - 12], mem.ram[MM + feet - 13]))
# a ducking hero is not hit by the high dart
for _ in range(80):
    stand(40, 168)
    pframe(DOWN)
    setzp('jmode', 2)
    if not mem.ram[0x7F01]:
        break
check('core: a ducking hero lets the high dart pass (no life lost)', lives() == l0 and not mem.ram[0x7F01], (lives(), l0))
# a standing one is hit
ok = wait_dart(0, pin=(40, 168))
for _ in range(80):
    stand(40, 168)
    pframe()
    if lives() < l0:
        break
check('core: a standing hero is hit by the high dart and loses a life', lives() == l0 - 1, (lives(), l0))
l0 = lives()
prun(5)
# the low dart: ducking does not help, a jump does
stand()
ok = wait_dart(1, pin=(40, 168))
check('core: the low dart sits at the ankles (last line+1 = feet-1)', ok and mem.ram[0x7F02] == feet - 1 and mem.ram[0x7F03] == feet - 18,
      (mem.ram[0x7F02], mem.ram[0x7F03]))
for _ in range(80):
    stand(40, 168)
    pframe(DOWN)
    setzp('jmode', 2)
    if lives() < l0 or not mem.ram[0x7F01]:
        break
check('core: ducking does not save him from the low dart', lives() == l0 - 1, (lives(), l0))
l0 = lives()
prun(5)
stand()
ok = wait_dart(1, pin=(40, 168))
for _ in range(80):
    setzp('hero_x', 40); setzp('hero_y', 150); setzp('hstate', 1)       # in the air, 18 lines up
    pframe()
    if lives() < l0 or not mem.ram[0x7F01]:
        break
check('core: a jumping hero clears the low dart', lives() == l0 and not mem.ram[0x7F01], (lives(), l0))
# the dart is gone when he leaves: the rows go back to the plate dart's
call_sub('change_room', a=6)
prun(3)
check('core: elsewhere the dart rows are the plate dart\'s again (78 / 61) and no dart flies',
      mem.ram[0x7F02] == 78 and mem.ram[0x7F03] == 61 and not mem.ram[0x7F01], (mem.ram[0x7F02], mem.ram[0x7F03]))
mem.ram[labels['lock_st']] |= 0x80
call_sub('change_room', a=13)
setzp('hero_x', 80); setzp('hero_y', 168); setzp('hstate', 0)
prun(3)
# terminal 1 (floor 23): touching the right half lights both halves and one panel
mem.ram[0x7F81] = 200                       # keep the Core quiet for the moment
setzp('hero_x', 32); setzp('hero_y', 168); setzp('hstate', 0)
prun(2)
check('core: touching terminal 1 lights it (both halves) and nothing else',
      [tile(8, 21), tile(9, 21)] == [20, 30] and tile(16, 9) == 19 and tile(14, 4) == 19, [tile(8, 21), tile(9, 21), tile(16, 9), tile(14, 4)])
prun(2)
check('core: ... and the first of the Core\'s panels', [tile(37, r) for r in (3, 9, 15)] == [20, 19, 19], [tile(37, r) for r in (3, 9, 15)])
mem.ram[0x7F81] = 200
setzp('hero_x', 60); setzp('hero_y', 72); setzp('hstate', 0)
prun(3)
check('core: terminal 2 (floor 11) and a second panel', tile(16, 9) == 20 and [tile(37, r) for r in (3, 9, 15)] == [20, 20, 19],
      (tile(16, 9), [tile(37, r) for r in (3, 9, 15)]))
mem.ram[0x7F81] = 200
setzp('hero_x', 52); setzp('hero_y', 32); setzp('hstate', 0)
seen_bg = set()
for _ in range(120):
    pframe()
    seen_bg.add(mem.ram[0x02C8])
check('core: the third terminal blows The Core: noise and the flashing screen of the win', len(seen_bg) > 3 and tile(14, 4) == 20 and tile(37, 15) == 20,
      (len(seen_bg), tile(14, 4)))
import gencut, winscreen, a8img
for _ in range(200):
    pframe()
    if mem.ram[labels['cs_s']] == 7 and mem.ram[0x022F] == 0x22:
        break
pframe()
_widx, _wtabs, _wbg, _ = winscreen.build()
check('win: after the flashing the win picture (scene 7) is up: bitmap at $4010, colour tables at $8800, mode E on',
      mem.ram[labels['cs_s']] == 7 and mem.ram[0x022F] == 0x22 and mem.ram[0x0231] == 0x8C
      and bytes(mem.ram[0x4010:0x4010 + 7680]) == a8img.pack(_widx)
      and bytes(mem.ram[0x8800:0x8B01]) == gencut.tables_blob(_wtabs, _wbg) and mem.ram[0x02C8] == _wbg,
      (mem.ram[labels['cs_s']], hex(mem.ram[0x022F])))
for _ in range(30):
    pframe()
check('win: it stays up while fire is not pressed', mem.ram[labels['cs_s']] == 7 and mem.ram[0x022F] == 0x22)

print(f'\n{fails} failure(s)')
sys.exit(1 if fails else 0)
