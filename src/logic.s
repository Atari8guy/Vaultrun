; Hero and robot logic.
; Coordinates: x in colour clocks (0..152), y in scanlines (top of sprite).
; A tile is 4 clocks wide and 8 scanlines tall; the hero is 8 x 16.

TILE_CHIP  = 5
TILE_SW_OFF = 19            ; puzzle switch (off), switch (on), gate
TILE_SW_ON  = 20
TILE_GATE   = 21            ; 21 full, 22-24 fading (21 and 22 solid)
TILE_GATE_LAST = 24
GATE_STEP   = 6             ; frames per fade step
TILE_LOCK_T   = 25         ; padlock on the last room's exit: closed (top, bottom), open
TILE_LOCK_B   = 26
TILE_LOCK_OPEN_T = 27
TILE_LOCK_OPEN_B = 28
TILE_SW_OFF_R = 29          ; terminal: monitor top-right (off), (on), keyboard and desk (left, right)
TILE_SW_ON_R  = 30
TILE_PLATE  = 33            ; pressure plate (solid, like a floor)
TILE_PCB    = 34            ; first PCB trace glyph; these have no flags
TILE_PULSE = 123            ; the floor plate with a green line: the scanner pulses (the floor interrupt makes COLOR0 green on that line)
TILE_MAT0  = 124            ; the three stages of a chip materializing (level-0 charset only): blue energy condensing into it
TILE_LIFE  = 127            ; the little hero icon: one per life left (top right of the info row)
land_t  = $7F94             ; frames of landing squash left
prev_air = $7F95            ; 1 if the hero was in the air at the last frame pick
run_t   = $7F96             ; video frames in the current run frame
run_f   = $7F97             ; the current run frame 0-5
prev_dir = $7F98            ; the facing at the last frame (a change on the ground while moving is a turn: the skid)
skid_t  = $7F99             ; frames of skid left
idle_t  = $7F9A             ; frames standing still (breathing starts after a while)
limp_h  = $7FA7             ; frames the limp animation keeps running after a step
dth_t   = $7F9B             ; the death animation's frame counter
snd_s   = $7F9C             ; a sweeping sound's pitch step per frame (0 = none)
snd_f   = $7F9D             ; ... and its current AUDF1
TILE_DIGIT = 6              ; glyphs 6-15 = '0'-'9', 16 = ':'
TILE_COLON = 16
HUD_TIME   = $00            ; digits use COLOR2 (black); bit 7 would select COLOR3,
                            ; which is now the lift shaft's dark grey
HUD_CHIPS  = 9              ; chip icons start at this column of row 0

.segment "RODATA"
; tile flags: bit0 solid, bit1 ladder, bit2 item, bit3 switch. Ids 4 and 17 are lift rails
; (not solid). Every id that can appear below the info row needs an entry.
gate_seq: .byte 22, 21, 22, 23, 22, 23, 24, 23, 24, 0   ; flicker out
tileflags: .byte 0,1,2,1,0,4
    .res 13, 0              ; ids 6-18: digits, colon, right rail, shaft backdrop
    .byte 8, 0, 1, 1, 0, 0  ; 19 switch off, 20 on, 21-22 gate (solid), 23-24 fading gate
    .byte 0, 0, 0, 0        ; 25-28 padlock pictures
    .byte 8, 0, 0, 0        ; 29 monitor top-right off (a switch too), 30 on, 31-32 desk
    .byte 1                 ; 33 pressure plate (solid)

; row base addresses into ROOMBUF (rows 24-26 alias row 23 so a stray
; lookup below the screen stays harmless)
rowlo: .repeat 27, r
    .byte <(ROOMBUF + .min(r, 23) * 40)
.endrepeat
rowhi: .repeat 27, r
    .byte >(ROOMBUF + .min(r, 23) * 40)
.endrepeat

.segment "CODE"

; ---------------------------------------------------------------
; Tile access. get_tile: A = column, Y = row -> A = tile id.
; Leaves ptr pointing at the row and tcol holding the column.
get_tile:
    sta tcol
    lda rowlo,y
    sta ptr
    lda rowhi,y
    sta ptr+1
    ldy tcol
    lda (ptr),y
    rts

; get_flags: A = column, Y = row -> A = tile flags
get_flags:
    jsr get_tile
    and #$7F                ; bit 7 only picks the colour register
    cmp #TILE_PCB           ; trace pictures are plain background
    bcs @none
    tay
    lda tileflags,y
    rts
@none:
    lda #0
    rts

; Hero foot columns (c0, c1) and centre column (cc)
calc_cols:
    lda hero_x
    clc
    adc #1
    lsr
    lsr
    sta c0
    lda hero_x
    clc
    adc #4
    lsr
    lsr
    sta cc
    lda hero_x
    clc
    adc #6
    lsr
    lsr
    sta c1
    rts

; check_support: carry set if the hero is standing on something.
; Only possible when feet are on a tile boundary (y mod 8 = 0).
check_support:
    jsr lift_supports       ; standing on (or landing on) the lift platform?
    bcs @yes
    lda hero_y
    and #7
    bne @no
    jsr calc_cols
    lda hero_y
    clc
    adc #16
    lsr
    lsr
    lsr
    sta frow
    tay
    lda c0
    jsr get_flags
    and #1
    bne @yes
    ldy frow
    lda c1
    jsr get_flags
    and #1
    bne @yes
    ; top of a ladder counts as ground when nothing ladder-like is above
    ldy frow
    lda cc
    jsr get_flags
    and #2
    beq @no
    ldy frow
    dey
    lda cc
    jsr get_flags
    and #2
    bne @no
