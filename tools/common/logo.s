; ----------------------------------------------------------------------
;  logo.s - loading screen (the first file the boot program loads).
;  Unpacks a hires
;  picture (common/logo.py, PackBits) into a bitmap at $8000 (RAM under
;  the ROM; the TED reads RAM), colours at $0800 / $0C00, then loads the
;  file named in the project's loadname.inc with the KERNAL from a loader
;  in the tape buffer and starts it (SYS 4109): the picture stays on screen
;  while it loads (outside the file's $1001..).
;  ca65 -D PRELOAD: first the file named in the project's preload.inc (to
;  its own address, e.g. data above the packed game's area; if it is not
;  there, the game is loaded all the same).
;  Build (in the project folder): ca65 -I . -I build tools\common\logo.s /
;  ld65 -C tools\common\logo.cfg (see build.bat)
; ----------------------------------------------------------------------
TED_CR1     = $FF06
TED_CR2     = $FF07
TED_BMP     = $FF12
TED_VMAT    = $FF14
TED_BG      = $FF15
TED_BORDER  = $FF19
TED_RAST    = $FF1D             ; raster line, low 8 bits
SETMSG      = $FF90
SETLFS      = $FFBA
SETNAM      = $FFBD
LOAD        = $FFD5
BITMAP      = $8000
LUMA        = $0800             ; $FF14 base + $000: luminance nibbles
CHROMA      = $0C00             ; $FF14 base + $400: colour nibbles
FG_LUMA     = 5                 ; green on black, as the game's lines
FG_HUE      = 5
src         = $FB               ; (zero page, interrupts off meanwhile)
dst         = $FD
TBUF        = $0333             ; tape buffer: the loader
        .import __LDR_LOAD__

.segment "LOADADDR"
        .word $1001
.segment "CODE"
        .word :+, 10            ; 10 SYS4109
        .byte $9E, "4109", 0
:       .word 0
start:
        sei
        lda #0
        sta TED_CR1             ; screen off while unpacking
        sta TED_BG
        sta TED_BORDER
        lda #0                  ; colours: all black (faded in later)
        tax
        jsr set_col
        lda #<pic               ; unpack the picture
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
        lda TED_BMP             ; bitmap $8000 from RAM (bit 2 clear),
        and #$03                ; keep voice 1's frequency bits
        ora #(BITMAP >> 13) << 3
        sta TED_BMP
        lda TED_VMAT
        and #$07
        ora #>LUMA
        sta TED_VMAT
        lda TED_CR2             ; hires, 40 columns; PAL / NTSC (bit 6) as it is
        and #$40
        ora #$08
        sta TED_CR2
        lda #$3B                ; bitmap, screen on, 25 rows
        sta TED_CR1
        ldy #0                  ; fade in: black, then green luma 0..5
fade:   ldx #FADE_FR
:       lda TED_RAST            ; a TV frame: wait for raster line 204
        cmp #204
        bne :-
:       lda TED_RAST
        cmp #204
        beq :-
        dex
        bne :--
        lda fd_luma,y
        ldx fd_chroma,y
        jsr set_col
        iny
        cpy #FADE_N
        bne fade
        cli
        ldx #ldr_end - ldr - 1  ; the loader to the tape buffer
:       lda __LDR_LOAD__,x
        sta TBUF,x
        dex
        bpl :-
        jmp TBUF

; set_col: A = luma byte, X = chroma byte into all 1000 cells
set_col:
        sta col_l
        stx col_c
        ldx #0
:       lda col_l
        sta LUMA,x
        sta LUMA + $100,x
        sta LUMA + $200,x
        sta LUMA + $2E8,x
        lda col_c
        sta CHROMA,x
        sta CHROMA + $100,x
        sta CHROMA + $200,x
        sta CHROMA + $2E8,x
        inx
        bne :-
        rts
col_l:  .byte 0
col_c:  .byte 0
FADE_FR     = 7                 ; TV frames per step (6 steps: ~0.85 s)
fd_luma:    .byte 0, 1, 2, 3, 4, FG_LUMA
fd_chroma:  .byte FG_HUE << 4, FG_HUE << 4, FG_HUE << 4
            .byte FG_HUE << 4, FG_HUE << 4, FG_HUE << 4
FADE_N      = * - fd_chroma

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
.ifndef PRELOAD
ldr:
        lda #0                  ; no KERNAL messages
        jsr SETMSG
        lda #ldr_nend - ldr_name
        ldx #<ldr_name
        ldy #>ldr_name
        jsr SETNAM
        lda $AE                 ; the boot's device
        cmp #8
        bcs :+
        lda #8
:       tax
        lda #1
        ldy #1                  ; to its own address
        jsr SETLFS
        lda #0
        jsr LOAD
        bcs ldr                 ; (error: once more)
        jmp $100D               ; the game's start (packed: SYS 4109)
.else
ldr:
        lda #0                  ; no KERNAL messages
        jsr SETMSG
        lda #ldr_pend - ldr_pname
        ldx #<ldr_pname
        ldy #>ldr_pname
        jsr ldr_one             ; (an error: the game without it)
ldr_game:
        lda #ldr_nend - ldr_name
        ldx #<ldr_name
        ldy #>ldr_name
        jsr ldr_one
        bcs ldr_game            ; (error: once more)
        jmp $100D               ; the game's start (packed: SYS 4109)
ldr_one:                        ; A, X, Y = the name: LOAD it
        jsr SETNAM
        lda $AE                 ; the boot's device
        cmp #8
        bcs :+
        lda #8
:       tax
        lda #1
        ldy #1                  ; to its own address
        jsr SETLFS
        lda #0
        jmp LOAD
ldr_pname:                      ; the file before: preload.inc of the
        .include "preload.inc"  ; project
ldr_pend:
.endif
ldr_name:                       ; the next file: loadname.inc of the
        .include "loadname.inc" ; project (ca65 -t plus4: PETSCII)
ldr_nend:
ldr_end:

.segment "CODE"
pic:
        .include "logo_data.inc"     ; (build/, ca65 -I build)
