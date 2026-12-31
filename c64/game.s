; ----------------------------------------------------------------------
;  game.s - the game, from the Plus/4 version (vezerk.s): rooms, player,
;  robots, shots, the mission.  The figures are characters in the screen
;  memory as there, only empty ones: sprites.s draws them
; ----------------------------------------------------------------------
; frame_wait: the next step; when the last one took too long: at once (up to 3
; are made good, so the game keeps its pace: an NTSC frame is short)
frame_wait:
        lda fw_last
:       cmp ticks
        beq :-
        inc fw_last
        lda ticks
        sec
        sbc fw_last
        cmp #4
        bcc :+
        lda ticks
        sta fw_last
:       rts

; random: 16-bit xorshift (7, 9, 8); A = new high byte (keeps X, Y)
random:
        lda rnd+1
        lsr a
        lda rnd
        ror a
        eor rnd+1
        sta rnd+1
        ror a
        eor rnd
        sta rnd
        eor rnd+1
        sta rnd+1
        rts

; rand_n: A = n -> A = 0..n-1 (keeps X, Y)
rand_n:
        sta rn_n
        jsr random
        sta rn_r
        lda #8
        sta rn_c
        lda #0
        lsr rn_r
@l:     bcc :+
        clc
        adc rn_n
:       ror a
        ror rn_r
        dec rn_c
        bne @l
        rts

; cell_ptr: Y = row -> scr (chars), col (attributes); keeps X, Y
cell_ptr:
        lda row_lo,y
        sta scr
        sta col
        lda row_hi,y
        sta scr+1
        eor #(>SCREEN) ^ (>ATTR)
        sta col+1
        rts

; get_cell: A = char at (cx, cy); scr / col on the row, Y = cx; keeps X
get_cell:
        ldy cy
        jsr cell_ptr
        ldy cx
        lda (scr),y
        rts

; put_cell: A = char at (cx, cy) in colour pcol; keeps X
put_cell:
        pha
        ldy cy
        jsr cell_ptr
        ldy cx
        pla
        sta (scr),y
        lda pcol
        sta (col),y
        rts

; print_at: ptr2 = text ($FF ends), X = column, Y = row, A = colour
print_at:
        sta pcol
        jsr cell_ptr
        txa
        clc
        adc scr
        sta scr
        sta col
        bcc :+
        inc scr+1
        inc col+1
:       ldy #0
@l:     lda (ptr2),y
        cmp #$FF
        beq @rts
        sta (scr),y
        lda pcol
        sta (col),y
        iny
        bne @l
@rts:   rts

; put_bcd: A = BCD byte as two digits at (scr),y, colour pcol; Y += 2
put_bcd:
        pha
        lsr a
        lsr a
        lsr a
        lsr a
        ora #$30
        sta (scr),y
        lda pcol
        sta (col),y
        iny
        pla
        and #$0F
        ora #$30
        sta (scr),y
        lda pcol
        sta (col),y
        iny
        rts

clear_screen:
        ldx #0
:       lda #32
        sta SCREEN,x
        sta SCREEN+$100,x
        sta SCREEN+$200,x
        sta SCREEN+$2E8,x
        lda #COL_TEXT
        sta ATTR,x
        sta ATTR+$100,x
        sta ATTR+$200,x
        sta ATTR+$2E8,x
        inx
        bne :-
        rts

; clear_row: Y = row (keeps Y)
clear_row:
        jsr cell_ptr
        sty tmp+3
        ldy #39
:       lda #32
        sta (scr),y
        lda #COL_TEXT
        sta (col),y
        dey
        bpl :-
        ldy tmp+3
        rts

; common_frame: once per TV frame in every state
common_frame:
        jsr sp_update
        jsr msg_update
        jsr sp_active           ; effects quieter while the robots talk
        beq :+
        lda #SAY_GAP
        sta say_gap
        lda #8
        bne @vol
:       lda say_gap             ; (frames of silence still to keep)
        beq :+
        dec say_gap
:       lda #13
@vol:   sta sfx_vol
        jsr wall_glow
        lda ticks
        and #7
        bne @rts
        lda ticks               ; robot shot: frame (ticks / 8) & 7
        and #$38
        tax
        ldy #0
:       lda rb_anim,x
        sta CHARSET + CH_RB * 8,y
        inx
        iny
        cpy #8
        bne :-
@rts:   rts

; wall_glow: the walls glow slowly (title and game): the wall chars get
; the colour of glow_tab (16 steps of 8 frames); WG_ROWS rows per frame,
; so a pass over the screen takes 13 frames; the door keeps its red
WG_ROWS = 2
wall_glow:
        lda ticks
        lsr a
        lsr a
        lsr a
        and #15
        tax
        lda glow_tab,x
        sta wg_col
        lda #WG_ROWS
        sta wg_n
@row:   ldy wg_row
        lda row_lo,y
        sta ptr
        sta ptr2
        lda row_hi,y
        sta ptr+1
        eor #(>SCREEN) ^ (>ATTR)
        sta ptr2+1
        ldy #39
@cell:  lda (ptr),y             ; a wall char (CH_WALL .. CH_WALL + 15)?
        and #$F0
        cmp #CH_WALL
        bne @next
        lda (ptr2),y            ; (colour RAM: only 4 bits)
        and #$0F
        cmp #COL_DOOR
        beq @next
        lda wg_col
        sta (ptr2),y
@next:  dey
        bpl @cell
        ldy wg_row
        iny
        cpy #25
        bcc :+
        ldy #0
:       sty wg_row
        dec wg_n
        bne @row
        rts
.assert CH_WALL & 15 = 0, error, "wall_glow: CH_WALL must be a multiple of 16"

; ======================================================================
;  subtitles (row 24) and sentences
; ======================================================================
; The words go into sub_line, a copy of the row, and from there onto the
; screen.  A message (msg_begin) has the row to itself for msg_t frames;
; then the words come back (msg_update).  So the two never mix.
sub_clear:
        lda sub_x
        sta sub_pos
        ldx #39
        lda #32
:       sta sub_line,x
        dex
        bpl :-
; sub_show: sub_line onto the screen (not while a message is shown)
sub_show:
        lda msg_t
        bne @rts
        ldx #39
:       lda sub_line,x
        sta SCREEN + ROW_SUB * 40,x
        lda #COL_SUB
        sta ATTR + ROW_SUB * 40,x
        dex
        bpl :-
@rts:   rts

; sub_word: A = word: its name at sub_pos (an announcer phrase: its line
; on the briefing page lights up instead)
sub_word:
.if ANN_N > 0
        cmp #ANN_BASE
        bcc :+
        jmp ann_hl
:
.endif
        tax
        lda wn_lo,x
        sta ptr2
        lda wn_hi,x
        sta ptr2+1
        ldy #0
        lda (ptr2),y
        sta sw_len
        clc
        adc sub_pos
        cmp #41
        bcc :+
        lda #0
        sta sub_x
        jsr sub_clear
:       ldx sub_pos
        ldy #1
@l:     lda (ptr2),y
        sta sub_line,x
        inx
        iny
        dec sw_len
        bne @l
        inx
        stx sub_pos
        lda #90
        sta sub_timer
        jmp sub_show

; msg_begin: A = frames: the row for a message (print it next); the
; words wait in sub_line.  Uses A, X only
msg_begin:
        sta msg_t
        ldx #39
        lda #32
:       sta SCREEN + ROW_SUB * 40,x
        dex
        bpl :-
        rts

; msg_update: once per frame: the message's time over: the words back
msg_update:
        lda msg_t
        beq @rts
        dec msg_t
        bne @rts
        jmp sub_show
@rts:   rts

; say_set: A = sentence set: a random template of it, groups filled in
; at random, queued behind a subtitle mark (centred)
say_set:
        tax
        lda set_lo,x
        sta ptr2
        lda set_hi,x
        sta ptr2+1
        ldy #0
        lda (ptr2),y            ; number of templates
        jsr rand_n
        asl a
        tay
        iny
        lda (ptr2),y
        pha
        iny
        lda (ptr2),y
        sta ptr2+1
        pla
        sta ptr2
        lda #0
        sta sb_n
        sta sb_len
        tay
@l:     sty sb_i
        lda (ptr2),y
        cmp #$FF
        beq @done
        cmp #$80
        bcc @w
        and #$7F                ; group: one of its words
        tax
        lda grp_lo,x
        sta ptr
        lda grp_hi,x
        sta ptr+1
        ldy #0
        lda (ptr),y
        jsr rand_n
        tay
        iny
        lda (ptr),y
@w:     ldx sb_n
        sta say_buf,x
        inc sb_n
        tax
        lda wn_lo,x
        sta ptr
        lda wn_hi,x
        sta ptr+1
        ldy #0
        lda (ptr),y
        sec                     ; length + 1 (space)
        adc sb_len
        sta sb_len
        ldy sb_i
        iny
        cpy #16
        bne @l
@done:  lda sp_qhead            ; room for the whole sentence in the queue
        clc                     ; (free: head - tail - 1)?  Else dropped
        sbc sp_qtail
        and #63
        sec
        sbc #2                  ; (the mark, the column)
        bcc @rts
        cmp sb_n
        bcc @rts
        lda #41                 ; column: (40 - text length) / 2
        sec
        sbc sb_len
        lsr a
        sta tmp
        lda #SP_MARK
        jsr sp_push
        lda tmp
        jsr sp_push
        ldx #0
@q:     cpx sb_n
        beq @rts
        lda say_buf,x
        jsr sp_push
        inx
        bne @q
@rts:   rts

; say_idle: A = set, only if the robots have been silent for a while
SAY_GAP     = 150               ; frames
say_idle:
        pha
        jsr sp_active
        ora say_gap
        bne :+
        pla
        jmp say_set
:       pla
        rts
; ======================================================================
;  game
; ======================================================================
game_start:
        jsr sid_quiet
        lda #0
        sta score
        sta score+1
        sta score+2
        sta mission
        sta laser
        sta mg
        sta mg_h
        sta weapon
        sta shield
        lda #1
        sta mission_bcd
        lda #3
        sta lives
        jsr sp_flush
        lda #1                  ; "coins detected in pocket": in the first
        sta say_coins           ; room (the briefing page: the announcer)
; new_mission: a new base, you at its entrance; the briefing first
new_mission:
        jsr gen_map
        lda #0
        sta alert
        sta alert_say
        sta map_all
        sta t_bank
        lda #ENT_X
        sta m_x
        lda #ENT_Y
        sta m_y
        lda #ENT_I
        sta m_i
        lda #1                  ; in through the outside door (bottom)
        sta entry_side
        jsr brief_draw
        lda #G_BRIEF
        sta game
play:
        ldx #$FF
        txs
@loop:  jsr frame_wait
        jsr read_input
        jsr common_frame
        jsr read_m
.ifdef CHEAT
        jsr read_t
.endif
        jsr @state
        jsr spr_build           ; the sprites of the next frame
.ifdef AUTO
        jsr auto_show
.endif
        jmp @loop
@state: lda game                ; the routine of the state
        asl a
        tax
        lda g_vec+1,x
        pha
        lda g_vec,x
        pha
        rts
g_vec:  .word over_frame-1, play_frame-1, dying_frame-1, exit_frame-1
        .word over_frame-1, map_frame-1, brief_frame-1, win_frame-1

play_frame:
        lda key_m               ; M: the map
        beq :+
        jmp map_open
:
.ifdef CHEAT
        lda key_t               ; T (tester): into the terminal room, after
        beq :+                  ; the data theft into the entrance room
        jmp cheat_goal
:
.endif
        jsr player_update
        lda game
        cmp #G_PLAY
        bne @rts
        jsr inv_update
        jsr pbullets_update
        jsr rbullets_update
        jsr emp_update
        lda emp_t               ; EMP: the robots stand still
        bne :+
        jsr robots_update
:       jsr spark_update
        jsr expl_update
        jsr laser_update
        jsr room_timers
        jsr esc_update
@rts:   rts

; read_m: key_m = 1 in the frame the M key goes down (m_old: held)
read_m:
        lda #0
        sta key_m
        lda #$EF                ; keyboard row 4: M = bit 4
        jsr key_row
        and #$10
        beq @up
        lda m_old
        bne @rts
        inc key_m
        lda #1
        sta m_old
        rts
@up:    lda #0
        sta m_old
@rts:   rts

.ifdef CHEAT
; read_t (tester): key_t = 1 in the frame the T key goes down
read_t:
        lda #0
        sta key_t
        lda #$FB                ; keyboard row 2: T = bit 6
        jsr key_row
        and #$40
        beq @up
        lda t_old
        bne @rts
        inc key_t
        lda #1
        sta t_old
        rts
@up:    lda #0
        sta t_old
@rts:   rts

; cheat_goal (tester, T in the game): straight into the room of the next
; goal - the terminal room; after the data theft the last room, the
; entrance (out through its outside door) - in through its first door;
; no robots in there
cheat_goal:
        ldx m_i                 ; the robots left here stay
        lda robots_left
        sta m_rob,x
        ldx #ENT_I
        lda alert
        bne @found
        ldx #MAP_N - 1
