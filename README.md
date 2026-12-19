# Vaultrun (proof of concept)

An original platformer engine for the Atari 8-bit, written in 6502 assembly.
Target: NTSC, 130XE-class 128K. Collect the data chips in each vault room, climb
ladders, jump low walls, and avoid the patrol robots. Collect all 15 chips, then pick the lock at the vault door.

Controls: joystick port 1. Left/right walk, up/down on ladders, trigger jumps.

## Build

    ca65 -g -I src -o build/main.o src/main.s
    ld65 -C src/game.cfg -Ln build/vaultrun.lbl -o build/vaultrun.xex build/main.o

Generated data: `python3 tools/genrooms.py src/rooms.inc` (rooms, plus `src/pcb.inc` trace glyphs) and
`python3 tools/genshapes.py src/shapes.inc` (hero frames; edit the ASCII art in
that script, it prints a contact sheet and mirrors the left-facing set).
Headless regression test (py65, with 130XE bank emulation):
`python3 tools/simtest.py build/vaultrun.xex build/vaultrun.lbl`

## Memory map

| Range        | Use                                                        |
|--------------|------------------------------------------------------------|
| $2000-$3400  | code, charset ($3000) (XEX load image; must stay below $4000) |
| $4000-$7FFF  | extended RAM window: 4 banks, rooms of 960 bytes, 17 per bank (68 in all); today 3 rooms in bank 0 |
| $8000        | ROOMBUF, also the ANTIC screen (mode 4, 40x24)             |
| $8400        | display list                                               |
| $9000        | single-line player/missile area: missiles $9300 (scanner bars), P0 hero suit $9400, P1 robot, P2 hero accent, P3 lift |

The program image sits below $4000 because the bank window hides main RAM there while a bank
is open. Room maps are not part of it: `tools/genrooms.py` puts them in per-bank XEX blocks,
each preceded by an INIT block (`$02E2`) whose routine (`bankNsel`) opens that bank, so the
loader writes the rooms straight into extended RAM and nothing is copied at boot. The linker
config has a BIN/BHD/BDT group per bank and unused banks add nothing to the file. Room `i` is
in bank `i / 17` at window offset `(i % 17) * 960`; `bankport`, `rm_wlo` and `rm_whi` give
`load_room` and `save_room` the bank value and window address. `VAULT_RPB=2 python3
tools/genrooms.py src/rooms.inc` squeezes 2 rooms per bank to exercise bank crossing (the
full test suite passes that way too). Per-room tables elsewhere (`lstop`, 8 entries) must grow
before the room count passes 8.

## Engine notes

- Tiles are 4 clocks x 8 lines; the hero is 8 x 16 (2 x 2 tiles).
- Rooms live in extended banks. Leaving a room writes the live map back to its
  bank, so collected chips stay collected.
- The rooms are loaded into the banks by the XEX itself (see Memory map).

## Hero animation

The figure is drawn athletic: small head, broad shoulders tapering to a narrow waist, long legs, a leaning run with a longer stride (art in `tools/genshapes.py`). It is still 8 x 16, so collisions, jumps and ladders are unchanged.

Frame ids (+12 for the left-facing set): 0 stand, 1-4 run cycle (new frame every
4 video frames while moving), 5-6 climb (swaps every 4 frames of vertical
movement), 7-10 tuck-and-roll (a ball that spins, phase every 3 frames, for the
whole jump including the fall back down), 11 fall pose (walking off an edge).
`pick_frame` in `logic.s` chooses the frame once per frame; `draw_sprites` copies it
into player 0. The hitbox stays 8x16 during the roll.

## Two-colour hero

Every frame is 32 bytes: a suit layer for player 0 and an accent layer for
player 2, never overlapping, drawn at the same HPOS. In `tools/genshapes.py`,
`#` is suit and `o` is accent; `colorize()` makes the head (scanlines 0-3) and
boots (14-15) accent, and the roll's spin marker is accent too. Colours are set in
`init_gfx` (`PCOLR0` suit $1E yellow, `PCOLR2` accent $2A tan).

## Info row and countdown

Row 0 shows the time left as MM:SS in columns 1-5 (black 3x5 digits, generated into
`src/font.inc`), then one chip icon per chip collected from column 9. The clock
counts real video frames from the OS frame clock (60 per second on NTSC), so a slow
frame can't lose time. Start time is `TIME_M1`/`TIME_M0` at the top of `main.s`
(currently 15:00 for testing). At 00:00 the background flashes dark red and the
trigger restarts the game.

Attract mode is disabled by clearing the OS `ATRACT` timer every frame in `wait_frame`.

## Playfield colours

The five ANTIC mode 4 colour registers, set in `init_gfx` from constants at the top
of `main.s` (hue in the high nibble, luminance in the low):

| Register | Value      | Used for                                              |
|----------|------------|-------------------------------------------------------|
| COLOR4   | `COL_BORDER` $02, very dark grey | screen border (see below)      |
| COLOR0   | `COL_PCB` $C8 PCB green | wall bricks, lift guide rails, data chips |
| COLOR1   | $96 blue   | ladders                                               |
| COLOR2   | `COL_FLOOR` $00, black | floors, wall mortar, timer digits         |
| COLOR3   | `COL_SHAFT` $04, dark grey | lift shaft backdrop                |

COLOR3 is reached by setting bit 7 of a map cell's character code, so a shaft cell is
stored as glyph 18 | $80 = $92 (`SHAFT` in `tools/genrooms.py`). `get_flags` masks
bit 7 off before the tile-flag lookup, so the shaft cell behaves as open air. Timer
digits used to sit on COLOR3 (white); they now use COLOR2 (black) to free it.
Further colours by region (per-floor backgrounds, per-room palettes) would need a
display list interrupt.

### Border

COLOR4 is both the background and the border, so the border has its own value and the
playfield grey (`COL_BACK`, kept in `bgcol`) is put on COLBK by display list interrupts:
interrupt 0 (flag on the last blank line) writes `bgcol` when the playfield starts, and
interrupt 4 (flag on the last mode line) writes `COL_BORDER` when it ends. The scanner
interrupts are numbers 1-3. The left and right borders sit beside playfield lines, so they
stay grey; only the top and bottom borders are dark. The win/lose flashes write both COLOR4
and `bgcol`.

## Lifts

Each room has one lift shaft (`lift=` in `tools/genrooms.py`): a 4-tile-wide hole in
every floor above the shaft's bottom stop, with guide-rail tiles (4 left, 17 right)
on either side. The platform is a double-width sprite on player 3, so it moves
smoothly in 2-scanline steps. Stops are floor surfaces (`floor_y`: 48, 88, 136, 184),
so at a stop the platform is flush with the floor and the hero can walk on or off.

Stand on the platform (fully inside the shaft) and push up or down: it travels to the
next stop in that direction and keeps going there even if you step off; holding the
stick rides through consecutive floors. Only the rider can call it. The hero is carried
while it moves. A falling hero lands on the platform, and up to 3 scanlines of
overlap snap him onto the surface (the lift may be rising into him); with the lift
elsewhere the open shaft just drops him to the next floor. Rooms: 0 = floor 23 <-> 17,
1 = floor 17 <-> 11, 2 = floors 17 <-> 11 <-> 6.

