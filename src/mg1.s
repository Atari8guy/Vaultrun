; Minigame 1: the memory keypad (Simon). A pad lights and sounds; repeat the growing sequence of 5 with the
; stick. A wrong move starts again with a new sequence. OPTION quits. Success shows a digit of the boss code.

seq      = $7F40            ; the sequence (5 pads: 0 up, 1 right, 2 down, 3 left)
round    = $7F46
idx      = $7F47
padv     = $7F48
lampi    = $7F49

.segment "MG1C"

mg1_run:
    ldx #4                  ; the briefing first (scene 4), until fire
    jsr briefing_go
    lda #<DLIST             ; (the briefing left its own display list: mg_open must save the game's)
    sta SDLSTL
    lda #>DLIST
    sta SDLSTH
    tsx
    stx sp_save
    jsr mg_open
    lda #4                  ; the silver plate with its four pads and the hub
    sta rc
    lda #1
    sta rr
    lda #32
    sta rw
    lda #22
    sta rh
    lda #G_PLATE
    sta rt
    jsr mg_rect
    jsr knob_init           ; the hub: a joystick top (spy.s)
    ldx #3
@p: jsr mg1_off
    dex
    bpl @p
    jsr mg1_lamps
    jsr mg_on
@new:
    ldx #4
@r: lda RANDOM
    and #3
    sta seq,x
    dex
    bpl @r
    lda #1
    sta round
    jsr mg1_lamps
@round:
    ldy #30
    jsr mg_wait
    lda #0
    sta idx
@show:                      ; play the first `round` pads
    ldx idx
    lda seq,x
    tax
    jsr mg1_on
    ldy #18
    jsr mg_wait
    jsr mg1_off
    ldy #8
    jsr mg_wait
    inc idx
    lda idx
    cmp round
    bne @show
    lda #0
    sta idx
@in:                        ; repeat them
    jsr mg1_get
    stx padv
    jsr mg1_on
    ldy #10
    jsr mg_wait
@hold:                      ; keep it lit while the stick is held
    lda inp
    and #15
    beq @up
    jsr mg_tick
    jmp @hold
@up:
    jsr mg1_off
    ldx idx
    lda seq,x
    cmp padv
    bne @fail
    inc idx
    lda idx
    cmp round
    bne @in
    inc round               ; the round is done
    jsr mg1_lamps
    lda round
    cmp #6
    bne @round
    ; --- solved
    jsr mg1_good
    jsr knob_off
    jsr mg1_showcode            ; the digit of the code, until fire
@f1:
    jsr mg_tick
    lda trig
    beq @f1                 ; (fire still held from the terminal touch)
@f2:
    jsr mg_tick
    lda trig
    bne @f2
    jmp mg_ok
@fail:
    jsr mg1_bad
    jmp @new

; Wait for the stick to come back to centre, then a direction: X = pad.
mg1_get:
@n: jsr mg_tick
    lda inp
    and #15
    bne @n
@d: jsr mg_tick
    lda inp
    and #15
    ldx #3
@m: cmp mg1_stick,x
    beq @got
    dex
    bpl @m
    bmi @d
@got:
    rts

; Light pad X (green, with its tone) / darken it. Keep X.
mg1_on:
    lda #G_GREEN
    ldy mg1_tone,x
    sty AUDF1
    ldy #$A8
    sty AUDC1
    bne mg1_fill
mg1_off:
    lda #G_BLACK
    ldy #0
    sty AUDC1
mg1_fill:
    sta rt
    lda mg1_pc,x
    sta rc
    lda mg1_pr,x
    sta rr
    lda #8
    sta rw
    lda #4
    sta rh
    txa
    pha
    jsr mg_rect
    pla
    tax
    rts

; The five progress lamps along the bottom: round-1 of them lit.
mg1_lamps:
    lda #0
    sta lampi
@l: lda lampi
    asl
    asl
    clc
    adc #12
    sta rc
    lda #20
    sta rr
    lda #2
    sta rw
    lda #1
    sta rh
    lda #G_LAMP0
    ldx lampi
    inx
    cpx round
    bcs @s
    lda #G_LAMP1
@s: sta rt
    jsr mg_rect
    inc lampi
    lda lampi
    cmp #5
    bne @l
    rts

mg1_stick: .byte 1, 8, 2, 4          ; stick bits for up, right, down, left
mg1_tone:  .byte $60, $48, $38, $50
mg1_pc:    .byte 16, 25, 16, 7
mg1_pr:    .byte 3, 9, 15, 9

MG_SHOWCODE_SUB mg1_showcode

