; ----------------------------------------------------------------------
;  music64.s - the title music, "Mandalena" (Mantalio), a Greek traditional
;  zeibekiko, in two versions: mu_tune 0 synth, 1 traditional.  The SID
;  player of the Plus/4 version (sid.s), its tunes too (made by
;  ..\gen_vezerk.py, copied by gen_game.py: build/music.inc).
;  Called by the title loop, not by the interrupt: the speech chip must not wait.
;
;  A voice's stream (bytes):
;    n d        $00-$5F: note n (A1 = 0, in semitones), d frames
;    $60 d      rest (gate off: the release), d frames
;    $61 d      hold: on as it is, d frames
;    $62 i      instrument i
;    $63 a b c d  a chord (4 notes)      $64 d  the chord as an arpeggio
;    $65 v r    volume to v (0..8), a step every r frames (0: at once)
;    $66 c r    filter cutoff to c, a step every r frames (0: at once)
;    $67 x      filter resonance and voices ($D417)
;    $68 m      filter mode ($10 low pass, $20 band pass, $40 high pass)
;    $69 n      the robot may speak: teaser n
;    $6A g      glide: 0 off, 1 fast .. 4 slow
;    $FF        end (voice 1: the other version follows)
;  An instrument (i_*, by index): waveform, a waveform for the first
;  frame (the pick: noise for a plucked string), attack/decay,
;  sustain/release, pulse width, its sweep and top, vibrato delay and
;  size (frequency >> i_vsh), flags (2: legato: a new note while one
;  sounds only glides), tremolo (re-picked every i_trem + 2 frames),
;  arpeggio speed.  A new note: one frame gate off, then the pick frame
;  (a fresh attack every time).
; ----------------------------------------------------------------------
SID_REG     = $D400
MU_PTR      = $1A               ; (2)

.segment "DATA"
; mus_stop: silence, the SID as the effects need it
mus_stop:
        lda #0
        sta mus_on
        jmp sid_init

; mus_start: the version mu_tune from its beginning
mus_start:
        lda #1
        sta mus_on
        jsr sid_init
        lda mu_tune             ; tune * 3 + voice
        asl a
        adc mu_tune
        sta mu_tmp
        ldx #2
@c:     txa
        clc
        adc mu_tmp
        tay
        lda sid_tlo,y
        sta s_plo,x
        lda sid_thi,y
        sta s_phi,x
        lda #0
        sta s_wait,x
        sta s_on,x
        sta s_end,x
        sta s_arp,x
        sta s_glide,x
        sta s_rt,x
        sta s_pk,x
        jsr s_setins            ; instrument 0 for a start
        dex
        bpl @c
        lda #0
        sta mu_tease
        sta mu_lfo
        sta f_cut
        sta f_tgt
        sta f_res
        sta f_mode
        sta sa_i
        sta sa_cnt
        lda #1
        sta mu_vrate
        sta mu_vcnt
        sta f_rate
        sta f_cnt
        lda #6
        sta mu_vcur
        sta mu_vtgt
        rts

; mus_play: once per TV frame
mus_play:
        lda sp_ntsc             ; NTSC: 60 frames a second: 5 of 6
        beq :+
        inc mu_skp
        lda mu_skp
        cmp #6
        bcc :+
        lda #0
        sta mu_skp
        rts
:       ldx #2
@ev:    jsr s_chan
        dex
        bpl @ev
        lda s_end               ; voice 1 at its end: the other version
        beq :+
        lda mu_tune
        eor #1
        sta mu_tune
        jsr mus_start
        jmp mus_play
:       ldx #2
@v:     jsr s_voice
        dex
        bpl @v
        inc mu_lfo
        jsr mu_env
        jmp s_filter

; s_chan: X = voice: the next event when the last one is over
s_chan:
        lda s_end,x
        bne @rts
        lda s_wait,x
        bne @dec
        jsr s_event
        lda s_end,x
        bne @rts
@dec:   dec s_wait,x
@rts:   rts

; s_event: X = voice: commands up to the next event that takes time
s_event:
        lda s_plo,x
        sta MU_PTR
        lda s_phi,x
        sta MU_PTR+1
