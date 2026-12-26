; ----------------------------------------------------------------------
;  fast64.s - the fast loader (part of logo64.s) for the 1541 / 1570 / 1571
;
;  fl_start (C64): asks the drive's ROM who it is, sends it the program
;  below and starts it.  C set: no such drive, or no answer -> the KERNAL
;  loads.  Else fl_recv (tape buffer) takes the file.
;
;  One wire for the data, one for the clock: the C64 pulls or releases CLK,
;  the drive puts the next bit on DATA.  The C64 sets the pace, so the
;  picture (bad lines), PAL / NTSC and other drives on the cable do no harm.
;  DATA low between the blocks: the drive is reading.  A block: how many
;  bytes (0: the end), then the bytes, then a CLK pulse: taken
; ----------------------------------------------------------------------
FL_ZB       = $02               ; the byte coming in
FL_REL      = $F7               ; $DD00 with CLK released, pulled
FL_PULL     = $F8
FL_CNT      = $F9
        .import __DRV_LOAD__, __DRV_RUN__, __DRV_SIZE__

.segment "CODE"
fl_dev: ldx $BA
        cpx #8
        bcs :+
        ldx #8
:       txa
        rts

; fl_cmd: "M-" + A, address src2, to the drive's command channel (left open)
fl_cmd: pha
        jsr fl_dev
        jsr $FFB1               ; LISTEN
        lda #$6F
        jsr $FF93               ; SECOND
        lda #'M'
        jsr $FFA8               ; CIOUT
        lda #'-'
        jsr $FFA8
        pla
        jsr $FFA8
        lda dst
        jsr $FFA8
        lda dst+1
        jmp $FFA8

fl_start:
        lda #0
        sta $90
        lda #<$FFFE             ; the drive's interrupt vector: $FE67 in all
        sta dst                 ; ROMs of the 1541 family
        lda #>$FFFE
        sta dst+1
        lda #'R'
        jsr fl_cmd
        lda #2
        jsr $FFA8
        jsr $FFAE               ; UNLSN
        lda $90
        bmi fl_no
        jsr fl_dev
        jsr $FFB4               ; TALK
        lda #$6F
        jsr $FF96               ; TKSA
        jsr $FFA5               ; ACPTR
        pha
        jsr $FFA5
        pha
        jsr $FFAB               ; UNTLK
        pla
        tax
        pla
        cmp #$67
        bne fl_no
        cpx #$FE
        beq fl_send
fl_no:  sec
        rts

fl_send:
        lda #<__DRV_LOAD__      ; the program, 32 bytes at a time
        sta src
        lda #>__DRV_LOAD__
        sta src+1
        lda #<__DRV_RUN__
        sta dst
        lda #>__DRV_RUN__
        sta dst+1
        ldx #<((__DRV_SIZE__ + 31) / 32)
@part:  stx FL_CNT
        lda #'W'
        jsr fl_cmd
        lda #32
        jsr $FFA8
        ldy #0
:       lda (src),y
        jsr $FFA8
        iny
        cpy #32
        bne :-
        jsr $FFAE
        lda src
        clc
        adc #32
        sta src
        bcc :+
        inc src+1
:       lda dst
        clc
        adc #32
        sta dst
        bcc :+
        inc dst+1
:       ldx FL_CNT
        dex
        bne @part
        lda #<__DRV_RUN__
        sta dst
        lda #>__DRV_RUN__
        sta dst+1
        lda #'E'
        jsr fl_cmd
        jsr $FFAE
        sei
        ldx #0                  ; does it answer (DATA low for good)?
        ldy #0                  ; At most about a second
@wait:  bit $DD00
        bmi @high
        inx                     ; low 256 times: yes
        bne @wait
        lda $DD00
        and #$07
        sta FL_REL
        ora #$10
        sta FL_PULL
        clc
        rts
@high:  ldx #200                ; high: a millisecond
:       dex
        bne :-
        iny
        bne @wait
        inc FL_CNT              ; (0 from the loop above)
        lda FL_CNT
        cmp #4
        bne @wait
        cli
        sec
        rts

; ---------------------------------------------------------------- the C64's part
.segment "LDR"
fl_recv:
        lda #<$07FF             ; (the file starts with its address: 2 bytes)
        sta dst
        lda #>$07FF
        sta dst+1
