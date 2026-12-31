; ----------------------------------------------------------------------
;  figures.s - VEZERK: multicolour figures of 14 x 14 pixels that glide
;
;  The game works on SCREEN / ATTR as before (who stands where), but in a
;  room that screen is not shown.  Shown is one of two others (DISP_A, DISP_B),
;  each with its own character set: on the hidden one the figures are drawn
;  into characters 128..253 (9 for each figure), then the two change places
;  (in the interrupt below the picture).  Text and walls stay hires: in the
;  TED's multicolour mode bit 3 of a cell's colour decides.
;
;  fig_frame, once per TV frame after the game: draws as many figures as
;  fit into the frame; the game's pace does not depend on it.
;  Figures: robots 0..11, 12 the spark, 13 you (drawn last: on top).
; ----------------------------------------------------------------------
DISP_A      = $C800             ; colours; characters + $400
SET_A       = $D000
SET_B       = $D800
DISP_B      = $E000
OFS_A       = >(DISP_A - ATTR)  ; high byte: the game's screen -> shown
OFS_B       = >(DISP_B - ATTR)
O_SPARK     = MAXR
O_MAN       = MAXR + 1
NOBJ        = MAXR + 2
RING_CH     = 112               ; you with the shield's ring: 4 x 4 characters
CH_BLOCK    = 106               ; the map's full block
FR_GUN      = 42
FIG_CH      = 128               ; the first character of figure 0
FR_MAN      = 32
FR_SPARK    = 38
COL_MC1     = $21               ; dark grey, light red
COL_MC2     = $52
TED_MC1     = $FF16
TED_MC2     = $FF17
TED_RASTH   = $FF1C
TED_RASTL   = $FF1D

; ---------------------------------------------------------------- the start
; (at $C800, the file build/hi_C800.bin: later the screens are there)
.segment "FIGINIT"
; fig_init: the pictures shifted by 0, 1, 2, 3 double pixels: columns of 14
; bytes, 2 + 2 + 3 + 3 of them; the tables of colours and characters
fig_init:
        lda #COL_MC1
        sta TED_MC1
        lda #COL_MC2
        sta TED_MC2
        lda #0
        sta disp_on
        sta flip_req
        sta f_busy
        lda #<fig_pic
        sta f_img
        lda #>fig_pic
        sta f_img+1
        ldx #0
@pic:   stx f_pic
        lda fr_lo,x
        sta f_dst
        lda fr_hi,x
        sta f_dst+1
        lda #0
        sta f_sh
@sh:    lda #0
        sta f_r
@row:   lda f_r
        asl a
        tay
        lda (f_img),y
        sta f_c0
        iny
        lda (f_img),y
        sta f_r0
        lda #0
        sta f_tmp
        ldx f_sh
        beq @put
:       lsr f_c0
        ror f_r0
        ror f_tmp
        lsr f_c0
        ror f_r0
        ror f_tmp
        dex
        bne :-
@put:   ldy f_r
        lda f_c0
        sta (f_dst),y
        tya
        clc
        adc #14
        tay
        lda f_r0
        sta (f_dst),y
        ldx f_sh
        cpx #2
        bcc :+
        tya
        clc
        adc #14
        tay
        lda f_tmp
        sta (f_dst),y
:       inc f_r
        lda f_r
        cmp #14
        bne @row
        ldx f_sh
        lda f_dst
        clc
        adc sh_len,x
        sta f_dst
        bcc :+
        inc f_dst+1
:       inc f_sh
        lda f_sh
        cmp #4
        bne @sh
        lda f_img
        clc
        adc #28
        sta f_img
        bcc :+
        inc f_img+1
:       ldx f_pic
        inx
        cpx #FIG_N
        jne @pic
        ldx #0                  ; colours: 0-7 as they are, others the nearest
@c:     txa
        and #$0F
        tay
        txa
        and #$F0
        sec
        sbc lum_sub,y
        ora hue_map,y
        sta col_map,x
        inx
        bne @c
@h:     txa                     ; characters: the figures' own are blank
        cmp #CH_PR0
        bcc @is
        cmp #CH_SPARK + 1
        bcc @bl
        cmp #CH_ROBOT
        bcc @is
        cmp #CH_ROBOT + NKIND
        bcs @is
@bl:    lda #32
@is:    sta ch_map,x
        inx
        bne @h
        lda #CH_BLOCK
        sta ch_map + CH_QB + 15
        rts
