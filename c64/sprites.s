; ----------------------------------------------------------------------
;  sprites.s - the figures: you, the spark and up to 12 robots
;
;  The game logic moves in cells of 8 x 8 pixels.  spr_build (main loop,
;  once per frame) lets the pictures glide after it, 14 x 14 pixels
;  centred on their cells, and lays out the next frame.  The colour of a
;  figure is the colour of its cell in the colour RAM.
;
;  Sprite 0 is you, sprite 1 the spark (if there is one), the others are
;  shared by the robots: sorted by height, each sprite is used again
;  further down (raster interrupt, spr_event).  Too many robots side by
;  side: the ones too much flicker.
; ----------------------------------------------------------------------
O_MAN       = MAXR              ; the objects: robots 0..11, you, the spark
O_SPARK     = MAXR + 1
NOBJ        = MAXR + 2
SPR_PTR     = SCREEN + $3F8
SPR_BASE    = (SPRITES - $4000) / 64
SPR_H       = 21                ; lines until a sprite can be used again
SPR_USED    = 15                ; lines of it that show something
BOTTOM      = 251               ; raster line of the frame interrupt

; spr_snap: all figures stand on their cells at once (a new room)
spr_snap:
        lda #1
        sta sp_snap
        rts

; spr_off: no figures from the next frame on
spr_off:
        lda #0
        sta spr_ready
        ldx sm_back
        sta i_en,x
        sta e_cnt,x
        inc spr_ready
        rts

; laser_gun: while the laser shoots your gun and the counter pulse red
laser_gun:
        jsr weapon_now
        cmp #1
        beq :+
        lda #0
        beq :++
:       lda ticks
        and #8
:       cmp lg_now
        beq @rts
        sta lg_now
        ldx #LG_N - 1
@l:     lda lg_lo,x
        sta ptr
        lda lg_hi,x
        clc
        adc #>SPRITES
        sta ptr+1
        lda lg_off,x
        ldy lg_now
        beq :+
        lda lg_on,x