@block: bit $DD00               ; the drive reads
        bpl @block
        jsr fl_byte
        sta FL_CNT
        tax
        beq @ack
        ldy #0
:       jsr fl_byte
        sta (dst),y
        iny
        cpy FL_CNT
        bne :-
        tya
        clc
        adc dst
        sta dst
        bcc @ack
        inc dst+1
@ack:   lda FL_PULL             ; taken
        sta $DD00
        ldx #10
:       dex
        bne :-
        lda FL_REL
        sta $DD00
        lda FL_CNT
        bne @block
        jmp ldr_go

; fl_byte: 8 bits, the lowest first (X changed)
fl_byte:
        ldx #4
:       lda FL_PULL
        sta $DD00
        jsr fl_rts              ; (the drive needs up to 13 cycles)
        nop
        lda $DD00
        asl a
        ror FL_ZB
        lda FL_REL
        sta $DD00
        jsr fl_rts
        nop
        lda $DD00
        asl a
        ror FL_ZB
        dex
        bne :-
        lda FL_ZB
fl_rts: rts

; ---------------------------------------------------------------- the drive's part
.segment "DRV"
DBUF        = $0300             ; buffer 0: job $00, track $06, sector $07
drv:    lda #2                  ; DATA low: busy
        sta $1800
dr_dir: lda #18                 ; the directory
        sta $06
        lda #1
        sta $07
dr_ds:  jsr dr_read
        ldy #0
dr_ent: sty dr_y
        lda DBUF+2,y            ; a file, closed?
        bpl dr_nxt
        ldx #0
:       lda DBUF+5,y
        cmp dr_name,x
        bne dr_nxt
        iny
        inx
        cpx #dr_nend - dr_name
        bne :-
        ldy dr_y
        lda DBUF+3,y
        sta $06
        lda DBUF+4,y
        sta $07
        bne dr_file
        beq dr_file
dr_nxt: lda dr_y
        clc
        adc #32
        tay
        bcc dr_ent
        lda DBUF+1
        sta $07
        lda DBUF
        sta $06
        bne dr_ds
        beq dr_dir              ; not there: once more

dr_file:
        jsr dr_read
        ldx #254
        lda DBUF
        bne :+
        ldx DBUF+1              ; the last block: its last byte
        dex
:       stx dr_cnt
        txa
        jsr dr_ready
        ldy #2
:       lda DBUF,y
        jsr dr_send
        iny
        dec dr_cnt
        bne :-
        jsr dr_taken
        lda DBUF+1
        sta $07
        lda DBUF
        sta $06
        bne dr_file
        lda #0                  ; the end
        jsr dr_ready
        jsr dr_taken
        lda #4
:       bit $1800
        bne :-
        lda #0
        sta $1800
        rts

; dr_read: the sector into the buffer, until it works
dr_read:
        ldx #5
:       lda #$80
        jsr dr_job
        beq dr_rts
        dex
        bne :-
        lda #$C0                ; the head to track 1 and back
        jsr dr_job
        jmp dr_read
dr_job: sta $00
        cli
:       lda $00
        bmi :-
        cmp #1
dr_rts: rts

; dr_taken: CLK pulled: the block is taken; busy again
dr_taken:
        lda #4
:       bit $1800
        beq :-
        lda #2
        sta $1800
        cli
        rts

; dr_ready: DATA high, then A is sent.  dr_send: a bit with each change of CLK
dr_ready:
        pha
        sei
        lda #4
:       bit $1800
        bne :-
        lda #0
        sta $1800
        pla
dr_send:
        eor #$FF
        sta dr_b
        lda #4
.repeat 4
        ldx #0
        lsr dr_b
        bcc :+
        ldx #2
:       bit $1800               ; CLK pulled
        beq :-
        stx $1800
        ldx #0
        lsr dr_b
        bcc :+
        ldx #2
:       bit $1800               ; CLK released
        bne :-
        stx $1800
.endrepeat
        rts
dr_name:    .byte "VZ GAME", $A0
dr_nend:
dr_y:       .byte 0
dr_cnt:     .byte 0
dr_b:       .byte 0
.segment "CODE"