@yes:
    sec
    rts
@no:
    clc
    rts

; solid_col: A = column; carry set if that column is solid anywhere
; along the hero's body (top, middle, bottom rows).
solid_col:
    sta scol
    lda hero_y
    lsr
    lsr
    lsr
    tay
    lda scol
    jsr get_flags
    and #1
    bne @s
    lda hero_y
    clc
    adc #8
    lsr
    lsr
    lsr
    tay
    lda scol
    jsr get_flags
    and #1
    bne @s
    lda hero_y
    clc
    adc #15
    lsr
    lsr
    lsr
    tay
    lda scol
    jsr get_flags
    and #1
    bne @s
    clc
    rts
@s:
    sec
    rts

; ---------------------------------------------------------------
; Joystick, read once per frame (the lift and the hero both use it).
read_input:
    lda STICK0
    eor #$0F
    and #$0F            ; bit0 up, bit1 down, bit2 left, bit3 right
    sta inp
    lda STRIG0
    sta trig            ; 0 = pressed
    rts

update_hero:
    lda hstate
    beq hero_ground
    cmp #1
    bne @cl
    jmp hero_air
@cl: jmp hero_climb

hero_ground:
    lda hero_y
    sta fall_y
    lda inp
    and #1
    beq @noup
    jsr calc_cols       ; up on a ladder: grab it
    lda hero_y
    clc
    adc #8
    lsr
    lsr
    lsr
    tay
    lda cc
    jsr get_flags
    and #2
    beq @noup
    lda #2
    sta hstate
    rts
@noup:
    lda inp
    and #2
    beq @nodown
    jsr calc_cols       ; down onto a ladder top: start climbing
    lda hero_y
    clc
    adc #16
    lsr
    lsr
    lsr
    tay
    lda cc
    jsr get_flags
    and #2
    beq @nodown
    lda #2
    sta hstate
    lda hero_y
    clc
    adc #2
    sta hero_y
    rts
@nodown:
    lda inp                 ; stick down on the floor: duck (jmode 2), and stay put
    and #2
    beq @up
    lda #2
    sta jmode
    rts
@up:
    ldx jmode
    sta jmode
    cpx #2
    bne @nohop
    lda #5                  ; letting go of down: spring up out of the push-up pose (a little hop, arms wide)
    sta jcnt
    lda #1
    sta hstate
    rts
@nohop:
    lda trig
    bne @walk
    lda #14             ; jump: 14 frames x 2 px
    sta jcnt
    lda #1
    sta hstate
    sta jmode           ; this jump is a tuck and roll
    lda #$FF
    sta rcnt            ; wraps to 0 on the first frame, so phase 0 gets a full 3 frames
    lda #0
    sta rph
    rts
@walk:
    jsr hero_walk
    jsr check_support
    bcs @ok
    lda #1              ; walked off an edge: fall
    sta hstate
    lda #0
    sta jcnt
@ok:
    rts

hero_air:
    lda jcnt
    beq @fall
    jsr calc_cols       ; rising: stop if head hits something solid
    lda hero_y
    sec
    sbc #2
    lsr
    lsr
    lsr
    sta hrow
    tay
    lda c0
    jsr get_flags
    and #1
    bne @bonk
    ldy hrow
    lda c1
    jsr get_flags
    and #1
    bne @bonk
    dec jcnt
    lda hero_y
    sec
    sbc #2
    sta hero_y
    jmp hero_walk       ; air control (tail call)
@bonk:
    lda #0
    sta jcnt
    jmp hero_walk
@fall:
    lda hero_y
    clc
    adc #2
    sta hero_y
    jsr check_support
    bcc @still
    lda hero_y          ; landed: a fall of more than a level costs his stride (and a grunt)
    sec
    sbc fall_y
    bcc @ok                 ; (landing higher than he took off, on top of a block: no fall at all)
    cmp #LIMP_FALL
    bcc @ok
    lda #1
    sta limp
    lda #$F8
    sta AUDF1
    lda #$8B
    sta AUDC1
    lda #16
    sta snd_t
@ok:
    lda #0
    sta hstate
    sta jmode
    rts
@still:
    jmp hero_walk

hero_climb:
    lda hero_y
    sta fall_y
    lda limp
    beq @go
    lda anim
    and #1
    beq @go
    rts
@go:
    jsr calc_cols
    lda inp
    and #1
    beq @nu
    lda hero_y          ; up: need ladder under the new feet position
    clc
    adc #14
    lsr
    lsr
    lsr
    tay
    lda cc
    jsr get_flags
    and #2
    beq @chk
    lda hero_y
    sec
    sbc #2
    sta hero_y
    jmp @chk
@nu:
    lda inp
    and #2
    beq @chk
    lda hero_y          ; down: only while there is ladder below the feet
    clc
    adc #16
    lsr
    lsr
    lsr
    tay
    lda cc
    jsr get_flags
    and #2
    beq @chk
    lda hero_y
    clc
    adc #2
    sta hero_y
@chk:
    lda hero_y
    cmp #176
    bcc @below
    jmp room_down       ; down through the hole in the bottom floor
@below:
    cmp #10
    bcs @inside
    jmp room_up         ; up through the ladder in the ceiling
@inside:
    jsr check_support
    bcc @r
    lda #0              ; reached floor or ladder top
    sta hstate
@r:
    rts

; Horizontal movement, one clock per frame, with tile collision and
; room changes at the screen edges.
hero_walk:
    lda limp                ; hurt by a fall: half speed, one frame in two
    beq @go
    lda anim
    and #1
    beq @go
    rts
