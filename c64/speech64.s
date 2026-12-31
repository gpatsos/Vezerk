; ----------------------------------------------------------------------
;  speech64.s - speech driver for the C64 Magic Voice module: T6721A
;  behind a 6525 TPI at $DF80-$DF87 and a FIFO (VICE: 8 nibbles, 32 bits).
;
;  As the module's own ROM does it (251476, $A001 start, $A1CD feed), but
;  without interrupts from the chip (they would be NMIs).  A frame of
;  speech is 24 nibbles for 20 ms; a timer calls sp_poll 5 times a frame.
;
;  VICE (t6721.c, magicvoice.c; measured in 3.11): after a frame the chip
;  waits 18745 cycles (PAL) and shows "room" only after that, when
;  it already needs the next frame.  Feeding only then is too late: a gap in
;  every frame, the voice trembles.  So after each frame the FIFO gets the
;  first 8 nibbles of the next one, although the chip shows no room; the
;  rest follows at the first call after the wait.
;
;  Port A ($DF80)  bits 0-3 data nibble, bit 4 strobe (rising edge)
;                  bit 6 in: EOS' (high = idle), bit 7 in: FIFO has room
;  Port B ($DF81)  bits 0-3 command nibble, bit 4 strobe, bit 5 as the ROM
;  Port C ($DF82)  interrupt latches: bit 2 end of speech, bit 3 data
;  $DF85           interrupt mask: 0, no NMIs
;  $DF86 (which memory the module shows) is left as the module set it.
;
;  Needs: SP_PTR (zero page, 2 bytes); sp_vocab = address of the vocabulary
;  (words\*.prg without the load address).
; ----------------------------------------------------------------------
MV_DATA     = $DF80
MV_CMD      = $DF81
MV_LATCH    = $DF82
MV_DDRA     = $DF83
MV_DDRB     = $DF84
MV_MASK     = $DF85
MV_AIR      = $DF87
SP_SPEED    = 4
SP_LIMIT    = 600               ; calls of sp_poll a word may take at most

; sp_timer: CIA 1 timer A for sp_poll.  In VICE the next frame is possible
; about 19300 (PAL) / 20050 (NTSC) cycles after the last one, and that one has
; been played after 19705 / 20454: the 5th call has to come in between
; (measured with tools\probe_frames.py: 3850 too short, 3880-3910 perfect).
sp_timer:
@w:     lda $D012               ; the last raster line: 311 PAL, 262 NTSC
@l:     cmp $D012
        beq @l
        bmi @w
        ldx #<3910              ; 5 * 3910 = 19550, PAL
        ldy #>3910
        and #$20
        eor #$20
        sta sp_ntsc
        beq :+
        ldx #<4060              ; 5 * 4060 = 20300, NTSC
        ldy #>4060
:       stx $DC04
        sty $DC05
        rts

; sp_init: C = 1: a Magic Voice is there (its registers as its ROM set them)
sp_init:
        lda #0
        sta sp_busy
        sta sp_here
        lda MV_DDRA
        cmp #$1F
        bne @no
        lda MV_DDRB
        cmp #$7F
        bne @no
        lda #0
        sta MV_MASK             ; no interrupts from the chip
        lda MV_MASK
        and #$1F
        bne @no
        inc sp_here
        sec
        rts
@no:    clc
        rts

.ifdef SP_NMI
; ----------------------------------------------------------------------
;  As the module's ROM feeds a real chip (sp_nmi <> 0): the chip takes the bits
;  in its own time and does not wait, so each free place in the FIFO makes an
;  NMI and is filled at once.  sp_nmi_irq = the NMI routine (A, X, Y not saved)
; ----------------------------------------------------------------------
sp_nmi_start:                   ; (the commands are written)
        ldx #33
        jsr sp_fill             ; the first nibble without asking
        lda #1                  ; START
        jsr sp_cmd
        lda #0
        sta MV_LATCH
        lda MV_AIR
        lda sp_cmds+8           ; the port as the ROM leaves it
        and #$0F
        ora #$30
        sta MV_CMD
        lda #1
        sta sp_busy
        lda #$0C                ; NMIs: room in the FIFO, end of speech
        sta MV_MASK
        rts
sp_nmi_irq:
        pha
        txa
        pha
        tya
        pha
        cld
        lda MV_MASK
        beq @out
        lda #0
        sta MV_MASK
        lda MV_AIR
        and #$0C
        cmp #$08
        bne @end                ; the word has ended
        lda sp_busy
        beq @out
        ldx #33
        jsr sp_fill
        lda #$0C
        sta MV_MASK
        bne @out
@end:   jsr sp_stop
@out:   pla
        tay
        pla
        tax
        pla
        rti
; a nibble, then more while there is room (X - 1 at most)
sp_fill:
        jsr sp_nib
        dex
        beq :+
        lda MV_DATA
        bpl :+
        lda #$F7                ; (only now, as the ROM does it)
        sta MV_LATCH
        bne sp_fill
:       rts
sp_nmi:     .byte 1             ; 0: the polling way
.endif

; sp_cmd: A = command nibble (keeps X, Y)
sp_cmd:
        and #$0F
        ora #$20
        sta MV_CMD
        ora #$10
        sta MV_CMD
        rts

; sp_stop: silence now
sp_stop:
        lda #0
.ifdef SP_NMI
        sta MV_MASK             ; no more NMIs
.endif
        sta sp_busy
        lda sp_here
        beq :+
        lda #2                  ; STOP
        jsr sp_cmd
:       rts

; sp_start: A = word: start it now
sp_start:
        ldx sp_here
        bne :+
        rts
