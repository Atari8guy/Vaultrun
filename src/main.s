; Vaultrun - proof of concept engine for Atari 8-bit (NTSC, 130XE 128K)
; Original game code and art. Collect the data chips in the vault rooms
; while dodging the patrol robots.
;
; Memory map
;   $2000-$3FFF  program and charset (loaded from XEX)
;   $4000-$7FFF  extended RAM window: rooms are loaded straight into banks 0-3
;                (17 rooms of 960 bytes per bank) by INIT blocks in the XEX
;   $8000        ROOMBUF  960 bytes, doubles as the ANTIC screen
;   $8400        display list
;   $9000        player/missile area (single-line resolution, 2K)

.include "atari.inc"

ROOMBUF = $8000
.import __LOCKC_LOAD__, __LOCKC_SIZE__
.import __BOSS_LOAD__, __BOSS_SIZE__, __HIGHC_LOAD__, __HIGHC_SIZE__
.import __MG1C_LOAD__, __MG1C_SIZE__, __MG2C_LOAD__, __MG2C_SIZE__
lives    = $7F00            ; lives left (main RAM $7F00: free, and the cut scenes never touch it)
LIVES_START = 5
DLIST   = $8400
PMGBASE = $9000
P0MEM   = PMGBASE + $400    ; hero suit
P1MEM   = PMGBASE + $500    ; robot
P2MEM   = PMGBASE + $600    ; hero accent (head and boots), same position as P0
P3MEM   = PMGBASE + $700    ; lift platform
MMEM    = PMGBASE + $300    ; missiles: 0 the hero's hair, 1 the dart / enemy shots, 3 his shirt

; Countdown start time, MM:SS (15:00 for testing)
TIME_M1 = 1
TIME_M0 = 5

; Playfield colours (hue in the high nibble, luminance in the low)
COL_BACK  = $08             ; background: medium grey
COL_BORDER = $02            ; screen border: very dark grey
COL_TRACE = $00             ; the circuit traces (COLOR3, map code | $80), which the scanner beams turn green; the lift shaft backdrop is plain COLOR2 black
COL_FLOOR = $00             ; floors (and wall mortar, timer digits): black
COL_PCB  = $26              ; ceiling, bricks, lift rails, data chips: brown
COL_CRIMSON = $44           ; robot
PULSE_GREEN = $CA           ; the scanner pulses: the green of the title lettering
COL_SUIT = $94              ; hero's suit and boots (player 0)
COL_SKIN = $2C              ; hero's head (player 2)

SCAN_DIV = 4                ; scanner beams step once every this many frames (power of 2): a scanline every 4 frames

.segment "HEADER0"
    .word $FFFF
.segment "HEADER"
    .word charset           ; the file's first byte is the first charset
    .word endmark           ; last byte loaded (inclusive)

