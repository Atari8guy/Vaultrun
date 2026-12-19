; The lock-picking mini game, and the locked exit of the last room.
; Original design: a lock with five pins. A needle sweeps along a track; press
; the trigger while it is inside the green zone to set the next pin. Each pin
; has a narrower zone and a faster needle. A miss drops every pin and you start
; again; pull the stick down to give up. The countdown is paused meanwhile.

MDL     = $8C00             ; the mini game's display list

LK_NEEDLE_Y   = 128         ; needle = missile 3, scanlines 128-167 (tile rows 16-20)
LK_NEEDLE_LEN = 40
LK_X0         = 64          ; HPOS of track clock 0 (screen column 4)
LK_XMAX       = 126
LK_BG         = $02         ; background, and the flashes for a miss and for success
LK_BAD        = $34
LK_GOOD       = $C4

.segment "CODE"

; ---------------------------------------------------------------
; Right edge of the last room. Only the bottom floor has the exit.
; Without all the chips the lock stays shut (low buzz); with them the
; mini game starts, and picking the lock opens the exit for good.
exit_try:
    lda hero_y
    cmp #168
    bne @r
    lda lock_st
    bne @through            ; open: on into the grid
    lda chips
    cmp #TOTAL_CHIPS
    bcs @pick
    lda snd_t               ; not enough chips: buzz, but don't restart it every frame
    bne @r
    lda #$F0
    sta AUDF1
    lda #$AA
    sta AUDC1
    lda #14
    sta snd_t
@r:
    rts
@through:
    lda #1
    sta hero_x
    lda #GRID_ENTRY
    jmp change_room
@pick:
    jsr load_lock
    jsr lockpick
    beq @gaveup
    lda #1
    sta lock_st
    lda #TILE_LOCK_OPEN_T   ; the padlock on the exit swaps to its open picture
    sta ROOMBUF+21*40+39
    lda #TILE_LOCK_OPEN_B
    sta ROOMBUF+22*40+39
    lda #0
    sta chips               ; the chip count starts again for what comes next
    inc level
    jmp draw_hud
@gaveup:
    lda hero_x              ; step back from the edge so we don't re-enter at once
    sec
    sbc #16
    sta hero_x
    rts

; Sound timer for the short "locked" buzz (and anything else that needs one).
update_snd:
    lda snd_t
    beq @r
    lda snd_s               ; a sweeping sound (the laser): the pitch moves by snd_s every frame
    beq @ns
    lda snd_f
    clc
    adc snd_s
    sta snd_f
    sta AUDF1
@ns:
    dec snd_t
    bne @r
    lda #0
    sta AUDC1
    sta snd_s
@r:
    rts

; The game's tune (dark techno, 128 steps of 7 frames = 8 bars at about 128 BPM): stabs on POKEY channel 2, a rolling bass on
; channel 3, and the drums on channel 4 (a pitch-dropping kick on every beat, a short noise hat on the offbeats), all quietly
; (the effects on channel 1 stay on top). SELECT switches it off and on. Called once per frame from the main loop;
; mus_vbi (deferred vertical blank) silences the channels as soon as the main loop has stopped calling it.
; The space bar pauses: the picture stays (a darker background), the sound stops, and the clock does not run.
; Space again resumes. (The key code is read from the OS keyboard shadow CH; SKSTAT bit 2 says whether a key is still down.)
pause_bg = $7FA6
check_pause:
    lda CH
    cmp #$21
    bne @r
    jsr @rel
    lda #0
    sta AUDC1
    lda bgcol
    sta pause_bg
    lda #$04                ; dark grey while paused
    sta bgcol
@w:
    jsr wait_frame
    lda #0
    sta AUDC1
    lda CH
    cmp #$21
    bne @w
    jsr @rel
    lda pause_bg
    sta bgcol
    lda RTCLOK+2            ; (the paused time does not count)
    sta tclk
@r:
    rts
@rel:                       ; wait for the key to come up (a held key would repeat and un-pause at once), forget it
    jsr wait_frame
    lda SKSTAT
    and #4
    beq @rel
    lda #$FF
    sta CH
    rts

MUS_STEP = 7                ; (frames per step: mus_pace sets mus_len to 7, or 3 and 4 alternately in the arena)
mus_len = $7FB9
mus_i   = $7F9E             ; the step 0-127
mus_f   = $7F9F             ; the frame within the step
mus_off = $7FA0             ; 1 = switched off
mus_sel = $7FA1             ; SELECT as read last frame
mus_t   = $7FA2             ; RTCLOK+2 of the last tick