:       asl a
        adc #4                  ; (C = 0: less than 126 words)
        tay
        lda sp_vocab
        sta SP_PTR
        lda sp_vocab+1
        sta SP_PTR+1
        lda (SP_PTR),y          ; the table: big endian offsets
        tax
        iny
        lda (SP_PTR),y
        clc
        adc sp_vocab
        sta SP_PTR
        txa
        adc sp_vocab+1
        sta SP_PTR+1
        ldy #0
        sty sp_half
        sty sp_time
        sty sp_time+1
        sty sp_age
        lda (SP_PTR),y          ; header byte: conditions
        sta sp_cmds+8
        lsr a
        lsr a
        and #$FC
        sta sp_cmds+6
        inc SP_PTR
        bne :+
        inc SP_PTR+1
:       ldx #0                  ; idle (EOS' high)?  At most ~2 ms
@w:     bit MV_DATA
        bvs @go
        dex
        bne @w
.ifdef SP_NMI
        inc sp_age              ; a real chip may need longer: at most ~70 ms
        lda sp_age              ; (the ROM waits for ever)
        cmp #32
        bcc @w
.endif
@go:    sty MV_DATA
.ifdef SP_NMI
        sty sp_age
.endif
        ldx #0
@c:     lda sp_cmds,x
        jsr sp_cmd
        inx
        cpx #9
        bne @c
.ifdef SP_NMI
        lda sp_nmi
        beq :+
        jmp sp_nmi_start
:
.endif
        jsr sp_nib              ; the first nibble without asking
        ldx #7                  ; VICE shows no room before START
        lda MV_DATA
        and #$80
        sta sp_real             ; ($80: as the ROM expects it, a real chip?)
        bmi @real
        jsr sp_nibs
        beq @start
@real:  jsr sp_feed             ; fill the FIFO
@start:
        lda #1                  ; START
        jsr sp_cmd
        lda #0
        sta MV_LATCH            ; forget old ends of speech
        lda MV_AIR
        lda #1
        sta sp_busy
        rts

; sp_poll: every 4-5 ms: feeds the chip, sees the end of the word
sp_poll:
        lda sp_busy
        beq @rts
        lda MV_LATCH
        and #$04
        bne @end
        inc sp_time
        bne :+
        inc sp_time+1
:       lda sp_time
        cmp #<SP_LIMIT
        lda sp_time+1
        sbc #>SP_LIMIT
        bcs @late
.ifdef SP_NMI
        lda sp_nmi
        beq :+
        rts                     ; (fed by the NMI)
:
.endif
        jmp sp_feed
@late:  inc sp_errors           ; it never ended
@end:   jmp sp_stop
@rts:   rts

; sp_feed: nibbles while the FIFO has room; VICE: the rest of the frame as
; quickly as possible (the chip waits for it: a gap in the sound if it takes
; long) and then the first 8 nibbles of the next frame
sp_feed:
        bit MV_DATA
        bmi @go
        inc sp_age              ; the 5th call and not ready yet (this one early,
        lda sp_age              ; the last one late)?  Then wait a little
        cmp #5
        bcc sp_rts
        ldx #50
@r:     bit MV_DATA
        bmi @go
        dex
        bne @r
        rts
@go:    lda #0
        sta sp_age
        ldx #6                  ; VICE: the chip has emptied the FIFO for sure
@w:     dex
        bne @w
        ldy #0
        lda sp_half
        bne @high
@low:   lda (SP_PTR),y          ; about 30 cycles a nibble
        and #$0F
        sta MV_DATA
        ora #$10
        sta MV_DATA
        bit MV_DATA
        bpl @half
@high:  lda (SP_PTR),y
        lsr a
        lsr a
        lsr a
        lsr a
        sta MV_DATA
        ora #$10
        sta MV_DATA
        iny
        bit MV_DATA
        bpl @even
        cpy #16                 ; (never more than 32 nibbles)
        bne @low
@even:  ldx #0
        beq @done
@half:  ldx #1
@done:  stx sp_half
        tya
        clc
        adc SP_PTR
        sta SP_PTR
        bcc :+
        inc SP_PTR+1
:       lda sp_real
        bne sp_rts
        ldx #8
sp_nibs:                        ; X nibbles without asking
        jsr sp_nib
        dex
        bne sp_nibs
        rts
sp_rts: rts

; sp_nib: the next nibble (low one first) into the FIFO.  The words end with
; an end code and $FF $FF: behind it the pointer stays inside the $FFs
sp_nib:
        ldy #0
        lda (SP_PTR),y
        ldy sp_half
        bne @high
        inc sp_half
        and #$0F
        bpl @out
@high:  dec sp_half
        inc SP_PTR
        bne :+
        inc SP_PTR+1
:       lsr a
        lsr a
        lsr a
        lsr a
@out:   sta MV_DATA
        ora #$10
        sta MV_DATA
        rts

; STOP, APDN, AAGN, SPLD speed, CNDT1 x, CNDT2 x
sp_cmds:    .byte $02, $0A, $04, $05, SP_SPEED, $06, $00, $07, $00
sp_ntsc:    .byte 0             ; <> 0: NTSC
sp_vocab:   .word 0             ; the vocabulary
sp_here:    .byte 0             ; 1: a Magic Voice is there
sp_busy:    .byte 0             ; 1: a word is being spoken
sp_half:    .byte 0
sp_age:     .byte 0             ; calls since the last frame
sp_real:    .byte 0             ; <> 0: the chip shows room before START (not VICE)
sp_time:    .word 0
sp_errors:  .byte 0