sh_len:     .byte 28, 28, 42, 42
.segment "SIDHI"
sh_ofs:     .byte 0, 28, 56, 98
sh_cols:    .byte 2, 2, 3, 3

; fig_irq: from the interrupt below the picture: the screens change places
; (flip_req 1), or the plain screen again (2)
fig_irq:
        lda flip_req
        beq @rts
        ldx #0
        stx flip_req
        cmp #2
        beq @plain
        lda f_back
        tax
        eor #1
        sta f_back
        lda fi_mat,x
        sta TED_VMAT
        lda fi_set,x
        sta TED_CHR
        lda TED_CR2
        ora #$10
        sta TED_CR2
.ifdef FPS
        inc fps_n
.endif
@rts:   rts
@plain: lda #>ATTR
        sta TED_VMAT
        lda #>CHARSET
        sta TED_CHR
        lda TED_CR2
        and #$EF
        sta TED_CR2
        rts
fi_mat:     .byte >DISP_A, >DISP_B
fi_set:     .byte >SET_A, >SET_B
fi_ofs:     .byte OFS_A, OFS_B

; ---------------------------------------------------------------- the frame
; what a state shows: 0 the plain screen, 1 the room with figures, 2 without,
; 3 the map with you
fig_state:  .byte 0, 1, 1, 2, 1, 3, 0, 0

fig_frame:
        ldx game
        lda fig_state,x
        bne @on
        lda disp_on             ; map, briefing ...
        beq :+
        sei
        lda #2
        sta flip_req
        lda #0
        sta disp_on
        sta f_busy
        cli
:       rts
@on:    sta f_st
        lda disp_on
        beq :+
        lda fig_new
        beq :++
:       jsr fig_enter
:       jsr fig_rows
        lda flip_req            ; the last ones not shown yet
        bne @rts
        lda f_busy
        bne @more
        ldx f_back              ; the hidden screen: the figures of two
        lda fi_ofs,x            ; pictures ago away
        sta f_ofs
        jsr fig_erase
        lda #0
        sta f_i
        inc f_busy
@more:  ldx f_i
        cpx #NOBJ
        beq @done
        jsr fig_draw
        inc f_i
        bcc @more               ; (not there: took no time)
        lda TED_RASTH           ; time for one more?  Lines since the
        lsr a                   ; interrupt
        lda TED_RASTL
        ror a                   ; (pairs of lines)
        sec
        sbc #RAST_IRQ / 2
        bcs :+
        adc lin2                ; (PAL: 312 lines, NTSC 262)
:       ldx f_i
        cpx #O_MAN
        bne :+
        ldx shield              ; (you with the ring: twice the work)
        beq :+
        clc
        adc #26
:       cmp lin_max
        bcc @more
        lda ntsc                ; NTSC: is the next frame a free one?
        beq @rts
        lda six
        beq @more
        rts
@done:  lda #0
        sta f_busy
        lda #1
        sta flip_req
@rts:   rts

; fig_dark: from a plain screen to a room: a blank one is shown while the
; game's screen (its small figures) is drawn
fig_dark:
        lda disp_on
        bne @rts
        lda f_back
        eor #1
        tay
        ldx #0
        lda #32
        cpy #0
        bne @b
:       sta DISP_A + $400,x
        sta DISP_A + $500,x
        sta DISP_A + $600,x
        sta DISP_A + $700,x
        inx
        bne :-
        beq @show
@b:     sta DISP_B + $400,x
        sta DISP_B + $500,x
        sta DISP_B + $600,x
        sta DISP_B + $700,x
        inx
        bne @b
@show:  sei
        stx flip_req
        lda fi_mat,y
        sta TED_VMAT
        cli
@rts:   rts

; fig_enter: a new room (or back from the map): both screens from the game's
fig_enter:
        lda #0
        sta fig_new
        sta fig_hit
        sta f_busy
        sta ol_n
        sta ol_n+1
        ldx #NOBJ - 1
:       sta d_act,x
        dex
        bpl :-
        ldx #24
        lda #0
:       sta row_dirty,x
        dex
        bpl :-
        tax                     ; the characters 0..127
:       lda CHARSET,x
        sta SET_A,x
        sta SET_B,x
        lda CHARSET + $100,x
        sta SET_A + $100,x
        sta SET_B + $100,x
        lda CHARSET + $200,x
        sta SET_A + $200,x
        sta SET_B + $200,x
        lda CHARSET + $300,x
        sta SET_A + $300,x
        sta SET_B + $300,x
        lda #32                 ; no figures there
        sta DISP_A + $400,x
        sta DISP_A + $500,x
        sta DISP_A + $600,x
        sta DISP_A + $700,x
        sta DISP_B + $400,x
        sta DISP_B + $500,x
        sta DISP_B + $600,x
        sta DISP_B + $700,x
        inx
        bne :-
        ldx #7
        lda #$FF