@go:
    lda inp
    and #8
    beq @notr
    lda #0
    sta hero_dir        ; face right even if a wall blocks the step
    lda hero_x
    cmp #152
    bcc @rok
    jmp room_next
@rok:
    clc
    adc #8
    lsr
    lsr
    jsr solid_col
    bcs @notr
    inc hero_x
@notr:
    lda inp
    and #4
    beq @notl
    lda #1
    sta hero_dir
    lda hero_x
    bne @lok
    jmp room_prev
@lok:
    sec
    sbc #1
    lsr
    lsr
    jsr solid_col
    bcs @notl
    dec hero_x
@notl:
    rts

; ---------------------------------------------------------------
; Room changes. rm_nl / rm_nr / rm_nu / rm_nd give the room beyond each edge
; ($FF none, $FE the vault door). The current room is written back to its bank first (so
; picked-up chips and opened gates stay that way), then the neighbour is brought in.
room_next:
    ldx room
    lda rm_nr,x
    cmp #$FE
    bne @n
    jmp exit_try            ; the vault door
@n:
    cmp #$FF
    beq @r
    ldx #1
    stx hero_x
    jmp change_room
@r:
    rts

room_prev:
    ldx room
    lda rm_nl,x
    cmp #$FF
    beq @r
    ldx #151
    stx hero_x
    jmp change_room
@r:
    rts

; Climbed off the top of the screen (a ladder through the ceiling): arrive at the bottom
; of the room above, on its hole in the floor.
room_up:
    ldx room
    lda rm_nu,x
    cmp #$FF
    beq @stop
    cmp #$FD
    bne @go
    jmp door_try            ; the boss door
@go:
    ldx #170
    stx hero_y
    jmp change_room
@stop:
    lda #10
    sta hero_y
    rts

; Climbed down through the bottom floor: arrive at the top of the room below, on its ladder.
room_down:
    ldx room
    lda rm_nd,x
    cmp #$FF
    beq @stop
    ldx #12
    stx hero_y
    jmp change_room
@stop:
    lda #174
    sta hero_y
    rts

; A = room to go to; hero_x / hero_y are already set for the arrival.
change_room:
    pha
    lda dart_x
    beq @nd
    jsr dart_end            ; a dart in flight does not follow the hero
@nd:
    jsr save_lift
    jsr finish_gates
    jsr finish_mat
    jsr bubble_hide
    lda room
    jsr save_room
    pla
    sta room
    ; falls through

enter_room:
    lda hero_y              ; (a fall across a room edge starts over: no limp from the wrap-around)
    sta fall_y
    ldx room
    lda rm_cs,x             ; each level has its own charset (its own PCB traces)
    sta CHBAS
    lda room
    jsr load_room
    jsr draw_hud
    jsr init_lift
    jsr init_scanners
    jsr init_robot
    jmp spy_greet

; ---------------------------------------------------------------
; Chip pickup: look at the centre column across the hero's body rows.
collect:
    jsr calc_cols
    lda hero_y
    lsr
    lsr
    lsr
    tay
    jsr try_chip
    lda hero_y
    clc
    adc #8
    lsr
    lsr
    lsr
    tay
    jsr try_chip
    lda hero_y
    clc
    adc #15
    lsr
    lsr
    lsr
    tay
    jmp try_chip

try_chip:
    lda cc
    jsr get_tile
    cmp #TILE_CHIP
    beq @chip
    cmp #TILE_SW_OFF
    beq @sw
    cmp #TILE_SW_OFF_R
    bne @r
@sw:                        ; the terminal's monitor: a mini game first (if it has one), then light it up and open the gates
    ldx room
    lda rm_call,x           ; a room with a call terminal (half width): it brings the lift up to the top stop
    beq @gt
    lda lift_on
    beq @cr
    lda lift_hi             ; the terminal on the top floor brings the lift to the top stop ...
    ldx hero_y
    cpx #100
    bcc @ct
    lda lift_lo             ; ... the one on the bottom floor to the bottom stop
@ct:
    sta lift_tgt
@cr:
    rts
@gt:
    lda rm_term,x
    beq @open
    jsr run_term
    bcs @open
    lda hero_x              ; given up: step back from the terminal
    sec
    sbc #16
    bcs @bk
    lda #8
@bk:
    sta hero_x
    rts
@open:
    jsr light_terminal
    lda #1                  ; start the gates' fade-out
    sta gate_i
    sta gate_c
    rts
@chip:
    ldy tcol
    lda #0
    sta (ptr),y
    inc chips
    jmp draw_hud
@r:
    rts

; The gate fades out in steps: every GATE_STEP frames its tiles change to the next id
; in gate_seq (full, thinning, gone). gate_i is the next step (0 = idle).
update_gates:
    lda gate_i
    beq @r
    jsr zap
    dec gate_c
    bne @r
    lda #GATE_STEP
    sta gate_c
    ldx gate_i
    lda gate_seq-1,x
    jsr set_gates
    ldx gate_i
    lda gate_seq-1,x
    beq @done
    inc gate_i
    rts
@done:
    lda #0
    sta gate_i
    sta AUDC1               ; the crackle stops with the gate
@r:
    rts

; Electricity crackle, one burst per frame while the gate fades: random pitch,
; alternating noise ($80) and buzz ($C0) distortion, volume dying away with gate_i.
zap:
    lda RANDOM
    and #$3F
    ora #$08
    sta AUDF1
    lda #12
    sec
    sbc gate_i
    sta gnew
    lda RANDOM
    and #$40
    ora #$80
    ora gnew
    sta AUDC1
    rts