Lifts remember where they were left. Leaving a room stores the stop its lift is at
or heading for (`save_lift`, table `lstop`), so a trip in progress counts as finished
while you are away; `init_lift` restores it on re-entry. A new game (`reset_lifts`)
sends every lift back to its bottom stop.

## Scanner lights

The top three floors each carry a sweeping light bar, 4 colour clocks wide and 1
scanline high; the bottom floor has none. They are missiles 0-2 (double width, missile
DMA enabled with `SDMCTL` $3E). A bar sits on the last (8th) scanline of its floor's black band; those
rows are written into missile memory once in `init_gfx` and never change.

For every room and floor, `tools/genrooms.py` takes the longest unbroken stretch of
floor tiles on that floor's row (ladders and lift shafts break a stretch; a tie goes
to the leftmost) and emits `sc_lo` / `sc_hi`, indexed `room * 3 + floor`, so a bar
never crosses a ladder or a shaft. `update_scanners` moves each bar 1 clock every
4th frame (`SCAN_DIV` in `main.s`, 15 clocks per second) and turns it round at the
ends; `init_scanners` (new game and every room change) loads the limits and starts
the bars at staggered points (`sc_phase`) heading in alternating directions.

Colour: a missile is drawn in its player's colour and only player 1 (the robot) is
crimson, so a display list interrupt does the rest. `build_dl` sets the DLI flag on
the mode line above each scanner floor, `init_dli` installs `dli` in `VDSLST` and
enables it in `NMIEN` ($C0). On the bar's scanline the handler paints players 0 and 2
(the hero's suit and accent layers) crimson (`COL_CRIMSON`, $44), then restores them
a line later, so all three bars are crimson while the hero keeps his colours
everywhere else. `dli_n` counts the interrupts in a frame (cleared in `wait_frame`);
extras are ignored. One visible side effect: when the hero crosses a floor row on a
ladder, or falls through a shaft hole, the single scanline level with a bar is crimson
across his sprite.

## PCB traces

The grey wall panels carry random black circuit-board traces, drawn thin (horizontal runs 1 scanline, vertical 1 clock, pads 3x3): horizontal and vertical runs,
45-degree bends, T-junctions, solid pads, ring vias and a few parallel "bus" groups.
`tools/genpcb.py` draws them at pixel level onto each room's empty background, slices the
result into 4x8 glyphs (ids 19 on, black = pixel value 11 = COLOR2) and writes `src/pcb.inc`;
identical slices share a glyph, so all three rooms need under 110. `src/gfx.s` includes the file.

Placement: each storey (the panel between a floor and the ceiling or floor above) leaves its
bottom quarter, measured in scanlines, clear, and traces run up to the ceiling and stop there.
Traces only replace empty cells, so ladders, shafts, rails, walls, chips and floors are never
touched, and separate traces keep one pixel apart. The layout is seeded, so it is the same on
every build (`seed` in `genpcb.decorate`); change it for a different board. `get_flags` treats
ids 19+ as open air. Preview a room as text: `python3 tools/pcbpreview.py 1`.

## Switch and gate puzzle (room 1)

Room 1 has a switch on the right-hand end of floor 11 (tile 19, col 38 row 10) and a gate
(a zigzag blue energy line, tile 21, col 22, rows 2-5) that seals the top floor from the ceiling down, so the chip at
col 30 can't be reached until the switch is hit. Touching the switch (`try_chip` in
`logic.s`) turns it into tile 20 (the lamp goes green) and starts the gate's fade-out: every 6 frames
(`GATE_STEP`) `update_gates` swaps all gate tiles to the next id in `gate_seq` (full 21,
thinner 22-24, flickering, then empty). Ids 21-22 are solid, 23-24 are not, so the way
opens as the line breaks up. Leaving the room mid-fade finishes it (`finish_gates`). The
gate is a tile (`tileflags`), the switch an item (bit 3), so no collision code changed. Because the map is saved into the room's bank when you leave,
the open gate and lit switch persist. In `tools/genrooms.py` a room opts in with
`switch=(col, row)` and `gate=(col, first_row, last_row)`.

Sound: while the gate fades, `zap` (called every frame from `update_gates`) crackles on POKEY
channel 1: a random pitch from `RANDOM` each frame, alternating noise ($80) and buzz ($C0)
distortion, with the volume dying away from 11 to 2 as the fade goes on. It stops when the
gate is gone, and `finish_gates` and `init_gfx` silence it too. `init_gfx` also sets
`SKCTL` to 3 and `AUDCTL` to 0 so POKEY is running.

Fixed glyphs are now 0-24 (19 switch off, 20 switch on, 21-24 gate stages); PCB traces start
at 25 (`TILE_PCB`, checked against `pcb.inc` at assembly time), leaving 103 for traces.

New games: the rooms in the live banks are modified as you play, so each room also has a
pristine copy in the banks two above (`pbankport`); `reset_rooms` (called from `start`)
copies every pristine map over its live one. That limits the game to 2 live banks, i.e. 34
rooms with 17 per bank.

## Room 3 and the lock-picking mini game

Room 3 (the fourth room) is the vault door. It is entered from room 2 on the left; its one
way on is the padlock (tiles 25-26, col 39, rows 21-22) at the right-hand end of the bottom
floor. On the other floors the right edge is just a wall. The room has no chips: the 15
chips of rooms 0-2 are what opens the lock.

At the edge (`exit_try` in `src/lock.s`): with fewer than all `TOTAL_CHIPS` the lock only
buzzes (`snd_t`, `update_snd`); with all of them the mini game starts. Collecting every chip
no longer ends the game; the old win flash is gone.