:       sta SET_A + CH_BLOCK * 8,x
        sta SET_B + CH_BLOCK * 8,x
        dex
        bpl :-
        ldx #127
:       lda CHARSET + CH_WALL * 8,x
        and #$AA
        sta f_tmp
        lsr a
        ora f_tmp
        sta SET_A + CH_WALL * 8,x
        sta SET_B + CH_WALL * 8,x
        dex
        bpl :-
        lda #$80
        sta disp_on
        ldy #24
:       jsr fig_row
        dey
        bpl :-
        rts

; fig_rows: rows drawn anew by the game (row_dirty), two a frame; the status
; row and the subtitles now and then; the robots' shot turns
fig_rows:
        jsr fig_blink
        lda ticks
        and #7
        bne :+
        inc row_dirty + 24
:       cmp #4
        bne :+
        inc row_dirty
:       ldx #7
:       lda CHARSET + CH_RB * 8,x
        sta SET_A + CH_RB * 8,x
        sta SET_B + CH_RB * 8,x
        dex
        bpl :-
        lda #2
        sta f_tmp
        ldy #24
@l:     lda row_dirty,y
        beq @n
        lda #0
        sta row_dirty,y
        jsr fig_row
        dec f_tmp
        beq @rts
@n:     dey
        bpl @l
@rts:   rts

; fig_row: Y = row, from the game's screen onto both; not where a figure is
; (keeps Y)
fig_row:
        sty f_r
        lda #OFS_A
        jsr @one
        lda #OFS_B
@one:   sta f_c
        ldy f_r
        lda row_lo,y
        sta f_log
        sta f_chr
        sta f_att
        sta f_img
        lda row_hi,y
        sta f_log+1             ; the game's characters,
        sec
        sbc #4
        sta f_img+1             ; colours
        clc
        adc f_c
        sta f_att+1
        clc
        adc #4
        sta f_chr+1
        ldy #39
@c:     lda (f_chr),y
        cmp #RING_CH
        bcs @s
        lda (f_log),y
        ldx f_r
        beq :+                  ; (the status row shows your lives)
        tax
        lda ch_map,x
:       sta (f_chr),y
        lda (f_img),y
        tax
        lda col_map,x
        sta (f_att),y
@s:     dey
        bpl @c
        ldy f_r
        rts

; disp_cell: the game changed the cell at (scr),Y / (col),Y: onto both
; screens, if no figure is there (then fig_erase does it).  Keeps X, Y
disp_cell:
        bit disp_on
        bpl @rts
        stx f_x
        lda (scr),y
        tax
        lda ch_map,x
        sta f_ch
        lda (col),y
        tax
        lda col_map,x
        sta f_at
        lda scr
        sta dp
        lda scr+1
        clc
        adc #OFS_A
        jsr @one
        lda scr+1
        clc
        adc #OFS_B
        jsr @one
        ldx f_x
@rts:   rts
@one:   sta dp+1
        lda (dp),y
        cmp #RING_CH
        bcs :+
        lda f_ch
        sta (dp),y
        lda dp+1
        sec
        sbc #4
        sta dp+1
        lda f_at
        sta (dp),y
:       rts

; ---------------------------------------------------------------- a figure
; fig_erase: the hidden screen without its figures: the game's cells again
fig_erase:
        ldx f_back
        lda ol_n,x
        beq @rts
        sta f_tmp
        lda #0
        sta ol_n,x
        tay
        txa                     ; the list of screen A at ol_lo, of B behind
        beq :+
        lda #OL_MAX
:       clc
        adc f_tmp
        tax
@l:     dex
        lda ol_lo,x
        sta f_chr
        sta f_log
        lda ol_hi,x
        sta f_chr+1
        sec
        sbc f_ofs
        sta f_log+1
        stx f_x
        lda (f_log),y
        tax
        lda ch_map,x
        sta (f_chr),y
        cmp #32
        beq @n                  ; (blank: any colour)
        lda f_log+1
        sec
        sbc #4
        sta f_log+1
        lda f_chr+1
        sec
        sbc #4
        sta f_chr+1
        lda (f_log),y
        tax
        lda col_map,x
        sta (f_chr),y
