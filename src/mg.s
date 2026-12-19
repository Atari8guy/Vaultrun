; Terminal minigames: the helpers every minigame shares (main RAM), and the loader.
; The minigames themselves (mg1.s keypad, mg2.s circuit patch) are stored in extended bank 0 and run
; from main RAM $6100 after load_mg copies them (and their charset page at $6000) out of the bank window.
; State lives in absolute RAM $7F20-$7F6F (the zero page is full); the glyph ids are tools/genmg.py's.

MG_CHARS  = $6000
mgsv      = $7F20           ; the game screen's state while a minigame is up (9 bytes)
sp_save   = $7F30           ; stack pointer at entry: OPTION quits from anywhere by restoring it
G_PLATE   = 1
G_BLACK   = 2
G_GREEN   = 3
G_LAMP0   = 4
G_LAMP1   = 5
G_STEEL   = 6 | $80
G_SCREW   = 7

; The code digit a solved terminal reveals (its slot is in bits 2-3 of rm_term), with three lamps under it that
; show which of the three digits of the boss-door code it is. Expanded once in each overlay (own scope).
.macro MG_SHOWCODE_SUB name
.proc name
    ldx room
    lda rm_term,x
    lsr
    lsr
    sta $7F3F
    tax
    lda code_dig,x
    jsr mg_digit
    ldx #0
@l: stx $7F3E
    txa
    asl
    clc
    adc $7F3E
    clc
    adc #16
    sta rc
    lda #14
    sta rr
    lda #2
    sta rw
    lda #1
    sta rh
    lda #G_LAMP0
    ldx $7F3E
    cpx $7F3F
    bne @s
    lda #G_LAMP1
@s: sta rt
    jsr mg_rect
    ldx $7F3E
    inx
    cpx #3
    bne @l
    rts
.endproc
.endmacro

.segment "HIGHC"

; rr, rc -> ptr = MSCR + rr*40 + rc
mg_ptr:
    lda #<MSCR
    sta ptr
    lda #>MSCR
    sta ptr+1
    ldx rr
    beq @c
@m: lda ptr
    clc
    adc #40
    sta ptr
    bcc @n
    inc ptr+1
@n: dex
    bne @m
@c: lda ptr
    clc
    adc rc
    sta ptr
    bcc @r
    inc ptr+1
@r: rts

; Fill rw x rh tiles of rt with the top-left corner at (rc, rr). Uses up rh.
mg_rect:
    jsr mg_ptr
@row:
    ldy #0
    lda rt
@col:
    sta (ptr),y
    iny
    cpy rw
    bne @col
    lda ptr
    clc
    adc #40
    sta ptr
    bcc @n
    inc ptr+1
@n: dec rh
    bne @row
    rts

; A big digit (0-9): a 3x5 font, each pixel two tiles wide, in green on a black pad (columns 17-22, rows 9-13).
mg_digit:
    sta tmp
    asl
    asl
    clc
    adc tmp
    sta tmp                 ; digit * 5: index into mg_font
    lda #15
    sta rc
    lda #7
    sta rr
    lda #10
    sta rw
    lda #9
    sta rh
    lda #G_BLACK
    sta rt
    jsr mg_rect
    lda #9
    sta rr                  ; the digit's top row
    lda #5
    sta rn                  ; rows to go
@row:
    ldx tmp
    lda mg_font,x
    sta src                 ; the row's three bits
    lda #4
    sta src+1               ; bit mask, leftmost first
    lda #17
    sta rc
@bit:
    lda src
    and src+1
    beq @off
    lda #2
    sta rw
    lda #1
    sta rh
    lda #G_GREEN
    sta rt
    jsr mg_rect
@off:
    inc rc
    inc rc
    lsr src+1
    bne @bit
    inc tmp
    inc rr
    dec rn
    bne @row
    rts

; Open the minigame screen: save the game's, build the display list (as the lock does), standard colours,
; blank screen (not switched on yet: draw, then mg_on).
mg_open:
    jsr dli_off
    lda #0
    sta SDMCTL
    sta AUDC1
    jsr wait_frame
    ldx #4
@sv:
    lda COLOR0,x
    sta mgsv,x
    dex
    bpl @sv
    lda CHBAS
    sta mgsv+5
    lda SDLSTL
    sta mgsv+6
    lda SDLSTH
    sta mgsv+7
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
    lda #<MDL
    sta SDLSTL
    lda #>MDL
    sta SDLSTH
    lda #>MG_CHARS
    sta CHBAS
    lda #$C8
    sta COLOR0              ; green
    lda #$08
    sta COLOR1              ; silver
    lda #$00
    sta COLOR2              ; black
    lda #$0E
    sta COLOR3              ; bright steel
    lda #$02
    sta COLOR4
    ldx #7
    lda #0
@hp:
    sta HPOSP0,x            ; players and missiles out of sight (draw_sprites puts them back)
    dex
    bpl @hp
    lda #<MSCR
    sta ptr
    lda #>MSCR
    sta ptr+1
    ldx #4
    ldy #0
@cl:
    sta (ptr),y
    iny
    bne @cl
    inc ptr+1
    dex
    bne @cl
    rts

mg_on:
    lda #$3E                ; (players on too: the keypad's joystick ball)
    sta SDMCTL
    rts

; Put the game screen back.
mg_close:
    jsr knob_off
    lda #0
    sta SDMCTL
    sta AUDC1
    jsr wait_frame
    ldx #4
@rs:
    lda mgsv,x
    sta COLOR0,x
    dex
    bpl @rs
    lda mgsv+5
    sta CHBAS
    lda mgsv+6
    sta SDLSTL
    lda mgsv+7
    sta SDLSTH
    lda #$3E
    sta SDMCTL
    rts

; One video frame of a minigame: input, and OPTION quits (stack back to the entry level, then mg_quit).
mg_tick:
    jsr wait_frame
    jsr read_input
    jsr knob_tick
    lda CONSOL
    and #4
    bne @r
    ldx sp_save
    txs
    jmp mg_quit
@r: rts

mg_quit:
    jsr mg_close
    clc
    rts

mg_ok:
    jsr mg_close
    sec
    rts

; Y frames
mg_wait:
    jsr mg_tick
    dey
    bne mg_wait
    rts

; X = minigame (0 keypad, 1 circuit patch): copy its charset page and code out of bank 0 to $6000.
load_mg:
    lda #$E3
    sta cs_p
    lda mg_src,x
    sta src+1
    lda #0
    sta src
    sta dst
    lda #>MG_CHARS
    sta dst+1
    lda mg_hi,x
    clc
    adc #2                  ; the charset page, the code's whole pages and its last part-page
    sta rn
    jmp cs_copy

; A = 1 keypad, 2 circuit patch. Carry set on return when it was solved.
run_term:
    and #3                  ; (the high bits say which digit of the boss code it shows: the overlay reads them)
    cmp #3
    bne @mg
    jmp boss_term           ; the arena's terminals: no mini game, they overload the Core
@mg:
    pha
    tax
    dex
    jsr load_mg
    pla
    cmp #1
    bne @c
    jmp mg1_run
@c: jmp mg2_run

; The boss door (climbing off the top of room 6): the keypad overlay also holds the door's code entry.
door_try:
    ldx #0
    jsr load_mg
    jmp mg1_door

.segment "RODATA"
mg_hi: .byte >__MG1C_SIZE__, >__MG2C_SIZE__