.segment "ZEROPAGE"
hero_x:  .res 1
hero_y:  .res 1
hstate:  .res 1             ; 0 ground, 1 air, 2 climbing
jcnt:    .res 1
prev_hy: .res 1
rob_x:   .res 1
rob_y:   .res 1
rob_dx:  .res 1
rob_min: .res 1
rob_max: .res 1
rob_t:   .res 1
prev_ry: .res 1
room:    .res 1
chips:   .res 1
inp:     .res 1
trig:    .res 1
gate_i:  .res 1             ; gate fade step (0 = idle)
gate_c:  .res 1             ; frames until the next fade step
gnew:    .res 1
snd_t:   .res 1             ; frames left on a short sound
lock_st: .res 1             ; 0 exit locked, 1 picked
level:   .res 1             ; levels finished (the lock ends level 0)
lk_pin:  .res 1             ; lock-picking mini game state
lk_x:    .res 1
lk_dir:  .res 1
lk_prev: .res 1
lk_zlo:  .res 1
lk_zhi:  .res 1
lk_zi:   .res 1
lk_zwv:  .res 1
lk_spd:  .res 1
lk_tmp:  .res 1
lk_pn:   .res 1
lk_st:   .res 1
lk_res:  .res 1
rc:      .res 1             ; rectangle fill arguments
rr:      .res 1
rw:      .res 1
rh:      .res 1
rt:      .res 1
rn:      .res 1
c0:      .res 1
cc:      .res 1
c1:      .res 1
frow:    .res 1
hrow:    .res 1
scol:    .res 1
tcol:    .res 1
tmp:     .res 1
bk:      .res 1
ptr:     .res 2
src:     .res 2
dst:     .res 2
shape:   .res 2             ; current hero frame
hero_dir: .res 1            ; 0 facing right, 1 facing left
jmode:   .res 1             ; 1 while in a jump (tuck and roll)
last_x:  .res 1
last_y:  .res 1
mv_x:    .res 1             ; nonzero if the hero moved this frame
mv_y:    .res 1
anim:    .res 1             ; free-running frame counter
canim:   .res 1             ; climb counter (advances only when moving)
rcnt:    .res 1             ; roll sub-step counter
rph:     .res 1             ; roll phase
shape2:  .res 2             ; accent layer of the current hero frame
m1:      .res 1             ; time left, digits MM:SS
m0:      .res 1
s1:      .res 1
s0:      .res 1
tick:    .res 1             ; frames left in the current second (60 per second, NTSC)
tclk:    .res 1             ; last RTCLOK+2 value the timer has accounted for
timeup:  .res 1
lift_on: .res 1             ; this room has a lift
lift_x:  .res 1             ; platform left edge, colour clocks
lift_y:  .res 1             ; platform top, scanlines
lift_idx: .res 1            ; stop it last reached (0 = top floor)
lift_tgt: .res 1            ; stop it is heading for
lift_hi: .res 1             ; topmost stop of this shaft
lift_lo: .res 1             ; bottom stop of this shaft
prev_ly: .res 1
scan_x:  .res 3             ; scanner bar left edge per floor (0 = top), colour clocks
scan_d:  .res 3             ; direction per floor: 1 right, $FF left
scan_lo_c: .res 3           ; sweep limits for the current room
scan_hi_c: .res 3
scan_t:  .res 1             ; frame counter that paces the bars
bgcol:   .res 1             ; playfield background colour (the top DLI writes it to COLBK)
spy_on:  .res 1             ; 1 in a room whose patrol slot is the spy (she never moves)
bub_t:   .res 1             ; frames left on her speech bubble (0 = not showing)
rshp:    .res 2             ; shape of the room's patrol slot: robot or spy
cs_p:    .res 1             ; cut scene: PORTB value of the bank being copied
cs_sx:   .res 1             ; ... index into its sound script
cs_end:  .res 1             ; ... frames to show
cs_f:    .res 1             ; ... frames shown so far
cs_ln:   .res 1             ; raster routine: picture line
cs_cnt:  .res 1             ; ... lines left
cs_s:    .res 1             ; ... the scene shown (0 kiss, 1 embrace, 2 title)
cs_w2:   .res 1             ; ... temporary
hfr = cs_w2                 ; id of the current hero frame (indexes fr_sr/fr_sn/fr_sx: the shirt); shares the
                            ; cut scene's temporary: the two are never in use together
dli_n:   .res 1             ; display list interrupts handled so far this frame
lstop:   .res 16            ; per-room remembered lift stop
.assert NUM_ROOMS <= 16, error, "lstop holds 16 rooms: enlarge it before adding more"

.segment "CODE"
start:
    cld
    lda #0
    sta SDMCTL              ; display off while we rebuild everything
    jsr wait_frame
    lda #PORTB_MAIN
    sta PORTB
    jsr title               ; the title picture, until the trigger is pressed
    jsr build_dl
    jsr init_gfx
    jsr init_dli
    jsr reset_rooms         ; every game starts from the pristine maps
    jsr new_game
    lda #<DLIST
    sta SDLSTL
    lda #>DLIST
    sta SDLSTH
    lda #$3E                ; DL + missile + player DMA, single-line, normal width
    sta SDMCTL

