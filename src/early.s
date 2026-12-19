; The loading screen. These blocks come first in the XEX (see game.cfg): the static picture (src/early.inc, made
; by tools/genearly.py) goes to main RAM $8010 (above the extended-bank window, so no bank loaded later can ever be what ANTIC shows), then this display list
; and a tiny routine, which the DOS loader runs (INIT) at once. The picture is a mode E bitmap with one palette,
; so ANTIC shows it by itself while the rest of the game loads. The real title takes over when loading is done.
.segment "EARLYH2"
    .word $0600, early_end - 1

.segment "EARLYC"
early_dl:
    .byte $70, $70, $70, $70, $50           ; 8 + 8 + 8 + 8 + 6 blank lines above the picture, as the title
    .byte $4E, $10, $80                      ; bitmap line 0: LMS $8010
    .repeat 101
    .byte $0E
    .endrepeat
    .byte $4E, $00, $90                      ; line 102 reloads the address at the 4K boundary ($9000)
    .repeat 75
    .byte $0E
    .endrepeat
    .byte $41, <early_dl, >early_dl

early_show:
    lda #0
    sta $022F               ; SDMCTL: off while it is set up
    sta $4D                 ; ATRACT: no attract-mode colour cycling while loading
    lda #<early_dl
    sta $0230
    lda #>early_dl
    sta $0231
    lda #EARLY_BG
    sta $02C8
    lda #EARLY_C0
    sta $02C4
    lda #EARLY_C1
    sta $02C5
    lda #EARLY_C2
    sta $02C6
    lda #$22
    sta $022F
    rts
early_end:

.segment "EARLYI"
    .word $02E2, $02E3, early_show