@n:     ldx f_x
        dec f_tmp
        bne @l
@rts:   rts

; fig_draw: X = figure: glides towards its cell, is drawn.  C clear: not
; there
fig_draw:
        lda f_st
        cmp #2                  ; the room is wiped: no figures
        jeq @none
        ldy #0
        sty f_ov
        cmp #3
        beq @map
        cpx #O_SPARK
        jeq @spark
        jcs @man
        lda r_on,x              ; --- a robot
        jeq @none
        lda r_x,x
        sta f_c
        lda r_y,x
        sta f_r
        lda rob_period          ; slow ones: 1 pixel a frame
        jsr fig_glide
        lda r_k,x               ; its picture: kind * 8 + eye * 2 + step
        asl a
        asl a
        sta f_pic
        ldy #3                  ; the eye: off under EMP, else on you
        lda emp_t
        bne @eye
        ldy #0
        lda r_x,x
        cmp px
        beq @mid
        bcs @eye
        iny
@mid:   iny
@eye:   tya
        ora f_pic
        asl a
        sta f_pic
        lda d_x,x
        asl a
        clc
        adc d_y,x
        lsr a
        lsr a
        and #1
        ora f_pic
        sta f_pic
        jmp @color
@map:   cpx #O_MAN              ; --- the map: you on your room, walking,
        bne @none               ; blinking white
        inc f_ov
        lda m_x
        asl a
        adc m_x
        adc #MAP_X0
        asl a
        asl a
        sbc #0                  ; (C clear: - 1)
        sta d_x,x
        lda m_y
        asl a
        adc #MAP_Y0
        asl a
        asl a
        asl a
        sbc #2                  ; (- 3)
        sta d_y,x
        ldy #FR_MAN
        lda ticks
        and #16
        beq :+
        iny
        lda #COL_FLASH | 8
        bne :++
:       lda #COL_PLAYER | 8
:       sta f_col
        sty f_pic
        jmp fig_put
@none:  lda #0
        sta d_act,x
        clc
        rts
@spark: lda sk_on
        beq @none
        lda sk_x
        sta f_c
        lda sk_y
        sta f_r
        lda sk_per
        asl a
        jsr fig_glide
        lda ticks
        lsr a
        and #3
        clc
        adc #FR_SPARK
        sta f_pic
        lda #COL_SPARK | 8
        sta f_col
        inc f_ov
        jmp fig_put
@man:   lda px
        sta f_c
        lda py
        sta f_r
        jsr @cell
        sec
        sbc #CH_PR0
        cmp #6
        bcs @none               ; (shot, out of the door)
        adc #FR_MAN
        cmp #FR_MAN + 4
        bcs :+
        pha
        jsr weapon_now          ; the laser: a bigger red gun
        tay
        pla
        cpy #1
        bne :+
        adc #FR_GUN - FR_MAN - 1 ; (C set)
:       sta f_pic
        lda #0
        jsr fig_glide
@color: jsr @cell               ; its colour: the one of its cell
        lda f_log+1
        sec
        sbc #4
        sta f_log+1
        lda (f_log),y
        tay
        lda col_map,y
        ora #8                  ; multicolour
        sta f_col
        cpx #O_MAN
        bne fig_put
        lda shield
        beq fig_put
        lda game
        cmp #G_PLAY
        bne fig_put
        jmp ring_put
@cell:  ldy f_r                 ; A = the game's character at (f_c, f_r)
        lda row_lo,y
        sta f_log
        lda row_hi,y
        sta f_log+1
        ldy f_c
        lda (f_log),y
        rts

; fig_put: picture f_pic of figure X at (d_x, d_y), colour f_col, onto the
; hidden screen: into its 9 characters, then those into the cells
fig_put:
        stx f_x
        lda d_x,x
        pha
        lsr a
        lsr a
        sta f_c0
        pla
        and #3
        sta f_sh
        lda d_y,x
        pha
        lsr a
        lsr a
        lsr a
        sta f_r0
        pla
        and #7
        sta f_yo
        ldy #3
        cmp #3
        bcs :+
        dey
:       sty f_nr
        ldx f_pic
        ldy f_sh
        lda fr_lo,x
        clc
        adc sh_ofs,y
        sta f_img
        lda fr_hi,x
        adc #0
        sta f_img+1
        lda sh_cols,y
        sta f_nc
        sta f_c
        ldx f_x
        lda fd_lo,x
        sta f_dst
        ldy f_back
        lda fi_set,y
        clc
        adc fd_hi,x
        sta f_dst+1
        lda f_yo
        clc
        adc #14
        sta f_tmp