Mini game (`lockpick`, art and tables from `tools/genlock.py` into `src/lock.inc`): its own
screen at $8800 with its own display list ($8C00) and charset (`CHARSET2`, $3800), five pins
above a track. A needle (missile 3, 2 clocks wide) sweeps the track; press the trigger while
it is inside the green zone to set the next pin. Zones narrow (6, 5, 5, 4, 4 tiles) and the
needle speeds up (1, 2, 2, 3, 3 clocks per frame) with each pin; the zone's place is random
(POKEY `RANDOM`). A miss gives a red flash and a low buzz and drops every pin. Pulling the
stick down gives up (the hero steps back from the edge). A trigger held from before the mini
game must be released first. All five pins: rising notes, green flash, the padlock turns
open (tiles 27-28), the chip counter resets to 0 and `level` goes up. The countdown is paused
while the mini game runs. Everything the room screen needs (charset, display list, five colour
registers, player 3's colour, size of the missiles) is saved on the stack and restored, and
the room's players and scanner bars are parked off screen meanwhile.

Once open, the exit leads on into the grid (below).
New game restores everything (`reset_rooms`, `lock_st`, `level`).

Memory: the load image now ends at $3C00. Fixed glyphs are 0-28 (25-28 the padlock), PCB
traces start at 29 (99 left), and four rooms of traces need a lighter density than three did.

## The grid beyond the lock (rooms 4-12)

Nine more rooms in a 3x3 grid; `GRID_ENTRY` = room 7 (middle row, left), reached from the open
vault door. Rooms are numbered row by row:

    4  5  6
    7  8  9      room 7 also leads back left to the vault room 3
    10 11 12

Left/right is the usual walk off the edge. Up/down are ladders: a ladder through the ceiling
of a room (columns `spec['up']`, rows 1-5) leads to the bottom of the room above; a ladder tile
in the bottom floor (`spec['down']`, row 23) leads to the top of the room below. The matching
rooms use the same columns (`LINK_COLS` in genrooms.py), so you arrive on the ladder you left by.
Climbing off the top (`hero_y < 10`) calls `room_up` (arrive y=170), off the bottom
(`hero_y >= 176`) calls `room_down` (arrive y=12), both holding the climbing state.

Navigation is table driven: `rm_nl/rm_nr/rm_nu/rm_nd` ($FF none, $FE the vault door).
`change_room` saves the lift and gates and the room, then `enter_room` loads the next.

Each level has its own charset (`charset` for rooms 0-3, `charset_b` for 4-12; the fixed glyphs
0-28 live in tiles.inc and are included in both) so the grid keeps full PCB density. `enter_room`
sets CHBAS from `rm_cs`. Level 1 traces are mostly orthogonal (`LEVEL1_DIAGONALS`, 0.25) to fit
nine rooms in 95 glyphs. Each grid room has 3 chips; 27 in all (`TOTAL_CHIPS2`): collecting them
flashes the screen (win) until the trigger is pressed, then a new game starts.

Memory layout: the three charsets are first in the file ($2000, $2400, $2800), then code; the
load image ends at $3F09, just under the $4000 window. `lstop` holds 16 rooms.

## The spy in room 12 and the cut scene

Room 12 (bottom right of the grid) has no robot: a female agent in a blue trench coat waits at the
bottom right, standing still. She is an original design in the classic trench-coat-and-fedora spy
mould. Two layers line up exactly: a 2x2 block of charset tiles holds the black hair/hat/belt/boots and the
blue coat, and player 1 (the robot's player, free in this room) paints the skin. `tools/genspy.py` makes
the art (`src/spy.inc`, `src/spyglyphs.inc`).

* **Slot reuse.** The room's robot slot holds her fixed position (`rm_spy` = 1, `rm_rlo/rm_ry`); `init_robot`
  points `rshp` at `spy_shape` and clears `rob_dx`, `update_robot` does nothing while `spy_on` is set, and
  `draw_sprites` draws through `(rshp)`.
* **Speech bubble.** On arrival `spy_greet` writes "HEY THERE!" (green tiles, black 3x5 capitals) into the
  screen above her; it comes down after 150 frames (`update_bubble`) or when the hero leaves
  (`bubble_hide`, called from `change_room` so it is never saved into the room). The bubble cells are
  reserved in the map generator (`RESERVED`) so no PCB traces run under it. The seven bubble and four spy glyphs
  sit at the top of the level-1 charset (ids 117-127), which lowers level 1's PCB density a little.
* **Her colours.** The fedora and coat use the ladder colour register (COLPF1); a display list interrupt on mode
  line 20 sets it crimson from line 21 down, so the ladders (and everything above) stay blue; the vertical blank
  restores it. For this room has no ladder reaching rows 21-22: the bottom floor is reached by the lift only
  (it runs down to floor 23). Hair, belt and boots are black tile pixels, the face is player 1 in skin colour.
* **Contact is fatal.** `check_hit` jumps to `spy_kill` instead of respawning the hero.
* **Cut scene (`src/spy.s`, art `tools/scenes.py`, converter `tools/a8img.py`, packer `tools/gencut.py`).**
  Two full-screen 160x192 frames (ANTIC mode E, 2 bits per pixel). The pictures are Brett's own paintings
  (art/user_kiss.png, art/user_embrace.png; `gencut.painting` lifts the shadows, scales them to 192 lines and
  centres them between black bars; the earlier hand-drawn versions are still in `scenes.py`) and `a8img.py`
  converts them to the Atari: for every scanline it picks the best 3 colours out of the 128-colour palette (the background colour is
  fixed per frame), with windowed palettes, hysteresis against stripes and serpentine Floyd-Steinberg dithering.
  Previews of the converted result: art/cut1.png, art/cut2.png. Your own artwork can go through the same
  converter (`a8img.convert`).
* **Per-scanline palette.** `cs_kernel` waits for the top of the picture (VCOUNT = 15), then after each `WSYNC`
  stores that line's three colours into COLPF0-2 from tables at $8800/$8900/$8A00 (50 CPU cycles per line, ANTIC
  takes about 50 of the 114, so ~14 cycles spare). Interrupts are off meanwhile. Frame data lives in extended
  **banks 1 and 3** (one frame each: 7680 bytes of bitmap, 3x192 table bytes, background) and is copied through
  $0600 to $4010 (the bitmap crosses the 4K boundary at line 102, so the display list has a second LMS).
  Chirp for the kiss, noise burst for the stab, then the game restarts (`jmp start`).
  **Timing is only counted in the simulator, not checked on real hardware**: if the left edge shows colour fringes
  or the colours are one line off, the kernel's start line / store order is the thing to adjust.

* **Title screen (`tools/title.py`, `title` in `src/spy.s`).** art/user_title.png (3:2) is fitted to 160x167 lines
  of the same mode E / per-scanline-palette display and lettered "VAULTRUN"; below it is an 11-line band with
  "PRESS FIRE" made by hand (pixel value 3 = COLPF2), 14 blank lines above in the wall colour (preview
  art/title.png). The title loop flashes the lettering by switching COLPF2 for those 11 lines between white and
  the background every 32 frames (the colour tables live in RAM at $8800). The bitmap is in bank 3 after the embrace
  frame (offset $2410), the colour tables in bank 1 after the kiss. `start` shows it first: it waits until the trigger
  has been let go and then pressed, so a held trigger from the last game does not skip it. The cut scene and the
  lose/win screens end in `start`, so the title comes back after each. The scene table `scn_*` in spy.s holds the
  per-picture parameters. A *loading* screen is not possible this way: the raster routine needs the CPU, which is
  busy loading.

Memory: the lock mini game's charset only has 9 glyphs, so it no longer occupies a whole 1K: the program code now
follows it in the same 1K block (game.cfg order CHARSET, CHARSETB, CHARSET2, CODE). That freed about 950 bytes;
the load image ends at $3EA5.

## The hero's colours (v28)

The suit and boots are player 0 in blue-grey (`COL_SUIT`), the head and the raised hands of the fall frame player 2
in skin (`COL_SKIN`), and the white shirt is **missile 3** (bits 7-6 of the missile memory bytes; bits 5-0 are the
three scanner bars): a 4-clock-wide strip, light grey like player 3's colour, that shows through gaps the suit layer
leaves on 2-3 chest rows (the dark tie is suit pixels inside the gap). `tools/genshapes.py` marks the shirt cells
with `w`, finds the 4-wide window for each frame and writes `fr_sr/fr_sn/fr_sx`; `draw_sprites` clears and redraws
the shirt rows each frame and sets HPOSM3. The rolling ball has no shirt. The lock mini game removes the shirt rows
from missile memory because it uses missile 3 for its needle. (Preview: art/hero_preview.png.)

## v29 changes

* The robot is now 12 scanlines tall (a dome on treads, standing on the floor; 8 was too small) and a jump of 12
  clears it (the old 16-scanline robot needed 14, more than the headroom on the second floor allows). Any height
  from 1 to 16 is possible: the player's picture is one byte per scanline; the hit test is `cmp #12` in `check_hit`. The spy keeps her full
  16-scanline hit box (`check_hit` tests dy < 12, or < 14 for the spy).
* The spy's red: the display list interrupt is on mode line 19 and writes COLPF1 immediately (no WSYNC), a whole
  line before her hat, to get rid of a blue line on top of it.

* The ceiling, brick walls, lift rails and data chips (all COLOR0) are brown, `COL_PCB = $26` in main.s.

## v32: two laser walls and a bigger terminal

* Room 1 has a second gate (col 34, top floor) so the chip at (30,5) is closed in from both sides; the terminal
  opens both together (`set_gates` already replaced every gate tile). `gate=` in genrooms.py takes a list.
* The terminal is 2x2 tiles: a monitor (off: black screen; on: blue screen with text lines) on a keyboard, stand
  and desk (tile ids 19/29 monitor off, 20/30 on, 31/32 desk; PCB glyphs now start at id 33). Touching either off
  monitor tile (flag bit 3) lights the monitor (`light_terminal`) and starts the fade. Preview: art/terminal_preview.png.
* The six extra fixed glyphs cut into the PCB trace budget; genrooms.py now tries 24 trace layouts per level and
  keeps the densest one that fits (`VAULT_SEEDS`).

## Not done yet

Sound, a title screen, more than one robot per room, and PAL support. Not yet checked on real hardware or a full emulator.

## v33: lock mini game - prettier and harder

- Brass plate with a polished steel highlight on the top/left edges and a shadow on the bottom/right,
  corner screws, a rimmed track with tick marks, a drop shadow, a key plate with a keyhole,
  and shaded steel pin blocks (green when set). 19 glyphs in the lock charset.
- Harder: target zones are 5,4,4,3,3 tiles wide (was 6,5,5,4,4) and the needle moves
  2,2,3,3,4 clocks per frame (was 1,2,2,3,3).
- Pin slots and lamps are now drawn only by lk_pin_draw (saves table space).

## v34: lock briefing cut scene

- Before the lock mini game starts, scene 3 shows `art/user_lock.png` (128 px wide, 107 lines, squashed a little
  to fit) with the instructions lettered below it in a hand-made 3x5 font (`tools/briefing.py`). Fire (release,
  then press) continues to the mini game. It shows on every attempt, including after giving up.
- Memory: bitmap in bank 1 at $2800 (copied from window $6800, 24 pages), colour tables in bank 2 at $3100 behind
  the pristine rooms (own XEX block, segments BIN4/BHD4/BANK4, window $7100). `title` and `lock_brief` share the
  wait-for-fire loop; the flashing text is only for scene 2. The main load image now ends at $3FFF: no spare room
  left below $4000.

## v35: silver lock, lives

- Lock mini game colours: silver-grey plate ($08) with bright steel ($0E) highlights and pin blocks.
- Lives: 5 per game (`lives` at $7F00, outside the zero page and untouched by the cut scenes), shown as a digit at
  the top right of the info row. A robot hit costs one life and respawns the hero; at 0 the game ends like time up
  (flashing red, fire -> title). The spy's kiss still ends the game at once, whatever the lives.
- To make room the lock charset (152 bytes) moved out of the main image into bank 2 ($3500, with the briefing's
  tables) and is copied to $6000 when the lock starts. Main image now ends at $3F9C (100 bytes spare).

## v36: duck and drone

- Stick down on the floor (no ladder to grab) crouches: jmode 2, frame 24 (25 facing left), drawn in the lower
  8 scanlines. Standing back up on release. A crouching hero cannot walk or jump.
- Rooms whose robot patrols the second floor from the top (rob_y = 72) now have a drone instead: 6 scanlines
  (rotor, mast, 4-line pod, skids) in rows 2-7 of its sprite, rotor frames alternating every 4 video frames.
  Ducking passes under it; standing is a hit; a jump needs 14 scanlines of rise to clear it (robots: 12).
  The other robots and the spy are unchanged (a ducking hero is still hit by a ground robot).
- To make room, the lock mini game's code and tables (1012 bytes) moved to extended bank 2 ($3600) and run from
  main RAM $6100 after `load_lock` copies them (ld65 load/run segment LOCKC). Main image ends at $3C59.

## v37: traps and layout

- Pressure plates (new fixed glyph 33, solid, a raised blue pad on the floor; the PCB trace glyphs now start at 34).
  Stepping on one uses it up (it turns into plain floor). `rm_plate` per room: 1 = a chip appears at
  (rm_pcol, rm_prow), 2 = a dart. Room 0 (plate col 10, bottom floor -> chip on floor 11), room 2 (plate col 28,
  floor 11 -> chip at the bottom), room 8 (plate col 14, floor 11 -> dart). The two released chips count towards
  the 17 needed for the vault door.
- The dart is the floor-11 scanner missile (missile 1, crimson like the robots): 4 clocks wide, 2 scanlines tall at
  chest height (rows 76-77), from the right edge at 3 clocks per frame; the bar is hidden while it flies. A
  ducking hero passes under it; a standing hero (or one in the middle of a jump) loses a life (`hurt`). Leaving the
  room cancels it. State: `dart_x` at $7F01.
- Terminal + two laser gates now also in rooms 2 (top-floor chip), 9 (top-floor chip) and 11 (floor-11 chip), besides
  room 1; the terminals sit on floor 17 at col 34.
- Ladders were removed where the lift already covers the same floors: rooms 2 (top), 3, 4, 5, 6 (top), 8, 10 (bottom),
  11, 12 (top): those floor changes are lift-only. A lift now returns to its bottom stop whenever you leave the room
  and when you die in it, so it can never be left out of reach (only the rider can send it).

## v38 - terminal mini games

- Touching a terminal in room 2 or 9 starts the **memory keypad** (Simon): four pads light with their own tones,
  repeat a growing sequence of five with the stick (a wrong pad = red flash, buzz, new sequence). Room 11's terminal
  starts the **circuit patch**: a 6x4 grid of wire pieces, stick moves the cursor, fire turns a piece, connect the
  power source (left) to the lamp (right). Room 1's terminal still opens its gates at once.
- Solving one shows a big code digit (room 2: 4, room 9: 7, room 11: 2 - the future boss-door code `472`), fire
  closes the screen, lights the terminal and fades the gates. OPTION gives up: the hero steps back from the terminal.
- Both are overlays in extended bank 0 (after the rooms, $7100-$7EFF), copied to $6000 (charset) / $6100 (code) on
  demand (`load_mg`), shared helpers in `src/mg.s`, glyphs/puzzles generated by `tools/genmg.py` (8 circuit puzzles).
  `rm_term` / `rm_code` per room come from `tools/genrooms.py`. Main image now ends at $3FB6.
- Tests: `tools/simtest.py` (unchanged results, 271 PASS) and the new `tools/mgtest.py` (plays both mini games,
  the failure path and OPTION; 15 PASS). Not yet tried on real hardware.

## v39 - loading screen

- The XEX now starts with a loading screen: `tools/genearly.py` makes a one-palette (background + 3 colours, dithered)
  version of the title with "LOADING..." in the lettering band. Its bitmap loads first to main RAM $8010 (above the bank window, so no bank loaded later can show on screen; before any
  extended bank is opened), followed by a display list + routine at $0600 and an INIT block that switches it on, so
  ANTIC shows it by itself while the rest of the file (game image and all banks) loads. It needs no CPU, unlike the
  real title's colour-per-scanline kernel. When loading is done the full-colour title appears with its flashing
  "PRESS FIRE" as before.
- File order: `$FFFF`, loading-screen blocks (`EARLY*` segments in game.cfg, `src/early.s`, generated `src/early.inc`),
  the game image's block header, game image, banks, run address. Preview: `art/early_loading.png`.
- Not tried on real hardware: it assumes the loader leaves $0600-$06E8 and main RAM $8010-$9BDF alone.

## v40 - the boss door and the arena (room 13)

- **Room 6** has a new ladder (cols 20-21) from its top floor up through the ceiling. It leads to **room 13**, the
  boss arena above it (4 floors, ladders, a lift, a robot; for now one chip on its top floor stands in for The Core:
  taking it - the 28th chip - ends the game with the win flash). The door is `rm_nu[6] = $FD` (DOORED).
- Climbing the ladder: without all 27 grid chips just the low buzz (like the vault lock); with them a **code screen**
  (the keypad overlay, `mg1_door`): three digits, stick up/down changes the selected digit, left/right selects one,
  fire tries the code. Wrong: red flash and buzz, the screen stays (OPTION leaves, the hero is put a little way down
  the ladder). Right (4 7 2): the door stays open for the rest of the game (bit 7 of `lock_st`) and the hero arrives
  on the hole in the arena's floor.
- The three terminals each reveal one digit and now also show which one it is: three lamps under the digit, the
  lit one = position (room 2 = first digit 4, room 9 = second 7, room 11 = third 2). `rm_term` holds the game in
  bits 0-1 and the digit position in bits 2-3; `mg_code` (RODATA, from tools/genmg.py) holds the digits.
- Banks: bank 0 and bank 2 hold 14 rooms now ($4000-$747F), so the briefing tables / lock charset+code (bank 2) and the
  minigame overlays (bank 0) moved up (see game.cfg); the keypad overlay is 4 pages, MG2 ends at $7F94.
  Main image ends at $3FDB (36 bytes spare!).
- Tests: `tools/mgtest.py` now also drives the door (35 PASS); `tools/simtest.py` 274 PASS. Not run on hardware.

## v41 - THE CORE (the boss)

- Room 13 is now the boss arena: the right-hand wall (cols 36-39) is **The Core**, with three dark panels; three
  terminals stand on floors 23 (col 8), 11 (col 16) and 6 (col 14). The patrol robot is hidden (parked below the
  screen). There is no chip in the arena any more: collecting all 27 grid chips only opens the way (the door).
- The Core shoots darts along whichever floor the hero is standing on (never while he is on a ladder, the lift or
  in the air): a **high dart** (chest height - duck under it) or a **low dart** (ankles - jump it; ducking does not
  help). A tone warns 20 frames before each shot: high tone = high dart, low tone = low dart. Shots come every
  ~110-140 frames, 25 frames sooner for each terminal overloaded.
- Touching a terminal overloads it (no mini game): it lights and so does one of the Core's panels. The third one
  blows The Core (60 frames of noise and flashing), then the win flash, fire restarts.
- Code: `src/boss.s` lives in main RAM at **$A000** (its own XEX block, loaded once, never copied; `boss_tick` is
  called every frame from the main loop, `boss_term` from `try_chip` through `run_term`, room-13 terminals are type
  3). The plate dart's code (`logic.s`) now takes its rows from `dart_b`/`dart_t` ($7F02/3, defaults 78/61 set by
  `boss_tick` in every other room), so the boss shoots on any floor. `win` is only reached from `boss_tick`.
  Arena data (terminal and panel addresses) is generated into `src/bossdata.inc`. Main image ends at $3FE3.
