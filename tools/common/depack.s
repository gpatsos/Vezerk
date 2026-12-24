; ----------------------------------------------------------------------
;  Packed loader (built by tools/common/pack.py).
;  BASIC stub at $1001 -> the mover copies the packed stream and the
;  depacker up to $DA00 (free until the game runs) and switches the ROM off;
;  the depacker writes the program back to $1001.. and jumps to ENTRY
;  (ca65 -D ENTRY=..., the game's start).  The border flickers
;  while it works.
;
;  Stream: bytes and bit bytes mixed, in the order they are read (a
;  bit byte is fetched when the last one is used up, bit 7 first).
;  Per segment: address (2 bytes), then tokens:
;    0, byte              literal
;    1, gamma(len - 1), gamma(((dist - 1) >> 6) + 1), 6 bits
;                         match: len bytes from dist back
;    1, gamma(255)        segment end
;  then the next address; address hi 0 = end.  gamma: interlaced Elias
;  gamma (value 1, then per 0 bit one data bit, a 1 bit ends).
; ----------------------------------------------------------------------
.import __DEP_LOAD__, __DEP_RUN__, __DEP_SIZE__

src         = $02
dst         = $04
ref         = $06
val         = $08
ofs         = $0A
len         = $0C
bits        = $0D
TED_CR1     = $FF06
TED_BORDER  = $FF19
TED_RAM     = $FF3F

.segment "LOADADDR"
        .word $1001
.segment "STUB"
        .word stub_end          ; 10 SYS 4109
        .word 10
        .byte $9E
        .byte "4109",0
stub_end:
        .word 0
mover:
.ifdef SAVE_DRIVE
        lda $AE                 ; the drive it came from (for a game that
        sta $FFF0               ; loads more files; RAM under the KERNAL)
.endif
        sei
        lda #$0B                ; screen off: double clock all the time
        sta TED_CR1
        ; copied backwards (last page first, each page from its end): the
        ; target may overlap the PRG, it lies above it
DEP_PAGES = (__DEP_SIZE__ + 255) / 256
        lda #<(__DEP_LOAD__ + (DEP_PAGES - 1) * 256)
        sta src
        lda #>(__DEP_LOAD__ + (DEP_PAGES - 1) * 256)
        sta src+1
        lda #<(__DEP_RUN__ + (DEP_PAGES - 1) * 256)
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
        sta TED_RAM             ; RAM everywhere
        jmp depack

.segment "DEP"
stream:                         ; (first: the code after it is not
        .incbin "stream.bin"       ; reached by the writes)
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
dp_mat: inc TED_BORDER
        jsr gamma               ; length - 1 (255: end)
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
        lda ofs                 ; ref = dst - distance = dst + ~(distance - 1)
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