s_ev:   ldy #0
        lda (MU_PTR),y
        cmp #$60
        bcc @note
        cmp #$FF
        beq @end
        sec
        sbc #$60
        asl a
        tay
        lda s_cmds+1,y
        pha
        lda s_cmds,y
        pha
        rts
@end:   lda #1
        sta s_end,x
        lda #0
        sta s_on,x
        rts
@note:  jsr s_newnote
        lda #2
        ; (on into s_timed)

; s_timed: A = length of the event in bytes; its last byte = frames
s_timed:
        pha
        tay
        dey
        lda (MU_PTR),y
        sta s_wait,x
        pla
        clc
        adc MU_PTR
        sta s_plo,x
        lda MU_PTR+1
        adc #0
        sta s_phi,x
        rts

; s_skip: A = bytes of a setting, then the next command
s_skip:
        clc
        adc MU_PTR
        sta MU_PTR
        bcc :+
        inc MU_PTR+1
:       jmp s_ev

s_cmds:
        .word sc_rest - 1, sc_hold - 1, sc_ins - 1, sc_chord - 1, sc_strum - 1
        .word sc_vol - 1, sc_cut - 1, sc_res - 1, sc_mode - 1, sc_tease - 1
        .word sc_glide - 1

sc_rest:
        lda #0
        sta s_on,x
        sta s_arp,x
        lda #2
        jmp s_timed
sc_hold:
        lda #2
        jmp s_timed
sc_ins:
        ldy #1
        lda (MU_PTR),y
        jsr s_setins
        lda #2
        jmp s_skip
sc_chord:
        ldy #4
:       lda (MU_PTR),y
        sta sa_n - 1,y
        dey
        bne :-
        lda #5
        jmp s_skip
sc_strum:
        lda #1
        sta s_arp,x
        sta s_on,x
        lda #0
        sta sa_i
        sta sa_cnt
        jsr s_trig
        lda #2
        jmp s_timed
sc_vol:
        ldy #1
        lda (MU_PTR),y
        sta mu_vtgt
        iny
        lda (MU_PTR),y
        sta mu_vrate
        sta mu_vcnt
        bne :+
        lda mu_vtgt             ; rate 0: at once
        sta mu_vcur
:       lda #3
        jmp s_skip
sc_cut:
        ldy #1
        lda (MU_PTR),y
        sta f_tgt
        iny
        lda (MU_PTR),y
        sta f_rate
        sta f_cnt
        bne :+
        lda f_tgt
        sta f_cut
:       lda #3
        jmp s_skip
sc_res:
        ldy #1
        lda (MU_PTR),y
        sta f_res
        lda #2
        jmp s_skip
sc_mode:
        ldy #1
        lda (MU_PTR),y
        sta f_mode
        lda #2
        jmp s_skip
sc_tease:
        ldy #1
        lda (MU_PTR),y
        sta mu_tease
        lda #2
        jmp s_skip
sc_glide:
        ldy #1
        lda (MU_PTR),y
        sta s_glide,x
        lda #2
        jmp s_skip

; s_trig: X = voice: a fresh attack (a frame gate off, then the pick)
s_trig:
        lda #1
        sta s_rt,x
        lda #0
        sta s_vcnt,x
        rts

; s_setins: A = instrument for voice X: pulse width, envelope
s_setins:
        sta s_ins,x
        tay
        lda i_pw,y
        sta s_pwhi,x
        lda #0
        sta s_pwlo,x
        lda i_pwm,y
        sta s_pwd,x
        lda i_ad,y
        pha
        lda i_sr,y
        ldy s_reg,x
        sta SID_REG + 6,y
        pla
        sta SID_REG + 5,y
        rts

; s_newnote: A = note, voice X: its frequency, vibrato size, glide from
; the last one (or not), a fresh attack unless legato
s_newnote:
        tay
        lda sf_lo,y
        sta s_tlo,x
        lda sf_hi,y
        sta s_thi,x
        lda #0
        sta s_arp,x
        sta s_vcnt,x
        ldy s_ins,x             ; vibrato: frequency >> i_vsh, halved
        lda i_vsh,y
        beq @nov
        sta mu_tmp
        lda s_tlo,x
        sta mu_d
        lda s_thi,x
        sta mu_d+1