@find:  lda m_item,x
        cmp #IT_TERM
        beq @found
        dex
        bpl @find
        rts
@found: stx m_i
        lda #0
        sta m_rob,x
        txa                     ; column, row
        ldy #0
@div:   cmp #MAP_W
        bcc @col
        sbc #MAP_W
        iny
        bne @div
@col:   sta m_x
        sty m_y
        ldy #0                  ; the first door
@door:  lda m_conn,x
        and dir_bit,y
        bne @in
        iny
        cpy #3
        bne @door
@in:    sty entry_side
        lda #4
        jsr sfx_play
        jmp room_start
.endif

; ----------------------------------------------------------------------
;  the mission: briefing, terminal, countdown, way out
; ----------------------------------------------------------------------
brief_draw:
        jsr sp_quiet            ; no robot on the briefing page: silence,
        lda #0                  ; the subtitle row empty
        sta msg_t
        sta sub_x
        sta sub_timer
        jsr sub_clear
        jsr clear_room
        jsr draw_status
        PRINT t_mission, t_mission_X, 3, 7    ; "YOUR MISSION"
        PRINT t_b1, t_b1_X, 5, COL_TEXT
        PRINT t_b2, t_b2_X, 6, COL_TEXT
        PRINT t_b3, t_b3_X, 7, 10
        PRINT t_b4, t_b4_X, 9, 3
        PRINT t_bbon, 5, 11, COL_TEXT
        PRINT t_blas, 15, 11, COL_TEXT
        PRINT t_blife, 25, 11, COL_TEXT
        PRINT t_bmap, 34, 11, COL_TEXT
        PRINT t_bemp, 5, 13, COL_TEXT
        PRINT t_bshld, 15, 13, COL_TEXT
        PRINT t_btime, 25, 13, COL_TEXT
        PRINT t_bgun, 34, 13, COL_TEXT
        ldx #BRIEF_N - 1        ; the power-ups before their names
@icon:  ldy brief_iy,x
        jsr cell_ptr
        ldy brief_it,x
        lda it_char,y
        pha
        lda it_col,y
        ldy brief_ix,x
        sta (col),y
        pla
        sta (scr),y
        dex
        bpl @icon
        PRINT t_b5, t_b5_X, 15, 10             ; each in its power-up's
        PRINT t_b7, t_b7_X, 16, COL_IMAP        ; colour
        PRINT t_b8, t_b8_X, 17, COL_IEMP
        PRINT t_b9, t_b9_X, 18, COL_SHIELD
        PRINT t_b10, t_b10_X, 19, COL_ITIME
        PRINT t_b11, t_b11_X, 20, COL_GUN
        PRINT t_b6, t_b6_X, 21, COL_TEXT
        PRINT t_press, t_press_X, 23, 2
.if ANN_N > 0
        jmp ann_start           ; (rows and columns: ann_cells, gen_vezerk.py)
.else
        rts
.endif
BRIEF_N     = 8
brief_ix:   .byte 3, 13, 23, 32, 3, 13, 23, 32  ; the icons: columns,
brief_iy:   .byte 11, 11, 11, 11, 13, 13, 13, 13 ; rows, what (it_char):
brief_it:   .byte 0, 1, 2, 4, 5, 6, 7, 8        ; bonus, laser, life, map,
                                                ; EMP, shield, time, gun

brief_frame:
        lda fire_new
        beq @rts
        lda #0
        sta fire_new
.if ANN_N > 0
        jsr ann_stop
.endif
        jmp room_start
@rts:   rts


; clear_room: rows 1..23
clear_room:
        ldy #ROW_TOP
:       jsr clear_row
        iny
        cpy #ROW_BOT + 1
        bne :-
        rts

; term_touch: the player at the terminal: the data, the self-destruct
; (the countdown, the alarm: all rooms full of robots again)
term_touch:
        lda alert
        bne @rts
        lda #1
        sta alert
        ldx #MAP_N - 1
        lda #$FF
:       sta m_rob,x
        dex
        bpl :-
        lda #$10                ; the data: 1000 points
        jsr add_score_100
        jsr esc_start
        jsr draw_status
        jsr draw_item           ; the terminal: red, blinking
        jsr sp_flush
        lda #150
        jsr msg_begin
        PRINT t_data, t_data_X, ROW_SUB, 10
        lda #150                ; the robots: "INTRUDER ALERT", when the
        sta alert_say           ; message is gone
        lda #9
        jsr sfx_play
        lda #60
        sta flash
        lda #10
        sta flash_col
@rts:   rts

; esc_start: the time to escape: 0:30, 0:15 more for each room of the
; shortest way out (at most 9 minutes)
esc_start:
        lda #0
        sta esc_m
        lda #ESC_BASE
        sta esc_s
        lda #50
        sta esc_f
        ldx m_i
        ldy m_dist,x
        beq @rts
        sed
@add:   lda esc_m
        cmp #9
        bcs @done
        lda esc_s
        clc
        adc #ESC_ROOM
        cmp #$60
        bcc :+
        sbc #$60
        inc esc_m               ; (0..9: the same in BCD)
:       sta esc_s
        dey
        bne @add
@done:  cld
@rts:   ldy t_bank              ; time capsules taken before the alarm:
        beq @x                  ; 20 seconds more each
@tb:    lda #$20
        jsr esc_add
        dey
        bne @tb
        sty t_bank
@x:     rts

; esc_add: A = seconds more to escape (BCD, below $60); at most 9:59
; (keeps X, Y)
esc_add:
        sed
        clc
        adc esc_s
        cmp #$60
        bcc :+
        sbc #$60                ; (C set)
        inc esc_m               ; (0..9: the same in BCD)
:       sta esc_s
        cld
        lda esc_m
        cmp #10
        bcc :+
        lda #9
        sta esc_m
        lda #$59
        sta esc_s
:       rts

; esc_dec: one second less (BCD m:ss); C set: the time was up already
esc_dec:
        lda esc_s
        ora esc_m
        bne :+
        sec
        rts
:       sed
        lda esc_s
        sec
        sbc #1
        bcs :+
        lda esc_m
        sbc #0
        sta esc_m
        lda #$59
:       sta esc_s
        cld
        clc
        rts

; esc_update: once per frame in the game: the countdown; at 0:00 the
; base goes up.  The robots' alarm call comes a little after the terminal
esc_update:
        lda alert
        beq @rts
        lda alert_say
        beq :+
        dec alert_say
        bne :+
        lda #SET_ALERT
        jsr say_set
:       dec esc_f
        bne @rts
        lda #50
        sta esc_f
        jsr esc_dec
        bcs base_boom
        jsr draw_timer
        lda esc_m               ; the last 10 seconds: ticks
        bne @rts
        lda esc_s
        cmp #$11
        bcs @rts
        lda #11
        jmp sfx_play
@rts:   rts

; base_boom: too late: the base explodes with you inside (explosions on
; free cells, not on the rows of the text)
base_boom:
        lda #3
        jsr sfx_play
        lda #120
        sta flash
        lda #10
        sta flash_col
        lda px                  ; you first
        sta cx
        lda py
        sta cy
        jsr expl_add
        lda #MAXEX - 1
        sta tmp+3
        lda #60                 ; tries
        sta tmp+2
@ex:    dec tmp+2
        beq @text
        lda #38
        jsr rand_n
        clc
        adc #1
        sta cx
        lda #14                 ; rows 2..8 and 15..21
        jsr rand_n
        clc
        adc #2
        cmp #9
        bcc :+
        adc #5                  ; (C set: + 6)
:       sta cy
        jsr get_cell
        cmp #32
        bne @ex
        jsr expl_add
        dec tmp+3
        bne @ex
@text:  PRINT t_boom, t_boom_X, 10, 10
        jmp game_over

; mission_win: out through the entrance with the self-destruct on
mission_win:
        lda #G_WIN
        sta game
        lda #0
        sta g_timer
        sta fire_new
        jsr clear_room
        PRINT t_win, t_win_X, 9, 13
        PRINT t_tbon, WIN_TX, WIN_TY, COL_TEXT
        jsr win_time
        lda #5
        jsr sfx_play
        lda #30
        sta flash
        lda #13
        sta flash_col
        rts

; win_frame: the time left counts down, 10 points a second; then the
; next mission (harder robots)
win_frame:
        lda g_timer
        bne @wait
        jsr esc_dec
        bcs @counted
        jsr draw_timer
        jsr win_time
        lda #$10
        jsr add_score
        lda #11
        jmp sfx_play
@counted:
        lda #150
        sta g_timer
        rts
@wait:  lda fire_new
        bne @next
        dec g_timer
        bne @rts
@next:  lda #0
        sta fire_new
        lda mission             ; difficulty: up to 3 (+ 6 levels)
        cmp #3
        bcs :+
        inc mission
:       sed
        lda mission_bcd
        clc
        adc #1
        sta mission_bcd
        cld
        jmp new_mission
@rts:   rts

; win_time: the time left after "TIME BONUS" (row WIN_TY)
WIN_TX = 13                             ; "TIME BONUS m:ss", centred
WIN_TY = 12
win_time:
        ldy #WIN_TY
        jsr cell_ptr
        ldy #WIN_TX + 11
        jmp put_time

; ----------------------------------------------------------------------
;  the base: 10 x 10 rooms
; ----------------------------------------------------------------------
; gen_map: a new base.  The doors: a spanning tree (depth first from the
; entrance) and N_LOOPS more; the distances from the entrance; the
; terminal in the farthest room; the power-ups in other rooms
gen_map:
        lda rnd                 ; the layouts of the rooms come from here
        sta map_seed
        lda rnd+1
        sta map_seed+1
        ldx #MAP_N - 1
:       lda #0
        sta m_conn,x
        sta m_item,x
        sta m_flag,x
        lda #$FF
        sta m_rob,x
        sta m_dist,x
        dex
        bpl :-
        ldx #ENT_I              ; the tree: m_flag 1 = in it; m_stack
        stx m_stack
        lda #1
        sta m_flag,x
        sta gm_sp
@dfs:   ldy gm_sp
        beq @loops
        ldx m_stack-1,y         ; the room on top: its neighbours not in
        stx gm_c                ; the tree yet
        lda #0
        sta gm_n
        ldy #3
@nb:    ldx gm_c
        jsr room_nb
        bcs @nn
        lda m_flag,x
        bne @nn
        tya
        ldx gm_n
        sta gm_d,x
        inc gm_n
@nn:    dey
        bpl @nb
        lda gm_n
        bne @go
        dec gm_sp               ; none: back one room
        jmp @dfs
@go:    jsr rand_n              ; one of them, by chance: a door, on there
        tax
        ldy gm_d,x
        ldx gm_c
        jsr link_rooms
        lda #1
        sta m_flag,x
        txa
        ldy gm_sp
        sta m_stack,y
        inc gm_sp
        jmp @dfs
@loops: lda #N_LOOPS            ; more doors: loops, other ways
        sta gm_n
@lp:    lda #MAP_N
        jsr rand_n
        tax
        lda #4
        jsr rand_n
        tay
        jsr link_rooms
        dec gm_n
        bne @lp
        ldx #ENT_I              ; distances (breadth first; m_stack: the
        lda #0                  ; queue, gm_c its head, gm_sp its end)
        sta m_dist,x
        stx m_stack
        sta gm_c
        lda #1
        sta gm_sp
@bfs:   ldy gm_c
        cpy gm_sp
        beq @far
        ldx m_stack,y
        inc gm_c
        stx gm_r0
        ldy #3
@bn:    ldx gm_r0
        lda m_conn,x
        and dir_bit,y
        beq @bx
        jsr room_nb
        lda m_dist,x
        cmp #$FF
        bne @bx
        stx gm_r1
        ldx gm_r0
        lda m_dist,x
        clc
        adc #1
        ldx gm_r1
        sta m_dist,x
        txa
        ldx gm_sp
        sta m_stack,x
        inc gm_sp
@bx:    dey
        bpl @bn
        jmp @bfs
@far:   ldx m_stack + MAP_N - 1 ; found last: the farthest room
        lda #IT_TERM
        sta m_item,x
@map:   lda #MAP_N              ; the map: 3..8 rooms from the entrance, so
        jsr rand_n              ; it helps early
        tay
        lda m_dist,y
        cmp #3
        bcc @map
        cmp #9
        bcs @map
        lda m_item,y
        bne @map
        lda #IT_MAP
        sta m_item,y
        ldx #0                  ; the power-ups: not at the entrance, one
@items: lda it_list,x           ; in a room
        beq @done
        sta gm_n
@pick:  lda #MAP_N
        jsr rand_n
        tay
        cpy #ENT_I
        beq @pick
        lda m_item,y
        bne @pick
        lda gm_n
        sta m_item,y
        inx
        bne @items
@done:  ldx #MAP_N - 1          ; nothing seen yet
        lda #0
:       sta m_flag,x
        dex
        bpl :-
        rts