- Tests: mgtest.py 51 PASS (door, darts, duck/jump, terminals, victory), simtest.py 274 PASS. Not run on hardware.

## v42 - keypad briefing

- The memory keypad (tone lock, rooms 2 and 9) is now preceded by a briefing cut scene (scene 4) from the user's keypad
  painting (art/user_keypad.jpg) with the instructions lettered below it, shown until fire (like the lock's).
  `tools/briefing2.py` makes the picture, `tools/genbrief2.py` writes `src/brief2.inc`: since the banks are full, the
  scene's data (bitmap + colour tables, 7168 bytes) is its own XEX block in main RAM at $A400-$BFFF, loaded once
  (scene 4 in `scn_*` uses port $FF = main RAM). `cs_load` copies it to $4000 / $8800 like the other scenes.
- `mg1_run` calls `briefing_go` with scene 4 first, then puts the game's display list back (the briefing leaves its
  own) before `mg_open` saves the game screen. Main image ends at $3FEE (17 bytes spare); the keypad overlay is
  exactly 1024 bytes (its limit).
- The circuit patch and the door's code screen have no briefing yet. Tests: mgtest.py 54 PASS, simtest.py 274 PASS.

## v43 - circuit patch briefing

- The circuit patch (rooms with the circuit terminal, e.g. room 11) now opens with its own briefing (scene 5) from the
  broken-circuit-board painting (art/user_circuit.jpg): "POWER ENTERS AT THE LEFT EDGE. TURN EACH PIECE TO LAY A PATH TO THE
  LAMP ON THE RIGHT. STICK MOVES, FIRE TURNS A PIECE. PRESS OPTION TO GIVE UP." Fire continues. `tools/briefing3.py` (reuses
  briefing2's pipeline, brighter picture settings) and `tools/genbrief3.py` -> `src/brief3.inc`.