; Leaving the room mid-fade: finish at once so the saved map has no half-gate.
finish_gates:
    lda gate_i
    beq @r
    lda #0
    sta gate_i
    sta AUDC1
    jmp set_gates
@r:
    rts

; The terminal's two monitor tiles go from off (19, 29) to on (20, 30) wherever they are in the live map.
light_terminal:
    lda #<ROOMBUF
    sta src
    lda #>ROOMBUF
    sta src+1
    ldx #3
@page:
    ldy #0
@b:
    jsr @one
    iny
    bne @b
    inc src+1
    dex
    bne @page
    ldy #0
@t:
    jsr @one
    iny
    cpy #192
    bne @t
    rts
@one:
    lda (src),y
    cmp #TILE_SW_OFF
    bne @r
    lda #TILE_SW_ON
    sta (src),y
    rts
@r:
    cmp #TILE_SW_OFF_R
    bne @s
    lda #TILE_SW_ON_R
    sta (src),y
@s:
    rts

; A = new tile id: replace every gate tile (ids 21-24) in the live map.
set_gates:
    sta gnew
    lda #<ROOMBUF
    sta src
    lda #>ROOMBUF
    sta src+1
    ldx #3
@page:
    ldy #0
@b:
    jsr @one
    iny
    bne @b
    inc src+1
    dex
    bne @page
    ldy #0
@t:
    jsr @one
    iny
    cpy #192
    bne @t
    rts
@one:
    lda (src),y
    cmp #TILE_GATE
    bcc @s
    cmp #TILE_GATE_LAST+1
    bcs @s
    lda gnew
    sta (src),y
@s:
    rts

; Info row (row 0): time left as MM:SS in columns 1-5, then one chip icon
; per chip collected starting at column HUD_CHIPS.
draw_hud:
    ldx #39
    lda #0
@c:
    sta ROOMBUF,x
    dex
    bpl @c
    jsr draw_time
    ldx lives               ; lives left: one little hero each from column 35 on
    beq @nl
@lv:
    lda #TILE_LIFE
    sta ROOMBUF+34,x
    dex
    bne @lv
@nl:
    lda level               ; one chip icon and the number of chips still to collect in this stage
    beq @t0
    lda #TOTAL_CHIPS2
    bne @t1
@t0:
    lda #TOTAL_CHIPS
@t1:
    sec
    sbc chips
    bcs @ok
    lda #0
@ok:
    ldx #0
@dg:
    cmp #10
    bcc @de
    sbc #10
    inx
    bne @dg
@de:
    pha
    lda #TILE_CHIP
    sta ROOMBUF+HUD_CHIPS
    txa
    clc
    adc #TILE_DIGIT|HUD_TIME
    sta ROOMBUF+HUD_CHIPS+1
    pla
    clc
    adc #TILE_DIGIT|HUD_TIME
    sta ROOMBUF+HUD_CHIPS+2
    rts

draw_time:
    lda m1
    clc
    adc #TILE_DIGIT|HUD_TIME
    sta ROOMBUF+1
    lda m0
    clc
    adc #TILE_DIGIT|HUD_TIME
    sta ROOMBUF+2
    lda #TILE_COLON|HUD_TIME
    sta ROOMBUF+3
    lda s1
    clc
    adc #TILE_DIGIT|HUD_TIME
    sta ROOMBUF+4
    lda s0
    clc
    adc #TILE_DIGIT|HUD_TIME
    sta ROOMBUF+5
    rts

; ---------------------------------------------------------------
; Countdown. Counts real video frames (60 per second on NTSC) from the
; OS frame clock, so a slow frame can't make the timer lose time.
init_time:
    lda #TIME_M1
    sta m1
    lda #TIME_M0
    sta m0
    lda #0
    sta s1
    sta s0
    sta timeup
    lda #60
    sta tick
    lda RTCLOK+2
    sta tclk
    rts

update_time:
@again:
    lda tclk
    cmp RTCLOK+2
    beq @done
    inc tclk
    dec tick
    bne @again
    lda #60
    sta tick
    jsr dec_second
    jsr draw_time
    jmp @again
@done:
    rts

; One second off the MM:SS digits; sets timeup when 00:00 is reached.
dec_second:
    lda s0
    beq @s0z
    dec s0
    jmp @chk
@s0z:
    lda s1
    beq @s1z
    dec s1
    lda #9
    sta s0
    jmp @chk
@s1z:
    lda m0                  ; borrow from the minutes
    ora m1
    beq @chk                ; already 00:00
    lda #5
    sta s1
    lda #9
    sta s0
    lda m0
    beq @m0z
    dec m0
    jmp @chk
@m0z:
    lda #9
    sta m0
    dec m1
@chk:
    lda m1                  ; time is up when every digit is zero
    ora m0
    ora s1
    ora s0
    bne @r
    lda #1
    sta timeup
@r:
    rts

; ---------------------------------------------------------------
; Robot: patrols between rob_min and rob_max at 1 clock / 2 frames.
init_robot:
    ldx room
    lda rm_rlo,x
    sta rob_min
    sta rob_x
    lda rm_rhi,x
    sta rob_max
    lda rm_ry,x
    sta rob_y
    lda rm_spy,x
    sta spy_on
    bne @spy
    lda #<rob_shape
    sta rshp
    lda #>rob_shape
    sta rshp+1
    lda #1
    sta rob_dx
    rts
@spy:                       ; the spy stands still
    lda #<spy_shape
    sta rshp
    lda #>spy_shape
    sta rshp+1
    lda #0
    sta rob_dx
    rts