; ---------------------------------------------------------------------------------------------------
; The boss door (room 6's ceiling ladder). Not enough chips: the low buzz, like the vault lock. All of them:
; a three-digit combination, entered with the stick: up/down changes the digit, left/right picks the digit,
; fire tries the code. The right code opens the door for good (bit 7 of lock_st) and the hero climbs through.
dig     = $7F40             ; the three digits entered
dsel    = $7F43
dpi     = $7F44
dpt     = $7F45
ddi     = $7F47             ; drawing scratch
ddcol   = $7F48
ddgl    = $7F49
ddrow   = $7F4A
ddbits  = $7F4B
ddmask  = $7F4C
ddpc    = $7F4D
ddr     = $7F4E

mg1_door:
    lda lock_st
    bmi @go                 ; already open
    lda chips
    cmp #TOTAL_CHIPS_DOOR
    bcs @enter
    lda snd_t               ; not all chips yet: buzz, but don't restart it every frame
    bne @back
    lda #$F0
    sta AUDF1
    lda #$AA
    sta AUDC1
    lda #14
    sta snd_t
    bne @back
@enter:
    jsr mg3_run
    bcc @back
    lda lock_st
    ora #$80
    sta lock_st
@go:
    lda #170                ; through the ceiling: arrive on the hole in the arena's floor
    sta hero_y
    lda #BOSS_ROOM
    jmp change_room
@back:
    lda #20                 ; stay on the ladder, a little way down, so it does not trigger again at once
    sta hero_y
    rts

mg3_run:
    tsx
    stx sp_save
    jsr mg_open
    lda #4
    sta rc
    lda #1
    sta rr
    lda #32
    sta rw
    lda #22
    sta rh
    lda #G_PLATE
    sta rt
    jsr mg_rect
    lda #9                  ; the black pad the three digits sit on
    sta rc
    lda #6
    sta rr
    lda #22
    sta rw
    lda #9
    sta rh
    lda #G_BLACK
    sta rt
    jsr mg_rect
    lda #0
    sta dig
    sta dig+1
    sta dig+2
    sta dsel
    sta dpi
    sta dpt                 ; (fire is still held from the climb)
    jsr mg3_draw
    jsr mg_on
@loop:
    jsr mg_tick
    lda inp
    and #15
    tax
    cpx dpi
    stx dpi
    beq @fire
    txa
    beq @fire
    and #1                  ; up: digit + 1
    beq @nu
    ldx dsel
    inc dig,x
    lda dig,x
    cmp #10
    bne @ch
    lda #0
    sta dig,x
    beq @ch
@nu:
    lda inp
    and #2                  ; down: digit - 1
    beq @nd
    ldx dsel
    dec dig,x
    bpl @ch
    lda #9
    sta dig,x
    bne @ch
@nd:
    lda inp
    and #4                  ; left
    beq @nl
    lda dsel
    beq @fire
    dec dsel
    jmp @ch
@nl:
    lda inp
    and #8                  ; right
    beq @fire
    lda dsel
    cmp #2
    beq @fire
    inc dsel
@ch:
    jsr mg3_draw
@fire:
    lda trig
    cmp dpt
    sta dpt
    beq @lp
    cmp #0
    bne @lp                 ; released
    ldx #2                  ; pressed: is it the code?
@cmp:
    lda dig,x
    cmp code_dig,x
    bne @bad
    dex
    bpl @cmp
    jsr mg1_good
    jmp mg_ok
@bad:
    jsr mg1_bad
@lp:
    jmp @loop

; The three digits, 3x5 pixels of two tiles each, columns 10-15 / 17-22 / 24-29, rows 8-12: the selected one
; in green with a lit lamp under it, the others white.
mg3_draw:
    lda #0
    sta ddi
@d: lda ddi
    asl
    asl
    asl
    sec
    sbc ddi
    clc
    adc #10
    sta ddcol
    sta rc
    lda #8
    sta rr
    lda #6
    sta rw
    lda #5
    sta rh
    lda #G_BLACK
    sta rt
    jsr mg_rect
    lda #G_LAMP0            ; the lamp under it
    ldx ddi
    cpx dsel
    bne @l0
    lda #G_LAMP1
@l0:
    sta rt
    lda ddcol
    clc
    adc #2
    sta rc
    lda #13
    sta rr
    lda #2
    sta rw
    lda #1
    sta rh
    jsr mg_rect
    lda #G_STEEL
    ldx ddi
    cpx dsel
    bne @c0
    lda #G_GREEN
@c0:
    sta ddgl
    ldx ddi
    lda dig,x
    sta ddr
    asl
    asl
    clc
    adc ddr
    sta ddrow               ; digit * 5: index into mg_font
    lda #0
    sta ddr                 ; row 0-4
@row:
    ldx ddrow
    lda mg_font,x
    sta ddbits
    lda #4
    sta ddmask
    lda ddcol
    sta ddpc
@bit:
    lda ddbits
    and ddmask
    beq @off
    lda ddpc
    sta rc
    lda #8
    clc
    adc ddr
    sta rr
    lda #2
    sta rw
    lda #1
    sta rh
    lda ddgl
    sta rt
    jsr mg_rect
@off:
    inc ddpc
    inc ddpc
    lsr ddmask
    bne @bit
    inc ddrow
    inc ddr
    lda ddr
    cmp #5
    bne @row
    inc ddi
    lda ddi
    cmp #3
    beq @end
    jmp @d
@end:
    rts

; Solved: green flash and two rising tones. Wrong: red flash and a buzz.
mg1_good:
    lda #$C4
    sta COLOR4
    lda #$50
    sta AUDF1
    lda #$A8
    sta AUDC1
    ldy #20
    jsr mg_wait
    lda #$30
    sta AUDF1
    ldy #20
    jsr mg_wait
    lda #0
    sta AUDC1
    lda #$02
    sta COLOR4
    rts

mg1_bad:
    lda #$34
    sta COLOR4
    lda #$F0
    sta AUDF1
    lda #$AA
    sta AUDC1
    ldy #16
    jsr mg_wait
    lda #0
    sta AUDC1
    lda #$02
    sta COLOR4
    rts