@col:   lda #0                  ; --- a column: 24 bytes
        ldy f_yo
        beq :++
:       dey
        sta (f_dst),y
        bne :-
:       ldy #23
:       sta (f_dst),y
        dey
        cpy f_tmp
        bcs :-
        lda f_dst
        sta f_chr
        clc
        adc f_yo
        sta f_dst
        lda f_dst+1
        sta f_chr+1
        adc #0
        sta f_dst+1
        ldy #13
:       lda (f_img),y
        sta (f_dst),y
        dey
        bpl :-
        lda f_img
        clc
        adc #14
        sta f_img
        bcc :+
        inc f_img+1
        clc
:       lda f_chr
        adc #24
        sta f_dst
        lda f_chr+1
        adc #0
        sta f_dst+1
        dec f_c
        bne @col
        lda #0
        sta f_rg
        lda #3
        sta f_str
        ldx f_x
        lda fd_ch,x
        sta f_base
fig_cells:                      ; --- the cells
        lda #0
        sta f_r
@row:   lda f_r0
        clc
        adc f_r
        beq @nr                 ; (not on the status row, the subtitles)
        cmp #ROW_SUB
        bcs @nr
        tay
        lda row_lo,y
        sta f_chr
        sta f_att
        lda row_hi,y
        clc
        adc f_ofs
        sta f_chr+1
        sec
        sbc #4
        sta f_att+1
        lda f_base
        clc
        adc f_r
        sta f_code
        lda f_c0
        sta f_c
        ldx f_nc
        tay
@cc:    cpy #40
        jcs @nr
        lda f_rg
        bne @ring
@core:  lda (f_chr),y
        cmp #RING_CH
        jcs @both               ; another figure there
        cmp #32
        beq @new
        cmp #CH_WALL
        bcc @stay
        cmp #CH_WALL + 16
        bcc @wall
        cmp #CH_LZV + 1         ; shots, the beam, explosions: behind it
        bcc @new
@stay:  lda f_ov                ; an item, text: it stays; only the spark
        beq @nc                 ; flies over it (and you on the map)
@new:   stx f_tmp
        jsr @add
        bcs @nc
@set:   lda f_code
        sta (f_chr),y
        lda f_col
        sta (f_att),y
@nc:    lda f_code
        clc
        adc f_str
        sta f_code
        iny
        dex
        jne @cc
@nr:    inc f_r
        lda f_r
        cmp f_nr
        jne @row
        ldx f_x
        sec
        rts
@ring:  txa                     ; the ring: only you may get into others' cells
        eor #$FF
        sec
        adc f_nc                ; the column
        cmp g_cl
        bcc @edge
        cmp g_ch
        bcs @edge
        lda f_r
        cmp g_rl
        bcc @edge
        cmp g_rh
        bcc @core
@edge:  lda (f_chr),y           ; a cell with nothing but the ring: where it is
        cmp #32                 ; free, or a shot
        beq @new
        cmp #CH_PBH
        bcc @nc
        cmp #CH_LZV + 1
        bcc @new
        bcs @nc
@wall:  sty f_c                 ; a wall: its line into our character (double
        stx f_tmp               ; pixels), in the wall's colour
        ldx #f_img
        jsr @adr
        lda f_code
        ldx #f_dst
        jsr @adr
        ldy #7
:       lda (f_img),y
        ora (f_dst),y
        sta (f_dst),y
        dey
        bpl :-
        ldy f_c
        jsr @add
        jcs @nc
        lda f_st                ; (the map: in your colour)
        cmp #3
        jeq @set
        lda f_code
        sta (f_chr),y
        lda (f_att),y
        ora #8
        sta (f_att),y
        jmp @nc
@add:   ldx f_back              ; the cell into the list for fig_erase; X
        lda ol_n,x              ; back from f_tmp; C set: no room in it
        cmp #OL_MAX
        bcs @full
        inc ol_n,x
        cpx #0
        beq :+
        clc
        adc #OL_MAX
:       tax
        tya
        clc
        adc f_chr
        sta ol_lo,x
        lda f_chr+1
        adc #0
        sta ol_hi,x
@full:  ldx f_tmp
        rts
@both:  sty f_c                 ; its pixels into our character; do any meet?
        stx f_tmp
        sta g_sy
        lda #0
        sta g_st
        lda g_sy
        ldx #f_img
        jsr @adr
        lda f_code
        ldx #f_dst
        jsr @adr
        ldy #7