main_loop:
    jsr wait_frame
    jsr cheat_key
    jsr init_dli            ; (the cut scenes and mini games switch the display list interrupts off)
    jsr beam_flags          ; (before ANTIC gets to the beams)
    jsr draw_sprites        ; PMG writes right after vblank starts
    jsr read_input
    jsr update_lift         ; before the hero, so a rider is carried first
    jsr update_hero
    jsr collect
    jsr check_plate
    jsr update_gates
    jsr update_snd
    jsr music_tick
    jsr update_robot
    jsr update_bubble
    jsr update_scanners
    jsr check_hit
    jsr update_dart
    jsr update_mat
    jsr boss_tick           ; the arena's Core (and the plate dart's defaults everywhere else): src/boss.s
    jsr pick_frame          ; choose the hero frame for next frame's draw
    jsr update_time
    lda timeup
    beq @alive
    jmp lose
@alive:
    jmp main_loop

; The Core is overloaded (boss_tick jumps here): flash the background until the trigger is pressed.
win:
@rel:
    jsr wait_frame
    lda STRIG0
    beq @rel                ; let go of the trigger first
    ldy #90                 ; the explosion: a second and a half of flashing, then the win screen (scene 7)
@flash:
    jsr wait_frame
    lda RTCLOK+2
    asl
    sta COLOR4
    sta bgcol
    dey
    bne @flash
    jsr win_scene
    jmp start

; Out of lives or time: the background flashes dark red for ten seconds (fire cuts it short), then the game over screen
; (scene 6) stays until fire is pressed and let go.
lose:
@rel:
    jsr wait_frame
    lda STRIG0
    beq @rel                ; let go of the trigger first
    ldx #10                 ; ten seconds of 60 frames
@sec:
    ldy #60
@flash:
    jsr wait_frame
    lda RTCLOK+2
    and #$10                ; toggles every 16 frames
    beq @k
    lda #$40
@k:
    sta COLOR4
    sta bgcol
    lda STRIG0
    beq @go
    dey
    bne @flash
    dex
    bne @sec
@go:
    ldx #6
    jsr briefing_go
    jmp start

; Unpack scene cs_s's two packed streams (tools/gengameover.py, genbrief2.py): the bitmap to $4000 (pad bytes first), the colour
; tables to $8800. Tokens: 0 end, 1-127 literals, $80-$BF fill (n+1 copies of the next byte), $C0-$FF copy n+1 from 40 back.
go_unpack:
    ldx cs_s
    lda scn_sl,x
    sta src
    lda scn_sh,x
    sta src+1
    lda #0
    sta dst
    lda #$40
    sta dst+1
    jsr unlz
    ldx cs_s
    lda scn_ql,x
    sta src
    lda scn_qh,x
    sta src+1
    lda #0
    sta dst
    lda #$88
    sta dst+1
    jmp unlz

; Scenes packed in bank 3: copy the stream's pages to $6000 (scratch), unpack to $4000; the same for the tables -> $8800.
stage_scene:
    jsr @stage
    lda #0
    sta dst
    lda #$40
    sta dst+1
    jsr @unp
    ldx cs_s
    lda scn_th,x
    sta src+1
    lda scn_tn,x
    sta rn
    jsr @stage2
    lda #0
    sta dst
    lda #$88
    sta dst+1
@unp:
    lda #0
    sta src
    lda #$60
    sta src+1
    jmp unlz
@stage:
    ldx cs_s
    lda scn_bh,x
    sta src+1
    lda scn_np,x
    sta rn
@stage2:
    lda scn_bp,x
    sta cs_p
    lda #0
    sta src
    sta dst
    lda #$60
    sta dst+1
    jmp cs_copy
unlz:
@t: jsr @get
    beq @end
    bmi @hi
    tax
@lit:
    jsr @get
    jsr @put
    dex
    bne @lit
    beq @t
@hi:
    cmp #$C0
    bcs @cp
    and #$3F
    tax
    inx
    jsr @get
    sta tmp
@fl:
    lda tmp
    jsr @put
    dex
    bne @fl
    beq @t
@cp:
    and #$3F
    tax
    inx