; (update_robot: in the spare player memory run, spy.s)

; ---------------------------------------------------------------
; Lifts. One platform per room, drawn on player 3. It travels between
; floor stops (floor_y table, index 0 = top floor); a stop is a floor
; surface, so at a stop the platform is flush with the floor. Stand on it
; and push up or down to send it one floor; it keeps going to that floor
; even if you step off. lift_idx is the stop it last reached, lift_tgt
; the stop it is heading for.
init_lift:
    ldx room
    lda rm_lon,x
    sta lift_on
    lda rm_lx,x
    sta lift_x
    lda rm_lhi,x
    sta lift_hi
    lda rm_llo,x
    sta lift_lo
    lda lstop,x             ; wherever it was left (bottom stop on a new game)
    sta lift_idx
    sta lift_tgt
    tax
    lda floor_y,x
    sta lift_y
    rts

; New game: every lift goes back to its bottom stop.
reset_lifts:
    ldx #0
@l:
    lda rm_llo,x
    sta lstop,x
    inx
    cpx #NUM_ROOMS
    bne @l
    rts

; Leaving a room: remember where its lift is heading. A lift that is
; still travelling finishes its trip while the player is away.
save_lift:
    ldx room
    lda lift_lo             ; the lift goes back to its bottom stop whenever you leave (so it can never be
    sta lstop,x             ; stranded out of reach: only the rider can send it)
    rts

; lift_supports: carry set if the hero's feet are on the platform. The
; platform is 16 clocks wide; the hero only needs to overlap it. Landing
; is forgiving: feet up to 3 scanlines below the surface still count
; (the lift may be rising into a falling hero), and the hero is snapped on.
lift_supports:
    lda lift_on
    beq @no
    lda hero_x
    clc
    adc #6
    sec
    sbc lift_x
    bcc @no                 ; hero entirely left of the platform
    cmp #21
    bcs @no                 ; hero entirely right of it
    lda hero_y
    clc
    adc #16                 ; feet
    sec
    sbc lift_y
    bcc @no                 ; feet still above the surface
    cmp #4
    bcs @no                 ; well below it
    lda lift_y
    sec
    sbc #16
    sta hero_y              ; snap onto the platform
    sec
    rts
@no:
    clc
    rts

; lift_riding: carry set if the hero is on the platform AND fully inside
; the shaft, so it is safe to carry him (and take commands from him).
lift_riding:
    jsr lift_supports
    bcc @no
    lda hero_x
    sec
    sbc lift_x
    bcc @no
    cmp #9
    bcs @no
    sec
    rts
@no:
    clc
    rts

update_lift:
    lda lift_on
    beq @r
    ldx lift_tgt
    lda floor_y,x
    cmp lift_y
    bne @moving
    stx lift_idx            ; arrived: stationary at stop lift_tgt
    jsr lift_riding         ; only the rider can send it
    bcc @r
    lda inp
    and #1
    beq @nu
    lda lift_idx            ; up: next stop towards the top
    cmp lift_hi
    beq @r
    sec
    sbc #1
    sta lift_tgt
    jmp update_lift
@nu:
    lda inp
    and #2
    beq @r
    lda lift_idx            ; down: next stop towards the bottom
    cmp lift_lo
    bcs @r
    clc
    adc #1
    sta lift_tgt
    jmp update_lift
@moving:
    lda #0
    sta tmp
    jsr lift_riding         ; carry the hero if he is on board
    bcc @go
    inc tmp
@go:
    ldx lift_tgt
    lda floor_y,x
    cmp lift_y
    bcc @up                 ; target above us
    lda lift_y
    clc
    adc #2
    sta lift_y
    lda tmp
    beq @r
    lda hero_y
    clc
    adc #2
    sta hero_y
    rts
@up:
    lda lift_y
    sec
    sbc #2
    sta lift_y
    lda tmp
    beq @r
    lda hero_y
    sec
    sbc #2
    sta hero_y
@r:
    rts

; ---------------------------------------------------------------
; Choose which hero frame to draw. Frame ids: 0 stand, 1-4 run,
; 5-6 climb, 7-10 tuck-and-roll, 11 fall; +12 when facing left.
pick_frame:
    lda hero_x
    eor last_x
    sta mv_x
    lda hero_y
    eor last_y
    sta mv_y
    lda limp                ; limping moves him every other frame: count him as moving for two frames after each step,
    beq @nlh                ; or he would flicker between the run and the stand frames
    lda mv_x
    beq @lh
    lda #2
    sta limp_h
    bne @nlh
@lh:
    lda limp_h
    beq @nlh
    dec limp_h
    lda #1
    sta mv_x
@nlh:
    lda hero_x
    sta last_x
    lda hero_y
    sta last_y
    inc anim
    lda hero_dir            ; a turn on the ground while moving: skid for 5 frames
    cmp prev_dir
    beq @pd
    sta prev_dir
    lda mv_x
    beq @pd
    lda hstate
    bne @pd
    lda #5
    sta skid_t
@pd:
    lda hstate
    cmp #2
    bne :+
    jmp @climb
:
    cmp #1
    bne :+
    jmp @air
:
    lda #0                  ; on the ground (or just landed)
    ldx prev_air
    beq @gl
    sta prev_air
    lda #3
    sta land_t              ; 3 frames of landing squash
@gl:
    lda jmode           ; ducking: the crouch frame (30, mirrored 31)
    beq @nd
    lda #0
    sta skid_t
    sta idle_t
    lda #30
    clc
    adc hero_dir
    tax
    jmp show_frame