:       lda (f_img),y
        lsr a
        ora (f_img),y
        and #$55
        sta g_c
        lda (f_dst),y
        lsr a
        ora (f_dst),y
        and g_c
        ora g_st
        sta g_st
        lda (f_img),y
        ora (f_dst),y
        sta (f_dst),y
        dey
        bpl :-
        ldx f_x                 ; you and a robot
        cpx #O_MAN
        bne :+
        lda g_sy
        cmp #FIG_CH + O_SPARK * 9
        bcs :+
        lda g_st
        beq :+
        sta fig_hit
:       ldy f_c
        ldx f_tmp
        jmp @set
@adr:   sta 0,x                 ; A = character -> (X) its bytes in the hidden
        lda #0                  ; screen's set
        asl 0,x
        rol a
        asl 0,x
        rol a
        asl 0,x
        rol a
        ldy f_back
        clc
        adc fi_set,y
        sta 1,x
        rts

; ring_put: you with the shield: picture f_pic with the ring around it (4 double
; pixels and 6 lines bigger) into the characters RING_CH on, then the cells
ring_put:
        stx f_x
        lda ticks               ; it glows
        and #8
        beq :+
        lda #COL_SHIELD + $10 | 8
        sta f_col
:       lda #$80                ; (RING_CH * 8 = $380)
        sta f_dst
        ldy f_back
        lda fi_set,y
        clc
        adc #3
        sta f_dst+1
        ldy #127
        lda #0
:       sta (f_dst),y
        dey
        bpl :-
        lda d_x + O_MAN
        sec
        sbc #2
        pha
        lsr a
        lsr a
        sta f_c0
        pla
        and #3
        sta f_sh
        ldy #3
        cmp #2
        bcc :+
        iny
:       sty f_nc
        lda d_y + O_MAN
        sec
        sbc #3
        pha
        lsr a
        lsr a
        lsr a
        sta f_r0
        pla
        and #7
        sta f_yo
        ldy #3
        cmp #5
        bcc :+
        iny
:       sty f_nr
        lda #0                  ; --- the ring, 4 columns of 32 bytes
        sta f_c
@c:     lda f_sh
        asl a
        asl a
        asl a
        asl a
        ora f_c
        tax
        lda f_c
        asl a
        asl a
        asl a
        asl a
        asl a
        ora f_yo
        tay
        lda ring_pat,x
        jsr @put
        lda ring_pat + 4,x
        jsr @put
        lda ring_pat + 8,x
        jsr @put
        lda #14
        sta f_tmp
        lda ring_pat + 12,x
:       jsr @put
        dec f_tmp
        bne :-
        lda ring_pat + 8,x
        jsr @put
        lda ring_pat + 4,x
        jsr @put
        lda ring_pat,x
        jsr @put
        inc f_c
        lda f_c
        cmp #4
        bne @c
        lda d_x + O_MAN         ; --- you in it
        pha
        lsr a
        lsr a
        sec
        sbc f_c0
        sta g_cl
        asl a
        asl a
        asl a
        asl a
        asl a
        adc f_yo
        adc #$80 + 3
        sta f_dst
        pla
        and #3
        tay
        ldx f_pic
        lda fr_lo,x
        clc
        adc sh_ofs,y
        sta f_img
        lda fr_hi,x
        adc #0
        sta f_img+1
        lda sh_cols,y
        sta f_c
        clc
        adc g_cl
        sta g_ch
        lda f_yo
        clc
        adc #3
        pha
        lsr a
        lsr a
        lsr a
        sta g_rl
        pla
        clc
        adc #13 + 8
        lsr a
        lsr a
        lsr a
        sta g_rh
@m:     ldy #13
:       lda (f_img),y
        ora (f_dst),y
        sta (f_dst),y
        dey
        bpl :-
        lda f_img
        clc
        adc #14
        sta f_img
        bcc :+
        inc f_img+1
        clc
:       lda f_dst
        adc #32
        sta f_dst
        dec f_c
        bne @m
        lda #RING_CH
        sta f_base
        lda #4
        sta f_str
        sta f_rg
        jmp fig_cells
@put:   sta (f_dst),y
        iny
        rts

