; Atari 8-bit hardware and OS equates (NTSC, XL/XE/130XE)

; --- OS shadow registers (page 2/3) ---
RTCLOK   = $12        ; 3-byte frame clock, +2 = low byte (60 Hz NTSC)
ATRACT   = $4D        ; attract-mode timer; the OS cycles colours when it passes $80
SDMCTL   = $022F
SDLSTL   = $0230
SDLSTH   = $0231
GPRIOR   = $026F
STICK0   = $0278
STRIG0   = $0284
PCOLR0   = $02C0
PCOLR1   = $02C1
PCOLR2   = $02C2
PCOLR3   = $02C3
COLOR0   = $02C4
COLOR1   = $02C5
COLOR2   = $02C6
COLOR3   = $02C7
COLOR4   = $02C8      ; background / border
CONSOL   = $D01F      ; console keys: bit 0 START, 1 SELECT, 2 OPTION (0 = pressed)
CHBAS    = $02F4
code_dig = $7FA3      ; the three digits of the boss-door code (random for every game), one per terminal
CH       = $02FC      ; last key pressed (OS shadow of KBCODE; $FF = none), space = $21
SKSTAT   = $D20F      ; bit 2 = 0 while a key is held down
VVBLKD   = $0224      ; deferred vertical blank vector
VDSLST   = $0200      ; display list interrupt vector

; --- GTIA ---
HPOSP0   = $D000
HPOSP1   = $D001
HPOSP2   = $D002
HPOSP3   = $D003
HPOSM0   = $D004
HPOSM1   = $D005
HPOSM2   = $D006
HPOSM3   = $D007
SIZEP0   = $D008
SIZEP1   = $D009
SIZEP2   = $D00A
SIZEP3   = $D00B
SIZEM    = $D00C      ; missile widths, 2 bits each: 01 = double (4 clocks)
COLPM0   = $D012      ; hardware player colours (the OS copies PCOLRn here each vblank)
COLPM1   = $D013
COLPM2   = $D014
GRACTL   = $D01D

; --- PIA ---
PORTB    = $D301      ; XE bank select / ROM enables

; --- ANTIC ---
DMACTL   = $D400
PMBASE   = $D407
WSYNC    = $D40A
NMIEN    = $D40E

; PORTB values: bit0 OS ROM on, bit1 BASIC off, bit4 = 0 -> CPU sees
; extended RAM window at $4000-$7FFF, bits 2-3 pick the bank, bit5 = 1
; keeps ANTIC on main RAM.
PORTB_MAIN = $FF
COLBK    = $D01A      ; hardware background / border colour
AUDF1    = $D200      ; POKEY channel 1 frequency
AUDC1    = $D201      ; POKEY channel 1 distortion (high 3 bits) and volume
AUDF2    = $D202
AUDC2    = $D203
AUDF3    = $D204
AUDC3    = $D205
AUDF4    = $D206
AUDC4    = $D207
AUDCTL   = $D208      ; POKEY audio control
RANDOM   = $D20A      ; POKEY random number (read)
SKCTL    = $D20F      ; POKEY serial/keyboard control (3 = running, needed for sound)
VCOUNT   = $D40B      ; vertical line counter (scanline / 2)
COLPF0   = $D016      ; playfield colour registers
COLPF1   = $D017
COLPF2   = $D018
COLPF3   = $D019