@nd:
    lda land_t
    beq @nl
    dec land_t
    lda #14                 ; the landing squash
    beq :+
    jmp @set
:
@nl:
    lda skid_t
    beq @nsk
    dec skid_t
    lda #0
    sta idle_t
    lda #34                 ; the skid frame (34, mirrored 35)
    clc
    adc hero_dir
    tax
    jmp show_frame
@nsk:
    lda mv_x            ; on the ground: run if moving, otherwise stand
    beq @stand
    lda #0
    sta idle_t
    inc run_t           ; the six run frames last 3 video frames each
    lda run_t
    cmp #3
    bcc @rf0
    lda #0
    sta run_t
    inc run_f
    lda run_f
    cmp #6
    bcc @rf0
    lda #0
    sta run_f
@rf0:
    lda run_f
    clc
    adc #1
    bne @set
@stand:
    sta run_t               ; (A = 0 from the lda mv_x) a standing hero starts the next run from the first frame
    sta run_f
    lda idle_t
    cmp #100
    bcs @idle
    inc idle_t
    lda #0
    beq @set
@idle:
    lda anim                ; after a couple of seconds still: breathe, a scanline lower for half of every 64 frames
    and #$20
    beq @set
    lda #36                 ; the breathing frame (36, mirrored 37)
    clc
    adc hero_dir
    tax
    jmp show_frame
@climb:
    lda mv_y
    beq @cs
    inc canim           ; swap hands and feet every 4 frames of climbing
@cs:
    lda #0
    sta idle_t
    lda canim
    lsr
    lsr
    and #3                  ; four phases: hand, together, other hand, together
    lsr
    bcs @cmid
    clc
    adc #7
    bne @set
@cmid:
    lda #32                 ; the hands-together frame (32, mirrored 33)
    clc
    adc hero_dir
    tax
    jmp show_frame
@air:
    lda #0
    sta idle_t
    lda #1
    sta prev_air
    lda jmode
    beq @fall
    inc rcnt                ; a jump: tucked and spinning all the way, the phase advances every 3 frames
    lda rcnt
    cmp #3
    bcc @rf
    lda #0
    sta rcnt
    inc rph
@rf:
    lda rph
    and #3
    clc
    adc #9
    bne @set
@fall:
    lda #13
@set:
    ldx hero_dir
    beq show_frame
    clc
    adc #15
show_frame:
    tax
    stx hfr
    lda fr_lo,x
    sta shape
    lda fr_hi,x
    sta shape+1
    lda shape               ; accent layer is the 16 bytes after the suit layer
    clc
    adc #16
    sta shape2
    lda shape+1
    adc #0
    sta shape2+1
    rts

; ---------------------------------------------------------------
; Scanner beams. Three thin green bands (3 scanlines) sweep up and down the room, each inside its own zone of mode lines
; (bz_lo / bz_hi: the scanline where the beam starts, 1 per frame, bouncing at the zone ends). The beam is a colour change:
; for its scanlines the dli turns COLOR3 (black: only the circuit traces of the background are drawn in it, map code | $80) green, so the green
; shows only on the traces, never on the grey or on the floors, blocks and terminals. Zones are separate so the display list interrupts keep their order:
; 1-3 the beams, 4 the spy's (her room), then the bottom one. scan_x = a beam's first scanline (playfield scanline 0 = the top of
; the info row), scan_d its direction, scan_lo_c / scan_hi_c the zone.
init_scanners:
    ldx #2
@l:
    lda bz_lo,x
    sta scan_lo_c,x
    lda bz_hi,x
    sta scan_hi_c,x
    lda bz_lo,x             ; start part-way along, clamped to the far end
    clc
    adc sc_phase,x
    bcs @clamp
    cmp scan_hi_c,x
    bcc @set
@clamp:
    lda scan_hi_c,x
@set:
    sta scan_x,x
    lda #1                  ; even zones start downwards, odd upwards
    sta scan_d,x
    txa
    and #1
    beq @next
    lda #$FF
    sta scan_d,x
@next:
    dex
    bpl @l
    rts

update_scanners:
    inc scan_t              ; step only every SCAN_DIV-th frame
    lda scan_t
    and #SCAN_DIV-1
    bne @idle
    ldx #2
@l:
    lda scan_d,x
    bmi @left
    lda scan_x,x            ; heading down
    cmp scan_hi_c,x
    bcc @right              ; not at the end yet: step
    lda #$FF                ; at the bottom end: turn round
    sta scan_d,x
    bne @next               ; always taken (A = $FF)
@right:
    inc scan_x,x
    jmp @next
@left:
    lda scan_x,x            ; heading up
    cmp scan_lo_c,x
    beq @turn               ; at the top end
    bcs @step               ; still below it: step
@turn:
    lda #1
    sta scan_d,x
    bne @next               ; always taken (A = 1)
@step:
    dec scan_x,x
@next:
    dex
    bpl @l
@idle:
    rts

beam_l  = $7F8E             ; (3) scanlines the interrupt waits after its first line, per beam
beam_r  = $7F91             ; (3) display list offset where the beam's interrupt is flagged (0 = none yet)

; First thing after the vertical blank (before ANTIC reaches the beams): move each beam's DLI flag in the display list.
; Beam scanline S: the interrupt comes on mode line r_f (its last scanline), the handler's first WSYNC lands on the
; hardware one line after the start of line r_f + 1 and every further WSYNC adds one, so with t = S - 1
; r_f + 1 = t >> 3 (list offset of line r_f = (t >> 3) + 4) and the extra WSYNCs = t & 7.
beam_flags:
    ldx #2