- No memory was left anywhere for another 7K picture, so its data is an XEX block at **$D800-$EFFF: the RAM under the OS ROM**
  (writes go to the RAM underneath while the ROM is on, so the loader can put it there). `cs_copy` reads it with PORTB $FE
  (OS ROM off, "bank" value $FE in the scene table) and switches the NMIs off for each page (no vectors without the ROM), back to $C0 after.
- Dropped the unused scn_xc/xd (blank-lines-below) code to make room. If a DOS objects to loading under the ROM this is the
  one block to suspect (the symptom would be a hang while loading): move it by changing BRIEF3M in game.cfg.

## v44 - polish: life icons, push-up duck, game over screen, memory

- **Lives** are little hero icons (glyph 127, COLOR1) from column 35 of the info row instead of a digit. To free the glyph the
  level-0 trace budget is 93 glyphs (density 0.44 instead of 0.50) and the level-1 spy glyphs start at 116.
- **Duck** is a push-up pose: lying low in the lower 7 scanlines, head forward, arm straight down (`DUCK` in genshapes.py), drawn
  with double-width players (SIZEP0/SIZEP2 = 1, x 4 clocks left) so it is 16 clocks long. Letting go of down springs the hero up:
  a 5-frame hop (hstate 1, jmode 0 = the arms-wide frame) that lands standing. The drone still passes over the pose; the
  hop leaves him exposed for those frames.
