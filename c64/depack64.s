; ----------------------------------------------------------------------
;  depack64.s - the packed game (built by tools\pack64.py): BASIC line, the
;  mover copies the packed stream and the depacker up to below $CC00, the
;  depacker writes the game back to $0801.. and starts it.  The stream is
;  the one of the Plus/4 version (..\tools\common\depack.s, pack.py)
; ----------------------------------------------------------------------
.import __DEP_LOAD__, __DEP_RUN__, __DEP_SIZE__

src         = $02
dst         = $04
ref         = $06
val         = $08
ofs         = $0A
len         = $0C
bits        = $0D

.segment "LOADADDR"
        .word $0801
.segment "STUB"
        .word :+, 10            ; 10 SYS2061
        .byte $9E, "2061", 0
:       .word 0
        sei
        ; backwards (last page first): the target may overlap the file
DEP_PAGES = (__DEP_SIZE__ + 255) / 256
        lda #<__DEP_LOAD__
        sta src
        lda #>(__DEP_LOAD__ + (DEP_PAGES - 1) * 256)
        sta src+1
        lda #<__DEP_RUN__
        sta dst
        lda #>(__DEP_RUN__ + (DEP_PAGES - 1) * 256)
        sta dst+1
        ldx #<DEP_PAGES
        ldy #0
:       dey
        lda (src),y
        sta (dst),y
        cpy #0
        bne :-
        dec src+1
        dec dst+1
        dex
        bne :-
        lda #$35                ; RAM under BASIC and KERNAL
        sta $01
        jmp depack

.segment "DEP"
stream: .incbin "stream.bin"
depack:
        lda #<stream
        sta src
        lda #>stream
        sta src+1
        lda #$80
        sta bits
        ldy #0
dp_seg: jsr getb
        sta dst
        jsr getb
        cmp #0
        beq dp_go
        sta dst+1
dp_tok: asl bits                ; (getbit inline)
        bne :+
        jsr refill
:       bcs dp_mat
        lda (src),y             ; literal
        sta (dst),y
        inc src
        bne :+
        inc src+1
:       inc dst
        bne dp_tok
        inc dst+1
        jmp dp_tok
dp_mat: jsr gamma               ; length - 1 (255: end)
        lda val
        cmp #255
        beq dp_seg
        sta len
        jsr gamma               ; distance - 1 = (val - 1) * 64 + 6 bits
        lda val
        sec
        sbc #1
        sta ofs
        lda val+1
        sbc #0
        sta ofs+1
        ldx #6
:       jsr getbit
        rol ofs
        rol ofs+1
        dex
        bne :-
        lda ofs                 ; ref = dst - distance
        eor #$FF
        clc
        adc dst
        sta ref
        lda ofs+1
        eor #$FF
        adc dst+1
        sta ref+1
        ldx len
        inx
dp_cpy: lda (ref),y             ; (forward: overlaps repeat)
        sta (dst),y
        iny
        dex
        bne dp_cpy
        tya                     ; dst += length
        ldy #0
        clc
        adc dst
        sta dst
        bcc dp_tok
        inc dst+1
        jmp dp_tok
dp_go:  jmp ENTRY

gamma:  lda #1
        sta val
        lda #0
        sta val+1
:       jsr getbit
        bcs :+
        jsr getbit
        rol val
        rol val+1
        jmp :-
:       rts

getbit: asl bits                ; C = next bit
        bne :+
refill: lda (src),y
        inc src
        bne *+4
        inc src+1
        sec
        rol a
        sta bits
:       rts
getb:   lda (src),y
        inc src
        bne :+
        inc src+1
:       rts
