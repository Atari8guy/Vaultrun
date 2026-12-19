; The spy of room 12: her speech bubble and the cut scene when she gets her man.
; She is an ordinary "robot" slot that never moves (init_robot gives it her shape,
; update_robot skips it); touching her ends the game with a two-frame cut scene.

BUBBLE_FRAMES = 150         ; how long "HEY THERE!" stays up

.segment "CODE"

; Called when a room has been entered: the spy greets the hero.
spy_greet:
    lda #$04                ; plain mode line 19 ...
    ldx spy_on
    beq @f
    lda #$84                ; ... but in her room it carries a DLI: from line 20 down the ladder colour is her red
@f: sta DLIST+24            ; (the display list's row r sits at offset 5+r); the vertical blank restores blue
    lda #COL_CRIMSON        ; player 1: the robot's crimson, or in her room her skin
    ldx spy_on
    beq @p
    lda #$2C
@p: sta PCOLR1
    lda spy_on
    beq @r
    ldx #0                  ; table index
    ldy #0                  ; offset inside the bubble's screen area
@l:
    lda bubble_tiles,x
    sta ROOMBUF+BUBBLE_OFF,y
    iny
    inx
    cpx #BUBBLE_W
    beq @n
    cpx #BUBBLE_W*2
    beq @n
    cpx #BUBBLE_W*3
    bne @l
    lda #BUBBLE_FRAMES
    sta bub_t
@r:
    rts
@n:
    tya
    clc
    adc #40-BUBBLE_W
    tay
    jmp @l

update_bubble:
    lda bub_t
    beq @r
    dec bub_t
    bne @r
    jmp bubble_erase
@r:
    rts

; Leaving the room: take the bubble down first so it is not saved into the room.
bubble_hide:
    lda bub_t
    bne @go
    rts
@go:
    lda #0
    sta bub_t
    ; falls through
bubble_erase:
    ldx #0
    ldy #0
    lda #0
@l:
    sta ROOMBUF+BUBBLE_OFF,y
    iny
    inx
    cpx #BUBBLE_W
    beq @n
    cpx #BUBBLE_W*2
    beq @n
    cpx #BUBBLE_W*3
    bne @l
@r:
    rts
@n:
    tya
    clc
    adc #40-BUBBLE_W
    tay
    lda #0
    jmp @l

; ---------------------------------------------------------------
; The cut scene: two paintings, each a 160x192 four-colour bitmap (ANTIC mode E) with its own
; three colours on every scanline (tools/gencut.py). The bitmap is copied from its extended bank
; to main RAM $4010 (one page at a time through a buffer, because the bank window hides main RAM)
; and the per-line colour tables to $8800-$8AFF; cs_kernel then paints COLPF0-2 line by line.
CS_BUF = $0600
CS_T0  = $8800              ; colour of pixel value 1 (COLPF0) per picture line
CS_T1  = $8900              ; ... 2 (COLPF1)
CS_T2  = $8A00              ; ... 3 (COLPF2)
CS_BG  = $8B00              ; the frame's background colour (pixel value 0)
TITLE_PIC = 167             ; the title: lines of painting; the 11 lines of lettering follow
TITLE_WHITE = $0E

spy_kill:
    lda #0
    sta SDMCTL
    sta AUDC1
    sta bub_t
    jsr wait_frame
    ldx #3
@park:
    sta HPOSP0,x            ; players and missiles off screen
    sta HPOSM0,x
    dex
    bpl @park
    lda #0
    ldx #0                  ; the kiss
    ldy #150
    jsr cs_scene_snd
    lda #1                  ; the embrace, and the knife
    ldx #snd_embrace-snd_kiss
    ldy #230
    jsr cs_scene_snd
    jmp start               ; back to the title screen

; (the cut scene machinery lives in the cold code segment HIGHC, $9C00)
.segment "HIGHC"
; A = scene (0 kiss, 1 embrace), X = start of its sound script, Y = number of frames to show it.
cs_scene_snd:
    stx cs_sx
    sty cs_end
    tax
    jsr cs_load
@frame:
    jsr wait_frame
    jsr cs_kernel
    jsr cs_sound
    inc cs_f
    lda cs_f
    cmp cs_end
    bne @frame
    rts

; The title screen: the picture stays until the trigger has been let go and then pressed again.
title:
    ldx #2
    bne briefing_go         ; (always)
; The briefing before the lock mini game: the same wait for fire, with the picture of scene 3.
lock_brief:
    ldx #3
briefing_go:
    jsr cs_load
@t:
    jsr wait_frame
    lda cs_s
    cmp #3
    bcs @k                  ; (no flashing text in the briefings and the game over screen: scenes 3 to 6)
    lda RTCLOK+2            ; flash "PRESS FIRE": its 11 lines (167-177) use pixel value 3 = COLPF2, whose
    and #$20                ; colour is white for half a second and the background's for the next
    beq @on
    lda CS_BG
    bne @w                  ; (never 0 in a title with a grey wall; even if it were, only the flash is lost)
@on:
    lda #TITLE_WHITE
@w: ldx #10
@f: sta CS_T2+TITLE_PIC,x
    dex
    bpl @f
@k: jsr cs_kernel
    lda cs_s
    cmp #7
    bne @nm
    jsr win_music           ; the win screen's tune
@nm: lda cs_f
    bne @armed
    lda STRIG0
    beq @t                  ; still held from before
    inc cs_f
    bne @t
@armed:
    lda STRIG0
    bne @t
    lda #0
    sta SDMCTL
    jmp wait_frame

; Show scene X: copy its bitmap and colour tables out of the extended banks, build its display
; list (3 blank lines, the picture, a second LMS at the 4K boundary after line 102) and switch it on.
cs_load:
    stx cs_s
    lda #0
    sta SDMCTL              ; screen off while the picture is copied
    sta AUDC1
    ldx #3
@park:
    sta HPOSP0,x            ; players and missiles off screen (their graphics latches may hold old data)
    sta HPOSM0,x
    dex
    bpl @park
    jsr wait_frame
    ldx cs_s
    lda scn_pk,x
    beq @cp                 ; 0: copied raw out of a bank (scenes 0 and 3)
    lsr
    bcc @mp
    jsr stage_scene         ; 1: packed in bank 3 (embrace, title, win)
    jmp cs_dl
@mp:
    jsr go_unpack           ; 2: packed in main RAM (the briefings and the game over screen, main.s)
    jmp cs_dl
@cp:
    lda scn_bp,x
    sta cs_p
    lda scn_bh,x            ; bitmap source page in the bank window; destination $4000
    sta src+1
    lda scn_np,x
    sta rn
    lda #0
    sta src
    sta dst
    lda #$40
    sta dst+1
    jsr cs_copy
    ldx cs_s
    lda scn_tp,x            ; tables and background -> $8800-$8BFF
    sta cs_p
    lda scn_th,x
    sta src+1
    lda #0
    sta src
    sta dst
    lda #$88
    sta dst+1
    lda #4
    sta rn
    jsr cs_copy
cs_dl:
    ; --- the display list. The bitmap starts at $4010 so that the 4K boundary at $5000 falls
    ; exactly between lines 101 and 102, where the second LMS reloads the address.
    ldx cs_s
    ldy #0
    lda #$70
    sta MDL
    sta MDL+1
    sta MDL+2
    ldy #3
    cpx #2
    bne @x
    jsr title_top           ; the title: its top is rewritten with the credits (spy.s, XTRA)
    bne @2                  ; (always: Y = 7)
@x: lda scn_xa,x            ; optional extra blank lines above the picture
    beq @1
    sta MDL,y
    iny
@1: lda scn_xb,x
    beq @2
    sta MDL,y
    iny
@2: lda #$4E
    sta MDL,y
    iny
    lda #$10
    sta MDL,y
    iny
    lda #$40
    sta MDL,y
    iny
    lda #$0E
    ldx #101                ; lines 1-101
@a: sta MDL,y
    iny
    dex
    bne @a
    lda #$4E                ; line 102 reloads the address at $5000
    sta MDL,y
    iny
    lda #$00
    sta MDL,y
    iny
    lda #$50
    sta MDL,y
    iny
    ldx cs_s
    lda scn_nl,x
    sec
    sbc #103
    tax
    lda #$0E                ; lines 103 to the end
@b: sta MDL,y
    iny
    dex
    bne @b
@4: jsr dli_off
    lda #$41
    sta MDL,y
    iny
    lda #<MDL
    sta MDL,y
    sta SDLSTL
    iny
    lda #>MDL
    sta MDL,y
    sta SDLSTH
    lda CS_BG
    sta COLOR4
    lda #$22                ; display list DMA, normal-width playfield, no player/missile DMA
    sta SDMCTL
    lda #0
    sta cs_f
    rts

.segment "RODATA"
; per scene: 0 the kiss, 1 the embrace, 2 the title
scn_bp: .byte CUT_PORT1, CUT_PORT3, CUT_PORT3, CUT_PORT1, 0, 0, 0, CUT_PORT3   ; bank with the bitmap (scenes 4-6: packed streams in main RAM)
scn_bh: .byte $40, ST1_BH, ST2_BH, $68, 0, 0, 0, ST7_BH                 ; its page in the bank window
scn_np: .byte 31, ST1_NP, ST2_NP, 24, 0, 0, 0, ST7_NP                   ; pages to copy
scn_tp: .byte CUT_PORT1, 0, 0, $EB, 0, 0, 0, 0                          ; bank with the colour tables (raw scenes)
scn_sl: .lobytes 0, 0, 0, 0, kp_bm, cc_bm, go_bm, 0       ; scenes 4-6: the packed bitmap stream ...
scn_sh: .hibytes 0, 0, 0, 0, kp_bm, cc_bm, go_bm, 0
scn_ql: .lobytes 0, 0, 0, 0, kp_tb, cc_tb, go_tb, 0       ; ... and the packed colour tables
scn_qh: .hibytes 0, 0, 0, 0, kp_tb, cc_tb, go_tb, 0
scn_th: .byte $60, ST1_TH, ST2_TH, $75, 0, 0, 0, ST7_TH
scn_tn: .byte 4, ST1_TN, ST2_TN, 4, 0, 0, 0, ST7_TN              ; (staged scenes: pages of packed tables)
scn_pk: .byte 0, 1, 1, 0, 2, 2, 2, 1                             ; how the scene is loaded: raw / staged from bank 3 / packed in main RAM
scn_nl: .byte 192, 192, 178, 150, 150, 150, 150, 192                 ; picture lines
scn_vc: .byte 15, 15, 22, 23, 23, 23, 23, 15                        ; VCOUNT where the raster routine syncs (2 scanlines early)
scn_xa: .byte 0, 0, $70, $70, $70, $70, $70, 0   ; extra blank lines above (the title is 178 lines high:
scn_xb: .byte 0, 0, $50, $70, $70, $70, $70, 0   ; 8+6 above it, none below)
.assert scn_xb - scn_xa = 8, error, "scene tables: 8 entries each"
.assert scn_vc - scn_nl = 8, error, "scene tables: 8 entries each"
.assert scn_xa - scn_vc = 8, error, "scene tables: 8 entries each"
.assert scn_sl - scn_tp = 8, error, "scene tables: 8 entries each"
.assert scn_sh - scn_sl = 8, error, "scene tables: 8 entries each"
.assert scn_ql - scn_sh = 8, error, "scene tables: 8 entries each"
.assert scn_qh - scn_ql = 8, error, "scene tables: 8 entries each"
.assert scn_th - scn_qh = 8, error, "scene tables: 8 entries each"
.assert scn_tn - scn_th = 8, error, "scene tables: 8 entries each"
.assert scn_pk - scn_tn = 8, error, "scene tables: 8 entries each"
.assert scn_nl - scn_pk = 8, error, "scene tables: 8 entries each"
.assert scn_tp - scn_np = 8, error, "scene tables: 8 entries each"
.assert scn_np - scn_bh = 8, error, "scene tables: 8 entries each"
.assert scn_bh - scn_bp = 8, error, "scene tables: 8 entries each"
.segment "HIGHC"

; Copy rn pages from (src) in the bank named by cs_p to (dst) in main RAM.
cs_copy:
@page:
    sei
    lda cs_p
    lda cs_p
    sta PORTB
    ldy #0
@in:
    lda (src),y
    sta CS_BUF,y
    iny
    bne @in
    lda #PORTB_MAIN
    sta PORTB
    cli
    ldy #0
@out:
    lda CS_BUF,y
    sta (dst),y
    iny
    bne @out
    inc src+1
    inc dst+1
    dec rn
    bne @page
    rts

; The raster routine: one picture line per scanline. After each WSYNC (the CPU wakes near the end of
; the line, in the horizontal blank) the three colours for the NEXT line are stored, which takes
; 12 cycles, and the colours for the line after that are fetched while the picture is drawn.
; A line has 114 cycles and ANTIC takes about 50 of them, so the 34 cycles of preparation fit.
; Line 0 of the picture is scanline 32 (3 blank lines = 24 scanlines after scanline 8).
cs_kernel:
    ldx cs_s
    lda scn_nl,x
    sta cs_cnt
    lda #0
    sta cs_ln
    sei
@sync:
    lda VCOUNT              ; scanlines 30-31 (of the scene's picture top)
    cmp scn_vc,x
    bne @sync
    ldx CS_T1               ; colours for picture line 0
    lda CS_T2
    sta cs_w2
    lda CS_T0
    ldy cs_w2
    sta COLPF0              ; line 0's colours already now (the blank lines show only the background), so the top row
    stx COLPF1              ; is right even if the writes at the end of the last blank line were late
    sty COLPF2
    sta WSYNC               ; end of scanline 30
@line:
    sta WSYNC               ; end of the scanline before the picture line
    sta COLPF0
    stx COLPF1
    sty COLPF2
    inc cs_ln               ; fetch the next line's colours
    ldy cs_ln
    ldx CS_T1,y
    lda CS_T2,y
    sta cs_w2
    lda CS_T0,y
    ldy cs_w2
    dec cs_cnt
    bne @line
    cli
    rts

snd_kiss:                   ; a soft rising chirp
    .byte 4, $80, $A6
    .byte 14, $70, $A5
    .byte 24, $60, $A4
    .byte 38, 0, 0
    .byte $FF
snd_embrace:                ; the stab: a noise burst that dies away
    .byte 3, $20, $8F
    .byte 9, $40, $8A
    .byte 16, $70, $86
    .byte 30, 0, 0
    .byte $FF

.segment "HIGHH"
    .word __HIGHC_LOAD__, __HIGHC_LOAD__ + __HIGHC_SIZE__ - 1

; The win tune, in the spare page run at $9AA0: a rising C and F arpeggio on channel 2 over a bass on channel 3 and a
; tick on channel 4, speeding up by one frame per note every four notes. (mus_t keeps the watchdog from silencing it.)
.import __WINC_LOAD__, __WINC_SIZE__
.segment "WINH"
    .word __WINC_LOAD__, __WINC_LOAD__ + __WINC_SIZE__ - 1

.segment "WINC"
; The keypad's hub is the top of a joystick: a red ball with a white highlight, two double-width players (player 1 the ball,
; player 0 the highlight in front of it), that leans 3 clocks / 3 scanlines the way the stick is pushed. The hub tiles
; underneath are a black socket. (Also in the spare run at $9AA0: the keypad overlay in its bank has no room left.)
kb_on  = $7FB0              ; 1 while the ball is up
kb_x   = $7FB1              ; its lean, signed (clocks / scanlines)
kb_y   = $7FB2
kb_c0  = $7FB3              ; the game's colours for players 0 and 1, put back afterwards
kb_c1  = $7FB4
kb_m   = $7FB5              ; $FF draws, 0 erases
kb_t   = $7FB6
kb_u   = $7FB7
kb_w   = $7FB8
KB_X   = 120                ; HPOS of the ball's left edge (the hub is clocks 64-95 of the screen: HPOS 112-143)
KB_Y   = 76 + 32            ; its first row in player memory (hub rows 9-12 = scanlines 72-103)

knob_init:
    jsr kb_wipe             ; (the hero's and the robot's rows in players 0 and 1 would show as the ball's colours)
    lda #3
    sta GRACTL
    lda PCOLR0
    sta kb_c0
    lda PCOLR1
    sta kb_c1
    lda #$0E
    sta PCOLR0
    lda #$42
    sta PCOLR1
    lda #1                  ; double width
    sta SIZEP0
    sta SIZEP1
    sta kb_on
    lda #0
    sta kb_x
    sta kb_y
    lda #16                 ; the socket
    sta rc
    lda #9
    sta rr
    lda #8
    sta rw
    lda #4
    sta rh
    lda #G_BLACK
    sta rt
    jsr mg_rect
    lda #$FF
    sta kb_m
kb_put:                     ; draw (kb_m = $FF) or erase (0) the ball at its lean
    lda kb_x
    clc
    adc #KB_X
    sta HPOSP0
    sta HPOSP1
    lda kb_y
    clc
    adc #KB_Y
    sta kb_t
    ldx #23
@l: txa
    clc
    adc kb_t
    tay
    lda kb_hi,x
    and kb_m
    sta P0MEM,y
    lda kb_bd,x
    and kb_m
    sta P1MEM,y
    dex
    bpl @l
    rts

; Once a frame (from mg_tick), keeping X and Y: lean to the stick.
knob_tick:
    lda kb_on
    beq @r
    txa
    pha
    tya
    pha
    ldx #0
    lda inp
    and #8
    beq @nr
    ldx #3
@nr:
    lda inp
    and #4
    beq @nl
    ldx #$FD
@nl:
    ldy #0
    lda inp
    and #2
    beq @nd
    ldy #3
@nd:
    lda inp
    and #1
    beq @nu
    ldy #$FD
@nu:
    cpx kb_x
    bne @ch
    cpy kb_y
    beq @d
@ch:
    stx kb_w
    sty kb_u
    lda #0
    sta kb_m
    jsr kb_put
    lda kb_w
    sta kb_x
    lda kb_u
    sta kb_y
    lda #$FF
    sta kb_m
    jsr kb_put
@d: pla
    tay
    pla
    tax
@r: rts

.import __WIN2_LOAD__, __WIN2_SIZE__
.segment "W2H"
    .word __WIN2_LOAD__, __WIN2_LOAD__ + __WIN2_SIZE__ - 1

.segment "WIN2"
; Take the ball away (the solved screen draws its digit there; the game's players come back).
knob_off:
    lda kb_on
    beq @r
    lda #0
    sta kb_on
    sta kb_m
    jsr kb_put
    lda kb_c0
    sta PCOLR0
    lda kb_c1
    sta PCOLR1
    lda #0
    sta SIZEP0
    sta SIZEP1
    sta HPOSP0
    sta HPOSP1
@r: rts

kb_bd: .byte $18,$3C,$7E,$7E,$FF,$FF,$FF,$FF,$FF,$FF,$FF,$FF,$FF,$FF,$FF,$FF,$FF,$FF,$FF,$FF,$7E,$7E,$3C,$18
kb_hi: .byte $00,$00,$00,$30,$70,$60,$60,$40,$00,$00,$00,$00,$00,$00,$00,$00,$00,$00,$00,$00,$00,$00,$00,$00

; (in the boss block, which has room to spare)
.segment "BOSS"
kb_wipe:                    ; players 0 and 1 empty
    ldy #0
    tya
@l: sta P0MEM,y
    sta P1MEM,y
    iny
    bne @l
    rts

; One step of the sound script (triples: frame, AUDF1, AUDC1; $FF ends).
cs_sound:
    ldx cs_sx
    lda snd_kiss,x
    cmp cs_f
    bne @r
    lda snd_kiss+1,x
    sta AUDF1
    lda snd_kiss+2,x
    sta AUDC1
    inx
    inx
    inx
    stx cs_sx
@r:
    rts

.segment "HIGHC"

; ---------------------------------------------------------------------------------------------------------------
; Cold code and data in the unused start of the player/missile area ($9000-$92FF; the missiles begin at $9300).
.import __XTRA_LOAD__, __XTRA_SIZE__
.segment "XTRH"
    .word __XTRA_LOAD__, __XTRA_LOAD__ + __XTRA_SIZE__ - 1

.segment "XTRA"
wm_i   = $7FA8              ; the note 0-15
wm_f   = $7FA9              ; the frame within the note
wm_len = $7FAA              ; frames per note: 10, one less every 4 notes, down to 2
wm_c   = $7FAB              ; notes played; the tune stops after WM_END of them (10 seconds)
WM_END = 228
rob_p  = $7FBA              ; the drone's pause at the end of its flight (frames left)
DR_PAUSE = 40

; The win screen (scene 7): the same wait for fire, with a tune that keeps getting faster (win_music, below).
GRAFP0 = $D00D
GRAFM  = $D011
win_scene:
    lda #0
    ldx #3
@h: sta GRAFP0,x            ; every player and missile hidden for good: nothing of the arena (a latched shape, a position, a
    sta HPOSP0,x            ; colour) can show as a bar at the top left of the picture
    sta HPOSM0,x
    sta SIZEP0,x
    sta PCOLR0,x
    sta COLPM0,x
    dex
    bpl @h
    sta GRAFM
    sta SIZEM
    sta wm_i
    sta wm_f
    sta wm_c
    lda #10
    sta wm_len
    ldx #7
    jmp briefing_go

; The win tune: a rising C and F arpeggio on channel 2 over a bass on channel 3 and a tick on channel 4, speeding up by one
; frame per note every four notes. After WM_END notes (10 seconds) it falls silent. (mus_t keeps the watchdog from silencing it.)
win_music:
    lda RTCLOK+2
    sta mus_t
    lda wm_c
    cmp #WM_END
    bcc @go
    lda #0
    sta AUDC2
    sta AUDC3
    sta AUDC4
    rts
@go:
    ldx wm_f
    inx
    cpx wm_len
    bcc @st
    ldx #0
    inc wm_c
    lda wm_i
    clc
    adc #1
    and #15
    sta wm_i
    and #3
    bne @st
    lda wm_len
    cmp #3
    bcc @st
    dec wm_len
@st:
    stx wm_f
    ldy wm_i
    lda wm_n,y
    sta AUDF2
    cpx #6
    bcc @e
    ldx #6
@e: lda mus_env,x
    sta AUDC2
    lda #0
    ldx wm_f
    bne @t
    lda #$8A                ; the tick on the start of each note
@t: sta AUDC4
    lda #8
    sta AUDF4
    tya
    lsr
    lsr
    tay
    lda wm_b,y
    sta AUDF3
    lda #$A5
    sta AUDC3
    rts
; The game's display list interrupts are only for the game's screen: off in the cut scenes and mini games (main_loop turns them on again).
dli_off:
    lda #$40
    sta NMIEN
    lda #0
    sta GRACTL              ; players and missiles off too (init_dli turns them back on)
    rts
wm_n: .byte 96,80,60,48,40,29,40,48, 91,72,60,45,35,29,35,45
wm_b: .byte 243,243,182,163

; The music's pace: 7 frames to a step, and in the boss arena (the last board, where the Core is overloaded) 3 and 4 by turns: double.
mus_pace:
    lda #7
    ldx room
    cpx #BOSS_ROOM
    bne @s
    lda mus_i
    and #1
    clc
    adc #3
@s: sta mus_len
    rts

; The title screen's top: 16 blank lines, two rows of text and 6 blank lines (the OS font) with the credits. The display list is rewritten
; from its 3rd byte; the picture still starts 38 lines down. Returns Y = 7 (the next free byte of the list).
title_top:
    lda #$42
    sta MDL+2               ; (8 + 8 blank lines, then the text)
    lda #<credits
    sta MDL+3
    lda #>credits
    sta MDL+4
    lda #2
    sta MDL+5
    lda #$50
    sta MDL+6               ; (6 blank lines under the text: the picture's first rows come up a few lines early)
    lda #$E0
    sta CHBAS               ; the OS font (the game sets its own again)
    lda CS_BG
    sta COLOR2              ; text lines: the picture's wall colour behind white letters
    lda #$0E
    sta COLOR1
    ldy #7
    rts
credits:
    ; Game Design - Atari8guy
    .byte 0,0,0,0,0,0,0,0,39,97,109,101,0,36,101,115,105,103,110,0
    .byte 13,0,33,116,97,114,105,24,103,117,121,0,0,0,0,0,0,0,0,0
    ; Code - Sonnet 5.5   Art - ChatGPT
    .byte 0,0,0,35,111,100,101,0,13,0,51,111,110,110,101,116,0,21,14,21
    .byte 0,0,0,33,114,116,0,13,0,35,104,97,116,39,48,52,0,0,0,0

; The drone's flight: it turns at each end of its path only after a short pause, level (no tilt), its rotor still turning.
update_robot:
    lda spy_on
    bne @skip               ; she does not patrol
    lda rob_y
    cmp #72
    bne @rb                 ; the second floor from the top has a drone: its rotor turns every 4 frames
    lda rob_p
    cmp #DR_PAUSE+1
    bcc @ok
    lda #0                  ; (never more than a pause: a stale value from before is dropped)
    sta rob_p
@ok:
    lda anim
    and #4
    asl
    asl
    ldx rob_p
    bne @lv
    ldx rob_dx
    bpl @dr
    clc
    adc #32                 ; flying left: the tilted-the-other-way pair of shapes
    bne @dr                 ; (always)
@lv:
    clc
    adc #64                 ; pausing: the level pair
@dr:
    clc
    adc #<drone_shape
    sta rshp
    lda #>drone_shape
    adc #0
    sta rshp+1
    lda rob_p
    beq @nd
    dec rob_p
    rts                     ; (hovering: it does not move)
@rb:
    lda #0
    sta rob_p               ; (a robot's turn never leaves a pause behind for a drone room)
@nd:
    inc rob_t
    lda rob_t
    and #1
    bne @skip
    lda rob_x
    clc
    adc rob_dx
    sta rob_x
    cmp rob_max
    bcc @c1
    lda #$FF
    sta rob_dx
    lda #DR_PAUSE
    sta rob_p
@c1:
    lda rob_x
    cmp rob_min
    beq @low
    bcs @skip
@low:
    lda #1
    sta rob_dx
    lda #DR_PAUSE
    sta rob_p
@skip:
    rts

; Drone (replaces the robot on the second floor from the top): rotor, mast, a 4-line pod and skids in rows 2-7 of its 16,
; tilted gently: the two outer pixels at the tail end sit a scanline higher and the two at the nose end a scanline lower,
; so the nose points down in the direction of flight. Six shapes of 16 bytes: flying right (rotor frames A, B), flying left
; (A, B), and level (A, B) for the pause at the end of the path.
drone_shape:
    ; right, rotor A
    .byte %00000000,%11000000,%00000000,%01011011,%11111100,%01011010,%01111111,%00000010
    .byte %00000010,%00000000,%00000000,%00000000,%00000000,%00000000,%00000000,%00000000
    ; right, rotor B
    .byte %00000000,%00000000,%00111100,%01011000,%11111100,%01011010,%01111111,%00000010
    .byte %00000010,%00000000,%00000000,%00000000,%00000000,%00000000,%00000000,%00000000
    ; left, rotor A
    .byte %00000000,%00000011,%00000000,%11011010,%00111111,%01011010,%11111110,%01000000
    .byte %01000000,%00000000,%00000000,%00000000,%00000000,%00000000,%00000000,%00000000
    ; left, rotor B
    .byte %00000000,%00000000,%00111100,%00011010,%00111111,%01011010,%11111110,%01000000
    .byte %01000000,%00000000,%00000000,%00000000,%00000000,%00000000,%00000000,%00000000
    ; level, rotor A (the blades on both sides of the mast, no tilt)
    .byte %00000000,%11000011,%00000000,%01011010,%11111111,%01011010,%01111110,%01000010
    .byte %01000010,%00000000,%00000000,%00000000,%00000000,%00000000,%00000000,%00000000
    ; level, rotor B
    .byte %00000000,%00000000,%00111100,%01011010,%11111111,%01011010,%01111110,%01000010
    .byte %01000010,%00000000,%00000000,%00000000,%00000000,%00000000,%00000000,%00000000

; A hidden extra: CTRL-L during the game gives endless lives. The five little men turn orange-brown (COLOR0 instead of
; COLOR1: glyph 127 in both charsets is redrawn with pixel value 01) and never go down. (cheat is loaded as 0 with the program.)
cheat: .byte 0
cheat_key:
    lda CH
    cmp #$80                ; CTRL and L
    bne @n
    lda #$FF
    sta CH
    sta cheat
    lda #5
    sta lives
    ldx #7
@g: lda @men,x
    sta charset+127*8,x
    sta charset_b+127*8,x
    dex
    bpl @g
    jsr draw_hud
@n: jmp check_pause
@men: .byte $14,$14,$55,$14,$14,$44,$44,$00
life_lost:
    lda cheat
    bne @r
    dec lives
@r: rts