music_tick:
    lda RTCLOK+2
    sta mus_t
    lda CONSOL
    and #2
    tax
    eor mus_sel
    beq @nk
    stx mus_sel
    cpx #0
    bne @nk                 ; (released)
    lda mus_off
    eor #1
    sta mus_off
@nk:
    lda mus_off
    beq @play
    lda #0
    sta AUDC2
    sta AUDC3
    sta AUDC4
    rts
@play:
    ldx mus_i
    inc mus_f
    lda mus_f
    cmp mus_len
    bcc @sn
    lda #0
    sta mus_f
    inx
    txa
    and #127
    sta mus_i
    tax
@sn:
    lda tune_m,x            ; the stab
    beq @rest
    sta AUDF2
    ldy mus_f
    lda mus_env,y
    sta AUDC2
    jmp @bass
@rest:
    lda #0
    sta AUDC2
@bass:
    lda tune_b,x
    beq @nb
    sta AUDF3
    lda #$A5
    sta AUDC3
    jmp @drum
@nb:
    lda #0
    sta AUDC3
@drum:
    txa
    and #3
    beq @kick               ; steps 0 of every 4: the kick
    cmp #2
    beq @hat                ; steps 2: the hat
@dq:
    lda #0
    sta AUDC4
    rts
@kick:
    ldy mus_f
    cpy #5
    bcs @dq
    lda kick_f,y
    sta AUDF4
    lda kick_v,y
    sta AUDC4
    rts
@hat:
    ldy mus_f
    cpy #2
    bcs @dq
    lda #6
    sta AUDF4
    lda hat_v,y
    sta AUDC4
    rts

mus_env: .byte $A6,$A5,$A4,$A3,$A2,$A2,$A1
kick_f:  .byte 52,97,142,187,232            ; pure tone dropping from about 600 Hz to 135 Hz
kick_v:  .byte $AB,$A9,$A7,$A5,$A3
hat_v:   .byte $85,$82                      ; white noise, short

mus_vbi:
    lda RTCLOK+2
    sec
    sbc mus_t
    cmp #4
    bcc @ok
    lda #0
    sta AUDC2
    sta AUDC3
    sta AUDC4
@ok:
    jmp $E462

; ---------------------------------------------------------------
; The mini game itself (code and data) is stored in extended bank 2 and runs from main RAM $6100: this
; copies the charset page ($6000, 1K aligned for CHBAS) and the code behind it out of the bank window.
load_lock:
    lda #$EB
    sta cs_p
    lda #$79                ; bank 2 offset $3900 = window page $79
    sta src+1
    lda #0
    sta src
    sta dst
    lda #>LK_CHARS
    sta dst+1
    lda #>__LOCKC_SIZE__
    clc
    adc #2                  ; the charset page, the code's whole pages and its last part-page
    sta rn
    jmp cs_copy

.segment "LOCKC"
; Returns A = 1 if the lock was picked, 0 if the player gave up (Z set).
lockpick:
    lda #0
    sta SDMCTL              ; display off while the screen is swapped
    sta AUDC1
    jsr wait_frame
    lda CHBAS               ; remember everything the game screen needs back
    pha
    lda SDLSTL
    pha
    lda SDLSTH
    pha
    lda COLOR0
    pha
    lda COLOR1
    pha
    lda COLOR2
    pha
    lda COLOR3
    pha
    lda COLOR4
    pha
    lda PCOLR3
    pha
    jsr lock_brief          ; the briefing picture, until fire is pressed
    jsr dli_off
    lda #3                  ; (the needle is a missile: players and missiles back on)
    sta GRACTL
    ; --- the mini game's display list
    lda #$70
    sta MDL
    sta MDL+1
    sta MDL+2
    lda #$44
    sta MDL+3
    lda #<MSCR
    sta MDL+4
    lda #>MSCR
    sta MDL+5
    ldx #0
    lda #$04