it_list:    .byte IT_BONUS, IT_BONUS, IT_BONUS, IT_BONUS, IT_BONUS, IT_BONUS
            .byte IT_BONUS, IT_BONUS, IT_LASER, IT_LASER, IT_LASER, IT_LASER
            .byte IT_LIFE, IT_LIFE, IT_EMP, IT_EMP, IT_EMP
            .byte IT_SHIELD, IT_SHIELD, IT_TIME, IT_TIME
            .byte IT_GUN, IT_GUN, IT_GUN, IT_GUN, 0

; room_nb: X = room, Y = direction -> C clear: X = the room that way;
; C set: the edge of the base (X kept).  Keeps Y
room_nb:
        txa
        cpy #1
        bcc @up
        beq @down
        jsr room_col
        cpy #2
        beq @left
        cmp #MAP_W - 1
        bcs @edge
        inx
        clc
        rts
@left:  cmp #1
        bcc @edge
        dex
        clc
        rts
@up:    sec
        sbc #MAP_W
        bcc @edge
        tax
        clc
        rts
@down:  clc
        adc #MAP_W
        cmp #MAP_N
        bcs @edge
        tax
        rts
@edge:  sec
        rts

; room_col: A = room -> A = its column (keeps X, Y)
room_col:
        sec
:       sbc #MAP_W
        bcs :-
        adc #MAP_W
        rts

; link_rooms: X = room, Y = direction: a door there and back (X = the
; other room, C clear); C set: the edge, nothing
link_rooms:
        stx gm_r0
        jsr room_nb
        bcs @rts
        lda m_conn,x
        ora dir_obit,y
        sta m_conn,x
        stx gm_r1
        ldx gm_r0
        lda m_conn,x
        ora dir_bit,y
        sta m_conn,x
        ldx gm_r1
        clc
@rts:   rts

; map_open: M in the game: the map (the room under it kept in save_scr /
; save_col; the game waits).  map_frame: M or fire again: back
map_open:
        ldx #0
:       lda SCREEN + 40,x
        sta save_scr,x
        lda SCREEN + 40 + 230,x
        sta save_scr + 230,x
        lda SCREEN + 40 + 460,x
        sta save_scr + 460,x
        lda SCREEN + 40 + 690,x
        sta save_scr + 690,x
        lda ATTR + 40,x
        sta save_col,x
        lda ATTR + 40 + 230,x
        sta save_col + 230,x
        lda ATTR + 40 + 460,x
        sta save_col + 460,x
        lda ATTR + 40 + 690,x
        sta save_col + 690,x
        inx
        cpx #230
        bne :-
        jsr clear_room
        jsr map_draw
        lda #G_MAP
        sta game
        lda #0
        sta fire_new
        rts

map_frame:
        lda key_m
        bne :+
        lda fire_new
        beq @rts
:       lda #0
        sta fire_new
        ldx #0
:       lda save_scr,x
        sta SCREEN + 40,x
        lda save_scr + 230,x
        sta SCREEN + 40 + 230,x
        lda save_scr + 460,x
        sta SCREEN + 40 + 460,x
        lda save_scr + 690,x
        sta SCREEN + 40 + 690,x
        lda save_col,x
        sta ATTR + 40,x
        lda save_col + 230,x
        sta ATTR + 40 + 230,x
        lda save_col + 460,x
        sta ATTR + 40 + 460,x
        lda save_col + 690,x
        sta ATTR + 40 + 690,x
        inx
        cpx #230
        bne :-
        lda px                  ; your figure back from the map to its cell
        sta cx
        lda py
        sta cy
        ldx #O_MAN
        jsr obj_snap
        lda #G_PLAY
        sta game
@rts:   rts

; map_draw: the rooms you have been in (and the doors next to them), you
; (your figure, a sprite: spr_build), the entrance, the terminal (red),
; power-ups seen
map_draw:
        lda alert
        bne :+
        PRINT t_mfind, t_mfind_X, 1, 3
        jmp :++
:       PRINT t_mesc, t_mesc_X, 1, 10
:       PRINT t_mlet, MAP_X0, MAP_Y0 - 1, 12
        lda #0                  ; the row numbers
        sta gm_c
        lda #MAP_Y0
        sta cy
        lda #MAP_X0 - 3
        sta cx
        lda #12
        sta pcol
:       lda gm_c
        ora #$30
        jsr put_cell
        inc cy
        inc cy
        inc gm_c
        lda gm_c
        cmp #MAP_W
        bne :-
        lda #0                  ; the rooms
        sta gm_c
        lda #MAP_Y0
        sta cy
@row:   lda #MAP_X0
        sta cx
@col:   ldx gm_c
        jsr map_room
        inc gm_c
        lda cx
        clc
        adc #3
        sta cx
        cmp #MAP_X0 + 3 * MAP_W
        bne @col
        inc cy
        inc cy
        lda cy
        cmp #MAP_Y0 + 2 * MAP_W
        bne @row
        lda #MAP_X0 + 3 * ENT_X ; the outside door of the entrance
        sta cx
        lda #MAP_Y0 + 2 * ENT_Y + 1
        sta cy
        lda #COL_DOOR           ; (red: shut; open: it glows like the rest)
        ldx alert
        beq :+
        lda #COL_WALL
:       sta pcol
        lda #CH_WALL + 5
        jsr put_cell
        PRINT t_mexit, MAP_X0 + 3 * ENT_X + 2, MAP_Y0 + 2 * ENT_Y + 1, 13
        PRINT t_mback, t_mback_X, ROW_BOT, COL_TEXT
        rts

; map_room: X = room at (cx, cy): its doors to the right and down (if you
; have been in one of the two rooms), then the room itself
map_room:
        lda m_flag,x            ; MF_SEEN: been there; with the map
        ora map_all             ; power-up: every room known
        sta gm_n
        lda m_conn,x
        and #8
        beq @down
        lda gm_n
        ora m_flag+1,x
        beq @down
        lda #COL_WALL
        sta pcol
        lda #CH_WALL + 10       ; a door: a line, like the walls (it glows)
        inc cx
        jsr put_cell
        inc cx
        lda #CH_WALL + 10       ; (put_cell leaves the colour in A)
        jsr put_cell
        dec cx
        dec cx
@down:  lda m_conn,x
        and #2
        beq @self
        lda gm_n
        ora m_flag+MAP_W,x
        beq @self
        lda #COL_WALL
        sta pcol
        lda #CH_WALL + 5
        inc cy
        jsr put_cell
        dec cy
@self:  ldy #CH_QB + 15         ; a full block
        cpx m_i                 ; you: free for your figure (spr_build)
        bne :+
        lda #32
        jmp put_cell
:
        lda #13                 ; the entrance: green
        cpx #ENT_I
        beq @put
        lda m_item,x
        cmp #IT_TERM
        bne :+
        lda #COL_TERMON         ; the terminal: red
        bne @put
:       ldy gm_n
        beq @rts                ; not known: not on the map
        tay
        beq @plain
        lda it_col-1,y          ; a power-up still there: its sign
        sta pcol
        lda it_char-1,y
        jmp put_cell
@plain: ldy #CH_QB + 15
        lda m_flag,x            ; been there: light grey; only from the
        beq :+                  ; map power-up: dark grey
        lda #15
        bne @put
:       lda #11
@put:   sta pcol
        tya
        jmp put_cell
@rts:   rts

; ----------------------------------------------------------------------
;  rooms
; ----------------------------------------------------------------------
room_start:
        ldx m_i                 ; level: a step every 3 rooms deeper in the
        lda m_dist,x            ; base, 2 a mission, 1 when the alarm is on
        ldy #0
:       cmp #3
        bcc :+
        sbc #3
        iny
        bne :-
:       tya
        clc
        adc mission
        adc mission
        adc alert
        cmp #8
        bcc :+
        lda #8
:       sta level
        tax
        lda lv_period,x
        sta rob_period
        lda lv_shots,x
        sta rob_shots
        lda lv_rbper,x
        sta rb_period
        lda lv_spark,x
        sta room_t
        jsr clear_entities
        jsr clear_room
        jsr room_seed           ; the layout: the same at every visit
        jsr build_maze
        jsr room_item
        jsr room_unseed
        jsr render_maze
        jsr draw_item
        ldx m_i
        lda m_flag,x
        ora #MF_SEEN
        sta m_flag,x
        jsr draw_status
        ldx entry_side
        lda entry_x,x
        sta px
        lda entry_y,x
        sta py
        lda #0
        sta pwalk
        sta pmt
        sta pcool
        sta emp_t               ; (EMP and the moment after a hit: in this
        sta inv_t               ; room only)
        lda #3                  ; facing right, left when in from the right
        cpx #3
        bne :+
        lda #2