@cl:
    lda dst
    sec
    sbc #40
    sta ptr
    lda dst+1
    sbc #0
    sta ptr+1
    ldy #0
    lda (ptr),y
    jsr @put
    dex
    bne @cl
    beq @t
@end:
    rts
@get:
    ldy #0
    lda (src),y
    inc src
    bne @g
    inc src+1
@g: cmp #0
    rts
@put:
    ldy #0
    sta (dst),y
    inc dst
    bne @p
    inc dst+1
@p: rts

wait_frame:
    lda #0
    sta ATRACT              ; keep attract mode from ever cycling the colours
    lda RTCLOK+2
@w:
    cmp RTCLOK+2
    beq @w
    lda #0
    sta dli_n               ; vertical blank: this frame's interrupt count starts again
    rts

new_game:
    ldx #2                  ; a new random boss-door code: one digit 0-9 for each of the three terminals
@cd:
    lda RANDOM
    and #15
    cmp #10
    bcc @cok
    sbc #10                 ; (10-15 fold onto 0-5)
@cok:
    sta code_dig,x
    dex
    bpl @cd
    jsr init_time
    lda #0
    sta dart_x
    sta mat_s
    sta limp
    lda #LIVES_START
    sta lives
    lda #0
    sta chips
    sta room
    sta gate_i
    sta lock_st
    sta level
    sta snd_t
    sta rob_t
    sta bub_t
    jsr load_room
    jsr respawn_hero
    lda hero_y
    sta prev_hy
    jsr init_robot
    lda rob_y
    sta prev_ry
    jsr reset_lifts
    jsr init_lift
    jsr init_scanners
    lda lift_y
    sta prev_ly
    lda #0
    sta hero_dir
    sta jmode
    sta canim
    sta rcnt
    sta rph
    sta anim
    lda hero_x
    sta last_x
    lda hero_y
    sta last_y
    jsr pick_frame
    jmp draw_hud

; ---------------------------------------------------------------
; Display list: 3 blank lines (puts the playfield top at PMG row 32),
; then 24 rows of ANTIC mode 4 reading from ROOMBUF.
build_dl:
    lda #$70
    sta DLIST
    sta DLIST+1
    lda #$F0                ; last blank line carries a DLI (border -> background grey)
    sta DLIST+2
    lda #$44
    sta DLIST+3
    lda #<ROOMBUF
    sta DLIST+4
    lda #>ROOMBUF
    sta DLIST+5
    ldx #0
    lda #$04
@l:
    sta DLIST+6,x
    inx
    cpx #23
    bne @l
    lda #$80                ; one blank scanline under the last mode line carries the DLI (background grey -> border): the
    sta DLIST+29            ; handler then runs on a line ANTIC is not stealing the CPU's cycles from, so its timing never wobbles
    lda #$41
    sta DLIST+30
    lda #<DLIST
    sta DLIST+31
    lda #>DLIST
    sta DLIST+32
    rts

; Hook up the display list interrupt (the handler is in logic.s).
init_dli:
    lda #<dli
    sta VDSLST
    lda #>dli
    sta VDSLST+1
    lda #$C0
    sta NMIEN               ; vertical blank + display list interrupts
    lda #3
    sta GRACTL              ; (and the players and missiles, which the cut scenes and mini games switch off)
    rts

