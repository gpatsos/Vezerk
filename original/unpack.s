; ----------------------------------------------------------------------
;  unpack.s - the compressed robot words: unpacks one 20 ms frame of
;  speech at a time into a ring for the speech chip (speech.s).
;
;  A word is a chain of key frames: control code (kind, mode, distance),
;  sound (entries of the tables for k1-k4 and k5-k10), energy step; the
;  frames in between are held or averaged.  All codes are Huffman codes.
;  The sound tables are expanded once (wm_init) into RAM.  Made by
;  our encoder (words/packed.bin); the 6 tables: 0 control, 1 energy,
;  2 pitch, 3 k1-k4, 4 k5-k10, 5 unvoiced k1-k4.
;
;  wm_init                   once
;  wm_start  A = word        begins a word (its first 13 bytes)
;  wm_frame                  one more frame; wm_done <> 0 after the last
;  Only used with interrupts off (or from the IRQ): own zero page.
; ----------------------------------------------------------------------
wz_src      = $20               ; bit reader: pointer (2), bit buffer,
wz_bb       = $22               ; the highest 1 marks its end
wz_tbl      = $24               ; (2)
wz_dst      = $26               ; (2)
wz_code     = $28
wz_first    = $29
wz_t0       = $2A
wz_t1       = $2B
wz_t2       = $2C
wz_cnt      = $2D

WM_LAST     = 0                 ; states: kind, k1-k10, energy, pitch
WM_NOW      = 16
WM_HALF     = 32
WM_QUART    = 48
WM_K        = 1
WM_E        = 11
WM_P        = 12
WM_V        = 0                 ; kinds: voiced, unvoiced, silent, (end 3)
WM_Z        = 2
WM_EBASE    = 28
WM_PERIOD   = VOCAB             ; 0 = the pitch is stored
WM_PITCH    = VOCAB+1
WM_TABS     = VOCAB+6           ; offsets of the 6 tables, of the word list

; next bit into C (A changed; keeps X, Y)
.macro WM_BIT
        lsr wz_bb
        bne *+5
        jsr wm_byte
.endmacro

wm_byte:                        ; the next byte: its first bit into C
        tya
        pha
        ldy #0
        lda (wz_src),y
        inc wz_src
        bne :+
        inc wz_src+1
:       sec
        ror a
        sta wz_bb
        pla
        tay                     ; (keeps C)
        rts

; wz_tbl = VOCAB + the word at WM_TABS + Y
wm_tab: clc
        lda WM_TABS,y
        adc #<VOCAB
        sta wz_tbl
        lda WM_TABS+1,y
        adc #>VOCAB
        sta wz_tbl+1
        rts

; the sound tables: 6 bit values -> bytes, behind one another at wm_book
wm_init:
        lda #<wm_book
        sta wz_dst
        lda #>wm_book
        sta wz_dst+1
        ldy #6
@tab:   sty wz_first
        jsr wm_tab
        ldy #0
        lda (wz_tbl),y          ; number of code lengths
        tax
        sta wz_t2
        lda #0
        clc
:       iny                     ; the sum of the counts: the entries
        adc (wz_tbl),y
        dex
        bne :-
        sta wz_t0
        sec                     ; the values follow the counts
        lda wz_tbl
        adc wz_t2
        sta wz_src
        lda wz_tbl+1
        adc #0
        sta wz_src+1
        lda #1
        sta wz_bb
@entry: lda #4
        ldy wz_first
        cpy #8
        bne :+
        lda #6
:       sta wz_cnt
@val:   ldx #6
:       WM_BIT
        ror wz_t1
        dex
        bne :-
        lda wz_t1
        lsr a
        lsr a
        tax
        lda wm_expand,x
        ldy #0
        sta (wz_dst),y
        inc wz_dst
        bne :+
        inc wz_dst+1
:       dec wz_cnt
        bne @val
        dec wz_t0
        bne @entry
        ldy wz_first
        iny
        iny
        cpy #12
        bne @tab
        rts

; one Huffman code of table Y / 2: A = its number
wm_huff:
        jsr wm_tab
        ldy #0
        sty wz_code
        sty wz_first
@l:     iny                     ; codes of length Y
        WM_BIT
        lda wz_code
        rol a
        cmp (wz_tbl),y
        bcc @f
        sbc (wz_tbl),y
        sta wz_code
        clc
        lda wz_first
        adc (wz_tbl),y
        sta wz_first
        jmp @l
@f:     adc wz_first            ; (C is clear)
        rts

; the same, A = the symbol (tables 0-2)
wm_sym: jsr wm_huff
        ldy #0
        sec
        adc (wz_tbl),y          ; behind the counts
        tay
        lda (wz_tbl),y
        rts

; the sound A of table X (0 k1-k4, 1 k5-k10, 2 unvoiced) into WM_NOW
wm_sound:
        ldy #0
        sty wz_t1
        asl a
        rol wz_t1
        sta wz_t0
        ldy wz_t1
        sty wz_t2
        asl a
        rol wz_t2               ; t2/A = 4 * the number, t1/t0 = 2 *
        cpx #1
        bne :+
        clc
        adc wz_t0
        tay
        lda wz_t2
        adc wz_t1
        sta wz_t2
        tya