@dl:
    sta MDL+6,x
    inx
    cpx #23
    bne @dl
    lda #$41
    sta MDL+29
    lda #<MDL
    sta MDL+30
    lda #>MDL
    sta MDL+31
    ; --- draw the lock
    jsr lk_draw
    lda #>LK_CHARS
    sta CHBAS
    lda #<MDL
    sta SDLSTL
    lda #>MDL
    sta SDLSTH
    lda #$C8
    sta COLOR0              ; green: set pins and the target zone
    lda #$08
    sta COLOR1              ; silver-grey plate
    lda #$00
    sta COLOR2              ; black
    lda #$0E
    sta COLOR3              ; bright steel
    lda #LK_BG
    sta COLOR4
    lda #$0F
    sta PCOLR3              ; the needle (missile 3 takes player 3's colour)
    ; --- hide the room's players and scanner bars, set up the needle
    lda #0
    sta HPOSP0
    sta HPOSP1
    sta HPOSP2
    sta HPOSP3
    sta HPOSM0
    sta HPOSM1
    sta HPOSM2
    sta SIZEM               ; the needle is 2 clocks wide
    ldx prev_hy             ; the hero's shirt is also missile 3: take it out of the missile memory
    ldy #16
@sh:
    lda MMEM+32,x
    and #$3F
    sta MMEM+32,x
    inx
    dey
    bne @sh
    ldy #LK_NEEDLE_LEN-1
@n:
    lda MMEM+32+LK_NEEDLE_Y,y
    ora #$C0
    sta MMEM+32+LK_NEEDLE_Y,y
    dey
    bpl @n
    lda #0
    sta lk_pin
    sta lk_x
    sta lk_dir
    jsr lk_newzone
    lda #0
    sta lk_prev             ; trigger counts as already held: wait for a fresh press
    lda #$3E
    sta SDMCTL
    ; --- main loop
@loop:
    jsr wait_frame
    jsr read_input
    lda inp
    and #2
    bne @cancel             ; stick down: give up
    jsr lk_step
    lda lk_x
    clc
    adc #LK_X0
    sta HPOSM3
    ldx lk_prev
    lda trig
    sta lk_prev
    bne @loop               ; trigger not pressed (flags from the LDA)
    cpx #0
    beq @loop               ; still held from before
    jsr lk_attempt          ; fresh press; C set when the whole lock is open
    bcc @loop
    lda #1
    bne @out
@cancel:
    lda #0
@out:
    sta lk_res
    ; --- put the game screen back
    lda #0
    sta SDMCTL
    sta AUDC1
    ldy #LK_NEEDLE_LEN-1
@c:
    lda MMEM+32+LK_NEEDLE_Y,y
    and #$3F
    sta MMEM+32+LK_NEEDLE_Y,y
    dey
    bpl @c
    lda #$54
    sta SIZEM
    lda #0
    sta HPOSM3
    jsr wait_frame
    pla
    sta PCOLR3
    pla
    sta COLOR4
    pla
    sta COLOR3
    pla
    sta COLOR2
    pla
    sta COLOR1
    pla
    sta COLOR0
    pla
    sta SDLSTH
    pla
    sta SDLSTL
    pla
    sta CHBAS
    lda #$3E
    sta SDMCTL
    lda lk_res
    rts

; Clear the mini screen, draw the rectangles, then the five pins at rest.
lk_draw:
    lda #<MSCR
    sta ptr
    lda #>MSCR
    sta ptr+1
    ldx #3
@page:
    ldy #0
    tya
@b:
    sta (ptr),y
    iny
    bne @b
    inc ptr+1
    dex
    bne @page
    ldy #192
    lda #0
@t:
    dey
    sta (ptr),y
    cpy #0
    bne @t
    ldx #0
@r:
    lda lk_rects,x
    cmp #$FF
    beq @pins
    sta rc
    lda lk_rects+1,x
    sta rr
    lda lk_rects+2,x
    sta rw
    lda lk_rects+3,x
    sta rh
    lda lk_rects+4,x
    sta rt
    txa
    pha
    jsr lk_rect
    pla
    clc
    adc #5
    tax
    bne @r
@pins:
    ldx #LK_PINS-1
@p:
    lda #0
    jsr lk_pin_draw
    dex
    bpl @p
    rts

; Fill rc,rr,rw,rh with tile rt on the mini screen.
lk_rect:
    lda rh
    sta rn
    ldx rr
@row:
    lda mrow_lo,x
    clc
    adc rc
    sta ptr
    lda mrow_hi,x
    adc #0
    sta ptr+1
    ldy #0
    lda rt
@col:
    sta (ptr),y
    iny
    cpy rw
    bne @col
    inx
    dec rn
    bne @row
    rts

; X = pin, A = 0 at rest (spring, steel block low, lamp off) / 1 set (green block up, lamp on).
; Keeps X.
lk_pin_draw:
    stx lk_pn
    sta lk_st
    lda lk_pincol,x
    sta rc
    lda #2
    sta rw
    lda #4
    sta rr
    lda #9
    sta rh
    lda #2
    sta rt                  ; clear the slot to black
    jsr lk_rect
    lda lk_st
    bne @set
    lda #5                  ; spring rows 4-8
    sta rh
    lda #LK_SPRING
    sta rt
    jsr lk_rect
    lda #9                  ; steel block rows 9-10
    sta rr
    lda #2
    sta rh
    lda #LK_STEEL
    jsr lk_blk
    lda #LK_LAMP0           ; lamp off
    bne @lamp
@set:
    lda #1                  ; spring row 4
    sta rh
    lda #LK_SPRING
    sta rt
    jsr lk_rect
    lda #5                  ; green block rows 5-6
    sta rr
    lda #2
    sta rh
    lda #LK_PINGL
    jsr lk_blk
    lda #LK_LAMP1           ; lamp on
@lamp:
    sta rt
    lda #3
    sta rr
    lda #1
    sta rh
    jsr lk_rect
    ldx lk_pn
    rts

; A = left tile of a two-tile wide block (the right half is the next code), rc/rr/rh set.
lk_blk:
    sta rt
    lda #1
    sta rw
    jsr lk_rect
    inc rc
    inc rt
    jsr lk_rect
    dec rc
    lda #2
    sta rw
    rts

; Pick the next target zone for pin lk_pin and redraw the track.
lk_newzone:
    ldx lk_pin
    lda lk_zw,x
    sta lk_zwv
    lda lk_sp,x
    sta lk_spd
    lda #33
    sec
    sbc lk_zwv
    sta lk_tmp              ; number of possible positions
    lda RANDOM
    and #$1F
    cmp lk_tmp
    bcc @ok
    sbc lk_tmp
@ok:
    sta lk_zi
    asl
    asl
    sta lk_zlo              ; first needle position inside the zone
    lda lk_zi
    clc
    adc lk_zwv
    asl
    asl
    sec
    sbc #2
    sta lk_zhi              ; last needle position inside the zone (needle is 2 wide)
    lda #4
    sta rc
    lda #17
    sta rr
    lda #32
    sta rw
    lda #3
    sta rh
    lda #2
    sta rt
    jsr lk_rect             ; bare track
    lda lk_zi
    clc
    adc #4
    sta rc
    lda lk_zwv
    sta rw
    lda #3
    sta rt
    jmp lk_rect             ; the green zone

; The needle sweeps back and forth: lk_x is 0..LK_XMAX, lk_dir 0 right / 1 left.
lk_step:
    lda lk_dir
    bne @l
    lda lk_x
    clc
    adc lk_spd
    cmp #LK_XMAX
    bcc @s
    lda #LK_XMAX
    ldx #1
    stx lk_dir
    bne @s
@l:
    lda lk_x
    sec
    sbc lk_spd
    bcs @s
    lda #0
    ldx #0
    stx lk_dir
@s:
    sta lk_x
    rts

; A fresh trigger press. Carry set on return when the fifth pin has been set.
lk_attempt:
    lda lk_x
    cmp lk_zlo
    bcc @miss
    lda lk_zhi
    cmp lk_x
    bcc @miss
    ; --- hit: the pin springs up
    ldx lk_pin
    lda #1
    jsr lk_pin_draw
    inc lk_pin
    lda lk_pin
    cmp #LK_PINS
    beq @done
    lda #$60                ; click
    ldx #$A8
    ldy #4
    jsr lk_tone
    jsr lk_newzone
    clc
    rts
@miss:
    lda #LK_BAD             ; wrong: red flash, low buzz, every pin drops
    sta COLOR4
    lda #$F0
    ldx #$AA
    ldy #14
    jsr lk_tone
    lda #LK_BG
    sta COLOR4
    ldx #LK_PINS-1
@d:
    lda #0
    jsr lk_pin_draw
    dex
    bpl @d
    lda #0
    sta lk_pin
    jsr lk_newzone
    clc
    rts
@done:                      ; picked: rising notes and a green flash
    lda #LK_GOOD
    sta COLOR4
    lda #$50
    ldx #$A8
    ldy #6
    jsr lk_tone
    lda #$40
    ldy #6
    jsr lk_tone
    lda #$30
    ldy #6
    jsr lk_tone
    lda #$20
    ldy #14
    jsr lk_tone
    sec
    rts

; A = AUDF1 value, X = AUDC1 value, Y = frames (a blocking beep).
lk_tone:
    sta AUDF1
    stx AUDC1
@w:
    jsr wait_frame
    dey
    bne @w
    lda #0
    sta AUDC1
    rts

.include "lock.inc"
