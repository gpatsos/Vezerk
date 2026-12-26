; ----------------------------------------------------------------------
;  queue.s - the words waiting to be spoken (from the Plus/4 version's
;  speech.s), on top of the driver speech64.s.  Without a Magic Voice only
;  the subtitles are shown, SP_NOHW frames a word.
; ----------------------------------------------------------------------
SP_MARK     = $FE               ; queue: subtitle start, next = column
SP_NOHW     = 24

; sp_push: A = word number or SP_MARK / column into the queue (keeps X, Y)
sp_push:
        sty q_y
        ldy sp_qtail
        sta sp_queue,y
        iny
        tya
        and #63
        cmp sp_qhead
        beq :+                  ; full: dropped
        sta sp_qtail
:       ldy q_y
        rts

; sp_flush: forget the queue (the word being spoken finishes)
sp_flush:
        lda sp_qtail
        sta sp_qhead
        lda #0
        sta sp_wait
        rts

; sp_quiet: silence now, the queue is forgotten
sp_quiet:
        php
        sei
        jsr sp_stop
        plp
        jmp sp_flush

; sp_active: A <> 0 while a word plays or words wait
sp_active:
        lda sp_busy
        ora sp_wait
        bne :+
        lda sp_qhead
        eor sp_qtail
:       rts

; sp_update: main loop, once per frame: starts the next queued word
sp_update:
        lda sp_busy
        bne @rts
        lda sp_wait             ; (no module: the time of a word)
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
        cpy #SP_MARK
        beq @mark
        tya
        pha
        jsr sub_word
        pla
        tax
        lda sp_here
        beq :+
        lda w_map,x
        jmp sp_start
:       lda #SP_NOHW
        sta sp_wait
        rts
@mark:  tax
        lda sp_queue,x
        sta sub_x               ; the column of the subtitle
        inx
        txa
        and #63
        sta sp_qhead
        jsr sub_clear
        jmp @next
@idle:  lda sub_timer
        beq @rts
        dec sub_timer
        bne @rts
        jmp sub_clear
@rts:   rts

.segment "BSS"
q_y:        .res 1
sp_qhead:   .res 1
sp_qtail:   .res 1
sp_wait:    .res 1
sp_queue:   .res 64
.segment "CODE"