:       sta pdir
        jsr set_face
        jsr draw_player
        jsr place_robots
        lda #8
        sta room_pre
        lda #150
        sta taunt_t
        lda #0
        sta sk_on
        sta bonus_done
        sta lz_t
        jsr spr_snap
        lda #G_PLAY
        sta game
        ldx say_coins           ; (the game's first room)
        lda #0
        sta say_coins
        lda robots_left
        beq @quiet
        lda #SET_ENTER
        ldy alert
        beq :+
        lda #SET_ESCAPE
:       cpx #0
        beq :+
        lda #SET_START
:       jmp say_set
@quiet: rts

; room_seed: the random numbers for this room's layout, from map_seed and
; the room (the same at every visit); room_unseed: the running ones back
room_seed:
        lda rnd
        sta rs_save
        lda rnd+1
        sta rs_save+1
        lda map_seed
        sta rnd
        lda map_seed+1
        sta rnd+1
        ldx m_i
        inx
:       lda rnd                 ; + (room + 1) * $A73B
        clc
        adc #$3B
        sta rnd
        lda rnd+1
        adc #$A7
        sta rnd+1
        dex
        bne :-
        ora rnd                 ; (never 0)
        bne :+
        inc rnd
:       ldx #6                  ; stirred
:       jsr random
        dex
        bne :-
        rts

room_unseed:
        lda rs_save
        sta rnd
        lda rs_save+1
        sta rnd+1
        rts

; room_item: where the item of this room lies (it_type 0: none): the
; middle of a random maze cell without an entry point (random numbers of
; the room: always the same place)
room_item:
        ldx m_i
        lda m_item,x
        sta it_type
        beq @rts
        lda #11
        jsr rand_n
        tax
        ldy it_cells,x
        ldx mz_col,y
        lda lat_x,x
        clc
        adc lat_x+1,x
        lsr a
        sta it_x
        ldx mz_row,y
        lda lat_y,x
        clc
        adc lat_y+1,x
        lsr a
        sta it_y
@rts:   rts
it_cells:   .byte 0, 1, 3, 4, 6, 7, 8, 10, 11, 13, 14

; draw_item: the item at (it_x, it_y); the terminal: 2 chars, its left
; half at it_x - 1
draw_item:
        ldx it_type
        beq @rts
        lda it_x
        sta cx
        lda it_y
        sta cy
        lda it_col-1,x
        cpx #IT_TERM
        bne :+
        ldy alert
        beq :+
        lda #COL_TERMON
:       sta pcol
        lda it_char-1,x
        jsr put_cell
        cpx #IT_TERM
        bne @rts
        dec cx
        lda #CH_TERM0
        jmp put_cell
@rts:   rts
it_char:    .byte CH_IBON, CH_ILAS, CH_ILIFE, CH_TERM1, CH_IMAP
            .byte CH_IEMP, CH_ISHLD, CH_ITIME, CH_IGUN
it_col:     .byte 7, COL_LASER, 10, COL_TERM, COL_IMAP
            .byte COL_IEMP, COL_SHIELD, COL_ITIME, COL_GUN

entry_x:    .byte 19, 19, 2, 37         ; by the side you come in: top,
entry_y:    .byte 3, 21, 12, 12         ; bottom, left, right
door_x:     .byte 19, 19, 0, 39
door_y:     .byte 1, 23, 12, 12
post_x:     .byte 8, 16, 24, 32, 8, 16, 24, 32
post_y:     .byte 8, 8, 8, 8, 16, 16, 16, 16
dir_dx:     .byte 0, 0, $FF, 1          ; up, down, left, right
dir_dy:     .byte $FF, 1, 0, 0
dir_di:     .byte <(-MAP_W), MAP_W, $FF, 1      ; the room number
dir_bit:    .byte 1, 2, 4, 8                    ; m_conn: the door that way,
dir_obit:   .byte 2, 1, 8, 4                    ; the door back

; wrow: Y = row -> ptr = its line in the wall map (keeps X, Y)
wrow:
        lda wrow_lo,y
        sta ptr
        lda wrow_hi,y
        sta ptr+1
        rts

; build_maze: wall map: border with the openings of the room (m_conn; the
; outside door: value 2), eight posts, from each (mostly) a wall to the
; next.  Only random numbers and the map decide: the same room each visit
build_maze:
        lda #<WMAP
        sta ptr
        lda #>WMAP
        sta ptr+1
        ldx #4
        lda #0
        tay
:       sta (ptr),y
        iny
        bne :-
        inc ptr+1
        dex
        bne :-
        ldy #ROW_TOP
        jsr wrow
        ldy #39
        lda #1
:       sta (ptr),y
        dey
        bpl :-
        ldy #ROW_BOT
        jsr wrow
        ldy #39
        lda #1
:       sta (ptr),y
        dey
        bpl :-
        ldy #ROW_TOP
:       jsr wrow
        sty tmp
        lda #1
        ldy #0
        sta (ptr),y
        ldy #39
        sta (ptr),y
        ldy tmp
        iny
        cpy #ROW_BOT + 1
        bne :-
        ldx #0                  ; the openings: where the map has doors; the
@op:    ldy m_i                 ; entrance's bottom is its outside door: red
        lda m_conn,y            ; (a wall) until the self-destruct is on
        and dir_bit,x
        beq @shut
        lda #0
        beq @set
@shut:  cpy #ENT_I
        bne @on
        cpx #1
        bne @on
        lda alert
        beq :+
        lda #0
        beq @set
:       lda #2
@set:   sta tmp
        cpx #2
        bcs @lr
        ldy #ROW_TOP
        cpx #0
        beq :+
        ldy #ROW_BOT
:       jsr wrow
        lda tmp
        ldy #18
        sta (ptr),y
        iny
        sta (ptr),y
        iny
        sta (ptr),y
        iny
        sta (ptr),y
        jmp @on
@lr:    lda #0
        cpx #2
        beq :+
        lda #39
:       sta tmp+1
        ldy #11
:       jsr wrow
        sty tmp+2
        ldy tmp+1
        lda tmp
        sta (ptr),y
        ldy tmp+2
        iny
        cpy #14
        bne :-
@on:    inx
        cpx #4
        bne @op
        jsr mz_walls            ; walls between the posts
        jsr mz_link             ; nothing cut off: all exits can be reached
        jmp mz_draw             ; posts and walls into the wall map

; The room as 5 x 3 cells.  Their corners are the posts (lattice points
; x 8/16/24/32, y 8/16) and the border (x 0/39, y 1/23).  mz_w per cell:
; bit 0 a wall on its east side, bit 1 on its south side.
MZ_CELLS    = 15
MZ_ARM      = 208               ; chance (of 256) that a post gets a wall
MZ_LONG     = 112               ; chance that it goes on through the next post

; mz_walls: from most posts a wall in a random direction to the next
; post or the border, sometimes on through posts that have no wall yet
mz_walls:
        ldx #MZ_CELLS - 1
        lda #0
:       sta mz_w,x
        dex
        bpl :-
        ldx #7
:       sta mz_used,x
        dex
        bpl :-
        ldx #7
@post:  stx mz_p
        jsr random
        cmp #MZ_ARM
        bcs @next
        and #3
        sta mz_d
        lda post_x,x            ; lattice point: x / 8 = 1..4, y / 8 = 1..2
        lsr a
        lsr a
        lsr a
        sta mz_i
        lda post_y,x
        lsr a
        lsr a
        lsr a
        sta mz_j
        lda #1
        sta mz_used,x
@seg:   jsr mz_seg
        bne @next               ; at the border or a post with a wall: ends
        jsr random
        cmp #MZ_LONG
        bcc @seg
@next:  ldx mz_p
        dex
        bpl @post
        rts

; mz_seg: wall from the lattice point (mz_i, mz_j) one step in direction
; mz_d (0 up, 1 down, 2 left, 3 right); the point moves along.  A = 0 if
; it is now on a post that had no wall yet (it has one now); A <> 0 on
; a post with a wall or on the border
mz_seg:
        ldx mz_d
        lda mz_j                ; the cell with the wall on its side: row
        clc                     ; j-1 (j going down), column i-1 (i going
        adc seg_dr,x            ; right)
        tay
        lda mul5,y
        clc
        adc mz_i
        clc
        adc seg_dc,x
        tay
        lda mz_w,y
        ora seg_bit,x
        sta mz_w,y
        lda mz_i
        clc
        adc dir_dx,x
        sta mz_i
        lda mz_j
        clc
        adc dir_dy,x
        sta mz_j
        lda mz_i
        beq @edge
        cmp #5
        beq @edge
        lda mz_j
        beq @edge
        cmp #3
        beq @edge
        asl a                   ; post number (j-1) * 4 + i-1
        asl a
        clc
        adc mz_i
        sec
        sbc #5
        tay
        lda mz_used,y
        pha
        lda #1
        sta mz_used,y
        pla
        rts
@edge:  lda #1
        rts

; mz_link: flood fill over the cells from the middle one.  As long as
; cells are cut off, one wall (by chance) between them and the reached
; cells is knocked out: every cell, every opening can be reached.
mz_link:
        ldx #MZ_CELLS - 1
        lda #0
:       sta mz_in,x
        dex
        bpl :-
        lda #1
        sta mz_in + 7
@fill:  lda #0
        sta mz_chg
        ldx #MZ_CELLS - 1
@cell:  lda mz_in,x
        beq @cn
        ldy mz_col,x
        cpy #4                  ; east
        beq :+
        lda mz_w,x
        lsr a
        bcs :+
        lda mz_in+1,x
        bne :+
        inc mz_in+1,x
        inc mz_chg
:       cpx #10                 ; south
        bcs :+
        lda mz_w,x
        and #2
        bne :+
        lda mz_in+5,x
        bne :+
        inc mz_in+5,x
        inc mz_chg
:       cpy #0                  ; west
        beq :+
        lda mz_w-1,x
        lsr a
        bcs :+
        lda mz_in-1,x
        bne :+
        inc mz_in-1,x
        inc mz_chg
:       cpx #5                  ; north
        bcc @cn
        lda mz_w-5,x
        and #2
        bne @cn
        lda mz_in-5,x
        bne @cn
        inc mz_in-5,x
        inc mz_chg
@cn:    dex
        bpl @cell
        lda mz_chg
        bne @fill
        ldy #0                  ; list the walls between reached and cut-off
        ldx #MZ_CELLS - 1       ; cells (mz_ck cell, mz_cb its wall bit)
@cand:  lda mz_in,x
        beq @kn
        lda mz_col,x            ; east
        cmp #4
        beq :+
        lda mz_in+1,x
        bne :+
        txa
        sta mz_ck,y
        lda #1
        sta mz_cb,y
        iny
:       cpx #10                 ; south
        bcs :+
        lda mz_in+5,x
        bne :+
        txa
        sta mz_ck,y
        lda #2
        sta mz_cb,y
        iny
:       lda mz_col,x            ; west: the east wall of the cell left
        beq :+
        lda mz_in-1,x
        bne :+
        dex
        txa
        inx
        sta mz_ck,y
        lda #1
        sta mz_cb,y
        iny
:       cpx #5                  ; north: the south wall of the cell above
        bcc @kn
        lda mz_in-5,x
        bne @kn
        txa
        sec
        sbc #5
        sta mz_ck,y
        lda #2
        sta mz_cb,y
        iny
@kn:    dex
        bpl @cand
        tya
        beq @done               ; all cells reached
        jsr rand_n
        tay
        ldx mz_ck,y
        lda mz_cb,y
        eor #$FF
        and mz_w,x
        sta mz_w,x
        jmp @fill
@done:  rts

; mz_draw: the walls of mz_w into the wall map, with the posts at their
; ends (a post without a wall stays away: a speck you hardly see)
mz_draw:
        ldx #MZ_CELLS - 1
@cell:  stx mz_p
        lda mz_w,x
        lsr a
        bcc @south
        ldy mz_col,x            ; east side: column line col+1, from the top
        lda lat_x+1,y           ; to the bottom line of the cell
        sta cx
        ldy mz_row,x
        lda lat_y+1,y
        sta tmp
        lda lat_y,y
        sta cy
:       jsr wset
        lda cy
        inc cy
        cmp tmp
        bne :-
        ldx mz_p
@south: lda mz_w,x
        and #2
        beq @next
        ldy mz_row,x            ; south side: row line row+1, from the left
        lda lat_y+1,y           ; to the right line of the cell
        sta cy
        ldy mz_col,x
        lda lat_x+1,y
        sta tmp
        lda lat_x,y
        sta cx
:       jsr wset
        lda cx
        inc cx
        cmp tmp
        bne :-
        ldx mz_p
@next:  dex
        bpl @cell
        rts

seg_dr:     .byte $FF, 0, $FF, $FF      ; cell row: j-1, j going down
seg_dc:     .byte $FF, $FF, $FF, 0      ; cell column: i-1, i going right
seg_bit:    .byte 1, 1, 2, 2            ; east side (up, down), south side
mul5:       .byte 0, 5, 10
lat_x:      .byte 0, 8, 16, 24, 32, 39  ; the lattice lines
lat_y:      .byte ROW_TOP, 8, 16, ROW_BOT
mz_col:     .byte 0, 1, 2, 3, 4, 0, 1, 2, 3, 4, 0, 1, 2, 3, 4
mz_row:     .byte 0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 2, 2, 2, 2, 2

wset:   ldy cy
        jsr wrow
        ldy cx
        lda #1
        sta (ptr),y
        rts

; render_maze: wall map -> wall chars by their neighbours (N 1, E 2,
; S 4, W 8); door cells red.  render_rows: Y = the first row, rm_end =
; the last + 1, rm_wcol = the wall colour (after a laser hole)
render_maze:
        lda #ROW_BOT + 1
        sta rm_end
        lda #COL_WALL
        sta rm_wcol
        ldy #ROW_TOP
render_rows:
@row:   sty cy
        jsr cell_ptr
        jsr wrow
        lda wrow_lo-1,y
        sta wup
        lda wrow_hi-1,y
        sta wup+1
        lda wrow_lo+1,y
        sta wdn
        lda wrow_hi+1,y
        sta wdn+1
        ldy #0
@col:   lda (ptr),y
        beq @next
        sta tmp+1
        lda #0
        sta tmp
        lda (wup),y
        beq :+
        lda #1
        sta tmp
:       lda (wdn),y
        beq :+
        lda tmp
        ora #4
        sta tmp
:       cpy #39
        beq :+
        iny
        lda (ptr),y
        dey
        cmp #0
        beq :+
        lda tmp
        ora #2
        sta tmp
:       cpy #0
        beq :+
        dey
        lda (ptr),y
        iny
        cmp #0
        beq :+
        lda tmp
        ora #8
        sta tmp
:       lda tmp
        clc
        adc #CH_WALL
        sta (scr),y
        lda rm_wcol
        ldx tmp+1
        cpx #2
        bne :+
        lda #COL_DOOR
:       sta (col),y
@next:  iny
        cpy #40
        bne @col
        ldy cy
        iny
        cpy rm_end
        bne @row
        rts

; place_robots: on free cells away from the player: in a full room
; (m_rob $FF) lv_robots (+0..2), else the ones left from the last visit
place_robots:
        ldx m_i
        lda m_rob,x
        cmp #$FF
        bne :+
        lda #3
        jsr rand_n
        ldx level
        clc
        adc lv_robots,x
:       cmp #MAXR + 1
        bcc :+
        lda #MAXR
:       sta tmp+3
        lda #0
        sta robots_left
        lda tmp+3
        beq @done
        ldx #0
@one:   lda #40
        sta tmp+2
@try:   dec tmp+2
        beq @skip
        lda #38
        jsr rand_n
        clc
        adc #1
        sta cx
        lda #21
        jsr rand_n
        clc
        adc #2
        sta cy
        lda cx
        sec
        sbc px
        bcs :+
        eor #$FF
        adc #1
:       cmp #9
        bcs @far
        lda cy
        sec
        sbc py
        bcs :+
        eor #$FF
        adc #1
:       cmp #7
        bcc @try
@far:   jsr get_cell
        cmp #32
        bne @try
        lda cx
        sta r_x,x
        lda cy
        sta r_y,x
        lda #1
        sta r_on,x
        lda #2
        sta r_cool,x
        jsr pick_kind
        sta r_k,x
        jsr random
        and #31
        clc
        adc #25
        sta r_t,x
        jsr draw_robot
        inc robots_left
        inx
@skip:  dec tmp+3
        bne @one
@done:  lda robots_left
        sta robots_total
        rts

; pick_kind: A = a robot kind by the level's mix (lv_mix: 3 sums of the
; 4 kinds' shares, of 128, a row per level); keeps X
pick_kind:
        lda level
        asl a
        adc level               ; level * 3 (C clear: level <= 8)
        tay
        jsr random              ; (keeps X, Y)
        and #127
        cmp lv_mix,y
        bcc @k0
        cmp lv_mix+1,y
        bcc @k1
        cmp lv_mix+2,y
        lda #2
        bcc @k
        lda #3
@k:     rts
@k1:    lda #1
        rts
@k0:    lda #0
        rts

; draw_robot: X = robot, at (cx, cy): the char and colour of its kind
; (keeps X)
draw_robot:
        ldy r_k,x
        lda rk_color,y
        sta pcol
        tya
        clc
        adc #CH_ROBOT
        jmp put_cell

clear_entities:
        lda #0
        ldx #MAXR - 1
:       sta r_on,x
        dex
        bpl :-
        ldx #MAXEX - 1
:       sta ex_t,x
        dex
        bpl :-
        ldx #MAXRB - 1
:       sta rb_on,x
        dex
        bpl :-
        ldx #MAXPB - 1
:       sta pb_on,x
        dex
        bpl :-
        sta rb_count
        sta rb_tick
        rts

; the status row: SCORE 0-11, HI 13-21, the room on the map (column
; letter, row digit) or the time left 23-26, laser 29-31, lives 34-38
draw_status:
        ldy #0
        jsr clear_row
        PRINT t_score, 0, 0, COL_TEXT
        PRINT t_hi2, 13, 0, COL_TEXT
        jsr draw_score
        jsr draw_hi
        jsr draw_room
        jsr draw_laser
        jsr draw_shield
        jmp draw_lives

draw_score:
        ldy #0
        jsr cell_ptr
        lda #COL_SCORE
        sta pcol
        ldy #6
        lda score+2
        jsr put_bcd
        lda score+1
        jsr put_bcd
        lda score
        jmp put_bcd

draw_hi:
        ldy #0
        jsr cell_ptr
        lda #COL_SCORE
        sta pcol
        ldy #16
        lda hi+2
        jsr put_bcd
        lda hi+1
        jsr put_bcd
        lda hi
        jmp put_bcd

draw_room:
        lda alert
        bne draw_timer
        ldy #0
        jsr cell_ptr
        ldy #24
        lda m_x                 ; A..J
        clc
        adc #1
        sta (scr),y
        lda #COL_SCORE
        sta (col),y
        iny
        lda m_y                 ; 0..9
        ora #$30
        sta (scr),y
        lda #COL_SCORE
        sta (col),y
        rts

; draw_timer: m:ss, red; blinking in the last 15 seconds.  put_time: the
; same at (scr),y
draw_timer:
        ldy #0
        jsr cell_ptr
        ldy #23
put_time:
        lda #COL_TIME
        ldx esc_m
        bne :+
        ldx esc_s
        cpx #$15
        bcs :+
        lda #COL_TIMELOW
:       sta pcol
        lda esc_m
        ora #$30
        sta (scr),y
        lda pcol
        sta (col),y
        iny
        lda #58                 ; :
        sta (scr),y
        lda pcol
        sta (col),y
        iny
        lda esc_s
        jmp put_bcd

; draw_laser: the weapon in use and its shots left: the laser at 29-31, the
; machine gun at 28-31, nothing for the pistol
draw_laser:
        ldy #0
        jsr cell_ptr
        jsr weapon_now
        ldy #28
        cmp #1
        bcc @none
        bne @gun
        lda #32
        sta (scr),y
        iny
        lda #CH_ILAS
        sta (scr),y
        lda #COL_LASER
        sta (col),y
        iny
        lda #COL_TEXT
        sta pcol
        lda laser
        jmp put_bcd
@gun:   lda #CH_IGUN
        sta (scr),y
        lda #COL_GUN
        sta (col),y
        iny
        lda mg_h
        ora #$30
        sta (scr),y
        lda #COL_TEXT
        sta (col),y
        sta pcol
        iny
        lda mg
        jmp put_bcd
@none:  lda #32
:       sta (scr),y
        iny
        cpy #32
        bne :-
        rts

; draw_shield: the shield in the status row (column 33) while you have it
draw_shield:
        ldy #0
        jsr cell_ptr
        ldy #33
        lda shield
        beq :+
        lda #COL_SHIELD
        sta (col),y
        lda #CH_ISHLD
        sta (scr),y
        rts
:       lda #32
        sta (scr),y
        rts

draw_lives:
        ldy #0
        jsr cell_ptr
        ldy #34
        ldx #0
:       lda #32
        cpx lives
        bcs :+
        lda #CH_LIFE
:       sta (scr),y
        lda #COL_PLAYER
        sta (col),y
        iny
        inx
        cpx #5
        bne :--
        rts

; add_score: A = points (BCD 00..99); add_score_100: A = hundreds (BCD);
; every 10000 an extra life
add_score_100:
        sta tmp
        lda score+2
        sta tmp+1
        sed
        clc
        lda score+1
        adc tmp
        sta score+1
        jmp as_hi
add_score:
        sta tmp
        lda score+2
        sta tmp+1
        sed
        clc
        lda score
        adc tmp
        sta score
        lda score+1
        adc #0
        sta score+1
as_hi:
        lda score+2
        adc #0
        sta score+2
        cld
        cmp tmp+1
        beq :+
        lda lives
        cmp #5
        bcs :+
        inc lives
        jsr draw_lives
        lda #7
        jsr sfx_play
:       jmp draw_score

check_hi:
        lda score+2
        cmp hi+2
        bcc @rts
        bne @new
        lda score+1
        cmp hi+1
        bcc @rts
        bne @new
        lda score
        cmp hi
        bcc @rts
        beq @rts
@new:   lda score
        sta hi
        lda score+1
        sta hi+1
        lda score+2
        sta hi+2
@rts:   rts

room_timers:
        lda sk_on               ; the spark comes when the time is up
        bne @taunt
        dec room_pre
        bne @taunt
        lda #8
        sta room_pre
        dec room_t
        bne @taunt
        jsr spark_start
@taunt: lda robots_left         ; now and then the robots talk (not while
        beq @rts                ; EMP holds them)
        lda emp_t
        bne @rts
        lda ticks
        and #1
        bne @rts
        jsr sp_active           ; (the pause begins when they are silent)
        bne @rts
        dec taunt_t
        bne @rts
        lda #90                 ; 6 .. 10 seconds
        jsr rand_n
        clc
        adc #160
        sta taunt_t
        lda #SET_TAUNT
        ldy alert
        beq :+
        lda #SET_ESCAPE
:       jmp say_idle
@rts:   rts

room_bonus:
        lda robots_total
        sta tmp+2
:       lda #$10
        jsr add_score
        dec tmp+2
        bne :-
        lda #120
        jsr msg_begin
        PRINT t_bonus, 10, ROW_SUB, 13
        lda #5
        jsr sfx_play
        lda #20
        sta flash
        lda #13
        sta flash_col
        rts

; room_exit: the player walked out (direction pdir): the next room on
; the map, or out of the base (the entrance's outside door)
room_exit:
        lda px
        sta cx
        lda py
        sta cy
        lda #32
        jsr put_cell
        ldx m_i                 ; the robots left stay in the room
        lda robots_left
        sta m_rob,x
        beq :+
        jsr sp_flush            ; robots left behind: they mock you
        lda #SET_CHICKEN
        jsr say_set
:       ldy pdir
        cpy #1
        bne :+
        ldx m_i
        cpx #ENT_I
        bne :+
        jmp mission_win
:       tya
        eor #1
        sta entry_side
        lda m_i
        clc
        adc dir_di,y
        sta m_i
        lda m_x
        clc
        adc dir_dx,y
        sta m_x
        lda m_y
        clc
        adc dir_dy,y
        sta m_y
        lda #4
        jsr sfx_play
        lda #G_EXIT
        sta game
        lda #ROW_TOP
        sta g_timer
        rts

exit_frame:
        ldy g_timer             ; the room is wiped, two rows a frame
        jsr clear_row           ; (not the subtitles)
        iny
        cpy #ROW_BOT + 1
        bcs :+
        jsr clear_row
        iny
        sty g_timer
        cpy #ROW_BOT + 1
        bcc :++
:       jmp room_start
:       rts

; ----------------------------------------------------------------------
;  player
; ----------------------------------------------------------------------
player_update:
        lda pcool
        beq :+
        dec pcool
:       lda inp
        and #IN_FIRE
        beq @nofire
        lda inp                 ; fire held: shoot where the stick points
        and #$0F
        beq @face
        jsr dir_from_inp
        sta pdir
        jsr set_face
        jsr draw_player
        lda pcool
        bne @rts
        jmp player_fire
@face:  jsr weapon_now          ; fire alone: shoot ahead; the machine gun as
        cmp #2                  ; long as it is held
        beq :+
        lda fire_new
        beq @rts
:
        lda #0
        sta fire_new
        lda pcool
        bne @rts
        jmp player_fire
@nofire:
        lda #0
        sta fire_new
        lda pmt
        beq :+
        dec pmt
        rts
:       lda inp
        and #$0F
        beq @rts
        jsr player_diag         ; two directions: straight across if free
        bcs @rts
        jsr dir_from_inp
        sta pdir
        jsr set_face
        lda #P_PERIOD
        sta pmt
        jmp player_step
@rts:   rts

; dir_from_inp: the stick (inp bits 0..3) -> A = direction; two at once
; alternate (diagonal = staircase)
dir_from_inp:
        lda inp
        and #$0F
        sta tmp
        and #$0C
        beq @vert
        lda tmp
        and #$03
        beq @horiz
        lda last_axis
        bne @vert
@horiz: lda #1
        sta last_axis
        lda tmp
        and #IN_LEFT
        beq :+
        lda #2
        rts
:       lda #3
        rts
@vert:  lda #0
        sta last_axis
        lda tmp
        and #IN_UP
        beq :+
        lda #0
        rts
:       lda #1
        rts

; player_diag: the stick on a diagonal: one step across if that cell is
; free, not on the border, and not between two wall corners (one of the
; two cells beside it free).  C = 1: moved.  Else C = 0 and the step goes
; as a staircase (dir_from_inp), which handles items, robots, exits
player_diag:
        lda inp
        and #$0C
        jeq @no
        ldx #2                  ; the horizontal direction: left 2, right 3
        and #IN_LEFT
        bne :+
        inx
:       stx dg_h
        lda inp
        and #$03
        jeq @no
        ldx #0                  ; the vertical direction: up 0, down 1
        and #IN_UP
        bne :+
        inx
:       ldy dg_h
        lda px
        clc
        adc dir_dx,y
        sta dg_x                ; target column
        beq @no                 ; (the border: as a staircase)
        cmp #39
        beq @no
        lda py
        clc
        adc dir_dy,x
        sta dg_y                ; target row
        cmp #ROW_TOP
        beq @no
        cmp #ROW_BOT
        beq @no
        sta cy
        lda dg_x
        sta cx
        jsr get_cell
        cmp #32
        bne @no
        lda dg_x                ; one cell beside it free
        sta cx
        lda py
        sta cy
        jsr get_cell
        cmp #32
        beq @go
        lda px
        sta cx
        lda dg_y
        sta cy
        jsr get_cell
        cmp #32
        bne @no
@go:    lda dg_h                ; facing left / right
        sta pdir
        jsr set_face
        lda px
        sta cx
        lda py
        sta cy
        lda #32
        jsr put_cell
        lda dg_x
        sta px
        lda dg_y
        sta py
        jsr step_snd
        jsr draw_player
        lda #P_PERIOD
        sta pmt
        sec
        rts
@no:    clc
        rts

set_face:
        lda pdir
        cmp #2
        bne :+
        lda #2
        sta pface
        rts
:       cmp #3
        bne :+
        lda #0
        sta pface
:       rts

; draw_player: you at (px, py): green, cyan with the shield, blinking
; white the moment after it took a hit (inv_t)
draw_player:
        lda px
        sta cx
        lda py
        sta cy
        lda #COL_PLAYER
        ldy shield
        beq :+
        lda #COL_SHIELD
:       sta pcol
        lda inv_t
        and #4
        beq :+
        lda #COL_FLASH
        sta pcol
:       lda pwalk
        and #1
        ora pface
        clc
        adc #CH_PR0
        jmp put_cell

; step_snd: a cell further: every other cell a footstep, left and right a
; little different; never over another noise
step_snd:
        inc pwalk
        lda pwalk
        lsr a
        bcs :+
        and #1
        adc #13
        ldx sv_on+1
        bne :+
        jmp sfx_play
:       rts

player_step:
        ldx pdir
        lda px
        clc
        adc dir_dx,x
        sta cx
        lda py
        clc
        adc dir_dy,x
        sta cy
        jsr get_cell
        cmp #32
        beq @free
        cmp #CH_EX0             ; explosions, laser beam: nothing there
        bcc :+
        cmp #CH_LZV + 1
        bcc @free
:       cmp #CH_WALL
        bcc :+
        cmp #CH_WALL + 16
        bcc @die                ; electrified
:       cmp #CH_PBH
        beq @rts
        cmp #CH_PBV
        beq @rts
        cmp #CH_TERM0           ; the terminal: data, self-destruct
        beq @term
        cmp #CH_TERM1
        beq @term
        cmp #CH_IBON            ; a power-up: taken
        bcc @die
        cmp #CH_IGUN + 1
        bcs @die
        jsr take_item
        jmp @free
@term:  jmp term_touch
@die:   jsr player_die          ; the shield took it: a robot you walked
        lda sh_took             ; into is fried
        beq @rts
        jsr get_cell
        jmp zap_at
@free:  lda cx                  ; on the border: through an opening
        beq @exit
        cmp #39
        beq @exit
        lda cy
        cmp #ROW_TOP
        beq @exit
        cmp #ROW_BOT
        beq @exit
        lda cx
        pha
        lda cy
        pha
        lda px
        sta cx
        lda py
        sta cy
        lda #32
        jsr put_cell
        pla
        sta py
        pla
        sta px
        jsr step_snd
        jmp draw_player
@exit:  jmp room_exit
@rts:   rts

player_fire:
        jsr weapon_now
        cmp #1
        bne :+
        jmp laser_fire
:       lsr a
        sta pf_mg               ; 1: the machine gun
        tay
        ldx #0
:       lda pb_on,x
        beq @got
        inx
        txa
        cmp pf_max,y
        bne :-
        rts
@got:   stx cur
        lda pf_cool,y
        sta pcool
        lda pf_snd,y
        jsr sfx_play
        ldy pdir
        tya
        sta pb_d,x
        lda px
        clc
        adc dir_dx,y
        sta pb_x,x
        sta cx
        lda py
        clc
        adc dir_dy,y
        sta pb_y,x
        sta cy
        lda pf_mg
        beq :+
        sed                     ; a shot less
        lda mg
        sec
        sbc #1
        sta mg
        lda mg_h
        sbc #0
        sta mg_h
        cld
        jsr draw_laser
:       ldx cur
        jmp pb_enter
pf_max:     .byte 2, MAXPB              ; the pistol, the machine gun: shots at once,
pf_cool:    .byte P_COOL, MG_COOL       ; frames between them, sound
pf_snd:     .byte 0, 15

; weapon_now: A = 1: the laser, 2: the machine gun, 0: the pistol; the one taken
; last first (keeps X)
weapon_now:
        ldy weapon
        beq :+
        lda mg
        ora mg_h
        bne @gun
:       lda laser
        beq :+
        lda #1
        rts
:       lda mg
        ora mg_h
        beq @rts
@gun:   lda #2
@rts:   rts

; take_item: A = the power-up the player walks onto (keeps cx, cy)
take_item:
        pha
        ldx m_i                 ; gone from the room for good
        lda #0
        sta m_item,x
        sta it_type
        lda #100                ; the subtitle row: the message
        jsr msg_begin
        pla
        cmp #CH_IBON
        bne :+
        lda #5                  ; 500 points
        jsr add_score_100
        PRINT t_ibon, t_ibon_X, ROW_SUB, 7
        jmp @done
:       cmp #CH_ILAS
        bne @life
        sed                     ; LASER_SHOTS laser shots (BCD, at most 99)
        lda laser
        clc
        adc #LASER_SHOTS
        bcc :+
        lda #$99
:       sta laser
        cld
        lda #0                  ; (this one first now)
        sta weapon
        jsr draw_laser
        PRINT t_ilas, t_ilas_X, ROW_SUB, COL_LASER
        jmp @done
@life:  cmp #CH_ILIFE
        bne @map
        lda lives               ; a life (at most 5)
        cmp #5
        bcs :+
        inc lives
        jsr draw_lives
:       PRINT t_ilife, t_ilife_X, ROW_SUB, 10
        jmp @done
@map:   cmp #CH_IMAP
        bne @emp
        lda #1                  ; the map: the whole base on it
        sta map_all
        PRINT t_imap, t_imap_X, ROW_SUB, COL_IMAP
        jmp @done
@emp:   cmp #CH_IEMP
        bne @shld
        lda #EMP_TIME           ; EMP: the robots stand still (emp_update),
        sta emp_t               ; grey; their shots are gone
        lda cx
        pha
        lda cy
        pha
        ldx #MAXRB - 1
@rb:    lda rb_on,x
        beq :+
        jsr remove_rbullet      ; (keeps X)
:       dex
        bpl @rb
        pla
        sta cy
        pla
        sta cx
        lda #1
        jsr emp_paint
        PRINT t_iemp, t_iemp_X, ROW_SUB, COL_IEMP
        jmp @done
@shld:  cmp #CH_ISHLD
        bne @time
        lda #1                  ; the shield: takes one hit (player_die)
        sta shield
        jsr draw_shield
        PRINT t_ishld, t_ishld_X, ROW_SUB, COL_SHIELD
        jmp @done
@time:  cmp #CH_IGUN
        bne @cap
        lda mg_h                ; the machine gun: 100 shots more
        cmp #9
        bcs :+
        inc mg_h
:       lda #1
        sta weapon
        jsr draw_laser
        PRINT t_igun, t_igun_X, ROW_SUB, COL_GUN
        jmp @done
@cap:   lda alert               ; the time capsule: 20 seconds more to
        bne :+                  ; escape; before the alarm: kept for then
        inc t_bank              ; (esc_start)
        jmp @tmsg
:       lda #$20
        jsr esc_add
        jsr draw_timer
@tmsg:  PRINT t_itime, t_itime_X, ROW_SUB, COL_ITIME
@done:  lda #10
        jmp sfx_play

; laser_fire: the beam from the player in direction pdir to the border or
; a wall; robots and shots in its way are gone; a wall inside the room
; gets a hole (blast), the outer wall only where doors are (blast_out).  The beam stays LZ_TIME frames (laser_update)
laser_fire:
        sed                     ; a shot less (BCD)
        lda laser
        sec
        sbc #1
        sta laser
        cld
        jsr draw_laser
        lda #P_COOL * 2
        sta pcool
        lda #8
        jsr sfx_play
        lda lz_t                ; the last beam still there: away with it
        beq :+
        jsr laser_clear
:       lda px
        sta lz_x
        sta cx
        lda py
        sta lz_y
        sta cy
        lda pdir
        sta lz_d
        lda #0
        sta lz_n
@step:  ldx lz_d
        lda cx
        clc
        adc dir_dx,x
        sta cx
        lda cy
        clc
        adc dir_dy,x
        sta cy
        lda cx                  ; the border: the beam ends
        beq @out
        cmp #39
        beq @out
        lda cy
        cmp #ROW_TOP
        beq @out
        cmp #ROW_BOT
        bne :+
@out:   jsr blast_out
        jmp @end
:       jsr get_cell
        cmp #32
        beq @beam
        cmp #CH_EX0
        bcc :+
        cmp #CH_LZV + 1
        bcc @beam
:       cmp #CH_ROBOT           ; a robot (any kind)
        bcc :+
        cmp #CH_ROBOT + NKIND
        bcs :+
        jsr find_robot
        bmi @end
        lda #1
        jsr kill_robot          ; (an explosion there now)
        jmp @next
:       cmp #CH_RB
        bne :+
        jsr find_rbullet
        bmi @end
        jsr remove_rbullet
        jmp @beam
:       cmp #CH_PBH
        beq :+
        cmp #CH_PBV
        bne @wall
:       jsr find_pbullet
        bmi @beam
        lda #0
        sta pb_on,x
        beq @beam
@wall:  cmp #CH_WALL            ; anything else stops it
        bcc @end
        cmp #CH_WALL + 16
        bcs @end
        jsr blast
        jmp @end
@beam:  lda #COL_LASER
        sta pcol
        lda lz_d
        cmp #2
        lda #CH_LZV
        bcc :+
        lda #CH_LZH
:       jsr put_cell
@next:  inc lz_n
        jmp @step
@end:   lda #LZ_TIME
        sta lz_t
        rts

; laser_update: the beam goes after LZ_TIME frames; laser_clear: at once
laser_update:
        lda lz_t
        beq lc_rts
        dec lz_t
        bne lc_rts
laser_clear:
        lda #0
        sta lz_t
        lda lz_x
        sta cx
        lda lz_y
        sta cy
        lda lz_n
        beq lc_rts
        sta tmp+3
@l:     ldx lz_d
        lda cx
        clc
        adc dir_dx,x
        sta cx
        lda cy
        clc
        adc dir_dy,x
        sta cy
        jsr get_cell
        cmp #CH_LZH
        beq :+
        cmp #CH_LZV
        bne @n
:       lda #32
        sta (scr),y
@n:     dec tmp+3
        bne @l
lc_rts: rts

; blast: the laser hits a wall at (cx, cy): a hole of 3 cells across the
; beam (never the border), the walls around get their new shapes
blast:
        lda #12
        jsr sfx_play
        lda cx
        sta lz_hx
        lda cy
        sta lz_hy
        jsr blast_cell
        lda lz_d
        cmp #2
        bcs @horiz
        dec cx                  ; the beam vertical: left and right too
        jsr blast_cell
        inc cx
        inc cx
        jsr blast_cell
        jmp @draw
@horiz: dec cy                  ; horizontal: above and below
        jsr blast_cell
        inc cy
        inc cy
        jsr blast_cell
@draw:  lda lz_hx
        sta cx
        lda lz_hy
        sta cy
        sec
        sbc #2
        cmp #ROW_TOP
        bcs :+
        lda #ROW_TOP
:       tay
        lda lz_hy
        clc
        adc #3
        cmp #ROW_BOT + 2
        bcc :+
        lda #ROW_BOT + 1
:       sta rm_end
        lda wg_col              ; (the colour the walls glow in now)
        sta rm_wcol
        jmp render_rows

; blast_out: the laser hits the outer wall at (cx, cy).  At the place where
; doors are, with a room behind it: a new door, for good, from both sides
; (m_conn: on the map too).  Else the wall holds; the red door as well
blast_out:
        ldx lz_d
        cpx #2
        bcs @lr
        lda cx                  ; above, below: columns 18..21
        cmp #18
        bcc @no
        cmp #22
        bcs @no
        lda m_y
        jmp @in
@lr:    lda cy                  ; the sides: rows 11..13
        cmp #11
        bcc @no
        cmp #14
        bcs @no
        lda m_x
@in:    cmp bo_edge,x           ; the edge of the base
        beq @no
        ldy cy
        jsr wrow
        ldy cx
        lda (ptr),y
        cmp #1
        bne @no                ; (open already)
        beq @yes
@no:    rts
@yes:
        ldy m_i
        lda m_conn,y
        ora dir_bit,x
        sta m_conn,y
        tya
        clc
        adc dir_di,x
        tay
        lda m_conn,y
        ora dir_obit,x
        sta m_conn,y
        lda #12
        jsr sfx_play
        lda lz_d
        cmp #2
        bcs @side
        lda #18
        sta cx
:       jsr @cell
        inc cx
        lda cx
        cmp #22
        bne :-
        beq @draw
@side:  lda #11
        sta cy
:       jsr @cell
        inc cy
        lda cy
        cmp #14
        bne :-
@draw:  ldx lz_d                ; the ends of the wall: their new shapes
        lda bo_end,x
        sta rm_end
        lda wg_col
        sta rm_wcol
        ldy bo_row,x
        jmp render_rows
@cell:  ldy cy
        jsr wrow
        ldy cx
        lda #0
        sta (ptr),y
        jmp expl_add
bo_edge:    .byte 0, MAP_W - 1, 0, MAP_W - 1    ; m_y, m_y, m_x, m_x
bo_row:     .byte ROW_TOP, ROW_BOT - 1, 10, 10
bo_end:     .byte ROW_TOP + 2, ROW_BOT + 1, 15, 15

; blast_cell: (cx, cy), a wall inside the room: gone (an explosion there)
blast_cell:
        lda cx
        beq @rts
        cmp #39
        bcs @rts
        lda cy
        cmp #ROW_TOP + 1
        bcc @rts
        cmp #ROW_BOT
        bcs @rts
        tay
        jsr wrow
        ldy cx
        lda (ptr),y
        cmp #1
        bne @rts
        lda #0
        sta (ptr),y
        jmp expl_add
@rts:   rts

; player_die: you are hit (a shot, a robot, a wall, the spark).  The
; shield takes one hit; then SH_INV frames you are safe (blinking).
; C set: you live (sh_took 1: the shield took this one); C clear: dead
; (or not in play).  Keeps cx, cy
player_die:
        lda #0
        sta sh_took
        lda game
        cmp #G_PLAY
        bne @no
        lda inv_t               ; the moment after the shield's hit: safe
        bne @live
        lda shield
        beq @die
        lda #0                  ; the shield takes it, and is gone
        sta shield
        lda #1
        sta sh_took
        lda #SH_INV
        sta inv_t
        jsr draw_shield
        lda #2
        jsr sfx_play
        lda #12
        sta flash
        lda #COL_SHIELD
        sta flash_col
        lda #100
        jsr msg_begin
        PRINT t_shlost, t_shlost_X, ROW_SUB, COL_SHIELD
@live:  sec
        rts
@die:   lda #G_DYING
        sta game
        lda #100
        sta g_timer
        lda #3
        jsr sfx_play
        lda #40
        sta flash
        lda #10
        sta flash_col
        jsr sp_flush
        lda #SET_DEATH
        jsr say_set
@no:    clc
        rts

; inv_update: the moment after the shield's hit: you blink
inv_update:
        lda inv_t
        beq @rts
        dec inv_t
        jmp draw_player
@rts:   rts

; zap_at: A = the char at (cx, cy): a robot there is destroyed (points)
zap_at:
        cmp #CH_ROBOT
        bcc @rts
        cmp #CH_ROBOT + NKIND
        bcs @rts
        jsr find_robot
        bmi @rts
        lda #1
        jmp kill_robot
@rts:   rts

dying_frame:
        jsr expl_update
        lda px
        sta cx
        lda py
        sta cy
        lda g_timer
        and #4
        beq :+
        lda #1
        sta pcol
        lda #CH_PD0
        bne :++
:       lda #3
        sta pcol
        lda #CH_PD1
:       jsr put_cell
        dec g_timer
        bne @rts
        jsr sid_quiet
        ldx m_i                 ; the robots left stay; you start again
        lda robots_left         ; where you came in
        sta m_rob,x
        dec lives
        beq :+
        jmp room_start
:       jmp game_over
@rts:   rts

game_over:
        lda #G_OVER
        sta game
        lda #250
        sta g_timer
        lda #0
        sta fire_new
        PRINT t_over, 14, 12, 10
        jsr check_hi
        jsr draw_hi
        jsr sp_flush
        lda #SET_OVER
        jmp say_set

over_frame:
        jsr expl_update
        dec g_timer
        bne :+
        jmp title
:       lda g_timer
        cmp #150
        bcs :+
        lda fire_new
        beq :+
        lda #0
        sta fire_new
        jmp title
:       rts

; ----------------------------------------------------------------------
;  shots
; ----------------------------------------------------------------------
pbullets_update:
        ldx #0
@l:     lda pb_on,x
        beq @n
        stx cur
        lda pb_x,x
        sta cx
        lda pb_y,x
        sta cy
        jsr get_cell
        cmp #CH_PBH
        beq :+
        cmp #CH_PBV
        bne :++
:       lda #32
        sta (scr),y
:       ldx cur
        ldy pb_d,x
        lda pb_x,x
        clc
        adc dir_dx,y
        sta pb_x,x
        sta cx
        lda pb_y,x
        clc
        adc dir_dy,y
        sta pb_y,x
        sta cy
        jsr pb_enter
        ldx cur
@n:     inx
        cpx #MAXPB
        bne @l
        rts

; pb_enter: X = player shot (cur), (cx, cy) = its new cell
pb_enter:
        lda cx
        cmp #40
        bcs @gone
        lda cy
        cmp #ROW_TOP
        bcc @gone
        cmp #ROW_BOT + 1
        bcs @gone
        jsr get_cell
        cmp #32
        beq @draw
        cmp #CH_EX0
        bcc :+
        cmp #CH_LZV + 1
        bcc @draw
:       cmp #CH_ROBOT           ; a robot (any kind)
        bcc :+
        cmp #CH_ROBOT + NKIND
        bcs :+
        jsr find_robot
        bmi @gone
        lda #1
        jsr kill_robot
        jmp @gone
:       cmp #CH_RB
        bne @gone
        jsr find_rbullet
        bmi @gone
        jsr remove_rbullet
@gone:  ldx cur
        lda #0
        sta pb_on,x
        rts
@draw:  ldx cur
        lda #1
        sta pb_on,x
        lda #COL_PB
        sta pcol
        lda pb_d,x
        cmp #2
        lda #CH_PBV
        bcc :+
        lda #CH_PBH
:       jmp put_cell

rbullets_update:
        dec rb_tick
        bpl @rts
        lda rb_period
        sta rb_tick
        ldx #MAXRB - 1
@l:     lda rb_on,x
        beq @n
        stx cur_b
        lda rb_x,x
        sta cx
        lda rb_y,x
        sta cy
        jsr get_cell
        cmp #CH_RB
        bne :+
        lda #32
        sta (scr),y
:       ldx cur_b
        ldy rb_d,x
        lda rb_x,x
        clc
        adc dir_dx,y
        sta rb_x,x
        sta cx
        lda rb_y,x
        clc
        adc dir_dy,y
        sta rb_y,x
        sta cy
        jsr rb_enter
        ldx cur_b
@n:     dex
        bpl @l
@rts:   rts

; rb_enter: X = robot shot (cur_b), (cx, cy) = its new cell
rb_enter:
        stx cur_b
        lda cx
        cmp #40
        bcs @gone
        lda cy
        cmp #ROW_TOP
        bcc @gone
        cmp #ROW_BOT + 1
        bcs @gone
        jsr get_cell
        cmp #32
        beq @draw
        cmp #CH_EX0
        bcc :+
        cmp #CH_LZV + 1
        bcc @draw
:       cmp #CH_ROBOT           ; a robot (any kind)
        bcc :+
        cmp #CH_ROBOT + NKIND
        bcs :+
        jsr find_robot
        bmi @gone
        lda #0
        jsr kill_robot
        jmp @gone
:       cmp #CH_PR0
        bcc :+
        cmp #CH_PD1 + 1
        bcs :+
        jsr player_die
        jmp @gone
:       cmp #CH_PBH
        beq :+
        cmp #CH_PBV
        bne @gone
:       jsr find_pbullet
        bmi @gone
        lda #0
        sta pb_on,x
        lda #32
        ldy cx
        sta (scr),y
@gone:  ldx cur_b
        lda rb_on,x
        beq :+
        lda #0
        sta rb_on,x
        dec rb_count
:       rts
@draw:  ldx cur_b
        lda rb_on,x
        bne :+
        lda #1
        sta rb_on,x
        inc rb_count
:       lda #COL_RB
        sta pcol
        lda #CH_RB
        jmp put_cell

; robot_fire: X = robot (cur_r), A = direction
robot_fire:
        sta rf_dir
        ldx #MAXRB - 1
:       lda rb_on,x
        beq @got
        dex
        bpl :-
        ldx cur_r
        rts
@got:   stx cur_b
        ldy cur_r
        lda r_x,y
        sta tmp
        lda r_y,y
        sta tmp+1
        ldy rf_dir
        tya
        sta rb_d,x
        lda tmp
        clc
        adc dir_dx,y
        sta rb_x,x
        sta cx
        lda tmp+1
        clc
        adc dir_dy,y
        sta rb_y,x
        sta cy
        lda #1
        jsr sfx_play
        ldx cur_b
        jsr rb_enter
        ldx cur_r
        rts

remove_rbullet:                 ; X = robot shot
        lda #0
        sta rb_on,x
        dec rb_count
        lda rb_x,x
        sta cx
        lda rb_y,x
        sta cy
        jsr get_cell
        cmp #CH_RB
        bne :+
        lda #32
        sta (scr),y
:       rts

; find_robot / find_pbullet / find_rbullet: at (cx, cy) -> X, N set if none
find_robot:
        ldx #MAXR - 1
@l:     lda r_on,x
        beq @n
        lda r_x,x
        cmp cx
        bne @n
        lda r_y,x
        cmp cy
        beq @f
@n:     dex
        bpl @l
@f:     rts

find_pbullet:
        ldx #MAXPB - 1
@l:     lda pb_on,x
        beq @n
        lda pb_x,x
        cmp cx
        bne @n
        lda pb_y,x
        cmp cy
        beq @f
@n:     dex
        bpl @l
@f:     rts

find_rbullet:
        ldx #MAXRB - 1
@l:     lda rb_on,x
        beq @n
        lda rb_x,x
        cmp cx
        bne @n
        lda rb_y,x
        cmp cy
        beq @f
@n:     dex
        bpl @l
@f:     rts

; ----------------------------------------------------------------------
;  robots
; ----------------------------------------------------------------------
robots_update:
        ldx #0
@l:     stx cur_r
        lda r_on,x
        beq @n
        dec r_t,x
        bne @n
        jsr robot_act
@n:     ldx cur_r
        inx
        cpx #MAXR
        bne @l
        rts

; emp_update: while emp_t runs (a step every 2 frames; play_frame: the
; robots stand still), the robots grey; in the last EMP_WARN steps they
; blink with their own colours; at the end their own colours again
emp_update:
        lda emp_t
        beq @rts
        lda ticks
        and #1
        bne @rts
        dec emp_t
        beq @own
        lda emp_t
        cmp #EMP_WARN
        bcs @rts
        and #4
        beq @own
        lda #1
        jmp emp_paint
@own:   lda #0
        jmp emp_paint
@rts:   rts

; emp_paint: A = 0: every robot in its kind's colour, else grey
; (COL_FROZEN); keeps cx, cy
emp_paint:
        sta tmp
        ldx #MAXR - 1
@l:     lda r_on,x
        beq @n
        ldy r_y,x
        jsr cell_ptr
        lda #COL_FROZEN
        ldy tmp
        bne :+
        ldy r_k,x
        lda rk_color,y
:       ldy r_x,x
        sta (col),y
@n:     dex
        bpl @l
        rts

; robot_act: X = robot (cur_r): shoot when in line, else walk
robot_act:
        ldy r_k,x               ; the pace: the level's, slower or faster by
        lda rob_period          ; kind (rk_dper, signed), at least 6 frames
        clc
        adc rk_dper,y
        cmp #6
        bcs :+
        lda #6
:       sta tmp
        jsr random
        and #7
        clc
        adc tmp
        sta r_t,x
        lda r_cool,x
        beq @cf
        dec r_cool,x
        jmp robot_move
@cf:    lda rk_fire,y           ; this kind never shoots
        beq robot_move
        lda rb_count
        cmp rob_shots
        bcs robot_move
        lda r_x,x
        cmp px
        bne @ry
        lda py
        cmp r_y,x
        lda #0
        bcc @fire
        lda #1
        bne @fire
@ry:    lda r_y,x
        cmp py
        bne robot_move
        lda px
        cmp r_x,x
        lda #2
        bcc @fire
        lda #3
@fire:  sta tmp+3
        jsr random              ; its aim: rk_fire of 256
        ldy r_k,x
        cmp rk_fire,y
        bcs robot_move
        lda tmp+3
        jsr robot_fire
        ldx cur_r
        ldy r_k,x
        lda rk_cool,y
        sta r_cool,x
        rts

robot_move:
        lda px
        sec
        sbc r_x,x
        sta rm_dx
        bpl :+
        eor #$FF
        clc
        adc #1
:       sta rm_adx
        lda py
        sec
        sbc r_y,x
        sta rm_dy
        bpl :+
        eor #$FF
        clc
        adc #1
:       sta rm_ady
        ora rm_adx
        beq @rts
        lda #3
        ldy rm_dx
        bpl :+
        lda #2
:       sta rm_hd
        lda #1
        ldy rm_dy
        bpl :+
        lda #0
:       sta rm_vd
        lda rm_adx
        cmp rm_ady
        bcc @vfirst
        lda rm_hd
        sta rm_d1
        lda rm_vd
        sta rm_d2
        lda rm_ady
        bne @try
        lda #$FF
        sta rm_d2
        bne @try
@vfirst:
        lda rm_vd
        sta rm_d1
        lda rm_hd
        sta rm_d2
        lda rm_adx
        bne @try
        lda #$FF
        sta rm_d2
@try:   jsr random              ; sometimes the other way first
        and #7
        bne :+
        lda rm_d2
        bmi :+
        ldy rm_d1
        sta rm_d1
        sty rm_d2
:       lda rm_d1
        jsr robot_try
        bcs @rts
        lda rm_d2
        bmi @rts
        jsr robot_try
@rts:   rts

; robot_try: X = robot (cur_r), A = direction -> C set: done (moved or
; something happened), C clear: did not go (X = cur_r again)
robot_try:
        tay
        lda r_x,x
        clc
        adc dir_dx,y
        sta cx
        lda r_y,x
        clc
        adc dir_dy,y
        sta cy
        lda cx                  ; robots stay off the border
        jeq @blk
        cmp #39
        jcs @blk
        lda cy
        cmp #ROW_TOP + 1
        jcc @blk
        cmp #ROW_BOT
        jcs @blk
        jsr get_cell
        cmp #32
        jeq @go
        cmp #CH_EX0
        bcc :+
        cmp #CH_LZV + 1
        jcc @go
:       cmp #CH_WALL
        bcc :+
        cmp #CH_WALL + 16
        bcs :+
        jsr random              ; a wall: the clever ones stop (rk_smart:
        ldy r_k,x               ; by kind)
        cmp rk_smart,y
        jcc @blk
        lda #1
        jsr kill_robot
        sec
        rts
:       cmp #CH_ROBOT           ; another robot (any kind)
        bcc :+
        cmp #CH_ROBOT + NKIND
        bcs :+
        jsr random
        ldy r_k,x
        cmp rk_smart,y
        bcc @blk
        jsr find_robot          ; crash: both
        bmi @blk
        lda #1
        jsr kill_robot
        ldx cur_r
        lda #1
        jsr kill_robot
        sec
        rts
:       cmp #CH_PR0
        bcc :+
        cmp #CH_PD1 + 1
        bcs :+
        jsr player_die
        ldx cur_r
        lda sh_took             ; the shield took it: this robot is fried
        beq @pd
        lda #1
        jsr kill_robot
@pd:    sec
        rts
:       cmp #CH_SPARK
        bne :+
        lda #0
        jsr kill_robot
        sec
        rts
:       cmp #CH_RB
        bne :+
        jsr find_rbullet
        bmi @blk
        jsr remove_rbullet
        ldx cur_r
        lda #0
        jsr kill_robot
        sec
        rts
:       cmp #CH_PBH
        beq :+
        cmp #CH_PBV
        bne @blk
:       jsr find_pbullet
        bmi @blk
        lda #0
        sta pb_on,x
        lda #32
        ldy cx
        sta (scr),y
        ldx cur_r
        lda #1
        jsr kill_robot
        sec
        rts
@blk:   ldx cur_r
        clc
        rts
@go:    lda cx
        pha
        lda cy
        pha
        lda r_x,x
        sta cx
        lda r_y,x
        sta cy
        lda #32
        jsr put_cell
        pla
        sta cy
        sta r_y,x
        pla
        sta cx
        sta r_x,x
        jsr draw_robot
        sec
        rts

; kill_robot: X = robot, A = 1: points for the player (X, cx, cy changed)
kill_robot:
        sta kr_score
        lda r_on,x
        beq @rts
        lda #0
        sta r_on,x
        lda r_k,x
        sta kr_kind
        lda r_x,x
        sta cx
        lda r_y,x
        sta cy
        jsr expl_add
        lda #2
        jsr sfx_play
        dec robots_left
        lda kr_score
        beq @nopts
        ldy kr_kind             ; the points of its kind (BCD)
        lda rk_p100,y
        beq :+
        jsr add_score_100
:       ldy kr_kind
        lda rk_p1,y
        beq :+
        jsr add_score
:       jsr random              ; last words, sometimes
        and #3
        bne @nopts
        lda #SET_HIT
        jsr say_idle
@nopts: lda robots_left
        bne @rts
        lda bonus_done
        bne @rts
        inc bonus_done
        jmp room_bonus
@rts:   rts

; ----------------------------------------------------------------------
;  explosions
; ----------------------------------------------------------------------
expl_add:                       ; at (cx, cy)
        ldx #MAXEX - 1
:       lda ex_t,x
        beq @got
        dex
        bpl :-
        ldx #0
@got:   lda #15
        sta ex_t,x
        lda cx
        sta ex_x,x
        lda cy
        sta ex_y,x
        lda #COL_EXPL
        sta pcol
        lda #CH_EX0
        jmp put_cell

expl_update:
        ldx #MAXEX - 1
@l:     lda ex_t,x
        beq @n
        dec ex_t,x
        lda ex_x,x
        sta cx
        lda ex_y,x
        sta cy
        jsr get_cell
        cmp #CH_EX0
        bcc @n
        cmp #CH_EX2 + 1
        bcs @n
        lda ex_t,x
        beq @clr
        cmp #11
        bcs @f0
        cmp #6
        bcs @f1
        lda #CH_EX2
        bne @set
@f0:    lda #CH_EX0
        bne @set
@f1:    lda #CH_EX1
@set:   ldy cx
        sta (scr),y
        jmp @n
@clr:   lda #32
        ldy cx
        sta (scr),y
@n:     dex
        bpl @l
        rts

; ----------------------------------------------------------------------
;  the spark: comes in where you came in, flies through walls
; ----------------------------------------------------------------------
spark_start:
        lda #1
        sta sk_on
        ldx entry_side
        lda door_x,x
        sta sk_x
        sta cx
        lda door_y,x
        sta sk_y
        sta cy
        jsr get_cell
        sta sk_uch
        lda (col),y
        sta sk_ucol
        lda #COL_SPARK
        sta pcol
        lda #CH_SPARK
        jsr put_cell
        ldx level
        lda lv_skper,x
        sta sk_per
        sta sk_t
        lda #100
        sta sk_acc
        lda #6
        jsr sfx_play
        jsr sp_flush
        lda #SET_SPARK
        jmp say_set

; spark_out: the spark is gone (it hit you, the shield took it; it was
; not drawn on your cell yet); the next one when the room's time is up
spark_out:
        lda #0
        sta sk_on
        ldx level
        lda lv_spark,x
        sta room_t
        lda #8
        sta room_pre
        rts

spark_update:
        lda sk_on
        jeq @rts
        dec sk_acc              ; faster and faster
        bne :+
        lda #100
        sta sk_acc
        lda sk_per
        cmp #4
        bcc :+
        dec sk_per
:       dec sk_t
        jne @rts
        lda sk_per
        sta sk_t
        lda sk_x
        sta cx
        lda sk_y
        sta cy
        lda sk_ucol
        sta pcol
        lda sk_uch
        jsr put_cell
        lda px
        cmp sk_x
        beq @sy
        bcs :+
        dec sk_x
        jmp @sy
:       inc sk_x
@sy:    lda py
        cmp sk_y
        beq @cell
        bcs :+
        dec sk_y
        jmp @cell
:       inc sk_y
@cell:  lda sk_x
        sta cx
        lda sk_y
        sta cy
        jsr get_cell
        sta sk_uch
        lda (col),y
        sta sk_ucol
        lda sk_uch
        cmp #CH_ROBOT           ; a robot (any kind)
        bcc :+
        cmp #CH_ROBOT + NKIND
        bcs :+
        jsr find_robot
        bmi @sp
        lda #0
        jsr kill_robot
        jmp @sp
:       cmp #CH_PR0
        bcc :+
        cmp #CH_PD1 + 1
        bcs :+
        jsr player_die
        jcs spark_out           ; you live (the shield): the spark is gone
        jmp @sp
:       cmp #CH_RB
        bne :+
        jsr find_rbullet
        bmi @sp
        jsr remove_rbullet
        jmp @sp
:       cmp #CH_PBH
        beq :+
        cmp #CH_PBV
        bne :++
:       jsr find_pbullet
        bmi @sp
        lda #0
        sta pb_on,x
        jmp @sp
:       cmp #CH_EX0
        bcc @draw
        cmp #CH_LZV + 1
        bcs @draw
@sp:    lda #32
        sta sk_uch
        lda #COL_TEXT
        sta sk_ucol
@draw:  lda sk_x
        sta cx
        lda sk_y
        sta cy
        lda #COL_SPARK
        sta pcol
        lda #CH_SPARK
        jmp put_cell
@rts:   rts

; levels (every 4 rooms one more, up to 8); the robot kinds (their pace
; on top of lv_period, aim, wits, points, colour) and their mix by level
; (lv_mix) come from gen_vezerk.py (KINDS, LV_MIX)
lv_period:  .byte 40, 34, 30, 26, 22, 19, 16, 14, 12   ; frames per robot step
lv_shots:   .byte 0, 1, 1, 2, 2, 3, 3, 4, 4            ; robot shots at once
lv_rbper:   .byte 4, 4, 3, 3, 3, 2, 2, 2, 2            ; frames per shot step
lv_spark:   .byte 156, 144, 131, 119, 106, 94, 81, 75, 69  ; x 8 frames
lv_skper:   .byte 14, 13, 12, 11, 10, 9, 8, 8, 7       ; spark: frames per step
lv_robots:  .byte 5, 6, 6, 7, 8, 8, 9, 10, 11

; ======================================================================
;  tables and data
; ======================================================================
row_lo:
.repeat 25, i
        .byte <(SCREEN + i * 40)
.endrep
row_hi:
.repeat 25, i
        .byte >(SCREEN + i * 40)
.endrep
wrow_lo:
.repeat 25, i
        .byte <(WMAP + i * 40)
.endrep
wrow_hi:
.repeat 25, i
        .byte >(WMAP + i * 40)
.endrep

.segment "BSS"
WMAP:       .res 1024           ; wall map, 40 x 25 (1 wall, 2 door)
mz_w:       .res MZ_CELLS       ; room cells: walls east (bit 0), south (1)
mz_in:      .res MZ_CELLS       ; flood fill: cell reached
mz_used:    .res 8              ; post has a wall
mz_ck:      .res 24             ; walls that could be knocked out: cell,
mz_cb:      .res 24             ; wall bit
mz_p:       .res 1
mz_d:       .res 1
mz_i:       .res 1
mz_j:       .res 1
mz_chg:     .res 1
game:       .res 1
g_timer:    .res 1
inp:        .res 1
fire_old:   .res 1
fire_new:   .res 1
last_axis:  .res 1
dg_h:       .res 1              ; player_diag: horizontal direction, target
dg_x:       .res 1
dg_y:       .res 1
flash:      .res 1
flash_col:  .res 1
rn_n:       .res 1
rn_r:       .res 1
rn_c:       .res 1
t_cnt:      .res 1
logo_shine: .res 1
sub_x:      .res 1
sub_pos:    .res 1
sub_timer:  .res 1
msg_t:      .res 1              ; frames the message keeps the subtitle row
sub_line:   .res 40             ; the words, as on the subtitle row
sw_len:     .res 1
say_buf:    .res 16
sb_n:       .res 1
sb_len:     .res 1
sb_i:       .res 1
score:      .res 3
hi:         .res 3
lives:      .res 1
level:      .res 1
m_x:        .res 1              ; the room on the map: column, row, number
m_y:        .res 1
m_i:        .res 1
map_seed:   .res 2              ; the layouts of this base's rooms
rs_save:    .res 2              ; room_seed: the running random numbers
mission:    .res 1              ; 0..3: harder robots
mission_bcd: .res 1
alert:      .res 1              ; 1: data stolen, self-destruct on
alert_say:  .res 1              ; frames to the robots' alarm call
esc_m:      .res 1              ; the time left: minutes, seconds (BCD),
esc_s:      .res 1              ; frames to the next second
esc_f:      .res 1
laser:      .res 1              ; laser shots (BCD)
map_all:    .res 1              ; 1: the map power-up taken (whole base)
key_t:      .res 1              ; T just pressed (tester, -D CHEAT), T held
t_old:      .res 1
say_coins:  .res 1              ; 1: the first room says SET_START
lz_t:       .res 1              ; the beam: frames left, start, direction,
lz_x:       .res 1              ; length, where it hit a wall
lz_y:       .res 1
lz_d:       .res 1
lz_n:       .res 1
lz_hx:      .res 1
lz_hy:      .res 1
it_type:    .res 1              ; the item in this room, where it lies
it_x:       .res 1
it_y:       .res 1
gm_n:       .res 1              ; gen_map, map_draw
gm_c:       .res 1
gm_sp:      .res 1
gm_r0:      .res 1
gm_r1:      .res 1
gm_d:       .res 4
key_m:      .res 1              ; M just pressed
rm_end:     .res 1              ; render_rows: the last row + 1, wall colour
rm_wcol:    .res 1
entry_side: .res 1
robots_left: .res 1
robots_total: .res 1
bonus_done: .res 1
room_t:     .res 1
room_pre:   .res 1
say_gap:    .res 1              ; frames until the robots chatter again
taunt_t:    .res 1
rob_period: .res 1
rob_shots:  .res 1
rb_period:  .res 1
rb_tick:    .res 1
rb_count:   .res 1
px:         .res 1
py:         .res 1
pdir:       .res 1
pface:      .res 1
pwalk:      .res 1
pmt:        .res 1
pcool:      .res 1
cur:        .res 1
cur_b:      .res 1
cur_r:      .res 1
rf_dir:     .res 1
kr_score:   .res 1
kr_kind:    .res 1
emp_t:      .res 1              ; EMP: steps of 2 frames left (0: off)
shield:     .res 1              ; 1: you have the shield
sh_took:    .res 1              ; player_die: 1 = the shield took this hit
inv_t:      .res 1              ; frames safe after the shield's hit
t_bank:     .res 1              ; time capsules taken before the alarm
rm_dx:      .res 1
rm_dy:      .res 1
rm_adx:     .res 1
rm_ady:     .res 1
rm_hd:      .res 1
rm_vd:      .res 1
rm_d1:      .res 1
rm_d2:      .res 1
r_on:       .res MAXR
r_x:        .res MAXR
r_y:        .res MAXR
r_t:        .res MAXR
r_cool:     .res MAXR
r_k:        .res MAXR           ; its kind (0..NKIND-1: rk_* in vz_data.inc)
mg:         .res 1              ; machine gun shots (BCD, 2 digits), hundreds
mg_h:       .res 1
weapon:     .res 1              ; 1: the machine gun first, 0: the laser
pf_mg:      .res 1              ; player_fire: 1 = the machine gun
pb_on:      .res MAXPB
pb_x:       .res MAXPB
pb_y:       .res MAXPB
pb_d:       .res MAXPB
rb_on:      .res MAXRB
rb_x:       .res MAXRB
rb_y:       .res MAXRB
rb_d:       .res MAXRB
ex_t:       .res MAXEX
ex_x:       .res MAXEX
ex_y:       .res MAXEX
sk_on:      .res 1
sk_x:       .res 1
sk_y:       .res 1
sk_t:       .res 1
sk_per:     .res 1
sk_acc:     .res 1
sk_uch:     .res 1
sk_ucol:    .res 1
; the music player: per channel (voice 1, voice 2)
m_old:      .res 1
eye_shown:  .res 1              ; the position of the robots' eye on screen
wg_row:     .res 1              ; wall_glow: the next row, rows left, colour
wg_n:       .res 1
wg_col:     .res 1
; ======================================================================
.segment "HIBSS"                ; RAM at $8000 (vezerk.cfg), not cleared
m_conn:     .res MAP_N          ; the doors of each room: up 1, down 2,
                                ; left 4, right 8
m_rob:      .res MAP_N          ; robots left ($FF: a full room)
m_item:     .res MAP_N          ; IT_BONUS / LASER / LIFE / TERM
m_dist:     .res MAP_N          ; rooms to the entrance
m_flag:     .res MAP_N          ; MF_SEEN
m_stack:    .res MAP_N          ; gen_map: the way (tree), the queue
save_scr:   .res 23 * 40        ; the room under the map (rows 1..23)
save_col:   .res 23 * 40
.segment "CODE"