init_gfx:
    lda #0
    sta AUDCTL
    sta AUDC1               ; sound off
    sta AUDC2
    sta AUDC3
    jsr wait_frame          ; (just after a vertical blank, so the next one is a frame away: safe to change the vector)
    lda #<mus_vbi           ; the deferred vertical blank hook that silences the tune whenever the main loop is not running
    sta VVBLKD
    lda #>mus_vbi
    sta VVBLKD+1
    lda #3
    sta SKCTL               ; POKEY running
    lda #>charset
    sta CHBAS
    lda #COL_PCB
    sta COLOR0              ; ceiling, bricks, rails, chips: brown
    lda #$96
    sta COLOR1              ; ladders: blue
    lda #COL_FLOOR
    sta COLOR2              ; floors, wall mortar, timer digits: black
    lda #COL_BACK
    sta bgcol               ; background grey, put on COLBK by the top DLI
    lda #COL_BORDER
    sta COLOR4              ; COLBK between frames and below the playfield: border
    lda #COL_TRACE
    sta COLOR3              ; circuit traces: black
    lda #COL_SUIT
    sta PCOLR0              ; hero suit and boots: blue-grey
    lda #COL_SKIN
    sta PCOLR2              ; hero head (and raised hands): skin
    lda #COL_CRIMSON
    sta PCOLR1              ; robot (and missile 1: the dart and the enemies' shots)
    lda #$0C
    sta PCOLR3              ; lift platform: light grey
    lda #$01
    sta GPRIOR              ; players in front of the playfield
    lda #<MMEM
    sta ptr
    lda #>MMEM              ; (from the missiles on: $9000-$92FF is code, spy.s)
    sta ptr+1
    ldx #5
    lda #0
@p:
    ldy #0
@b:
    sta (ptr),y
    iny
    bne @b
    inc ptr+1
    dex
    bne @p
    lda #%01010100
    sta SIZEM               ; missiles 1-3 double width = 4 clocks; missile 0 (the hair) normal, 2 clocks
    lda #>PMGBASE
    sta PMBASE
    lda #3
    sta GRACTL
    lda #0
    sta SIZEP0
    sta SIZEP1
    sta SIZEP2
    lda #1
    sta SIZEP3              ; lift platform is double width (16 clocks)
    rts

; ---------------------------------------------------------------
; Player/missile output. Erase the old image, draw the new one.
draw_sprites:
    ldx prev_hy
    ldy #16
    lda #0
@eh:
    sta P0MEM+32,x
    inx
    dey
    bne @eh
    ldx hero_y
    ldy #0
@dh:
    lda (shape),y
    sta P0MEM+32,x
    inx
    iny
    cpy #16
    bne @dh

    ldx prev_hy             ; accent layer (player 2), same rows
    ldy #16
    lda #0
@eh2:
    sta P2MEM+32,x
    inx
    dey
    bne @eh2
    ldx hero_y
    ldy #0
@dh2:
    lda (shape2),y
    sta P2MEM+32,x
    inx
    iny
    cpy #16
    bne @dh2
    ; the shirt: missile 3, whose bits are 7-6 of the missile bytes; the hair: missile 0 (bits 1-0), in the suit's colour
    ldx prev_hy
    ldy #16
@es:
    lda MMEM+32,x
    and #$3C
    sta MMEM+32,x
    inx
    dey
    bne @es
    ldx hfr
    ldy fr_sn,x
    beq @ns                 ; no shirt in this frame (the rolling ball)
    lda fr_sr,x
    clc
    adc hero_y
    sta tmp
    lda fr_sx,x
    clc
    adc hero_x
    adc #48
    sta HPOSM3
    ldx tmp
@ds:
    lda MMEM+32,x
    ora #$C0
    sta MMEM+32,x
    inx
    dey
    bne @ds
    beq @sd
@ns:
    lda #0
    sta HPOSM3
@sd:
    ldx hfr                 ; the hair: the head's top row, 2 clocks wide (none in the tucked ball)
    lda fr_hn,x
    beq @nh
    lda fr_hx,x
    clc
    adc hero_x
    adc #48
    sta HPOSM0
    ldx hfr
    lda fr_hr,x
    clc
    adc hero_y
    tax
    lda MMEM+32,x
    ora #$03
    sta MMEM+32,x
    jmp @hd
@nh:
    lda #0
    sta HPOSM0
@hd:
    lda hero_y
    sta prev_hy

    ldx prev_ry
    ldy #16
    lda #0
@er:
    sta P1MEM+32,x
    inx
    dey
    bne @er
    ldx rob_y
    ldy #0
@dr:
    lda (rshp),y
    sta P1MEM+32,x
    inx
    iny
    cpy #16
    bne @dr
    lda rob_y
    sta prev_ry

    ldx prev_ly             ; lift platform (player 3)
    ldy #4
    lda #0
@el:
    sta P3MEM+32,x
    inx
    dey
    bne @el
    ldx lift_y
    ldy #0
@dl:
    lda lift_shape,y
    sta P3MEM+32,x
    inx
    iny
    cpy #4
    bne @dl
    lda lift_y
    sta prev_ly
    lda lift_on
    beq @nolift             ; no lift in this room: park the sprite off-screen
    lda lift_x
    clc
    adc #48
@nolift:
    sta HPOSP3

    lda hero_x
    clc
    adc #48                 ; left edge of the normal-width playfield
    sta HPOSP0
    sta HPOSP2              ; accent layer sits exactly on the suit layer
    lda rob_x
    clc
    adc #48
    sta HPOSP1
    lda rob_y               ; parked below the screen (the arena has no robot): push it off the side too,
    cmp #$C8                ; or the overscan of a real TV shows the top half of it at the bottom
    bcc @rv
    lda #0
    sta HPOSP1
@rv:

    lda dart_x              ; the dart: missile 1, in place of the floor-11 bar
    beq @nd
    clc
    adc #48
    sta HPOSM1
@nd:
    rts

; ---------------------------------------------------------------
; 130XE banking. One room per bank, at the $4000 window.
; While the window is open the CPU cannot see main RAM $4000-$7FFF, so
; the copy loop, its source, and its destination all live outside it.
copy960:
    ldx #3
@page:
    ldy #0
@b:
    lda (src),y
    sta (dst),y
    iny
    bne @b
    inc src+1
    inc dst+1
    dex
    bne @page
    ldy #0
@t:
    lda (src),y
    sta (dst),y
    iny
    cpy #192
    bne @t
    rts

; New game: copy every room's pristine map (a second set of banks, never
; modified) over its live copy, undoing collected chips and opened gates.
reset_rooms:
    lda #0
    sta bk
