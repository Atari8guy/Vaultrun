; THE CORE: the boss of room 13 (the arena above room 6).
;
; The Core is the machine that fills the arena's right-hand wall. It fires darts along whichever floor the hero is
; standing on: a HIGH dart (chest height: duck under it) or a LOW dart (ankle height: jump it). A tone warns of
; each shot (high pitch = high dart, low pitch = low dart); the darts come faster the more it is overloaded.
; Three terminals (floors 23, 11 and 6) overload it: touching one lights it and one of the Core's three panels;
; the third explosion ends the game (the win flash). The darts are the plate dart's machinery (logic.s) with the
; rows it uses moved: dart_b / dart_t.
;
; This code lives in main RAM at $A000 (above the screen and player/missile memory), loaded from the XEX once,
; so it needs no copying: boss_tick is called every frame from the main loop, boss_term from try_chip (through
; run_term) when the hero touches one of the arena's terminals. State is in absolute RAM $7F80-$7F87.

b_init   = $7F80            ; 1 once the arena has been entered (cleared in every other room)
b_timer  = $7F81            ; frames to the next step
b_state  = $7F82            ; 0 waiting for the next shot, 1 the warning tone is sounding
b_kind   = $7F83            ; 0 high dart, 1 low dart
b_lit    = $7F84            ; terminals overloaded so far
b_t      = $7F85
e_room   = $7F86            ; the room the shooting enemies' shots (rm_shoot) were last dealt for
e_left   = $7F87            ; shots left in this room
e_timer  = $7F88            ; frames to the next one

.segment "BOSSH"
    .word $A000, __BOSS_LOAD__ + __BOSS_SIZE__ - 1

.segment "BOSS"
boss_tick:
    jsr mus_pace            ; (the tune runs at double pace in the arena)
    lda room
    cmp #BOSS_ROOM
    beq @in
    lda dart_x
    bne @busy               ; a dart or shot is flying: leave its lines alone
    lda #DART_Y+2           ; everywhere else the plate dart is the floor-11 one
    sta dart_b
    lda #DART_Y-15
    sta dart_t
@busy:
    lda #0
    sta b_init
    ldx room                ; the enemies of rooms 5, 9 and 11 (robots or drones) shoot twice per visit (and life),
    cpx e_room              ; along their own floor towards the hero: duck the high ones, jump the low ones
    beq @on
    stx e_room
    lda rm_shoot,x
    sta e_left
    lda #100
    sta e_timer
@on:
    lda e_left
    beq @n
    lda dart_x
    bne @n
    dec e_timer
    bne @n
    lda e_left
    cmp #$FF                ; room 9's drone never runs out of shots
    beq @nd
    dec e_left
@nd:
    lda RANDOM
    and #$3F
    clc
    adc #90
    sta e_timer
    lda rob_y               ; the shot: chest height of a hero on the enemy's floor (two lines, rob_y+4 and +5)
    clc
    adc #6
    sta dart_b
    sec
    sbc #17
    sta dart_t
    lda rob_x
    cmp hero_x
    bcc @rt
    sbc #4                  ; (carry set) flies left from its muzzle
    sta dart_x
    lda #$FD
    bne @go
@rt:
    adc #8                  ; (carry clear) flies right
    sta dart_x
    lda #3
@go:
    sta dart_dx
    jmp dart_go
@n:
    rts
@in:
    lda #$D0                ; the arena has no patrol: the robot waits below the screen (its 16 rows end at the
                            ; player memory's last byte: a lower one spills into the next player's page, at the top of the screen)
    sta rob_y
    lda b_init
    bne @run
    inc b_init
    lda #90                 ; the first shot comes after a moment
    sta b_timer
    lda #0
    sta b_state
@run:
    jsr boss_count
    cmp #3
    bne @play
    jmp @boom
@play:
    lda dart_x
    bne @r                  ; a dart is flying
    dec b_timer
    bne @r
    lda b_state
    bne @fire
    lda hstate              ; the warning: only while the hero is on the ground
    bne @late
    lda RANDOM
    and #1
    sta b_kind
    tax
    lda boss_tone,x
    sta AUDF1
    lda #$A8
    sta AUDC1
    lda #22
    sta snd_t
    lda #1
    sta b_state
    lda #20
    sta b_timer
@r:
    rts
@late:
    lda #1
    sta b_timer
    rts
@fire:
    lda #0
    sta b_state
    lda #110                ; the next shot: sooner the more terminals are overloaded
    ldx b_lit
    beq @rl
@s: sec
    sbc #25
    dex
    bne @s
@rl:
    sta b_t
    lda RANDOM
    and #31
    clc
    adc b_t
    sta b_timer
    lda hstate
    bne @r                  ; he left the ground during the warning: no shot
    lda hero_y              ; the dart's rows follow his feet
    clc
    adc #16
    sta b_t
    ldx b_kind
    sec
    sbc boss_db,x
    sta dart_b
    lda b_t
    sec
    sbc boss_dt,x
    sta dart_t
    jmp dart_start
@boom:                      ; the third terminal: The Core blows
    lda dart_x
    beq @e
    jsr dart_end
@e: lda #70
    sta b_t
@v: jsr wait_frame
    lda RANDOM
    sta COLOR4
    sta bgcol
    and #$3F
    sta AUDF1
    lda #$8F
    sta AUDC1
    dec b_t
    bne @v
    lda #0
    sta AUDC1
    jmp win

; Count the lit terminals, light that many of the Core's panels. Returns the count in A.
boss_count:
    lda #0
    sta b_lit
    ldx #2
@t: lda bt_lo,x
    sta ptr
    lda bt_hi,x
    sta ptr+1
    ldy #0
    lda (ptr),y
    cmp #TILE_SW_ON
    bne @n
    inc b_lit
@n: dex
    bpl @t
    ldx #0
@p: cpx b_lit
    bcs @d
    lda bp_lo,x
    sta ptr
    lda bp_hi,x
    sta ptr+1
    ldy #0
    lda #TILE_SW_ON
    sta (ptr),y
    iny
    lda #TILE_SW_ON_R
    sta (ptr),y
    inx
    bne @p
@d: lda b_lit
    rts

; try_chip found a terminal monitor (the tile at (ptr),tcol) while the hero stands in the arena: light just that
; one. Called through run_term from try_chip: drops try_chip's return address and returns to its caller.
boss_term:
    pla
    pla
    ldy tcol
    lda (ptr),y
    cmp #TILE_SW_OFF
    beq @l
    dey                     ; the right half of the monitor
@l: lda #TILE_SW_ON
    sta (ptr),y
    iny
    lda #TILE_SW_ON_R
    sta (ptr),y
    lda #$30                ; a rising blip
    sta AUDF1
    lda #$A8
    sta AUDC1
    lda #10
    sta snd_t
    rts

boss_tone: .byte $30, $90   ; the warning: high dart = high tone
boss_db:   .byte 10, 1      ; the dart's last line + 1 is this far above his feet (high: chest, low: ankle) ...
boss_dt:   .byte 27, 18     ; ... and a hero whose top is above feet - this much clears it (a jump)

.include "bossdata.inc"

.segment "BOSS"
; shots per visit for each room (the enemies of rooms 5 and 11 shoot twice; the robot of room 6 and room 9's drone ($FF) shoot without end)
rm_shoot: .byte 0,0,0,0,0,2,$FF,0,0,$FF,0,2,0,0