- **Game over**: out of lives or time flashes the background dark red for 10 s (fire cuts it short), then scene 6, a GAME OVER
  screen, until fire is pressed and let go, then the title. `tools/gengameover.py` draws it (3x5 font x4 wide x6 tall,
  orange gradient per line) and packs it with a tiny LZ (fill / literal / copy-the-line-above, 503 bytes for 7 K) into `src/gover.inc`
  at $A200; `go_unpack` (main.s) unpacks the bitmap to $4000 and the colour tables to $8800, then the usual scene display list.
- **Memory**: the cut scene machinery (cs_*, briefing_go, title) and the minigame helpers (mg.s) moved to the new cold-code
  segment HIGHC, loaded at $9C00 (1K, free main RAM above the loading picture): ~1 K more room in the main image.
  Still free: $9800-$9BDF (under the loading picture, load it last), ~$A15C-$A1FF, and $C000-$CFFF / $F400-$FFF9 under the OS ROM (data only).

## v45 - fixes and shooting enemies

- **Game over screen**: the scene table `scn_xb` had one entry too few for scene 6 (and `scn_xa` one too many), so its display list
  took a stray byte as its second blank-line instruction: the picture started lines early and the raster colours lagged it (top rows of
  the letters and the whole gold line, which uses colour 1, came out black). Fixed; `.assert`s now check every scene table has 7 entries;
  a test checks the display list's blank lines.
- **Patrols**: room 7's robot now walks x 16-92 (was 72-84), room 8's x 8-68 (was 48-60): the longest the floors allow.
- **Shooting enemies**: the enemies of rooms 5, 9 and 11 (robot or drone) shoot twice per visit (the count is dealt again on each
  entry and after losing a life): after ~1.5 s, then every 1.5-2.5 s. The shot is the plate dart's missile (M1, hiding the floor-11 bar
  while it flies) leaving the enemy's side towards the hero at chest height of its floor (rows rob_y+4/+5): duck high ones, jump low
  ones, as with the dart. `dart_dx` ($7F04) is the step (-3 / +3). Code and the per-room count table `rm_shoot` are in boss.s.
- The boss arena's parked robot (rob_y $F0) spilled into the hero accent player's page, rows 20-31, at the top of the screen: now rob_y $D0.

## v46 - circuit briefing fix, chips materialize

- The circuit briefing (v43) kept its data in the RAM under the OS ROM ($D800+); on the real machine it came out as orange garbage,
  so that trick is gone. Both briefings (keypad, circuit) are now packed with the game over screen's LZ and sit together in one
  block at $A400 (7145 of 7168 bytes). `cs_load` unpacks scenes 4-6 with `go_unpack` via the scene tables `scn_sl/sh/ql/qh`.
  The circuit painting is cropped to its middle 83 lines to fit (CROP_TOP/CROP_END in briefing3.py). `tools/genbrief2.py`
  makes both. Nothing uses the OS ROM RAM any more.
- A pressure plate's chip now materializes: three stages (glyphs 124-126 in the level-0 charset: blue energy lines like the gate's,
  condensing into the green chip), 9 frames each, then the chip tile and a blip. `update_mat` (every frame), `finish_mat` completes
  it if the hero leaves the room meanwhile; it is not collectible until it is whole.

## v47 - hard landings, test build

- **Falls**: landing after a drop of 72 scanlines or more from where the hero last stood or climbed (a level is 48; i.e. more than
  one level) makes him limp: half speed for walking and climbing (every other frame is skipped in `hero_walk` / `hero_climb`)
  and a low noise grunt (AUDF1 $F8, AUDC1 $8B, 16 frames). Jumps do not count (the measure is the net drop from take-off).
  It is cleared when a life is lost (`respawn_hero`) and by `new_game`. State: `limp` $7F8B, `fall_y` $7F8C; `enter_room`
  restarts the measure so a fall across a room edge does not count.
- **Test build**: `build/vaultrun.xex` is assembled with `-D INFINITE_LIVES` (`hurt` skips `dec lives`: the hero still goes back to the room
  start and the shooters re-arm, but the five icons stay). `build/vaultrun-normal.xex` is the normal game. Tests run on the normal one
  (`tools/build.sh` = normal; for the test build add `-D INFINITE_LIVES` to the ca65 line).
- v49: the fall measure is signed: landing higher than the take-off (jumping onto a block) is no fall (it had wrapped round to a huge drop and limped him).

## v50 - the win screen

- **Scene 7** (`art/user_win.png`, `tools/winscreen.py`): 144 lines of picture, "MISSION COMPLETE" (gold, double size) and three lines of
  the 3x5 font in white underneath, 192 lines in all. After the Core overloads, `win` (main.s) flashes the background for 90 frames,
  then shows the picture with `briefing_go` (wait for fire released, pressed, released) and returns to the title.
- **Bank layout changed**: the embrace, title and win pictures are LZ packed (the `unlz` format of the briefings) into extended bank 3
  (15.6 of 16 KB; `gencut.bank3_layout`); bank 1 keeps the kiss and the lock briefing raw. `scn_pk` says how a scene loads: 0 raw copy
  from a bank, 1 staged (`stage_scene`: pages copied to scratch $6000, unpacked to $4000; same for the tables to $8800), 2 packed in
  main RAM. All scene tables have 8 entries (asserted). The page numbers/counts of staged streams come from `src/cut.inc` (ST1_/ST2_/ST7_).
- Tests: bank layout compared with `gencut.bank3_layout`; mgtest checks the win picture is up after the Core's flashing.

## v51 - green scanner pulses, navy hair