@room:
    ldx bk
    lda rm_wlo,x
    sta src
    lda rm_whi,x
    sta src+1
    lda #<ROOMBUF
    sta dst
    lda #>ROOMBUF
    sta dst+1
    lda pbankport,x
    jsr xfer_a              ; pristine copy -> ROOMBUF
    lda bk
    jsr save_room           ; ROOMBUF -> live copy
    inc bk
    lda bk
    cmp #NUM_ROOMS
    bne @room
    rts

; A = room: bring it from its bank into ROOMBUF (which ANTIC displays).
load_room:
    sta bk
    tax
    lda rm_wlo,x            ; the room's slot in the $4000 window
    sta src
    lda rm_whi,x
    sta src+1
    lda #<ROOMBUF
    sta dst
    lda #>ROOMBUF
    sta dst+1
    jmp xfer

; A = room: write ROOMBUF back into that room's bank.
save_room:
    sta bk
    tax
    lda #<ROOMBUF
    sta src
    lda #>ROOMBUF
    sta src+1
    lda rm_wlo,x
    sta dst
    lda rm_whi,x
    sta dst+1
    ; fall through

; Open bank 'bk', copy 960 bytes src -> dst, restore normal memory.
xfer:
    ldx bk
    lda bankport,x
xfer_a:                     ; A = PORTB value that opens the bank
    sei
    sta PORTB
    jsr copy960
    lda #PORTB_MAIN
    sta PORTB
    cli
    rts

.include "logic.s"
.include "lock.s"
.include "mg.s"
.include "early.s"
.include "early.inc"
.include "mg.inc"
.include "mg1.s"
.include "mg2.s"
.include "boss.s"
.include "brief2.inc"       ; the keypad briefing (scene 4), main RAM $A400
.include "gover.inc"        ; the game over screen (scene 6), main RAM $A200
.include "spy.s"
.include "gfx.s"
.include "shapes.inc"
.include "tune.inc"

.include "cut.inc"           ; the two cut-scene frames, for extended bank 1
.include "rooms.inc"          ; room maps go to the extended banks, tables to RODATA

.segment "ENDMARK"
endmark:
    .byte 0

.segment "RUNHDR"
    .word $02E0, $02E1, start