@l:
    ldy beam_r,x
    beq @s
    lda #$04
    sta DLIST,y
@s:
    lda scan_x,x
    sec
    sbc #1
    pha
    and #7
    sta beam_l,x
    pla
    lsr
    lsr
    lsr
    clc
    adc #4
    tay
    sta beam_r,x
    lda #$84
    sta DLIST,y
    dex
    bpl @l
    rts

; Display list interrupt. Numbered per frame by dli_n: 0 the end of the top blank lines, 1-3 the three scanner beams
; (above), 4 the spy's (her room) and then the last mode line.
dli:
    pha
    txa
    pha
    ldx dli_n
    beq @top                ; (the beams, the commonest, go straight on: the fewer cycles before the first WSYNC the safer on a starved line)
    cpx #4
    bcs @hi
    sta WSYNC               ; -> first scanline of the next line
    inc dli_n
    lda beam_l-1,x          ; X = 1..3: the beam
    tax
    beq @g
@w: sta WSYNC
    dex
    bne @w
@g: lda #PULSE_GREEN
    sta COLPF3
    sta WSYNC
    sta WSYNC
    sta WSYNC               ; three scanlines of green
    lda COLOR3
    sta COLPF3
@out:
    pla
    tax
    pla
    rti
@top:
    lda bgcol               ; 0: the end of the top blank lines. Write at the very end of that (idle) line, in the horizontal
    sta WSYNC               ; blank, so the first mode line, where ANTIC steals nearly every cycle, never sees a late colour change
    nop
    nop
    sta COLBK
    inc dli_n
    jmp @out
