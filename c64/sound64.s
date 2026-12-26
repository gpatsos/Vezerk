; ----------------------------------------------------------------------
;  sound64.s - the sound effects on the SID: voice 1 tones, voice 2 noise,
;  voice 3 the robots' shots and second tones.  An effect has a program
;  for one or more voices:
;    attack/decay, sustain/release, pulse width (high byte), then steps:
;    frames, waveform + gate, frequency, its change a frame; frames 0: end
;    (gate off: the release)
; ----------------------------------------------------------------------
SF_PTR      = $1C               ; (2) the interrupt's own pointer

; sid_init: silence, full volume; sid_quiet: the effects stop
sid_init:
        ldx #$18
        lda #0
:       sta $D400,x
        dex
        bpl :-
        lda #15
        sta $D418
sid_quiet:
        lda #0
        sta sv_on
        sta sv_on+1
        sta sv_on+2
        sta $D404
        sta $D40B
        sta $D412
        rts

; sfx_play: A = effect (keeps X)
sfx_play:
        tay
        .repeat 3, V
        lda .ident(.sprintf("fx_h%d", V + 1)),y
        beq :+
        pha
        lda #0                  ; (the interrupt keeps off meanwhile)
        sta sv_on+V
        lda .ident(.sprintf("fx_l%d", V + 1)),y
        sta sv_lo+V
        pla
        sta sv_hi+V
        lda #1
        sta sv_on+V
:
        .endrepeat
        rts

; sfx_run: once per TV frame, from the interrupt
sfx_run:
        lda mus_on              ; (the title: the music has the SID)
        jne sr_rts
        lda sfx_vol             ; quieter while the robots talk
        sta $D418
        ldx #2
sr_v:   lda sv_on,x
        jeq sr_nx
        ldy sv_reg,x
        cmp #1
        bne @go
        inc sv_on,x             ; new: a frame of silence, so that the
        lda #0                  ; envelope starts from the beginning
        sta sv_cnt,x
        sta $D404,y
        sta $D405,y
        sta $D406,y
        jmp sr_nx
@go:    lda sv_cnt,x
        bne @run
        lda sv_lo,x
        sta SF_PTR
        lda sv_hi,x
        sta SF_PTR+1
        lda sv_on,x
        cmp #2
        bne @step
        inc sv_on,x             ; the envelope and the pulse width
        ldy #0
        lda (SF_PTR),y
        pha
        iny
        lda (SF_PTR),y
        pha
        iny
        lda (SF_PTR),y
        ldy sv_reg,x
        sta $D403,y
        pla
        sta $D406,y
        pla
        sta $D405,y
        lda #3
        jsr sr_adv
@step:  ldy #0
        lda (SF_PTR),y
        bne :+
        sta sv_on,x             ; the end: gate off
        ldy sv_reg,x
        lda sv_w,x
        and #$FE
        sta $D404,y
        jmp sr_nx
:       sta sv_cnt,x
        iny
        lda (SF_PTR),y
        sta sv_w,x
        iny
        lda (SF_PTR),y
        sta sv_fl,x
        iny
        lda (SF_PTR),y
        sta sv_fh,x
        iny
        lda (SF_PTR),y
        sta sv_dl,x
        iny
        lda (SF_PTR),y
        sta sv_dh,x
        lda #6
        jsr sr_adv
@run:   dec sv_cnt,x
        ldy sv_reg,x
        lda sv_fl,x
        sta $D400,y
        clc
        adc sv_dl,x
        sta sv_fl,x
        lda sv_fh,x
        sta $D401,y
        adc sv_dh,x
        sta sv_fh,x
        lda sv_w,x
        sta $D404,y
sr_nx:  dex
        jpl sr_v
sr_rts: rts

; sr_adv: the program of voice X goes on A bytes
sr_adv: clc
        adc SF_PTR
        sta SF_PTR
        sta sv_lo,x
        bcc :+
        inc SF_PTR+1
:       lda SF_PTR+1
        sta sv_hi,x
        rts
sv_reg: .byte 0, 7, 14

.segment "DATA"
;            shot   rshot  boom   dead   exit   bonus  spark  life   laser  alarm  item   tick   blast  steps         mgun
.define FX1  fx_sh, 0,     0,     fx_d1, fx_ex, fx_b1, fx_s1, fx_k1, fx_z1, fx_a1, fx_i1, fx_ti, fx_x1, 0,     0,     fx_mg
.define FX2  0,     0,     fx_bo, fx_d2, 0,     0,     fx_s2, 0,     fx_z2, 0,     0,     0,     fx_x2, fx_f1, fx_f2, 0
.define FX3  0,     fx_rs, 0,     fx_d3, 0,     fx_b3, 0,     fx_k3, 0,     fx_a3, fx_i3, 0,     fx_x3, 0,     0,     0
fx_l1:  .lobytes FX1
fx_h1:  .hibytes FX1
fx_l2:  .lobytes FX2
fx_h2:  .hibytes FX2
fx_l3:  .lobytes FX3
fx_h3:  .hibytes FX3

.macro ENV ad, sr, pw
        .byte ad, sr, pw
.endmacro
.macro STEP frames, wave, freq, slide
        .byte frames, wave
        .word (freq) & $FFFF, (slide) & $FFFF
.endmacro
.macro TONE frames, hz          ; a pulse tone in Hz
        STEP frames, $41, (hz) * 17, 0
.endmacro
PULSE = $41
SAW   = $21
TRI   = $11
NOISE = $81

fx_sh:  ENV $09, $00, 4         ; your shot: a crack, then down fast
        STEP 1, NOISE, $A000, 0
        STEP 6, PULSE, $7800, -$0C00
        STEP 6, PULSE, $3000, -$0500
        .byte 0
