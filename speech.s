; ----------------------------------------------------------------------
;  speech.s - Magic Voice / V364 speech driver: T6721A behind the
;  MOS 8706 at $FD20-$FD22, fed by interrupt, with a word queue.
;
;  Start of a word as the V364 ROM does it ($80F6): 9 command nibbles
;  (STOP, APDN, AAGN, SPLD speed, CNDT1 / CNDT2 from the word's header
;  byte), the first data byte without asking, START, IRQs on ($FD21 = 3).
;  IRQ: data request ($FD21 bit 7) -> feed while it asks; no request and
;  EOS' ($FD21 bit 6) low -> the word is done.  Tested in YAPE (V364).
;  Data: the robot vocabulary (words/vocab.prg, header $0A, ends with EOS + $FF
;  $FF); behind its end the feeder sends $FF.
;  PACKED = 1 (build.bat packed): the compressed words (words/packed.bin),
;  unpacked by unpack.s into a ring, one frame of speech per TV frame
;  (sp_unpack, from the IRQ).
;
;  Needs: vw_lo / vw_hi (start of each word, N + 1 entries), zero page
;  SP_PTR (2 bytes), sub_word (A = word) / sub_clear for the subtitles,
;  sub_x / sub_timer.  Without the hardware a word fails: the watchdog
;  runs out, or the "chip" says the word is done before it got all of
;  it, or it asks for far more than the word (a plain Plus/4 reads
;  random values at $FD20-$FD22).  After 3 failures in a row (2 if no
;  word was ever spoken to its end, sp_ok) only the subtitles are shown,
;  SP_NOHW frames a word.  The watchdog starts again
;  whenever the chip asks for data.
; ----------------------------------------------------------------------
SPCMD       = $FD20             ; bits 0-3 command nibble, bit 7 strobe
SPSTAT      = $FD21             ; read: 7 data request, 6 EOS', 0-1 IRQ
SPDATA      = $FD22             ; write: data byte (low nibble first)
SP_SPEED    = 4
SP_PAUSE    = $FD               ; queue: a pause, next = TV frames
SP_MARK     = $FE               ; queue: subtitle start, next = column
SP_WATCH    = 30                ; TV frames without a data request at most
SP_NOHW     = 24                ; TV frames per word without hardware
SP_PADMAX   = 96                ; bytes behind a word's end at most
.if PACKED
SP_FIRST    = 30                ; bytes ready when a word starts
SP_LOW      = 16                ; fewer waiting: unpack two frames at once
SP_FULL     = 200
.endif
SP_SLACK    = 8                 ; a word may end this many bytes before its end

sp_init:
        lda #0
        sta sp_busy
        sta sp_qhead
        sta sp_qtail
        sta sp_absent
        sta sp_ok
        sta sp_fails
        sta sp_wait
.if PACKED
        sta sp_pre
        sta sp_due
.endif
        sta SPSTAT
.if PACKED
        jsr wm_init
.endif
; the probe: the chip at rest, its interrupts off, reads the same status
; every time, without a data request (bit 7) or interrupt (bits 0, 1).
; Values that change: nothing there (a plain Plus/4 reads random values):
; no chip at once.  A steady value with those bits: one failure already
        ldx #0
        lda SPSTAT
        sta sp_y
@probe: lda SPSTAT
        cmp sp_y
        bne @none
        nop
        nop
        dex
        bne @probe
        and #$83
        beq @rts
        inc sp_fails
@rts:   rts
@none:  lda #1
        sta sp_absent
        rts

; sp_cmd: A = command nibble (keeps X, Y)
sp_cmd:
        and #$0F
        sta SPCMD
        ora #$80
        sta SPCMD
        rts

; sp_push: A = word number or SP_MARK / column into the queue (keeps X, Y)
sp_push:
        sty sp_y
        ldy sp_qtail
        sta sp_queue,y
        iny
        tya
        and #63
        cmp sp_qhead
        beq :+                  ; full: dropped
        sta sp_qtail
:       ldy sp_y
        rts

; sp_flush: forget the queue (the word being spoken finishes)
sp_flush:
        lda sp_qtail
        sta sp_qhead
        lda #0
        sta sp_wait
        rts

; sp_stop: silence now: the word being spoken stops, the queue is forgotten
sp_stop:
        php
        sei
        lda #0
        sta SPSTAT              ; no more interrupts from the chip
        sta sp_busy
        lda sp_absent
        bne :+
        lda #2                  ; STOP
        jsr sp_cmd