; fig_place: X = figure in the cell (f_c, f_r) -> (g_sx, g_sy), where it is
; drawn: 14 x 14 pixels in the middle of the 3 x 3 cells around it; with a wall
; or an item beside it moved away from that by 2-3 pixels, so it does not get
; into its cell (one colour a cell)
fig_place:
        lda #3
        sta g_yo
        lda #1
        sta g_xo
        cpx #O_SPARK            ; (flies through walls)
        jeq @set
        ldy f_r
        lda row_lo-1,y
        sta f_log
        lda row_hi-1,y
        sta f_log+1
        ldy f_c
        lda #0
        jsr @obst               ; above
        bcs @y
        lda f_c
        adc #80
        tay
        lda #6
        jsr @obst               ; below
        bcs @y
        lda #3
@y:     sta g_yo
        ldy f_c
        dey
        lda #0
        jsr @side               ; left
        bcs @x
        ldy f_c
        iny
        lda #3
        jsr @side               ; right
        bcs @x
        lda #1
@x:     sta g_xo
@set:   lda f_c
        asl a
        asl a
        sec
        sbc g_xo
        bcs :+
        lda #0
:       sta g_sx
        lda f_r
        asl a
        asl a
        asl a
        sec
        sbc g_yo
        sta g_sy
        rts
@side:  sta g_st                ; Y = c -+ 1: a wall in the cells it would be in?
        sty f_tmp               ; C set: yes; A as it came
        lda g_yo
        beq :+
        jsr @obst
        bcs @yes
:       lda f_tmp
        clc
        adc #40
        tay
        jsr @obst
        bcs @yes
        lda g_yo
        cmp #6
        beq @no
        lda f_tmp
        adc #80
        tay
        jsr @obst
        bcs @yes
@no:    clc
@yes:   lda g_st
        rts
@obst:  pha                     ; the cell (f_log),Y: C set: a wall, an item
        lda (f_log),y
        cmp #CH_WALL
        bcc @o
        cmp #CH_WALL + 16
        bcc @is
        cmp #CH_TERM0
        bcc @o
        cmp #CH_IGUN + 1
        bcs @isno
@is:    pla
        sec
        rts
@isno:  clc
@o:     pla
        rts

; ---------------------------------------------------------------- no overlaps
; near_robot: is a robot closer than A cells to (cx, cy) in both directions?
; C set: X = the robot.  Y = a robot that does not count.  near_you: all
near_you:
        ldy #$FF
near_robot:
        sta nr_l
        sty nr_s
        ldx #MAXR - 1
@l:     lda r_on,x
        beq @n
        cpx nr_s
        beq @n
        lda r_x,x
        sec
        sbc cx
        bcs :+
        eor #$FF
        adc #1
:       cmp nr_l
        bcs @n
        lda r_y,x
        sec
        sbc cy
        bcs :+
        eor #$FF
        adc #1
:       cmp nr_l
        bcs @n
        sec
        rts
@n:     dex
        bpl @l
        clc
        rts

; place_near: (cx, cy) too near to another robot (3 cells)?  C set: yes; keeps X
place_near:
        stx f_x
        lda #3
        jsr near_you
        ldx f_x
        rts

; fig_touch: pixels of you and of a robot met in the last picture (fig_hit): you
; are hit; the shield takes it: the robot is fried
fig_touch:
        lda fig_hit
        beq @rts
        lda #0
        sta fig_hit
        lda px
        sta cx
        lda py
        sta cy
        lda #2
        jsr near_you            ; which one: beside you, else 2 cells away
        bcs :+
        lda #3
        jsr near_you
        bcc @rts
:       stx cur_r
        jsr player_die
        ldx cur_r
        lda sh_took
        beq @rts
        lda #1
        jmp kill_robot
@rts:   rts

; rob_near: robot cur_r wants to (cx, cy), a free cell.  C clear: go (X = cur_r).
; C set: not; A = 0: another robot near, it waits; 1: it is done: both robots
; crash (seldom, the dumb ones more often)
rob_near:
        lda #3
        ldy cur_r
        jsr near_robot
        bcc @you
        jsr random
        cmp #12
        bcs @wait
        ldy cur_r
        lda r_k,y
        tay
        jsr random
        cmp rk_smart,y
        bcc @wait
        lda #1
        jsr kill_robot
        jmp @kill
@wait:  ldx cur_r
        lda #0
        sec
        rts
@you:   ldx cur_r
        clc
        rts
@kill:  ldx cur_r
        lda #1
        jsr kill_robot
        ldx cur_r
        lda #1
        sec
        rts