:       ldy #0
        sta (ptr),y
        dex
        bpl @l
        jsr weapon_now          ; (the machine gun's counter: as it is)
        cmp #2
        beq @rts
        lda #COL_LASER
        ldy lg_now
        beq :+
        lda #1
:       ldx #2
:       sta ATTR + 29,x
        dex
        bpl :-
@rts:   rts
.assert <SPRITES = 0, error, "laser_gun: SPRITES on a page"

spr_build:
        lda #0                  ; (late: a layout not shown yet is made anew)
        sta spr_ready
        jsr laser_gun
        lda game
        cmp #G_PLAY
        beq :+
        cmp #G_DYING
        beq :+
        cmp #G_MAP
        beq :+
        cmp #G_OVER
        bne spr_off
:       ldx sm_back             ; the buffer not on the screen: base 0 / 8
        lda sm_base,x
        sta sm_b
        lda #0
        sta sm_en
        sta sm_mx
        sta sm_ev
        ldx #7
:       sta last_y,x
        dex
        bpl :-
        inc gl_c                ; the pace of the glide: 4/3 pixels a frame
                                ; (you: 8 pixels in 6 frames)
        ldx gl_c
        cpx #3
        bcc :+
        ldx #0
        stx gl_c
:       lda gl_tab,x
        sta gl_fast
        lda rob_period          ; slow robots: 1 pixel a frame
        cmp #20
        lda #1
        bcs :+
        lda gl_fast
:       sta gl_rob
; --- on the map: only you, on your room, walking, blinking white
        lda game
        cmp #G_MAP
        bne @you
        lda m_x
        asl a
        adc m_x
        adc #MAP_X0
        sta cx
        lda m_y
        asl a
        adc #MAP_Y0
        sta cy
        ldy #COL_PLAYER
        lda ticks
        and #16
        beq :+
        ldy #COL_FLASH
:       sty sm_col
        cmp #1                  ; (C: the walking step)
        lda #SPR_BASE + FR_MAN
        adc #0
        sta sm_ptr
        ldx #O_MAN
        jsr obj_snap
        ldy #0
        jsr spr_first
        lda #1
        sta sm_hw0
        jmp @done
; --- you
@you:   lda px
        sta cx
        lda py
        sta cy
        jsr get_cell
        sec
        sbc #CH_PR0
        cmp #6
        bcs @noman              ; (not there: shot, out of the door)
        adc #SPR_BASE + FR_MAN
        sta sm_ptr
        lda (col),y
        sta sm_col
        ldx #O_MAN
        lda gl_fast
        jsr glide
        ldy #0
        jsr spr_first
        lda shield              ; the shield: a ring around you, glowing
        beq @noman
        ldy sm_b
        lda i_p,y
        clc
        adc #FR_RING - FR_MAN
        sta i_p,y
        lda ticks
        and #8
        beq :+
        lda #COL_RING2
        sta i_c,y
:       lda i_x,y               ; (you stand 4 pixels and 3 lines inside
        sec                     ; that picture)
        sbc #4
        sta i_x,y
        bcs :+
        lda sm_mx
        eor #1
        sta sm_mx
:       lda i_y,y
        sec
        sbc #3
        sta i_y,y
@noman: lda #1                  ; the first sprite of the robots
        sta sm_hw0
; --- the spark
        lda sk_on
        beq @nospk
        inc sm_hw0
        lda sk_x
        sta cx
        lda sk_y
        sta cy
        lda sk_was
        bne :+
        ldx #O_SPARK            ; just come in: at the door
        jsr obj_snap
:       lda ticks
        lsr a
        and #3
        clc
        adc #SPR_BASE + FR_SPARK
        sta sm_ptr
        lda #COL_SPARK
        sta sm_col
        ldx #O_SPARK
        lda #1
        jsr glide
        ldy #1
        jsr spr_first
@nospk: lda sk_on
        sta sk_was
; --- the robots: glide, picture, colour
        ldx #MAXR - 1
@rob:   lda r_on,x
        bne :+
        lda #$FF
        sta s_y,x
        jmp @rn
:       lda r_x,x
        sta cx
        lda r_y,x
        sta cy
        jsr get_cell            ; (its colour: grey under EMP)
        lda (col),y
        and #$0F
        sta s_c,x
        lda gl_rob
        jsr glide
        lda d_y,x
        sta s_y,x
        lda r_k,x               ; picture: kind * 8 + eye * 2 + legs
        asl a
        asl a
        sta sm_ptr
        ldy #3                  ; the eye: off under EMP, else it looks
        lda emp_t               ; at you
        bne @eye
        ldy #0
        lda r_x,x
        cmp px
        beq @mid
        bcs @eye
        iny
@mid:   iny
@eye:   tya
        ora sm_ptr
        asl a
        sta sm_ptr
        lda d_xl,x
        clc
        adc d_y,x
        lsr a
        lsr a
        and #1
        ora sm_ptr
        clc
        adc #SPR_BASE
        sta s_p,x
@rn:    dex
        bpl @rob
        lda #0
        sta sp_snap
; --- sorted by height (insertion sort: mostly sorted already)
        ldx #1
@s1:    lda s_ord,x
        sta sm_i
        tay
        lda s_y,y
        sta sm_y
        stx sm_x
@s2:    ldy s_ord-1,x
        lda s_y,y
        cmp sm_y
        bcc @s3
        beq @s3
        tya
        sta s_ord,x
        dex
        bne @s2
@s3:    lda sm_i
        sta s_ord,x
        ldx sm_x
        inx
        cpx #MAXR
        bne @s1
; --- shared out to the sprites
        lda ticks               ; too many side by side: every other frame
        and #1                  ; the first of them stays away instead
        bne :+
        lda #$FF
        sta ov_rob
:       lda sm_hw0
        sta sm_hw
        lda #0
        sta sm_i
@put:   ldx sm_i
        ldy s_ord,x
        lda s_y,y
        cmp #$FF
        beq @done
        cpy ov_rob
        beq @pn
        tya
        tax                     ; X = robot
        lda s_p,x
        sta sm_ptr
        lda s_c,x
        sta sm_col
        ldy sm_hw
        lda last_y,y
        bne @again
        jsr spr_first
        jmp @next
@again: clc
        adc #SPR_H
        bcs @over
        cmp d_y,x
        beq :+
        bcs @over
:       jsr spr_again
@next:  ldy sm_hw
        iny
        cpy #8
        bcc :+
        ldy sm_hw0
:       sty sm_hw
@pn:    inc sm_i
        lda sm_i
        cmp #MAXR
        bne @put
        beq @done
@over:  lda last_r,y            ; no sprite free
        sta ov_rob
        jmp @pn
@done:  ldx sm_back
        lda sm_en
        sta i_en,x
        lda sm_mx
        sta i_mx,x
        lda sm_ev
        sta e_cnt,x
        ldy sm_hw0
        lda mc_tab,y
        sta i_mc,x
        lda #1
        sta spr_ready
        rts

; spr_first: Y = sprite, X = object: its picture at the top of the frame
spr_first:
        lda d_y,x
        sta last_y,y
        txa
        sta last_r,y
        lda bit_tab,y
        ora sm_en
        sta sm_en
        lda d_xh,x
        beq :+
        lda bit_tab,y
        ora sm_mx
        sta sm_mx
:       tya
        clc
        adc sm_b
        tay
        lda d_xl,x
        sta i_x,y
        lda d_y,x
        sta i_y,y
        lda sm_ptr
        sta i_p,y
        lda sm_col
        sta i_c,y
        rts

; spr_again: Y = sprite, X = robot: used again below its last figure
spr_again:
        sty sm_y
        lda sm_ev
        clc
        adc sm_b
        tay
        inc sm_ev
        lda sm_y
        sta e_hw,y
        lda d_xl,x
        sta e_x,y
        lda d_xh,x
        sta e_xh,y
        lda d_y,x
        sta e_y,y
        lda sm_ptr
        sta e_p,y
        lda sm_col
        sta e_c,y
        stx sm_x
        ldx sm_y
        lda last_y,x
        clc
        adc #SPR_USED + 1
        sta e_line,y
        ldy sm_x
        lda d_y,y
        sta last_y,x
        tya
        sta last_r,x
        ldx sm_x
        rts

; obj_target: the place of a figure on (cx, cy): gl_x (2), gl_y
obj_target:
        lda cx
        asl a
        asl a
        asl a                   ; (cx < 40: the carry is bit 8)
        sta gl_x
        lda #0
        rol a
        sta gl_x+1
        lda gl_x
        clc
        adc #21
        sta gl_x
        bcc :+
        inc gl_x+1
:       lda cy
        asl a
        asl a
        asl a
        clc
        adc #47
        sta gl_y
        rts

; obj_snap: X = object: onto (cx, cy) at once
obj_snap:
        jsr obj_target
        lda gl_x
        sta d_xl,x
        lda gl_x+1
        sta d_xh,x
        lda gl_y
        sta d_y,x
        rts

; glide: X = object, A = pixels: towards (cx, cy); never more than 8 pixels
; (a cell) behind it.  Keeps X
glide:
        sta gl_n
        lda sp_snap
        bne obj_snap
        jsr obj_target
        lda gl_x                ; right or left?
        sec
        sbc d_xl,x
        sta gl_d
        lda gl_x+1
        sbc d_xh,x
        bcs @right
        lda gl_d
        eor #$FF
        clc
        adc #1
        jsr gl_step
        sta gl_d
        lda d_xl,x
        sec
        sbc gl_d
        sta d_xl,x
        bcs @y
        dec d_xh,x
        jmp @y
@right: lda gl_d
        beq @y
        jsr gl_step
        clc
        adc d_xl,x
        sta d_xl,x
        bcc @y
        inc d_xh,x
@y:     lda gl_y
        sec
        sbc d_y,x
        beq @rts
        bcs @down
        eor #$FF
        adc #1
        jsr gl_step
        sta gl_d
        lda d_y,x
        sec
        sbc gl_d
        sta d_y,x
        rts
@down:  jsr gl_step
        clc
        adc d_y,x
        sta d_y,x
@rts:   rts

; gl_step: A = pixels to go -> A = pixels now
gl_step:
        cmp gl_n
        bcc @rts                ; the rest of the way
        cmp #9
        bcc @n
        sbc #8                  ; (C set) too far behind
        cmp gl_n
        bcs @rts
@n:     lda gl_n
@rts:   rts

; ----------------------------------------------------------------------
;  interrupt
; ----------------------------------------------------------------------
; spr_top: at the bottom of the screen: the new layout, its first sprites
spr_top:
        lda spr_ready
        beq @same
        lda #0
        sta spr_ready
        lda sm_back             ; the buffers change places
        sta sm_front
        eor #1
        sta sm_back
@same:  ldx sm_front
        lda i_mx,x
        sta $D010
        lda i_mc,x
        sta $D01C
        lda i_en,x
        sta $D015
        lda sm_base,x
        sta ev_i
        clc
        adc e_cnt,x
        sta ev_end
        ldy ev_i
.repeat 8, I
        lda i_x + I,y
        sta $D000 + I * 2
        lda i_y + I,y
        sta $D001 + I * 2
        lda i_p + I,y
        sta SPR_PTR + I
        lda i_c + I,y
        sta $D027 + I
.endrepeat
        jmp ev_next

; spr_event: a sprite is used again; then the next line to interrupt at
spr_event:
        ldx ev_i
        ldy e_hw,x
        lda e_p,x
        sta SPR_PTR,y
        lda e_c,x
        sta $D027,y
        lda e_xh,x
        beq :+
        lda $D010
        ora bit_tab,y
        bne :++
:       lda bit_tab,y
        eor #$FF
        and $D010
:       sta $D010
        tya
        asl a
        tay
        lda e_x,x
        sta $D000,y
        lda e_y,x
        sta $D001,y
        inc ev_i
ev_next:
        ldx ev_i
        cpx ev_end
        beq @bottom
        lda e_line,x
        sec
        sbc #3
        ldy $D012
        cpy #BOTTOM - 1         ; (still at the bottom of the last frame)
        bcs @wait
        cmp $D012
        bcc spr_event           ; due already
@wait:  lda e_line,x
        sta $D012
        rts
@bottom:
        lda #BOTTOM
        sta $D012
        rts

sm_base:    .byte 0, 8
gl_tab:     .byte 1, 1, 2
bit_tab:    .byte 1, 2, 4, 8, 16, 32, 64, 128
mc_tab:     .byte $FF, $FF, $FD     ; multicolour: all but the spark (sprite 1)

.segment "BSS"
sp_snap:    .res 1
spr_ready:  .res 1              ; 1: a new layout waits for the interrupt
sm_back:    .res 1              ; the buffer being filled, the one shown
sm_front:   .res 1
sm_b:       .res 1
sm_en:      .res 1
sm_mx:      .res 1
sm_ev:      .res 1
sm_ptr:     .res 1
sm_col:     .res 1
sm_hw0:     .res 1
sm_hw:      .res 1
sm_i:       .res 1
sm_x:       .res 1
sm_y:       .res 1
sk_was:     .res 1
lg_now:     .res 1              ; laser_gun: 0 the plain gun, 8 the red one
ov_rob:     .res 1
gl_c:       .res 1
gl_fast:    .res 1
gl_rob:     .res 1
gl_n:       .res 1
gl_d:       .res 1
gl_x:       .res 2
gl_y:       .res 1
ev_i:       .res 1
ev_end:     .res 1
last_y:     .res 8
last_r:     .res 8
d_xl:       .res NOBJ           ; the pictures: where they are now
d_xh:       .res NOBJ
d_y:        .res NOBJ
s_y:        .res MAXR           ; the robots: height ($FF: none), picture,
s_p:        .res MAXR           ; colour, their order
s_c:        .res MAXR
s_ord:      .res MAXR
i_en:       .res 2              ; two layouts: the sprites at the top,
i_mx:       .res 2
i_mc:       .res 2
e_cnt:      .res 2
i_x:        .res 16
i_y:        .res 16
i_p:        .res 16
i_c:        .res 16
e_line:     .res 16             ; and the ones used again
e_hw:       .res 16
e_x:        .res 16
e_xh:       .res 16
e_y:        .res 16
e_p:        .res 16
e_c:        .res 16
.segment "CODE"