@sh:    lsr mu_d+1
        ror mu_d
        dec mu_tmp
        bne @sh
        lda mu_d+1
        beq :+
        lda #$FF
        sta mu_d
:       lda mu_d
        lsr a
@nov:   sta s_vamt,x
        lda s_glide,x           ; glide only from a note still sounding
        beq @jump
        lda s_on,x
        bne @leg
@jump:  lda s_tlo,x
        sta s_flo,x
        lda s_thi,x
        sta s_fhi,x
@leg:   ldy s_ins,x
        lda i_flag,y
        and #2
        beq @trig
        lda s_on,x
        bne @on
@trig:  jsr s_trig
@on:    lda #1
        sta s_on,x
        rts

; s_voice: X = voice: frequency, pulse width, control to the SID
s_voice:
        lda s_arp,x
        beq @gl
        ldy sa_i                ; the arpeggio: the chord's notes in turn
        lda sa_n,y
        tay
        lda sf_lo,y
        sta mu_d
        lda sf_hi,y
        sta mu_d+1
        ldy s_ins,x
        inc sa_cnt
        lda sa_cnt
        cmp i_arp,y
        bcc @out
        lda #0
        sta sa_cnt
        lda sa_i
        clc
        adc #1
        and #3
        sta sa_i
        jmp @out
@gl:    jsr s_glidef
        lda s_flo,x
        sta mu_d
        lda s_fhi,x
        sta mu_d+1
        lda s_vamt,x            ; vibrato, after its delay
        beq @out
        ldy s_ins,x
        lda s_vcnt,x
        cmp i_vib,y
        bcs @vib
        inc s_vcnt,x
        bcc @out
@vib:   lda mu_lfo
        and #7
        tay
        lda lfo_tab,y           ; -2..2 times the half size
        beq @out
        bmi @dn
        tay
@up:    lda mu_d
        clc
        adc s_vamt,x
        sta mu_d
        bcc :+
        inc mu_d+1
:       dey
        bne @up
        beq @out
@dn:    eor #$FF
        clc
        adc #1
        tay
@down:  lda mu_d
        sec
        sbc s_vamt,x
        sta mu_d
        bcs :+
        dec mu_d+1
:       dey
        bne @down
@out:   ldy s_reg,x
        lda mu_d
        sta SID_REG,y
        lda mu_d+1
        sta SID_REG + 1,y
        lda s_pwd,x             ; pulse width sweep, between $200 and the top
        beq @pwo
        clc
        adc s_pwlo,x
        sta s_pwlo,x
        lda s_pwd,x
        and #$80
        beq :+
        lda #$FF
:       adc s_pwhi,x
        sta s_pwhi,x
        ldy s_ins,x
        lda s_pwd,x
        bmi @pdn
        lda s_pwhi,x
        cmp i_pwh,y
        bcc @pwo
        bcs @flip
@pdn:   lda s_pwhi,x
        cmp #2
        bcs @pwo
@flip:  lda s_pwd,x
        eor #$FF
        clc
        adc #1
        sta s_pwd,x
@pwo:   ldy s_reg,x
        lda s_pwlo,x
        sta SID_REG + 2,y
        lda s_pwhi,x
        sta SID_REG + 3,y
        ldy s_ins,x             ; control: gate, pick, tremolo
        lda s_on,x
        beq @rel
        lda s_rt,x
        beq @pk
        lda #0                  ; a frame gate off: a fresh attack
        sta s_rt,x
        lda #1
        sta s_pk,x
        lda i_wave,y
        bne @ctl
@pk:    lda s_pk,x
        beq @hold
        lda #0                  ; the pick frame
        sta s_pk,x
        lda i_trem,y
        sta s_tc,x
        lda i_pick,y
        bne :+
        lda i_wave,y
:       ora #1
        bne @ctl
@hold:  lda i_trem,y            ; tremolo: picked again
        beq @gate
        dec s_tc,x
        bne @gate
        lda #1
        sta s_rt,x
@gate:  lda i_wave,y
        ora #1
        bne @ctl
@rel:   lda i_wave,y
@ctl:   ldy s_reg,x
        sta SID_REG + 4,y
        rts