; step_snd: a cell further: every other cell a footstep, a short quiet tap of
; noise, left and right a little different; never over another sound
step_snd:
        inc pwalk
        lda pwalk
        lsr a
        bcs @rts
        lsr a
        lda s1_t
        ora s2_t
        bne @rts
        lda #200
        bcc :+
        lda #170
:       sta s2_f
        lda #0
        sta s2_d
        lda #$40
        sta s2_n
        lda #1
        sta st_on
        sta s2_t
@rts:   rts

; fig_glide: X = figure, its cell (f_c, f_r), A = its pace (under 20: fast,
; up to 1.6 pixels a frame): moves (d_x, d_y): double pixels, lines
fig_glide:
        sta g_c
        jsr fig_place
        lda d_act,x
        bne @go
        inc d_act,x             ; just come in: there at once
        lda g_sx
        sta d_x,x
        lda g_sy
        sta d_y,x
        lda ticks
        sta d_t,x
        rts
@go:    lda ticks               ; frames since the last time
        tay
        sec
        sbc d_t,x
        cmp #6
        bcc :+
        lda #5
:       sta f_tmp
        lda g_c
        cmp #20
        bcs @slow
        tya
        sta d_t,x
        ldy f_tmp
        lda gl_y,y
        sta g_st
        lda gl_x,y
        jmp @m
@slow:  lda f_tmp
        sta g_st
        lda d_t,x               ; (every other frame: a double pixel)
        lsr a
        sta f_tmp
        tya
        sta d_t,x
        lsr a
        sec
        sbc f_tmp
        and #7
@m:     pha
        lda #8
        sta g_lim
        lda d_y,x
        ldy g_sy
        jsr @one
        sta d_y,x
        pla
        sta g_st
        lda #4
        sta g_lim
        lda d_x,x
        ldy g_sx
        jsr @one
        sta d_x,x
        rts
@one:   sta g_c                 ; A towards Y by g_st, at most g_lim behind
        tya
        sec
        sbc g_c
        beq @same
        bcs @up
        eor #$FF
        adc #1
        jsr @amt
        sta f_tmp
        lda g_c
        sec
        sbc f_tmp
        rts
@up:    jsr @amt
        clc
        adc g_c
        rts
@same:  lda g_c
        rts
@amt:   cmp g_st
        bcc @a                  ; the rest of the way
        sec
        sbc g_lim
        bcc @st
        cmp g_st
        bcs @a
@st:    lda g_st
@a:     rts
gl_y:       .byte 0, 2, 3, 5, 6, 8      ; pixels, double pixels in 0..5 frames
gl_x:       .byte 0, 1, 2, 2, 3, 4

fd_lo:                          ; figure -> its characters' bytes, first char
.repeat NOBJ, I
        .byte <(FIG_CH * 8 + I * 72)
.endrepeat
fd_hi:
.repeat NOBJ, I
        .byte >(FIG_CH * 8 + I * 72)
.endrepeat
fd_ch:
.repeat NOBJ, I
        .byte FIG_CH + I * 9
.endrepeat
        .include "fig.inc"

.segment "BSS"
OL_MAX      = 126
flip_req:   .res 1              ; 1: the hidden screen is ready, 2: the plain one
f_back:     .res 1              ; the hidden screen: 0 A, 1 B
f_busy:     .res 1              ; 1: figures of this picture still to draw
f_i:        .res 1
f_st:       .res 1
fig_new:    .res 1              ; 1: a new room is on the game's screen
row_dirty:  .res 25
d_act:      .res NOBJ           ; the figures: there?, where, when drawn last
d_x:        .res NOBJ
d_y:        .res NOBJ
d_t:        .res NOBJ
ol_n:       .res 2              ; the cells under figures, for each screen
ol_lo:      .res 2 * OL_MAX
ol_hi:      .res 2 * OL_MAX
col_map:    .res 256
ch_map:     .res 256
.segment "CODE"
; fig_blink: the TED does not blink in multicolour mode: the red that blinks (the
; terminal, the last seconds) red and black in turn, its row drawn anew
.assert COL_TERMON = COL_TIME | $80, error, "fig_blink: one blinking colour"
fig_blink:
        lda ticks
        and #15
        bne @rts
        lda ticks
        and #16
        beq :+
        lda #COL_TERMON & $7F
:       sta col_map + COL_TERMON
        lda #1
        ldx f_st
        cpx #3
        beq :+
        ldx it_y                ; the room: the terminal's row
        sta row_dirty,x
@rts:   rts
:       ldx #22                 ; the map: all
:       sta row_dirty + 1,x
        dex
        bpl :-
        rts