fx_mg:  ENV $05, $00, 4         ; the machine gun: a short, dry knock
        STEP 1, NOISE, $7000, 0
        STEP 2, PULSE, $2000, -$0800
        .byte 0
fx_rs:  ENV $09, $00, 2         ; a robot's shot: deeper, hollow
        STEP 1, NOISE, $5000, 0
        STEP 14, SAW, $3400, -$0320
        .byte 0
fx_bo:  ENV $0A, $00, 8         ; a robot bursts: a knock, noise dying away
        STEP 1, NOISE, $9000, 0
        STEP 2, PULSE, $0900, -$0200
        STEP 10, NOISE, $3000, -$0300
        STEP 24, NOISE, $1200, -$0060
        .byte 0
fx_d1:  ENV $0C, $00, 8         ; you die: a tumbling fall ...
        .repeat 9, I
        STEP 3, SAW, $4000 - I * $0600, $0300
        STEP 3, SAW, $4600 - I * $0600, -$0400
        .endrepeat
        .byte 0
fx_d2:  ENV $0C, $00, 8         ; ... in crackling noise ...
        STEP 3, NOISE, $C000, 0
        STEP 60, NOISE, $5000, -$0120
        .byte 0
fx_d3:  ENV $0C, $00, 2         ; ... and a deep hum
        STEP 54, PULSE, $0A00, -$0028
        .byte 0
fx_ex:  ENV $08, $42, 6         ; out of the room: up
        STEP 14, PULSE, $0800, $0180
        .byte 0
fx_b1:  ENV $07, $86, 4         ; bonus: a chord, going up
        TONE 4, 523
        TONE 4, 659
        TONE 4, 784
        TONE 4, 1047
        TONE 4, 1319
        TONE 10, 1568
        .byte 0
fx_b3:  ENV $07, $56, 2         ; (its echo)
        TONE 6, 262
        TONE 4, 523
        TONE 4, 659
        TONE 4, 784
        TONE 4, 1047
        TONE 10, 1319
        .byte 0
fx_s1:  ENV $20, $F8, 1         ; the spark comes: electric buzzing
        .repeat 10, I
        STEP 2, PULSE, $0500 + I * $40, 0
        STEP 1, PULSE, $1C00 + I * $0180, 0
        STEP 1, PULSE, $0700 + I * $40, 0
        .endrepeat
        .byte 0
fx_s2:  ENV $20, $A8, 8
        .repeat 10, I
        STEP 1, NOISE, $E000, 0
        STEP 3, NOISE, $2000 + I * $0800, $0400
        .endrepeat
        .byte 0
fx_k1:  ENV $07, $A8, 6         ; a life: a small fanfare
        TONE 5, 784
        TONE 5, 784
        TONE 5, 1047
        TONE 14, 1568
        .byte 0
fx_k3:  ENV $07, $88, 3
        TONE 5, 523
        TONE 5, 523
        TONE 5, 659
        TONE 14, 1047
        .byte 0
fx_z1:  ENV $0A, $00, 1         ; the laser: a sharp beam
        STEP 6, SAW, $F000, -$0C00
        STEP 10, PULSE, $A000, -$0E00
        .byte 0
fx_z2:  ENV $09, $00, 8
        STEP 12, NOISE, $FF00, -$1200
        .byte 0
fx_a1:  ENV $10, $F7, 5         ; the alarm: a siren
        .repeat 3
        STEP 10, PULSE, $1C00, $0180
        STEP 10, PULSE, $2B00, -$0180
        .endrepeat
        .byte 0
fx_a3:  ENV $10, $B7, 2         ; (a second one, a little off)
        .repeat 3
        STEP 10, SAW, $1C40, $0182
        STEP 10, SAW, $2B54, -$0182
        .endrepeat
        .byte 0
fx_i1:  ENV $09, $00, 4         ; an item: two bells
        TONE 4, 1319
        TONE 16, 1760
        .byte 0
fx_i3:  ENV $0A, $00, 8
        STEP 4, TRI, 2637 * 17, 0
        STEP 16, TRI, 3520 * 17, 0
        .byte 0
fx_ti:  ENV $04, $00, 3         ; a tick
        STEP 2, PULSE, $4000, -$1800
        .byte 0
fx_f1:  ENV $00, $00, 8         ; your steps: little taps of noise, 10 ms
        STEP 2, NOISE, $2800, -$0800
        .byte 0
fx_f2:  ENV $00, $00, 8
        STEP 2, NOISE, $2000, -$0600
        .byte 0
fx_x1:  ENV $0B, $00, 8         ; the base blows up: a deep fall ...
        STEP 40, TRI, $1000, -$0050
        .byte 0
fx_x2:  ENV $0C, $00, 8         ; ... under rolling noise
        STEP 2, NOISE, $FF00, 0
        STEP 16, NOISE, $4000, -$0300
        STEP 40, NOISE, $1000, -$0020
        .byte 0
fx_x3:  ENV $0B, $00, 1
        STEP 30, SAW, $0C00, -$0050
        .byte 0

.segment "BSS"
sfx_vol:    .res 1
sfx_due:    .res 1              ; 1: sfx_run has to come this frame
sv_on:      .res 3              ; 0 off, 1 new, 2 its envelope next, 3 runs
sv_lo:      .res 3              ; its program
sv_hi:      .res 3
sv_cnt:     .res 3              ; frames left of the step
sv_w:       .res 3
sv_fl:      .res 3
sv_fh:      .res 3
sv_dl:      .res 3
sv_dh:      .res 3
.segment "CODE"