:       clc
        adc wm_blo,x
        sta wz_tbl
        lda wz_t2
        adc wm_bhi,x
        sta wz_tbl+1
        cpx #1
        beq @six
        ldy #3
:       lda (wz_tbl),y
        sta wm_st+WM_NOW+WM_K,y
        dey
        bpl :-
        rts
@six:   ldy #5
:       lda (wz_tbl),y
        sta wm_st+WM_NOW+WM_K+4,y
        dey
        bpl :-
        rts
wm_blo: .byte <wm_book, <(wm_book+WM_N3*4), <(wm_book+WM_N3*4+WM_N4*6)
wm_bhi: .byte >wm_book, >(wm_book+WM_N3*4), >(wm_book+WM_N3*4+WM_N4*6)

; the next key into WM_NOW
wm_key: ldy #0
        jsr wm_sym
        sta wm_ctrl
        and #15
        sta wm_gap
        sta wm_todo
        lda wm_ctrl
        asl a
        rol a
        rol a
        and #3
        sta wm_st+WM_NOW
        ldx #WM_EBASE
        stx wm_st+WM_NOW+WM_E
        ldx WM_PITCH
        stx wm_st+WM_NOW+WM_P
        cmp #WM_Z
        bcs @r
        lda wm_ctrl
        and #$20
        beq @new
        ldx #9                  ; the same sound again
:       lda wm_st+WM_LAST+WM_K,x
        sta wm_st+WM_NOW+WM_K,x
        dex
        bpl :-
        bmi @en
@new:   lda wm_st+WM_NOW
        bne @un
        ldy #6
        jsr wm_huff
        ldx #0
        jsr wm_sound
        ldy #8
        jsr wm_huff
        ldx #1
        jsr wm_sound
        jmp @en
@un:    ldy #10
        jsr wm_huff
        ldx #2
        jsr wm_sound
@en:    ldy #2
        jsr wm_sym
        clc
        adc wm_st+WM_LAST+WM_E
        sta wm_st+WM_NOW+WM_E
        lda wm_st+WM_NOW
        bne @r
        lda WM_PERIOD
        bne @p
        ldy #4
        jsr wm_sym
        clc
        adc wm_st+WM_LAST+WM_P
@p:     sta wm_st+WM_NOW+WM_P
@r:     rts

; states st1 and st2 half and half into state std (signed values)
.macro WM_MID st1, st2, std
        lda wm_st+st1
        sta wm_st+std
        ldx #12
:       lda wm_st+st1,x
        clc
        adc wm_st+st2,x
        bvs :+                  ; then C is the sign of the sum
        cmp #$80
:       ror a
        sta wm_st+std,x
        dex
        bne :--
.endmacro
; A = the next byte into the ring; behind an odd number of unvoiced
; frames (6.5 bytes) everything is moved by 4 bits (keeps X)
wm_put: ldy wm_odd
        bne @half
        ldy wm_tail
        sta wm_ring,y
        inc wm_tail
        rts
@half:  sta wz_t2
        asl a
        asl a
        asl a
        asl a
        ora wm_hold
        ldy wm_tail
        sta wm_ring,y
        inc wm_tail
        lda wz_t2
        lsr a
        lsr a
        lsr a
        lsr a
        sta wm_hold
        rts

wm_silent:                      ; energy 1, pitch $7E, 80 bits 0
        lda #1
        jsr wm_put
        lda #$3F
        jsr wm_put
        ldx #10
wm_zeros:                       ; X zero bytes
:       lda #0
        jsr wm_put
        dex
        bne :-
        rts

; state X as a frame: energy 7 bits, pitch 7, k1-k3 10 (the lowest two
; are 0), k4 (unvoiced: the end) k5 k6 8, k7-k10 7; low bits first
wm_send:
        lda wm_st,x
        cmp #WM_Z
        beq wm_silent
        cmp #WM_V
        beq @v
        jsr @k14                ; unvoiced: 6 bytes and 4 bits
        lda wz_t0
        ldy wm_odd
        bne :+
        sta wm_hold             ; the 4 bits wait for the next frame
        inc wm_odd
        rts
:       asl a
        asl a
        asl a
        asl a
        ora wm_hold
        ldy #0
        sty wm_odd
        jmp wm_put
@v:     jsr @k14
        lda wm_st+WM_K+4,x      ; k5
        jsr @nib
        lda wm_st+WM_K+5,x      ; k6
        jsr @nib
        lda wm_st+WM_K+6,x      ; k7: 7 bits
        lsr a
        jsr @nib
        lda wm_st+WM_K+7,x      ; k8
        and #$FE
        asl a
        asl a
        ora wz_t0
        jsr wm_put
        lda wm_st+WM_K+7,x
        lsr a
        lsr a
        lsr a
        lsr a
        lsr a
        lsr a
        sta wz_t0
        lda wm_st+WM_K+8,x      ; k9
        and #$FE
        asl a
        ora wz_t0
        jsr wm_put
        lda wm_st+WM_K+8,x
        asl a                   ; its highest bit
        lda wm_st+WM_K+9,x      ; k10
        and #$FE
        adc #0
        jmp wm_put

