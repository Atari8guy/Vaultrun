; The fixed glyphs 0-33 shared by both room charsets (included twice by gfx.s).
    ; 0: empty
    .byte $00,$00,$00,$00,$00,$00,$00,$00
    ; 1: floor plate, solid COLOR2 (black)
    .byte $FF,$FF,$FF,$FF,$FF,$FF,$FF,$FF
    ; 2: ladder (rails in COLOR1, rungs on rows 1 and 5)
    .byte $82,$AA,$82,$82,$82,$AA,$82,$82
    ; 3: wall / ceiling block
    .byte $DD,$55,$77,$55,$DD,$55,$77,$55
    ; 4: lift shaft guide rail, left side (thin line on the right edge, COLOR0)
    .byte $01,$01,$01,$01,$01,$01,$01,$01
    ; 5: data chip (small diamond, COLOR0 = PCB green)
    .byte $00,$00,$14,$55,$55,$14,$00,$00
    ; 6-15: digits 0-9, 16: colon (timer font, generated)
    .include "font.inc"
    ; 17: lift shaft guide rail, right side (thin line on the left edge, COLOR0)
    .byte $40,$40,$40,$40,$40,$40,$40,$40
    ; 18: lift shaft backdrop, solid pixel value 11. Stored in the map as
    ;     18|$80 = $92, so it is drawn in COLOR3 (dark grey).
    .byte $FF,$FF,$FF,$FF,$FF,$FF,$FF,$FF
    ; 19: terminal monitor, top-left, off: black screen with a blue glint (COLOR2 / COLOR1). The terminal is
    ;     2x2 tiles: monitor (19/29 off, 20/30 on) above its keyboard, stand and desk (31, 32).
    .byte $00,$FF,$EB,$EF,$FF,$FF,$FF,$FF
    ; 20: monitor top-left, on: the screen lights up blue with black text lines
    .byte $00,$FF,$EA,$EF,$EA,$EF,$EA,$EA
    ; 21: puzzle gate: a zigzag energy line in blue (COLOR1); the tiles stack into one line
    .byte $A0,$28,$0A,$28,$A0,$28,$0A,$28
    ; 22-24: the gate fading out: rows drop away (6, 4, then 2 of 8 lines left)
    .byte $A0,$28,$00,$28,$A0,$28,$00,$28
    .byte $A0,$00,$0A,$00,$A0,$00,$0A,$00
    .byte $00,$00,$0A,$00,$00,$00,$A0,$00
    ; 25-28: the padlock on the exit, two tiles tall: closed (brass body, black keyhole),
    ; then open (green body, shackle lifted)
    .byte $28,$82,$82,$82,$AA,$AA,$AA,$AA
    .byte $AA,$AA,$BE,$AE,$AA,$AA,$AA,$00
    .byte $14,$41,$41,$40,$55,$55,$55,$55
    .byte $55,$55,$7D,$5D,$55,$55,$55,$00
    ; 29, 30: monitor top-right, off and on
    .byte $00,$FF,$FF,$FF,$FF,$FF,$FF,$FF
    .byte $00,$FF,$AB,$EB,$AB,$AB,$AB,$AB
    ; 31, 32: the keyboard, stand and desk below the monitor (left, right): desk top in COLOR0, legs on the floor
    .byte $FF,$03,$0F,$EE,$55,$55,$10,$10
    .byte $FB,$C0,$F0,$EE,$55,$55,$04,$04
    ; 33: pressure plate, solid like a floor: a raised blue pad (COLOR1) with a dark seam on the black floor
    .byte $AA,$AA,$FF,$AA,$FF,$FF,$FF,$FF
