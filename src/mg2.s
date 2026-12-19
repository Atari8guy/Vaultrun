; Minigame 2: the circuit patch. A 6x4 grid of wire pieces; the stick moves the cursor, fire turns a piece a
; quarter turn. Connect the power source on the left to the lamp on the right. OPTION quits.

cells  = $7F40              ; 24 pieces, masks N=1 E=2 S=4 W=8
lit    = $7F58              ; 24 flags: the power reaches this piece
cx     = $7F10
cy     = $7F11
prs    = $7F12              ; source row
prg    = $7F13              ; goal row
prevI  = $7F14
prevT  = $7F15
won    = $7F16
tr     = $7F17
tc     = $7F18
te     = $7F19
di     = $7F1A
dc     = $7F1B
dr     = $7F1C
dm     = $7F1D
dl     = $7F1E
ci     = $7F1F
cj     = $7F0F

.segment "MG2C"

mg2_run:
    ldx #5
    jsr briefing_go         ; the briefing (scene 5) first; it leaves its own display list: put the game's back
    lda #<DLIST
    sta SDLSTL
    lda #>DLIST
    sta SDLSTH
    tsx
    stx sp_save
    jsr mg_open
    lda #7                  ; the plate
    sta rc
    lda #2
    sta rr
    lda #26
    sta rw
    lda #16
    sta rh
    lda #G_PLATE
    sta rt
    jsr mg_rect
    ; pick one of the puzzles
    lda RANDOM
    and #7
    tax
    lda #<mg2_puzzles
    sta src
    lda #>mg2_puzzles
    sta src+1
    cpx #0
    beq @pk
@a: lda src
    clc
    adc #26
    sta src
    bcc @b
    inc src+1
@b: dex
    bne @a
@pk:
    ldy #0
    lda (src),y
    sta prs
    iny
    lda (src),y
    sta prg
    iny
@c: lda (src),y
    sta cells-2,y
    iny
    cpy #26
    bne @c
    lda #0
    sta cx
    sta prevI
    sta prevT               ; the fire button is still held from the terminal touch
    sta won
    lda prs
    sta cy
    ; the power source and the lamp
    lda prs
    jsr mg2_rowof
    tay
    ldx #10
    lda #20                 ; SRC
    jsr mg2_put
    lda prg
    jsr mg2_rowof
    tay
    ldx #29
    lda #G_LAMP0
    jsr mg2_put
    jsr mg2_trace
    jsr mg2_draw
    jsr mg_on
@loop:
    jsr mg_tick
    lda inp
    and #15
    tax
    cpx prevI
    stx prevI
    beq @fire
    txa
    beq @fire
    ldx cx                  ; the cell to redraw afterwards
    ldy cy
    stx cj
    sty ci
    lsr
    bcc @nu
    lda cy
    beq @nu
    dec cy
    jmp @mv
@nu:
    lda inp
    and #2
    beq @nd
    lda cy
    cmp #3
    beq @nd
    inc cy
    jmp @mv
@nd:
    lda inp
    and #4
    beq @nl
    lda cx
    beq @nl
    dec cx
    jmp @mv
@nl:
    lda inp
    and #8
    beq @fire
    lda cx
    cmp #5
    beq @fire
    inc cx
@mv:
    jsr mg2_draw_cell       ; the old cell without the cursor
    lda cx
    sta cj
    lda cy
    sta ci
    jsr mg2_draw_cell       ; the new one with it
@fire:
    lda trig
    cmp prevT
    sta prevT
    beq @lp
    cmp #0
    bne @lp                 ; released
    lda cy                  ; pressed: turn the piece under the cursor
    asl
    sta tmp
    asl
    clc
    adc tmp
    clc
    adc cx
    tax
    lda cells,x
    asl
    sta tmp
    lda cells,x
    lsr
    lsr
    lsr
    ora tmp
    and #15
    sta cells,x
    jsr mg2_trace
    jsr mg2_draw
    lda won
    bne @win
@lp:
    jmp @loop
@win:
    ; --- solved: the lamp lights
    lda prg
    jsr mg2_rowof
    tay
    ldx #29
    lda #G_LAMP1
    jsr mg2_put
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
    jsr mg2_showcode
@f1:
    jsr mg_tick
    lda trig
    beq @f1
@f2:
    jsr mg_tick
    lda trig
    bne @f2
    jmp mg_ok