; s_glidef: X = voice: the frequency moves 1/2^glide of the way a frame
s_glidef:
        lda s_glide,x
        beq @jump
        lda s_tlo,x
        sec
        sbc s_flo,x
        sta mu_d
        lda s_thi,x
        sbc s_fhi,x
        sta mu_d+1
        ora mu_d
        beq @rts
        ldy s_glide,x
@sh:    lda mu_d+1              ; difference >> glide (signed)
        cmp #$80
        ror mu_d+1
        ror mu_d
        dey
        bne @sh
        lda mu_d
        ora mu_d+1
        beq @jump
        lda s_flo,x
        clc
        adc mu_d
        sta s_flo,x
        lda s_fhi,x
        adc mu_d+1
        sta s_fhi,x
@rts:   rts
@jump:  lda s_tlo,x
        sta s_flo,x
        lda s_thi,x
        sta s_fhi,x
        rts

; s_filter: the cutoff steps towards its target; filter and volume (at
; most mu_vol: the robot speaks) to the SID
s_filter:
        lda f_cut
        cmp f_tgt
        beq @w
        dec f_cnt
        bne @w
        lda f_rate
        sta f_cnt
        lda f_cut
        cmp f_tgt
        bcc :+
        dec f_cut
        jmp @w
:       inc f_cut
@w:     lda #0
        sta SID_REG + $15
        lda f_cut
        sta SID_REG + $16
        lda f_res
        sta SID_REG + $17
        lda mu_vcur             ; volume 0..8 -> 0..15 (full from 7 on)
        cmp mu_vol
        bcc :+
        lda mu_vol
:       tay
        lda s_voltab,y
        ora f_mode
        sta SID_REG + $18
        rts

; mu_env: the volume steps towards its target
mu_env:
        lda mu_vcur
        cmp mu_vtgt
        beq @rts
        dec mu_vcnt
        bne @rts
        lda mu_vrate
        sta mu_vcnt
        lda mu_vcur
        cmp mu_vtgt
        bcc :+
        dec mu_vcur
        rts
:       inc mu_vcur
@rts:   rts

s_reg:      .byte 0, 7, 14
lfo_tab:    .byte 0, 1, 2, 1, 0, $FF, $FE, $FF
s_voltab:   .byte 0, 3, 5, 7, 9, 11, 13, 15, 15

        .include "music.inc"    ; sf_lo/hi, i_*, the tunes

.segment "BSS"
mus_on:     .res 1              ; 1: music (no effects)
mu_tune:    .res 1
mu_vol:     .res 1              ; the volume at most (0..8)
mu_vcur:    .res 1
mu_vtgt:    .res 1
mu_vrate:   .res 1
mu_vcnt:    .res 1
mu_lfo:     .res 1
mu_tease:   .res 1              ; the robot may speak: teaser n
mu_skp:     .res 1
mu_tmp:     .res 1
mu_d:       .res 2
s_plo:      .res 3              ; stream
s_phi:      .res 3
s_wait:     .res 3              ; frames to the next event
s_end:      .res 3
s_on:       .res 3              ; a note sounds (gate)
s_ins:      .res 3
s_arp:      .res 3              ; 1: the chord as an arpeggio
s_glide:    .res 3
s_rt:       .res 3              ; 1: this frame gate off (a fresh attack)
s_pk:       .res 3              ; 1: this frame the pick
s_tc:       .res 3              ; tremolo: frames to the next pick
s_tlo:      .res 3              ; target frequency
s_thi:      .res 3
s_flo:      .res 3              ; frequency now (glide)
s_fhi:      .res 3
s_vamt:     .res 3              ; vibrato: half its size
s_vcnt:     .res 3              ; frames of the note (vibrato delay)
s_pwlo:     .res 3              ; pulse width, its sweep
s_pwhi:     .res 3
s_pwd:      .res 3
sa_n:       .res 4              ; the chord
sa_i:       .res 1
sa_cnt:     .res 1
f_cut:      .res 1              ; filter cutoff, target, rate
f_tgt:      .res 1
f_rate:     .res 1
f_cnt:      .res 1
f_res:      .res 1
f_mode:     .res 1
.segment "CODE"