; energy, pitch, k1-k4; the last 4 bits into wz_t0
@k14:   ldy wm_st+WM_E,x
        lda wm_energy,y
        sta wz_t1
        lda #0
        ldy wm_st,x
        bne :+
        lda wm_st+WM_P,x
:       lsr a
        sta wz_t0
        lda wz_t1
        bcc :+
        ora #$80
:       jsr wm_put
        lda wz_t0
        jsr wm_put
        lda wm_st+WM_K,x        ; k1
        jsr wm_put
        lda wm_st+WM_K+1,x      ; k2
        asl a
        asl a
        jsr wm_put
        lda wm_st+WM_K+1,x
        asl a
        rol a
        rol a
        and #3
        sta wz_t0
        lda wm_st+WM_K+2,x      ; k3
        jsr @nib
        lda wm_st+WM_K+3,x      ; k4
; A = 8 bits behind the 4 bits in wz_t0
@nib:   sta wz_t1
        asl a
        asl a
        asl a
        asl a
        ora wz_t0
        jsr wm_put
        lda wz_t1
        lsr a
        lsr a
        lsr a
        lsr a
        sta wz_t0
        rts

wm_start:
        tax
        lda wm_map,x            ; the game's number -> packed.bin's
        asl a                   ; (at most 127 words)
        pha
        ldy #12
        jsr wm_tab
        pla
        tay
        clc
        lda (wz_tbl),y
        adc #<VOCAB
        sta wm_src
        iny
        lda (wz_tbl),y
        adc #>VOCAB
        sta wm_src+1
        lda #1
        sta wm_bb
        lda #0
        sta wm_head
        sta wm_tail
        sta wm_done
        sta wm_todo
        sta wm_odd
        lda #WM_Z
        sta wm_st+WM_LAST
        lda #WM_EBASE
        sta wm_st+WM_LAST+WM_E
        lda WM_PITCH
        sta wm_st+WM_LAST+WM_P
        lda #0
        jsr wm_put
        jmp wm_silent

wm_frame:
        lda wm_todo
        bne @go
        jsr wm_next             ; (only for the first key of a word)
@go:    dec wm_todo
        bne :+
        jmp @key
:
        ldx #WM_LAST
        lda wm_ctrl
        and #$10
        beq :+
        jmp @s                  ; held
:
        lda wm_todo
        cmp #2
        beq @half
        bcs @q1
        lda wm_gap              ; the last one in between
        cmp #2
        beq @half1
        WM_MID WM_HALF, WM_NOW, WM_QUART
        jmp @q
@q1:    WM_MID WM_LAST, WM_NOW, WM_HALF
        WM_MID WM_LAST, WM_HALF, WM_QUART
@q:     ldx #WM_QUART
        bne @s
@half1: WM_MID WM_LAST, WM_NOW, WM_HALF
@half:  ldx #WM_HALF
@s:     jmp wm_send
@key:   lda wm_st+WM_NOW
        cmp #3
        bne :+
        jmp wm_end
:
        ldx #12
:       lda wm_st+WM_NOW,x
        sta wm_st+WM_LAST,x
        dex
        bpl :-
        ldx #WM_LAST
        jsr wm_send
; the next key already now: then the averages have a frame of their own
wm_next:
        lda wm_src
        sta wz_src
        lda wm_src+1
        sta wz_src+1
        lda wm_bb
        sta wz_bb
        jsr wm_key
        lda wz_src
        sta wm_src
        lda wz_src+1
        sta wm_src+1
        lda wz_bb
        sta wm_bb
        rts
wm_end: lda wm_odd              ; to a byte boundary: an inaudible frame
        beq :+
        lda #1
        jsr wm_put
        ldx #5
        jsr wm_zeros
        lda wm_hold
        ldy #0
        sty wm_odd
        jsr wm_put
:       jsr wm_silent
        lda #$80                ; end of speech
        jsr wm_put
        lda #$FF
        jsr wm_put
        lda #$FF
        sta wm_done
        jmp wm_put

.segment "SPBSS"
wm_ring:    .res 256
wm_book:    .res WM_N3*4+WM_N4*6+WM_N5*4
wm_st:      .res 64
wm_src:     .res 2              ; the bit reader between two frames
wm_bb:      .res 1
wm_head:    .res 1              ; ring: next byte to send, next free one
wm_tail:    .res 1
wm_done:    .res 1
wm_ctrl:    .res 1
wm_gap:     .res 1
wm_todo:    .res 1
wm_odd:     .res 1
wm_hold:    .res 1
.segment "CODE"
