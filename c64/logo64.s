; ----------------------------------------------------------------------
;  logo64.s - the loading screen, the first file on the disk.  Unpacks the
;  picture (..\tools\common\logo.py, PackBits) to $E000 (RAM under
;  the KERNAL, the VIC sees it), colours at $CC00, fades it in and loads
;  the packed game "VZ GAME" with the fast loader (fast64.s) or, if the
;  drive is no 1541 / 1571, the KERNAL, from a loader in the tape buffer; the picture stays while it loads and unpacks (pack64.py keeps
;  $CC00 and up free)
; ----------------------------------------------------------------------
SETMSG      = $FF90
SETLFS      = $FFBA
SETNAM      = $FFBD
LOAD        = $FFD5
BITMAP      = $E000
COLOURS     = $CC00
src         = $FB
dst         = $FD
TBUF        = $033C
        .import __LDR_LOAD__

.segment "LOADADDR"
        .word $0801
.segment "CODE"
        .word :+, 10            ; 10 SYS2061
        .byte $9E, "2061", 0
:       .word 0
start:
        sei
        lda #0
        sta $D011               ; screen off while unpacking
        sta $D015
        sta $D020
        sta $D021
        jsr set_col             ; all black
        lda #<pic
        sta src
        lda #>pic
        sta src+1
        lda #<BITMAP
        sta dst
        lda #>BITMAP
        sta dst+1
        ldy #0
up_next:
        lda (src),y
        jsr up_src
        cmp #128
        beq up_done
        bcs up_run
        tax                     ; literal: n + 1 bytes
:       lda (src),y
        jsr up_src
        jsr up_dst
        dex
        bpl :-
        bmi up_next
up_run: eor #$FF                ; run: the next byte 257 - n times
        clc
        adc #2
        tax
        lda (src),y
        jsr up_src
:       jsr up_dst
        dex
        bne :-
        beq up_next
up_done:
        lda $DD00               ; VIC bank 3: $C000-$FFFF
        and #$FC
        sta $DD00
        lda #$38                ; bitmap $E000, colours $CC00
        sta $D018
        lda #$08
        sta $D016
        lda #$3B                ; bitmap, screen on
        sta $D011
        ldy #0                  ; fade in
fade:   ldx #7                  ; TV frames a step
:       bit $D011               ; a frame: line 256 and up, then not
        bpl :-
:       bit $D011
        bmi :-
        dex
        bne :--
        lda fd_col,y
        jsr set_col
        iny
        cpy #FADE_N
        bne fade
        cli
        ldx #0                  ; the loader to the tape buffer
:       lda __LDR_LOAD__,x
        sta TBUF,x
        inx
        cpx #<(ldr_end - ldr)
        bne :-
        jsr fl_start            ; the fast loader?
        bcs :+
        jmp fl_recv
:       jmp TBUF

; set_col: A = colour byte into all 1000 cells
set_col:
        ldx #0
:       sta COLOURS,x
        sta COLOURS + $100,x
        sta COLOURS + $200,x
        sta COLOURS + $2E8,x
        inx
        bne :-
        rts
fd_col: .byte $00, $B0, $50, $D0, $D0, $50     ; black, grey, green, a glow, green
FADE_N      = * - fd_col

up_src: inc src
        bne :+
        inc src+1
:       rts
up_dst: sta (dst),y
        inc dst
        bne :+
        inc dst+1
:       rts

.segment "LDR"
ldr:
        lda #0                  ; no KERNAL messages
        jsr SETMSG
        lda #ldr_nend - ldr_name
        ldx #<ldr_name
        ldy #>ldr_name
        jsr SETNAM
        ldx $BA                 ; the drive this file came from
        cpx #8
        bcs :+
        ldx #8
:       lda #1
        ldy #1                  ; to its own address
        jsr SETLFS
        lda #0
        jsr LOAD
        bcs ldr                 ; (error: once more)
ldr_go:
.ifdef CHECK
        lda #0                  ; the test: green if all came well, else red
        sta src
        sta src+1
        ldx #<$0801
        stx dst
        ldx #>$0801
        stx dst+1
        tay
@c:     lda (dst),y
        clc
        adc src
        sta src
        clc
        adc src+1
        sta src+1
        inc dst
        bne :+
        inc dst+1
:       lda dst
        cmp #<CHKEND
        lda dst+1
        sbc #>CHKEND
        bcc @c
        ldx #2
        lda src
        cmp #CHK1
        bne :+
        lda src+1
        cmp #CHK2
        bne :+
        ldx #5
:       stx $D020
:       jmp :-
.endif
        jmp $080D               ; the game: unpacks itself
ldr_name:
        .byte "VZ GAME"
ldr_nend:
        .include "fast64.s"
.segment "LDR"
ldr_end:

.segment "CODE"
pic:
        .include "logo_data.inc"
