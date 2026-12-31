; ----------------------------------------------------------------------
;  title.s - the title screen; the music: music64.s
; ----------------------------------------------------------------------
LOGO_Y      = 1
TAG_Y       = LOGO_Y + LOGO_ROWS + 1
MENU_Y      = TAG_Y + 3

t_pal:  .byte 'P' & 31, 'A' & 31, 'L' & 31, $FF
t_ntsc: .byte 'N' & 31, 'T' & 31, 'S' & 31, 'C' & 31, $FF

title:
        ldx #$FF
        txs
        lda #G_TITLE
        sta game
        lda #0
        sta flash
        jsr spr_off
        jsr sp_flush
        jsr sid_quiet
        jsr clear_screen
        jsr draw_title
        lda #0
        sta fire_new
        sta t_cnt
        sta rk_clock
        lda #8
        sta mu_vol
        jsr mus_start
        lda #$FF
        sta logo_shine
        sta eye_shown
        sta mu_shown
        sta m_old               ; (a direction still held: not yet)
        lda #HINT_GAP - 50      ; the first hint after 4 s
        sta hint_c
        lda chip_done           ; once, till then: is the speech module there?
        bne @loop
        inc chip_done
        lda sp_here
        beq :+
        PRINT t_mv, t_mv_X, MENU_Y + 11, 13
        jmp @loop
:       PRINT t_nomv, t_nomv_X, MENU_Y + 11, 10
@loop:  jsr frame_wait
        jsr mus_play            ; first: always at the same time in the frame
        jsr read_input
        jsr common_frame
        jsr title_anim
        jsr rk_reveal
        jsr title_tease
        jsr title_music
        jsr title_hint
        jsr title_font
        jsr random              ; (the random numbers run on)
        lda fire_new
        beq @loop
        lda #0
        sta fire_new
        jsr mus_stop
        jmp game_start

draw_title:
        ldy #0
        jsr fence
        ldy #TAG_Y + 1
        jsr fence
        ldx #0                  ; the logo
:       lda logo_map,x
        sta SCREEN + LOGO_Y * 40,x
        lda logo_map + LOGO_ROWS * 20,x
        sta SCREEN + LOGO_Y * 40 + LOGO_ROWS * 20,x
        inx
        cpx #LOGO_ROWS * 20
        bne :-
        PRINT t_tag, t_tag_X, TAG_Y, 3
        lda sp_ntsc             ; at the right end: PAL or NTSC
        bne :+
        PRINT t_pal, 36, TAG_Y, 12
        jmp :++
:       PRINT t_ntsc, 35, TAG_Y, 12
:
        ldx #15                 ; robot portraits, 4 rows: char k = 4 * row + column
@pr:    txa
        lsr a
        lsr a
        clc
        adc #MENU_Y + 1
        tay
        jsr cell_ptr
        txa
        and #3
        tay
        iny                     ; the left robot: columns 1..4
        txa
        clc
        adc #CH_PORT
        sta (scr),y
        lda port_col,x
        sta (col),y
        tya
        clc
        adc #34                 ; the right robot (mirrored): columns 35..38
        tay
        txa
        clc
        adc #CH_PORTM
        sta (scr),y
        lda port_colm,x
        sta (col),y
        dex
        bpl @pr
        PRINT t_hi, 11, MENU_Y, 3
        ldy #MENU_Y
        jsr cell_ptr
        lda #COL_SCORE
        sta pcol
        ldy #22
        lda hi+2
        jsr put_bcd
        lda hi+1
        jsr put_bcd
        lda hi
        jsr put_bcd
        PRINT t_robot, RK_TX0 + 2, MENU_Y + 2, 0        ; (black: rk_reveal)
        PRINT t_spark, 10, MENU_Y + 4, COL_TEXT
        PRINT t_wall, 10, MENU_Y + 6, COL_TEXT
        ldy #MENU_Y + 2         ; the robot kinds before their points
        jsr cell_ptr
        ldx #NKIND - 1
:       ldy rk_tx,x
        txa
        clc
        adc #CH_BOT
        sta (scr),y
        lda #0
        sta (col),y
        dex
        bpl :-
        ldy #MENU_Y + 4
        jsr cell_ptr
        ldy #8
        lda #CH_SPK
        sta (scr),y
        lda #COL_SPARK
        sta (col),y
        ldy #MENU_Y + 6
        jsr cell_ptr
        ldy #7
        lda #CH_WALL + 2
        sta (scr),y
        lda #COL_WALL
        sta (col),y
        iny
        lda #CH_WALL + 8
        sta (scr),y
        lda #COL_WALL
        sta (col),y
        rts

; fence: Y = row: an electric line over the whole width
fence:
        jsr cell_ptr
        ldy #39
:       lda #CH_WALL + 10
        sta (scr),y
        lda #COL_WALL
        sta (col),y
        dey
        bpl :-
        ldy #0
        lda #CH_WALL + 2
        sta (scr),y
        ldy #39
        lda #CH_WALL + 8
        sta (scr),y
        rts

title_anim:
        inc t_cnt
        lda t_cnt               ; a shine runs down the logo every 128 frames
        and #127
        cmp #21
        bcs :+
        tax
        lda shine_row,x
        bpl :++
:       lda #$FF
:       sta logo_shine
        lda t_cnt               ; one logo row a frame
        and #7
        tax
        cpx #LOGO_ROWS
        bcs @eye
        lda logo_base,x
        cpx logo_shine
        bne :+
        lda #1
