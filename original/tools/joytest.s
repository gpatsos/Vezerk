; ----------------------------------------------------------------------
;  joytest.s - shows what the Plus/4 joysticks deliver, read exactly as
;  VEZERK reads them (read_input): $FD30 = $FF, then $FF08 written with
;  $FA (joystick 1) or $FD (joystick 2), as the ROM's JOY, and read
;  back; fire is bit 6 or 7.  Interrupts off, so the KERNAL does not scan the keyboard.
;  The screen: the raw bytes in hex and binary, and the decoded
;  directions / fire (0 = pressed).  Any key row: SPACE as VEZERK reads it.
;  build: tools\joytest.bat
; ----------------------------------------------------------------------
SCREEN  = $0C00
COLOR   = $0800
KBD_ROW = $FD30
TED_KBD = $FF08

.segment "LOADADDR"
        .word $1001
.segment "CODE"
        .word :+, 10            ; 10 SYS4109
        .byte $9E, "4109", 0
:       .word 0
start:
        sei
        ldx #0
@cls:   lda #32
        sta SCREEN,x
        sta SCREEN + $100,x
        sta SCREEN + $200,x
        sta SCREEN + $2E8,x
        lda #$71                ; white
        sta COLOR,x
        sta COLOR + $100,x
        sta COLOR + $200,x
        sta COLOR + $2E8,x
        inx
        bne @cls
        ldx #0
@txt:   lda text,x
        beq @loop
        sta SCREEN,x
        inx
        bne @txt
@loop:  lda #$FF
        sta KBD_ROW
        lda #$FA                ; joystick 1 (as BASIC's JOY(1))
        sta TED_KBD
        lda TED_KBD
        ldy #3 * 40 + 9
        jsr show
        lda #$FD                ; joystick 2 (JOY(2))
        sta TED_KBD
        lda TED_KBD
        ldy #4 * 40 + 9
        jsr show
        lda #$7F                ; keyboard row 7 (SPACE = bit 4)
        sta KBD_ROW
        lda #$FF
        sta TED_KBD
        lda TED_KBD
        ldy #5 * 40 + 9
        jsr show
        lda #$FF
        sta KBD_ROW
        jmp @loop

; show: A = byte -> hex at SCREEN+Y, then 8 bits (bit 7 first)
show:
        sta val
        lsr a
        lsr a
        lsr a
        lsr a
        tax
        lda hex,x
        sta SCREEN,y
        lda val
        and #15
        tax
        lda hex,x
        sta SCREEN + 1,y
        tya
        clc
        adc #4
        tay
        ldx #8
        lda val
        sta bits
@b:     asl bits
        lda #$30                ; '0'
        bcc :+
        lda #$31                ; '1'
:       sta SCREEN,y
        iny
        dex
        bne @b
        rts

hex:    .byte $30, $31, $32, $33, $34, $35, $36, $37, $38, $39
        .byte $01, $02, $03, $04, $05, $06
val:    .byte 0
bits:   .byte 0

; screen codes: 40 columns a row
.macro row s
        .repeat .strlen(s), i
          .if .strat(s, i) >= $C1 && .strat(s, i) <= $DA   ; (PETSCII A-Z)
            .byte .strat(s, i) - $C0
          .elseif .strat(s, i) >= $41 && .strat(s, i) <= $5A
            .byte .strat(s, i) - $40
          .else
            .byte .strat(s, i)
          .endif
        .endrepeat
        .repeat 40 - .strlen(s)
          .byte $20
        .endrepeat
.endmacro
text:
        row "JOYSTICK TEST (AS VEZERK READS IT)"
        row "         HEX 76543210"
        row ""
        row "JOY 1:                 FF..RLDU $FA"
        row "JOY 2:                 FF..RLDU $FD"
        row "SPACE:                 ...S....  ROW 7"
        row ""
        row ""
        row ""
        row "0 = PRESSED, 1 = NOT PRESSED"
        .byte 0