- The crimson scanner bars (missiles 0-2) are gone. On the top three floors two green pulses (2 floor tiles each) run along each floor's
  unbroken stretch, one the mirror image of the other (`update_pulses`, logic.s). A pulse is the floor plate glyph 123 (`TILE_PULSE`) written
  over the floor tiles: its last scanline is pixel value 01 (COLOR0) and the floor interrupt turns COLOR0 to `PULSE_GREEN` ($CA, the green
  of the title lettering) for that one line. `get_flags` treats 123 as solid; `pul_clear` restores plain floor before a room is saved.
  Pulse step: one clock every 2 frames (`SCAN_DIV` = 2, a tile every 8 frames). Where a pulse crosses a lift shaft or ladder gap the green line shows there too (COLOR0 is
  a screen-wide register); the rails of a shaft pick up a green fleck on that line.
- Glyph budget: level 0 traces 34-122 (`MAX_GLYPHS` 89), pulse 123, chip materializing 124-126, life 127; level 1 spy glyphs now end at 122 (first = 123 - n),
  so its traces got 4 fewer glyphs (density 0.78).
- **Hair**: missile 0 (the suit's navy), 4 clocks wide over the head's top two rows where the frame has a 4-cell head row (`fr_hn` / `fr_hx` in
  shapes.inc); none in the roll or push-up.
- v52: the hair is the head's top row only (missile 0 now 2 clocks wide: `SIZEM` $54, restored as $54 after the lock mini game). The pulse glyph's last TWO lines are COLOR0 and the floor interrupt holds green for two scanlines (starting one line earlier), so a one-line timing error still shows green; reported on hardware as brown-orange in v51.
- v53: the floor interrupt starts its green one WSYNC earlier (hardware showed it one scanline low).

## v54 - scanner beams through the circuit traces

- The floor pulses are gone (glyph 123 is reserved but unused). Instead three green beams (3 scanlines thick, `PULSE_GREEN` $CA) sweep up and
  down the room, one in each of three zones of mode lines (`bz_lo`/`bz_hi`: scanlines 17-72, 73-120, 121-160), 1 scanline per frame. A beam is a
  colour change in the display list interrupt: COLOR2 (the black of the floors and the circuit traces) goes green for its scanlines, so it
  shows only against black, never on the grey. `beam_flags` (first thing after the vertical blank) moves each beam's DLI flag to the mode line it
  needs and stores how many extra WSYNCs the handler waits (`beam_l`); the zones keep the interrupt order (1-3 beams, 4 the spy, then the bottom).
  On the hardware the handler's first WSYNC comes one line late, which the arithmetic allows for (start line S: t = S - 1, flagged line = t >> 3 - 1, waits = t & 7).
- v55: only the circuit traces turn green. The traces are drawn in COLOR3 (map code | $80, added in `genrooms.decorate_all`; COLOR3 = black `COL_TRACE`) and the
  beam's interrupt recolours COLPF3, so floors, blocks, terminals (COLOR2) are untouched. The lift shaft backdrop is now plain glyph 18 in COLOR2 black
  (it was COLOR3 dark grey). Beams step once every 4 frames (`SCAN_DIV` 4: a scanline every 4th frame).

## v56 - hero animation
- Crouch pose (single width, head low) replaces the double-width push-up when ducking.
- Six-frame run cycle with a head bob (3 video frames per frame).
- Jump poses: stretch up, tucked spin near the top, reach down; one-frame-style landing squash (3 frames).
- Falling off a ledge and the hop out of a crouch use the arms-wide fall pose.

## v57 - hero frames moved out of the main image
- The hero's right-facing frames load to $9800 and the left-facing set to $8500 (free RAM; the loading picture is overwritten there at the very end of loading). The main image now ends at $3BB9, leaving about 1100 bytes for code and new animation tables.

## v58 - tuck restored, lift call terminal
- The jump is the original four-frame tuck-and-roll for the whole jump again (the stretch/tuck/reach poses only appeared in jumps with enough headroom, so floors 3 and 4 never tucked).
- Room 12 (the spy): a half-width terminal (one tile: monitor over desk) at column 12 on the top floor. Touching it sends the lift to the top stop; it can be used repeatedly.

## v59 - more hero animation
- Climbing is four phases (hand, hands together, other hand, hands together), 4 frames each.
- Turning round on the ground while moving plays 5 frames of skid (leaning back, feet braced).
- Standing still for about 100 frames starts a slow breathing bob (a scanline lower for half of every 64 frames).
- Losing a life: the hero is knocked up 24 scanlines, flails (two hit poses), hangs a moment, then drops off the bottom of the screen with a falling buzz before the room restarts (about 1 second).
- New frames are ids 32-41 (pairs: right, left): climb-mid, skid, breath, hit A, hit B. The simulation tests skip the death animation (they patch it to RTS) except one dedicated test.

## v60 - laser shots and a tune
- Every dart / enemy shot is now a laser "pew": a pure tone sweeping down in pitch over 10 frames (update_snd applies snd_s per frame to AUDF1).
- A looping original tune (tools/gentune.py -> src/tune.inc): 8 bars in A minor, melody on POKEY channel 2, bass on channel 3, one eighth note per 7 frames (about 7.5 s per loop), played quietly under the effects on channel 1. SELECT switches it off and on.
- music_tick runs once per frame in the main loop; a deferred vertical blank hook (mus_vbi, installed in init_gfx) silences channels 2 and 3 if it stops being called, so the mini games, cut scenes and the death animation stay quiet.
- Extra state at $7F9C-$7FA2; the test zero-check range now starts at $7FA3.

## v61 - room 6 call terminal, dark techno, buzzer death
- Room 6 gets the same half-width call terminal as the spy room (column 12, top floor); rm_call (generated) marks the rooms that have one and the terminal sends the lift to lift_hi.
- The tune is now dark techno in C phrygian: 8 bars of 16th-note steps (7 frames each, ~128 BPM), stabs on channel 2, a rolling bass on channel 3 (octave jump at the end of each bar), and drums on channel 4 generated in code (a pitch-dropping kick on every beat, a short noise hat on the offbeats). tools/gentune.py writes the note tables.
- Dying plays a game-show wrong-answer buzzer: three low square tones a hair apart (about 135 Hz) for 36 frames; the hero now hangs for 24 frames before falling.

## v62 - endless drone, no half robot in the arena
- Room 9's drone fires without end at the same pace (rm_shoot = $FF there; e_left is not counted down). The robots of rooms 5 and 11 still fire twice per visit.
- The boss arena parks its robot at rob_y $D0 (below the screen); on a real TV the overscan showed its top half at the bottom edge, so draw_sprites now also sets HPOSP1 to 0 for a parked robot (rob_y >= $C8).

## v63 - top-left and bottom-row flicker
- The grey/dark border switch (COLBK) was done in the DLI handler after a WSYNC, i.e. in the first scanline of the next line: at the top that is the first mode line, where ANTIC steals nearly every cycle, so the write landed late (a notch at the top left); at the bottom the handler itself ran on a starved scanline and could slip a scanline (the bottom row flickered).
- Top: the colour is preloaded and written at the very end of the (idle) last blank line, in the horizontal blank.
- Bottom: the DLI moved from the last mode line to a one-scanline blank instruction ($80) under it (DLIST+29, the list is one byte longer), and the dark border is written at the end of that line. So there is now one grey scanline under the playfield.

## v64 - call terminals top and bottom, pause, limp, chip countdown, random code, tilted drones
- Rooms 6 and 12 now have two half-width call terminals each: the top-floor one brings the lift to the top stop, the bottom-floor one (columns 11 and 10, rows 21-22) to the bottom stop (the terminal picks its stop by the hero's height; genrooms: `call=[(col,row),...]`).
- The space bar pauses (check_pause in lock.s, called at the top of the main loop): dark grey background, sound off, the clock does not run; space again resumes. Key code $21 from the OS shadow CH; SKSTAT bit 2 makes a held key wait for release first.
- Limping: while limp is set the hero counts as moving for 2 frames after every step, so he no longer flickers between run and stand frames.
- Info row: one chip icon and a two-digit number of chips still to collect in this stage (17 in stage 1, 27 in stage 2; it starts again after the lock).
- The boss-door code is random for every game: new_game deals three digits 0-9 into code_dig ($7FA3-5); the keypad / circuit mini games show them and the door compares with them.
- Drones: four tilted shapes (right/left x rotor A/B): the two outer pixels of the tail end a scanline higher and of the nose end a scanline lower, so the nose points down in the direction of flight.
- Memory: the main image is nearly full (about 10 bytes left); more data would have to move into the high RAM blocks.

## v65
- Win screen: the bright blast behind the hero's head is darkened before conversion (tools/winscreen.py `picture()`), so the face and hair now read as skin and dark against the fireball instead of dithering into orange.
- Not changed: music pace on the "championship" screen (awaiting clarification of which screen is meant).

## v66
- The win screen (after the Core is destroyed) now has a tune that keeps speeding up: a rising C / F arpeggio over a bass and a tick, 10 frames per note at first and one frame less every four notes, down to 2. It lives in its own block at $9AA0 (win_music in spy.s, segment WINC); the picture-wait loop calls it for scene 7 only, and the watchdog VBI silences it when the scene ends.
- simtest has win-screen checks; the loading-picture check now also skips $9800-$9BFF.

## v67 - joystick ball, display list interrupts off outside the game, beam handler entry
- Keypad (tonal lock): the white hub block is now the top of a joystick: a black socket (tiles) under a red ball (player 1, double width, 24 rows) with a white highlight (player 0), and the ball leans 3 clocks / 3 scanlines the way the stick is pushed (`knob_*` in spy.s, segments WINC/WIN2 at $9AA0 / $87A0 because the keypad overlay's bank block is full). `mg_on` now turns the player DMA on ($3E), `mg_tick` calls `knob_tick`, `mg_close` calls `knob_off` (colours, sizes and positions of players 0/1 are put back), and the solved screen takes the ball away before it draws the code digit.
- Top-left garbage in the mini games and spy cut scenes (best guess, unverified on hardware): the game's display list interrupts stayed enabled (NMIEN $C0) with the game's handler installed. They are now switched off (NMIEN $40) whenever a cut scene or mini game screen is built (`dli_off`), and `main_loop` switches them on again (`init_dli`) every frame.
- Scanner beams: the DLI handler's route to a beam's first WSYNC is 6 cycles shorter (beam first, then the top, spy and bottom cases), so it can no longer miss the line it aims for on a starved scanline.
- simtest/mgtest: ball and lean checks, NMIEN checks, the "extra interrupt" handler check (no WSYNC now).

## v68 - room 10 call terminals, room 6 shooter, white ball sprite, cut scene top row
- Room 10 (the 3-level lift at column 30) has the two half-width call terminals now: top floor and bottom floor, both at column 26.
- Room 6's robot fires without end (rm_shoot $FF, like room 9's drone: same 90-153 frame interval).
- Keypad: the white block was the hero's (and robot's) old rows in players 0 and 1, which the ball's players showed in the ball's colours. `knob_init` now empties both player pages first (`kb_wipe`, in the boss block).
- Spy cut scenes, top-left row (second attempt, unverified): `dli_off` now also switches the players and missiles off (GRACTL 0; `init_dli` turns them on again), and `cs_kernel` stores line 0's three colours as soon as it has synchronised, a whole scanline earlier than before, so the first picture row no longer depends on the writes at the end of the last blank line. `cs_sound` moved to the boss block to make room.
- Tests: room 10 layout, room 6 endless shots, stale player rows wiped, players parked.

## v69
- The lock (needle sweep) lost its white bar in v68: `dli_off` also switches the players and missiles off, and the needle is a missile. The lock's setup now turns them back on right after (`GRACTL` 3); simtest checks GRACTL and the display DMA on the lock screen.

## v70 - arena music, win tune stop, drone pause, title credits
- Memory: the first 768 bytes of the player/missile area ($9000-$92FF) are unused (missiles start at $9300), so cold code lives there now (ld65 memory XTRM, segments XTRH/XTRA, loaded as an extra XEX block). `init_gfx` clears the players and missiles only from $9300 on (5 pages). In it: `win_scene`, `win_music`, `dli_off`, `mus_pace`, `title_top` with the credits text, `update_robot` and `drone_shape` (moved out of the full main image).
- Final board (the Core arena): `music_tick` steps every `mus_len` frames instead of a fixed 7. `mus_pace` (called from `boss_tick` every frame) sets `mus_len` ($7FB9) to 7, or to 3 and 4 by turns in room 13: double pace.
- Win screen: the tune counts its notes (`wm_c`, $7FAB) and falls silent after 228, which is 600 frames (10 seconds) with the speed-up. The picture waits on as before.
- Win screen, crimson bar at the top left: the picture's top two lines are plain background in both bitmap and colour tables (`tools/winscreen.py`). Unverified guess at the cause; if the bar is still there, tell me its exact height.
- Drones: at either end of the path a drone hovers 40 frames (`rob_p`, $7FBA) in two new level, untilted shapes (rotor frames A and B) before it turns, then flies back tilted as before. Robots are unchanged.
- Title: the display list is rewritten by `title_top`: 22 blank lines, then two rows of ANTIC mode 2 text in the OS font (`CHBAS` $E0, white letters on the picture's wall colour) with the credits "Game Design - Atari8guy", "Code - Sonnet 5.5   Art - ChatGPT", then the picture at the same scanline as before (38 lines above it).
- Tests: tune pace in room 13 vs other rooms, win tune silent after 10 s, drone hover (still position, level shape, then turns), title display list and credit bytes.

## v71
- Title: the credits' two text rows now come first (16 blank lines, text, then 6 blank lines): the picture's first rows were coming up about 4 lines early and covered the bottom half of the lower row.
- Win screen, crimson bar: fixed (confirmed on hardware). The cause was a leftover player/missile from the arena. `win_scene` now hides every player and missile outright (graphics latches, positions, sizes, colours) instead of relying on the parking in `cs_load`. The start of the game sets them all again.
- The duck is a backward bend, as Neo dodges bullets: head back and low, arched torso, hips and knees forward (CROUCH in tools/genshapes.py). It still sits in the lower 8 scanlines, so the hit rules are unchanged.