:       plp
        jmp sp_flush

; sp_active: A <> 0 while a word plays or words wait
sp_active:
        lda sp_busy
        bne :+
        lda sp_qhead
        eor sp_qtail
:       rts

; sp_update: main loop, once per frame: starts the next queued word
sp_update:
        lda sp_busy
        bne @rts
        lda sp_wait             ; a pause between two words
        beq @next
        dec sp_wait
        rts
@next:  ldx sp_qhead
        cpx sp_qtail
        beq @idle
        lda sp_queue,x
        tay
        inx
        txa
        and #63
        sta sp_qhead
        cpy #SP_PAUSE
        bcs @code               ; SP_PAUSE / SP_MARK: a value follows
        tya
        pha
        jsr sub_word
        pla
        jmp sp_start
@code:  tax                     ; the value
        lda sp_queue,x
        pha
        inx
        txa
        and #63
        sta sp_qhead
        pla
        cpy #SP_MARK
        bne @pause
        sta sub_x               ; the column of the subtitle
        jsr sub_clear
        jmp @next
@pause: sta sp_wait
        rts
@idle:  lda sub_timer
        beq @rts
        dec sub_timer
        bne @rts
        jmp sub_clear
@rts:   rts

; sp_start: A = word, start it now
sp_start:
        tax
        lda sp_absent
        beq @hw
        lda #SP_NOHW
        sta sp_watch
        lda #1
        sta sp_busy
        rts
.if PACKED
@hw:    php
        sei
        txa
        sta sp_word
        jsr wm_start
        lda #0
        sta sp_pads
        lda #SP_WATCH
        sta sp_watch
        lda #1
        sta sp_pre              ; sp_unpack starts the chip in 1-2 frames
        sta sp_busy
        plp
        rts

; sp_unpack: from the IRQ handler, does its work once per TV frame:
; unpacks one frame of speech (two if few are waiting), then starts the
; chip when the first ones are ready
sp_unpack:
        lda sp_due
        beq @rts
        lda #0
        sta sp_due
        lda sp_busy
        beq @rts
        lda sp_absent
        bne @rts
        lda wm_done
        bne @st
        jsr sp_fill
        cmp #SP_FULL
        bcs @st
        jsr wm_frame
        lda sp_pre
        bne @st
        jsr sp_fill
        cmp #SP_LOW
        bcs @rts
        lda wm_done
        bne @rts
        jmp wm_frame
@st:    lda sp_pre
        beq @rts
        lda wm_done
        bne sp_go
        jsr sp_fill
        cmp #SP_FIRST
        bcs sp_go
@rts:   rts

; sp_fill: A = bytes in the ring
sp_fill:
        lda wm_tail
        sec
        sbc wm_head
        rts

; sp_go: start the chip (interrupts are off)
sp_go:  lda #0
        sta sp_pre
.else
@hw:    lda vw_lo,x
        sta SP_PTR
        lda vw_hi,x
        sta SP_PTR+1
        lda vw_lo+1,x
        sta sp_endlo
        sec                     ; spoken to its end: the chip stops at the
        sbc #SP_SLACK           ; end code, the last bytes ($FF $FF) it
        sta sp_oklo             ; never asks for
        lda vw_hi+1,x
        sta sp_endhi
        sbc #0
        sta sp_okhi
        ldy #0
        sty sp_pads
        lda (SP_PTR),y          ; header byte: conditions
        sta sp_cmds+8
        lsr a
        lsr a
        and #$FC
        sta sp_cmds+6
        inc SP_PTR
        bne :+
        inc SP_PTR+1
:
.endif
        php
        sei
        lda #SP_WATCH
        sta sp_watch
        lda #1
        sta sp_busy
        ldx #0                  ; idle (EOS' high)?  At most ~2 ms
@w:     bit SPSTAT
        bvs @go
        dex
        bne @w
@go:    ldx #0
@c:     lda sp_cmds,x
        jsr sp_cmd
        inx
        cpx #9
        bne @c
        jsr sp_feed
        lda #1                  ; START
        jsr sp_cmd
        lda #3                  ; IRQs: data request, end of speech
        sta SPSTAT
        plp
        rts

; sp_feed: the next byte, then more while the chip asks (at most 16);
; far behind the word's end: no chip there, the word fails
sp_feed:
        lda sp_pads
        cmp #SP_PADMAX
        bcc :+
        jmp sp_fail