:       pha
        txa
        clc
        adc #LOGO_Y
        tay
        jsr cell_ptr
        pla
        ldy #39
:       sta (col),y
        dey
        bpl :-
@eye:   jsr port_eye
        jsr sp_active           ; the music steps back while the robot talks
        beq :+
        lda #2
        bne :++
:       lda #8
:       sta mu_vol
        lda t_cnt               ; PRESS FIRE blinks
        and #31
        bne @rts
        lda t_cnt
        and #32
        beq :+
        PRINT t_nopress, 15, MENU_Y + 8, COL_TEXT
        rts
:       PRINT t_press, 15, MENU_Y + 8, 10
@rts:   rts

; rk_reveal: the robot kinds with their points come up one after the other,
; from black over the greys to the kind's colour
rk_reveal:
        lda rk_clock
        cmp #$FF
        beq @rts
        inc rk_clock
        ldy #MENU_Y + 2
        jsr cell_ptr
        ldx #NKIND - 1
@k:     lda rk_clock
        sec
        sbc rk_t0,x
        bcc @dark
        lsr a
        lsr a
        lsr a
        beq @dark
        cmp #4
        bcs @own
        tay
        lda rk_step-1,y
        bne @set
@dark:  lda #0
        beq @set
@own:   lda rk_color,x
@set:   ldy rk_tx,x
        sta (col),y             ; the robot
        iny
        iny
        sta (col),y             ; its points (3 digits)
        iny
        sta (col),y
        iny
        sta (col),y
        dex
        bpl @k
@rts:   rts
rk_step:    .byte 11, 12, 1             ; dark grey, grey, a flash
rk_t0:      .byte 24, 60, 96, 132       ; from which frame on

; title_tease: where the tune leaves room (mu_tease), the robot speaks
title_tease:
        lda mu_tease
        beq @rts
        ldx #0
        stx mu_tease
        cmp #1
        bne :+
        lda #SET_TEASE1
        jmp say_idle
:       lda #SET_TEASE2
        jmp say_idle
@rts:   rts

; title_music: a direction (cursor keys, joystick): the other version;
; its name 2 rows under PRESS FIRE
title_music:
        lda inp
        and #IN_UP | IN_DOWN | IN_LEFT | IN_RIGHT
        bne @key
        sta m_old
        beq @show
@key:   lda m_old
        bne @show
        inc m_old
        lda mu_tune
        eor #1
        sta mu_tune
        jsr mus_start
@show:  lda mu_tune
        cmp mu_shown
        beq @rts
        sta mu_shown
        tax
        bne :+
        PRINT t_mus_s, t_mus_s_X, MENU_Y + 10, 3
        rts
:       PRINT t_mus_t, t_mus_t_X, MENU_Y + 10, 3
@rts:   rts

; title_hint: how to change the music: 3 s, every 12 s
HINT_GAP    = 150               ; (steps of 4 frames)
HINT_SHOW   = 38
title_hint:
        lda ticks
        and #3
        bne @rts
        inc hint_c
        lda hint_c
        cmp #HINT_GAP
        bne :+
        ldy #MENU_Y + 11
        jsr clear_row
        PRINT t_mhint, t_mhint_X, MENU_Y + 11, 12
        rts
:       cmp #HINT_GAP + HINT_SHOW
        bne @rts
        lda #0
        sta hint_c
        PRINT t_nohint, t_mhint_X, MENU_Y + 11, 12
@rts:   rts

; title_font: F: the text font bold or thin (it stays for the game): the
; characters 0..63 and font_thin change places
title_font:
        lda #$FB
        jsr key_row
        and #$20
        beq @up
        lda f_old
        bne @rts
        inc f_old
        ldx #0
@l:     .repeat 2, P
        lda CHARSET + P * 256,x
        tay
        lda font_thin + P * 256,x
        sta CHARSET + P * 256,x
        tya
        sta font_thin + P * 256,x
        .endrepeat
        inx
        bne @l
        rts
@up:    sta f_old
@rts:   rts

logo_base:  .byte 7, 7, 8, 8, 10, 2, 2
shine_row:  .byte 0, 0, 0, 1, 1, 1, 2, 2, 2, 3, 3, 3, 4, 4, 4, 5, 5, 5, 6, 6, 6

; port_eye: the eye of the two title robots scans left and right
EYE_L = CHARSET + (CH_PORT + EYE_CROW * 4) * 8 + EYE_LINE
EYE_R = CHARSET + (CH_PORTM + EYE_CROW * 4) * 8 + EYE_LINE
port_eye:
        lda t_cnt
        and #63
        tax
        lda eye_pos,x
        cmp eye_shown
        beq @rts
        sta eye_shown
        asl a
        asl a
        asl a
        asl a
        tax
        .repeat 4, C
        .repeat 2, R
        lda eye_rows + C * 2 + R,x
        sta EYE_L + C * 8 + R
        lda eye_rows + (4 + C) * 2 + R,x
        sta EYE_R + C * 8 + R
        .endrepeat
        .endrepeat
@rts:   rts

.segment "BSS"
rk_clock:   .res 1
mu_shown:   .res 1
hint_c:     .res 1
f_old:      .res 1
chip_done:  .res 1              ; the message about the module was shown
.segment "CODE"