@hi:
    bne @n5                 ; (flags of the cpx #4) 4: the spy's DLI (her room), on mode line 19
    lda spy_on
    beq @bot
    inc dli_n               ; the ladder colour register (her hat and
    lda #COL_CRIMSON        ; coat) goes red at once, a whole line before her hat starts. Nothing in rows 19-22
    sta COLPF1              ; uses that register (the bubble is green and black, no ladder reaches here); the
    jmp @out                ; next vertical blank restores it
@n5:
    cpx #5
    bne @out                ; more interrupts than expected: ignore
@bot:                       ; 4 (all rooms but hers) or 5: the blank scanline under the playfield: grey to its end, then the dark border
    lda #COL_BORDER
    sta WSYNC
    nop
    nop
    sta COLBK
    inc dli_n
    jmp @out

; Touching the robot sends the hero back to the room's start point.
check_hit:
    lda hero_x
    sec
    sbc rob_x
    bcs @px
    eor #$FF
    clc
    adc #1
@px:
    cmp #7
    bcs @miss
    lda hero_y
    sec
    sbc rob_y
    bcs @py
    eor #$FF
    clc
    adc #1
@py:
    cmp #12                 ; the robot is 12 scanlines tall: a jump of 12 clears it ...
    bcc @chk
    ldx spy_on
    bne @c14
    ldx rob_y
    cpx #72
    bne @miss
@c14:
    cmp #14                 ; ... but the spy and the drone (the same check) reach 2 scanlines further
    bcs @miss
@chk:
    ldx rob_y
    cpx #72
    bne @hit
    ldx jmode               ; a drone flies over a ducking hero
    cpx #2
    beq @miss
@hit:
    lda spy_on
    beq @bot
    jmp spy_kill            ; her kiss is fatal
@bot:
    jmp hurt
@miss:
    rts

; The death: the hero is knocked up (flailing, hit poses 38-41) for 8 frames, hangs for 24, then drops out of the bottom of
; the screen. A game-show wrong-answer buzzer sounds (three low square tones a hair apart: the beating makes it rasp) for the
; first 36 frames, then the room restarts.
death_anim:
    lda #0
    sta dth_t
@lp:
    jsr wait_frame
    jsr beam_flags
    lda RTCLOK+2            ; (the vertical blank hook leaves channels 2 and 3 alone while we are using them)
    sta mus_t
    lda dth_t               ; flail: the two hit poses swap every 4 frames
    lsr
    lsr
    and #1
    asl
    clc
    adc #38
    clc
    adc hero_dir
    jsr show_frame
    lda dth_t
    cmp #8
    bcs @nu
    lda hero_y              ; rising 3 scanlines a frame
    sec
    sbc #3
    sta hero_y
    jmp @snd
@nu:
    cmp #32
    bcc @snd                ; hanging
    lda hero_y              ; then falling
    clc
    adc #4
    sta hero_y
@snd:
    lda dth_t
    cmp #36
    bcs @sq
    lda #236                ; the buzzer: about 135 Hz, three tones close together, full volume
    sta AUDF1
    lda #230
    sta AUDF2
    lda #223
    sta AUDF3
    lda #$AF
    sta AUDC1
    sta AUDC2
    lda #$AD
    sta AUDC3
    jmp @dr
@sq:
    lda #0
    sta AUDC1
    sta AUDC2
    sta AUDC3
@dr:
    jsr draw_sprites
    inc dth_t
    lda hero_y
    cmp #200
    bcc @lp
    lda #0
    sta AUDC1
    sta AUDC2
    sta AUDC3
    sta AUDC4
    rts

; A life lost (robot, drone or dart): back to the room's start, or the end of the game.
hurt:
    jsr death_anim
.ifndef INFINITE_LIVES
    jsr life_lost
.endif
    jsr draw_hud
    lda lives
    beq @over
    jmp respawn_hero
@over:
    jmp lose                ; no lives left

; ---------------------------------------------------------------
; Pressure plates (tile 33). Stepping on one uses it up (it becomes plain floor). rm_plate per room:
; 0 none, 1 a chip appears at (rm_pcol, rm_prow), 2 a dart is shot along floor 11.
dart_x  = $7F01             ; the dart's x in colour clocks (0 = none); it flies left from the right edge
DART_Y  = 76                ; its two scanlines: chest height of a hero standing on floor 11 (feet at 88)
dart_b  = $7F02             ; where the dart is: its last line + 1 (= DART_Y+2 for the plate dart; the boss moves it) ...
dart_t  = $7F03             ; ... and the lowest hero top that still touches it (= DART_Y-15). boss_tick sets both
BAR_ROW = 88+7              ; the floor-11 scanner bar's scanline (missile 1), hidden while the dart flies

check_plate:
    lda hstate
    bne @r                  ; only on the ground
    jsr calc_cols
    lda hero_y
    clc
    adc #16                 ; the row his feet are on
    lsr
    lsr
    lsr
    tay
    lda cc
    jsr get_tile
    cmp #TILE_PLATE
    bne @r
    ldy tcol
    lda #1
    sta (ptr),y             ; spent: plain floor
    ldx room
    lda rm_plate,x
    cmp #2
    beq dart_start
    lda #1                  ; a chip appears: it materializes in three stages (the gates dissolve the other way)
    sta mat_s
    lda #MAT_FRAMES
    sta mat_t
    lda #TILE_MAT0
    jsr mat_put
    lda #$30                ; a rising blip
    sta AUDF1
    lda #$A8
    sta AUDC1
    lda #8
    sta snd_t
@r:
    rts

limp    = $7F8B             ; 1 after a fall of more than a level: half speed (walking, climbing) until the game is over
fall_y  = $7F8C             ; the hero's y on his last frame on the ground or a ladder: where a fall began
LIMP_FALL = 72              ; a fall this many scanlines or more (a level is 48) hurts
mat_s   = $7F89             ; the materializing chip: stage 0 none, 1-3 (tiles TILE_MAT0+stage-1), then the chip
mat_t   = $7F8A             ; frames to the next stage
MAT_FRAMES = 9

; A = tile: put it where this room's plate chip belongs.
mat_put:
    pha
    ldx room
    lda rm_prow,x
    tay
    lda rowlo,y
    sta ptr
    lda rowhi,y
    sta ptr+1
    ldy rm_pcol,x
    pla
    sta (ptr),y
    rts

update_mat:
    lda mat_s
    beq mat_rts
    dec mat_t
    bne mat_rts
    lda #MAT_FRAMES
    sta mat_t
    inc mat_s
    lda mat_s
    cmp #4
    bcs finish_mat
    clc
    adc #TILE_MAT0-1
    jmp mat_put
finish_mat:                 ; also when the hero leaves the room in the middle of it
    lda mat_s
    beq @r
    lda #0
    sta mat_s
    lda #TILE_CHIP
    jsr mat_put
    lda #$40                ; a last blip
    sta AUDF1
    lda #$A8
    sta AUDC1
    lda #5
    sta snd_t
@r:
mat_rts:
    rts

dart_dx = $7F04             ; its step per frame: -3 (flying left, the plate and the boss) or +3 (an enemy's shot flying right)

dart_start:
    lda #156
    sta dart_x
    lda #$FD
    sta dart_dx
dart_go:
    lda MMEM+32+BAR_ROW     ; hide the bar, show the dart
    and #$F3
    sta MMEM+32+BAR_ROW
    ldx dart_b              ; (the dart's two lines end at dart_b-1)
    lda #$0C
    sta MMEM+30,x
    sta MMEM+31,x
    lda #$06                ; a laser: a bright tone sweeping down in pitch (AUDF rises 7 a frame) over 10 frames
    sta AUDF1
    sta snd_f
    lda #7
    sta snd_s
    lda #$AC
    sta AUDC1
    lda #10
    sta snd_t
    rts

update_dart:
    lda dart_x
    beq @r
    clc
    adc dart_dx
    sta dart_x
    cmp #4
    bcc dart_end
    cmp #158
    bcs dart_end
    sec                     ; |hero_x - dart_x| < 6 ?
    sbc hero_x
    bcs @p
    eor #$FF
    adc #1
@p:
    cmp #6
    bcs @r
    lda hero_y              ; the hero's top; a ducking one is 8 scanlines lower
    ldx jmode
    cpx #2
    bne @t
    clc
    adc #8
@t:
    cmp dart_b              ; top at or above the dart's last line ...
    bcs @r
    lda hero_y
    cmp dart_t              ; ... and feet below its first line
    bcc @r
    jsr dart_end
    jmp hurt
@r:
    rts

dart_end:
    lda #0
    sta dart_x
    sta HPOSM1
    ldx dart_b
    lda MMEM+30,x
    and #$F3
    sta MMEM+30,x
    lda MMEM+31,x
    and #$F3
    sta MMEM+31,x
    lda MMEM+32+BAR_ROW     ; the bar is back
    ora #$0C
    sta MMEM+32+BAR_ROW
    rts

respawn_hero:
    lda #0
    sta limp                ; losing a life shakes off the limp
    lda #$FF
    sta e_room              ; (the shooting enemies of rooms 5, 9 and 11 have their two shots again)
    lda lift_lo             ; (a hero who dies finds his room's lift back at its bottom stop)
    sta lift_idx
    sta lift_tgt
    tax
    lda floor_y,x
    sta lift_y
    ldx room
    lda rm_hx,x
    sta hero_x
    lda rm_hy,x
    sta hero_y
    lda #0
    sta hstate
    sta jcnt
    sta jmode
    rts