:       lda #SP_WATCH           ; it asks: it still speaks
        sta sp_watch
        ldy #0
        ldx #16
        bne @one
@f:     bit SPSTAT
        bpl @rts                ; no data request
.if PACKED
@one:   ldy wm_head
        cpy wm_tail
        beq @empty
        lda wm_ring,y
        sta SPDATA
        inc wm_head
        jmp @n
@empty: lda wm_done
        bne @pad
        txa
        pha
        jsr wm_frame            ; (late: the ring ran empty)
        pla
        tax
        jmp @one
.else
@one:   lda SP_PTR+1
        cmp sp_endhi
        bcc @real
        bne @pad
        lda SP_PTR
        cmp sp_endlo
        bcs @pad
@real:  lda (SP_PTR),y
        sta SPDATA
        inc SP_PTR
        bne @n
        inc SP_PTR+1
        bne @n
.endif
@pad:   lda #$FF
        sta SPDATA
        lda sp_pads             ; (counted up to SP_PADMAX)
        cmp #SP_PADMAX
        bcs @n
        inc sp_pads
@n:     dex
        bne @f
@rts:   rts

; sp_irq: from the IRQ handler (A, X, Y changed)
sp_irq:
        lda sp_busy
        beq @rts
        lda sp_absent
        bne @rts
.if PACKED
        lda sp_pre
        bne @rts                ; not started yet
.endif
        lda SPSTAT
        and #3
        beq @rts                ; not the speech chip
        bit SPSTAT
        bpl @nodr
        jmp sp_feed             ; data request: feed (as the ROM)
@nodr:  bvs @rts
.if PACKED
        lda wm_done             ; EOS' low: the word is done - after (about)
        beq sp_fail             ; all its bytes, else it is no chip
        jsr sp_fill
        cmp #SP_SLACK+1
        bcs sp_fail
.else
        lda SP_PTR+1            ; EOS' low: the word is done - after (about)
        cmp sp_okhi             ; all its bytes, else it is no chip
        bcc sp_fail
        bne @done
        lda SP_PTR
        cmp sp_oklo
        bcc sp_fail
.endif
@done:  lda #1
        sta sp_ok               ; a real chip: a word was spoken to its end
        lda #0
        sta SPSTAT
        sta sp_busy
        sta sp_fails
@rts:   rts

; sp_tick: from the IRQ handler once per TV frame: watchdog
sp_tick:
.if PACKED
        lda #1
        sta sp_due              ; a new TV frame: sp_unpack
.endif
        lda sp_busy
        beq @rts
        dec sp_watch
        beq sp_fail
@rts:   rts

; sp_fail: the word failed (no answer, or no real chip): it ends; after 3
; failures in a row (2 before any word was spoken to its end): no speech
; hardware, subtitles only (A, X changed)
sp_fail:
        lda #0
        sta sp_busy
        ldx sp_absent
        bne @rts
        sta SPSTAT
        inc sp_fails
        lda sp_fails
        ldx sp_ok               ; never a word to its end: 2 are enough
        bne :+
        cmp #2
        bcs @none
:       cmp #3
        bcc @rts
@none:  lda #1
        sta sp_absent
@rts:   rts

.if PACKED                      ; (the conditions of all packed words: $0A)
sp_cmds:    .byte $02, $0A, $04, $05, SP_SPEED, $06, $00, $07, $0A
.else
sp_cmds:    .byte $02, $0A, $04, $05, SP_SPEED, $06, $00, $07, $00
.endif

.segment "BSS"
sp_busy:    .res 1
sp_absent:  .res 1              ; 1: no speech hardware (3 failures)
sp_ok:      .res 1              ; 1: a word was spoken to its end (a chip)
sp_fails:   .res 1
sp_watch:   .res 1
sp_qhead:   .res 1
sp_qtail:   .res 1
sp_y:       .res 1
.if PACKED
sp_word:    .res 1              ; the word now spoken
sp_pre:     .res 1              ; 1: its first frames are being unpacked
sp_due:     .res 1              ; 1: a new TV frame
.else
sp_endlo:   .res 1
sp_endhi:   .res 1
sp_oklo:    .res 1              ; the word counts as spoken from here on
sp_okhi:    .res 1
.endif
sp_wait:    .res 1              ; TV frames still to wait (SP_PAUSE)
sp_pads:    .res 1              ; bytes sent behind the word's end
sp_queue:   .res 64
.segment "CODE"