; A = grid row -> Y-able screen row of its centre line: 4 + 3*A + 1
mg2_rowof:
    sta tmp
    asl
    clc
    adc tmp
    clc
    adc #5
    rts

; A glyph, X column, Y row: one tile.
mg2_put:
    sta rt
    stx rc
    sty rr
    lda #1
    sta rw
    sta rh
    jmp mg_rect

; Follow the current from the source: lit[] and won.
mg2_trace:
    ldx #23
    lda #0
@z: sta lit,x
    dex
    bpl @z
    sta won
    lda prs
    sta tr
    lda #0
    sta tc
    lda #8
    sta te
@s: lda tr
    asl
    sta tmp
    asl
    clc
    adc tmp
    clc
    adc tc
    tax
    lda cells,x
    and te
    beq @end
    lda #1
    sta lit,x
    lda cells,x
    eor te                  ; the way out
    cmp #2
    beq @e
    cmp #1
    beq @n
    cmp #4
    beq @so
    cmp #8
    bne @end
    dec tc                  ; west
    bmi @end
    lda #2
    sta te
    bne @s
@e: inc tc
    lda tc
    cmp #6
    bne @e2
    lda tr
    cmp prg
    bne @end
    lda #1
    sta won
@end:
    rts
@e2:
    lda #8
    sta te
    bne @s
@n: dec tr
    bmi @end
    lda #4
    sta te
    bne @s
@so:
    inc tr
    lda tr
    cmp #4
    beq @end
    lda #1
    sta te
    bne @s

mg2_draw:
    lda #0
    sta ci
@r: lda #0
    sta cj
@c: jsr mg2_draw_cell
    inc cj
    lda cj
    cmp #6
    bne @c
    inc ci
    lda ci
    cmp #4
    bne @r
    rts

; Draw the piece at row ci, column cj (3x3 tiles), with the cursor corners if it is there.
mg2_draw_cell:
    lda ci
    asl
    sta dm
    asl
    clc
    adc dm
    clc
    adc cj
    sta di
    lda cj
    asl
    clc
    adc cj
    clc
    adc #11
    sta dc
    lda ci
    asl
    clc
    adc ci
    clc
    adc #4
    sta dr
    sta rr
    lda dc
    sta rc
    lda #3
    sta rw
    sta rh
    lda #G_BLACK
    sta rt
    jsr mg_rect
    lda cx
    cmp cj
    bne @nc
    lda cy
    cmp ci
    bne @nc
    lda #G_GREEN            ; the four corners
    ldx dc
    ldy dr
    jsr mg2_put
    lda #G_GREEN
    ldx dc
    inx
    inx
    ldy dr
    jsr mg2_put
    lda #G_GREEN
    ldx dc
    ldy dr
    iny
    iny
    jsr mg2_put
    lda #G_GREEN
    ldx dc
    inx
    inx
    ldy dr
    iny
    iny
    jsr mg2_put
@nc:
    ldx di
    lda cells,x
    sta dm
    lda lit,x
    beq @u
    lda #6
@u: sta dl
    lda dm
    and #1                  ; north arm
    beq @a1
    lda #9
    clc
    adc dl
    ldx dc
    inx
    ldy dr
    jsr mg2_put
@a1:
    lda dm
    and #4                  ; south arm
    beq @a2
    lda #9
    clc
    adc dl
    ldx dc
    inx
    ldy dr
    iny
    iny
    jsr mg2_put
@a2:
    lda dm
    and #2                  ; east arm
    beq @a3
    lda #8
    clc
    adc dl
    ldx dc
    inx
    inx
    ldy dr
    iny
    jsr mg2_put
@a3:
    lda dm
    and #8                  ; west arm
    beq @a4
    lda #8
    clc
    adc dl
    ldx dc
    ldy dr
    iny
    jsr mg2_put
@a4:
    ldx dm                  ; the middle
    lda mg2_cen,x
    beq @r
    clc
    adc dl
    ldx dc
    inx
    ldy dr
    iny
    jmp mg2_put
@r: rts

; middle glyph by mask: 3 NE, 5 ARM_V, 6 ES, 9 WN, 10 ARM_H, 12 SW
mg2_cen:
    .byte 0,0,0,10,0,9,11,0,0,13,8,0,12,0,0,0

MG_SHOWCODE_SUB mg2_showcode
