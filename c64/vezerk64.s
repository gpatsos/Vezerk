; ----------------------------------------------------------------------
;  vezerk64.s - VEZERK for the C64 with the Magic Voice speech module
;
;  The game (game.s) is the one of the Plus/4 version (the folder above): it uses
;  the screen memory as its map of who stands where.  Around it, for the
;  C64: sprites (sprites.s), SID (sound64.s), speech (speech64.s, queue.s),
;  the title (title.s, music64.s) and this file: start, interrupt, input.
;
;  Memory: $0801 code, $4000 VIC bank 1 (charset $4000, screen $4800,
;  sprites $4C00), then texts, tables and words; $A000 variables.
;  ROMs off ($01 = $35).
;
;  -D AUTO: plays by itself (tests); shows frames lost, sprites reused
;  -D SPTEST (-D SFXON (-D SFXBLOCK)): do the effects disturb the speech?
;  -D SFXDEMO: first all the effects, one after the other
;  -D TRAD: the title begins with the traditional music
;  -D CHEAT: T: to the next goal; -D AUTO -D CHEAT -D TOUR: a short mission
; ----------------------------------------------------------------------
CHARSET     = $4000
SCREEN      = $4800
SPRITES     = $4C00
ATTR        = $D800
ANN_N       = 0                 ; (the announcer: switched off, as on the Plus/4)

ROW_TOP     = 1                 ; border rows of the room
ROW_BOT     = 23
ROW_SUB     = 24                ; subtitles

MAXR        = 12                ; robots
MAXPB       = 8                 ; player shots (the machine gun's; else 2)
MAXRB       = 4                 ; robot shots
MAXEX       = 8                 ; explosions

IN_UP       = 1
IN_DOWN     = 2
IN_LEFT     = 4
IN_RIGHT    = 8
IN_FIRE     = 16

G_TITLE     = 0
G_PLAY      = 1
G_DYING     = 2
G_EXIT      = 3
G_OVER      = 4
G_MAP       = 5                 ; the map on screen (the game waits)
G_BRIEF     = 6                 ; the mission briefing
G_WIN       = 7                 ; out of the base in time: the time bonus

P_PERIOD    = 5                 ; TV frames per step of the player
P_COOL      = 7                 ; TV frames between two shots
MG_COOL     = 4                 ; the same, the machine gun

MAP_W       = 10                ; the base: 10 x 10 rooms, room = y * 10 + x
MAP_N       = MAP_W * MAP_W
ENT_X       = 4                 ; the entrance: its outside door is at the
ENT_Y       = 9                 ; bottom of this room
ENT_I       = ENT_Y * MAP_W + ENT_X
N_LOOPS     = 24                ; doors on top of the spanning tree
IT_BONUS    = 1                 ; m_item: what lies in a room
IT_LASER    = 2
IT_LIFE     = 3
IT_TERM     = 4
IT_MAP      = 5                 ; the map power-up: the whole base on the map
IT_EMP      = 6                 ; EMP: the robots of the room stand still
IT_SHIELD   = 7                 ; the shield: takes one hit
IT_TIME     = 8                 ; the time capsule: 20 seconds more to escape
IT_GUN      = 9                 ; the machine gun: 100 shots
EMP_TIME    = 200               ; EMP: steps of 2 frames (8 s); the last
EMP_WARN    = 50                ; EMP_WARN steps (2 s) the robots blink
SH_INV      = 75                ; frames safe (blinking) after the shield's hit
MF_SEEN     = 1                 ; m_flag: you have been there
ESC_BASE    = $30               ; time to escape: 0:30 and 0:15 for each
ESC_ROOM    = $15               ; room of the way out (BCD seconds)
LASER_SHOTS = $50               ; laser shots a power-up (BCD; at most 99)
LZ_TIME     = 8                 ; frames the laser beam stays
MAP_X0      = 6                 ; the map screen: room (x, y) at column
MAP_Y0      = 3                 ; 6 + 3x, row 3 + 2y

COL_WALL    = 14
COL_DOOR    = 2                 ; (no colour of glow_tab)
COL_PLAYER  = 13
COL_PB      = 3
COL_RB      = 8
COL_SPARK   = 1
COL_EXPL    = 7
COL_TEXT    = 1
COL_SCORE   = 7
COL_SUB     = 7
COL_LASER   = 10
COL_TERM    = 3                 ; the terminal; red once used:
COL_TERMON  = 10
COL_TIME    = 7
COL_TIMELOW = 10                ; the last 15 seconds
COL_IMAP    = 13                ; the map power-up
COL_IEMP    = 4                 ; the EMP power-up
COL_FROZEN  = 12                ; robots under EMP: grey, switched off
COL_SHIELD  = 3                 ; the shield, you with it (cyan)
COL_FLASH   = 1                 ; you blinking after the shield's hit
COL_RING2   = 14                ; its ring glows: cyan and light blue
COL_ITIME   = 7                 ; the time capsule
COL_GUN     = 14                ; the machine gun

; zero page
ptr         = $02
ptr2        = $04
scr         = $06
col         = $08
SP_PTR      = $0A
.ifdef REALMV
SP_NMI      = 1                 ; speech64.s: fed by NMIs, as the module's ROM does it
.endif
tmp         = $0C               ; (4)
cx          = $10
cy          = $11
rnd         = $12               ; (2)
ticks       = $14
pcol        = $15
wup         = $16               ; (2)
wdn         = $18               ; (2)
fw_last     = $1E               ; frame_wait

        .import __BSS_RUN__, __BSS_SIZE__
        .macpack longbranch

.macro PRINT str, px_, py_, colr
        lda #<str
        sta ptr2
        lda #>str
        sta ptr2+1
        ldx #px_
        ldy #py_
        lda #colr
        jsr print_at
.endmacro

.segment "LOADADDR"
        .word $0801
.segment "CODE"
        .word :+, 10            ; 10 SYS2061
        .byte $9E, "2061", 0
:       .word 0
start:
        sei
        cld
        ldx #$FF
        txs
        lda #0
        sta $D011               ; screen off while setting up
        sta $D020
        sta $D021
        sta $D015
        sta $D01A
        lda #$7F                ; no interrupts from the CIAs
        sta $DC0D
        sta $DD0D
        lda $DC0D
        lda $DD0D
        lda #$35                ; RAM under BASIC and KERNAL
        sta $01
        lda #<__BSS_RUN__       ; BSS: zeros
        sta ptr
        lda #>__BSS_RUN__
        sta ptr+1
        ldx #>(__BSS_SIZE__ + 255)
        lda #0
        tay
:       sta (ptr),y
        iny
        bne :-
        inc ptr+1
        dex
        bne :-
        lda #<irq
        sta $FFFE
        lda #>irq
        sta $FFFF
.ifdef REALMV
        lda #<sp_nmi_irq        ; feeds a real speech chip
        sta $FFFA
        lda #>sp_nmi_irq
        sta $FFFB
.else
        lda #<nmi
        sta $FFFA
        lda #>nmi
        sta $FFFB
.endif
        lda $DD00               ; VIC bank 1: $4000-$7FFF
        and #$FC
        ora #2
        sta $DD00
        lda #$20                ; screen $4800, chars $4000
        sta $D018
        lda #$08
        sta $D016
        lda #0
        sta $D017
        sta $D01D
        sta $D01B
        lda #11                 ; the robots' dark parts, their eye
        sta $D025
        lda #10
        sta $D026
        ldx #MAXR - 1
:       txa
        sta s_ord,x
        dex
        bpl :-
        inc sm_back
        lda #$C3
        sta rnd
        lda #$5A
        sta rnd+1
        jsr sid_init
        lda #<w_vice            ; the words for VICE's speech chip
        sta sp_vocab
        lda #>w_vice
        sta sp_vocab+1
        jsr sp_init
        jsr clear_screen
.ifdef TRAD
        inc mu_tune
.endif
        lda #BOTTOM
        sta $D012
        lda #1
        sta $D019
        sta $D01A
        jsr sp_timer            ; CIA 1 timer A: the speech, every 4 ms
        jsr sid_tune
        lda #$11
        sta $DC0E
        lda #$81
        sta $DC0D
        lda #$1B
        sta $D011
        cli
.ifdef SPTEST                   ; the first 12 words, silent effects meanwhile
        ldx #0
@sp:    txa
        pha
        inc sp_lock
        jsr sp_start
        dec sp_lock
        ldy #11
@sw:    lda ticks
        clc
        adc #8
:       cmp ticks
        bne :-
.ifdef SFXON
        tya
        pha
        and #3
        tay
        lda @se,y
        jsr sfx_play
        pla
        tay
.endif
        dey
        bne @sw
        pla
        tax
        inx
        cpx #12
        bne @sp
@halt:  jmp @halt
@se:    .byte 12, 3, 9, 6
.endif
.ifdef SFXDEMO
        lda #15
        sta sfx_vol
        ldx #0
:       txa
        jsr sfx_play
        lda ticks
        clc
        adc #90
:       cmp ticks
        bne :-
        inx
        cpx #15
        bne :--
.endif
        jmp title

nmi:    rti

; sid_tune: NTSC: the SID's clock is 3.8 % faster: the notes' frequencies less
; 1/32 and 1/256 (right to 3 cents)
sid_tune:
        lda sp_ntsc
        beq @rts
        ldx #SF_N - 1
@n:     lda sf_lo,x
        sta tmp
        lda sf_hi,x
        sta tmp+1
        sta tmp+2
        ldy #5
:       lsr tmp+1
        ror tmp
        dey
        bne :-
        lda tmp
        clc
        adc tmp+2
        sta tmp
        bcc :+
        inc tmp+1
:       lda sf_lo,x
        sec
        sbc tmp
        sta sf_lo,x
        lda sf_hi,x
        sbc tmp+1
        sta sf_hi,x
        dex
        bpl @n
@rts:   rts

; ----------------------------------------------------------------------
;  irq: raster: sprites; at the bottom of the screen also the frame count,
;  effects, border.  Timer: the speech chip is fed.  That takes a while, so
;  the raster interrupt may come in between (sprites on time)
; ----------------------------------------------------------------------
irq:
        pha
        txa
        pha
        tya
        pha
        cld
        lda $D019
        and #1
        beq @timer
        sta $D019
        lda ev_i                ; sprites left to use again?  Else it is the
        cmp ev_end              ; frame interrupt at the bottom
        bne @event
.ifdef AUTO
        lda game
        beq :+
        lda spr_ready
        bne :+
        inc lost
:
.endif
        jsr spr_top
        lda sp_ntsc             ; NTSC: 60 frames a second, the game, its music
        beq @step               ; and effects take 5 of 6
        dec six
        bpl @step
        lda #5
        sta six
        bne @timer
@step:  inc ticks
.ifdef SFXBLOCK
        jsr sfx_run             ; (SPTEST: the simple way, to compare)
.else
        inc sfx_due
.endif
        lda flash
        beq :+
        dec flash
        and #2
        beq :+
        lda flash_col
:       cmp border              ; (only when it changes: a write shows as a dot)
        beq @timer
        sta border
        sta $D020
        jmp @timer
@event: jsr spr_event
@timer: lda $DC0D
        and #1
        beq @out
        lda sp_lock
        bne @out
        inc sp_lock
        cli
.ifdef AUTO
        inc au_poll
.endif
        jsr sp_poll
        sei
        dec sp_lock
@out:   lda sfx_due             ; the effects last, and not in the middle of
        beq @pop                ; feeding the speech chip, which must be on
        lda sp_lock             ; time: the interrupts may come in between
        bne @pop
        sta sfx_due
        cli
        jsr sfx_run
        sei
@pop:   pla
        tay
        pla
        tax
        pla
        rti

; ----------------------------------------------------------------------
;  input: joystick in either port, cursor keys, space
; ----------------------------------------------------------------------
; joy: A = both joysticks, 1 = pressed (bits as IN_*)
joy:    lda #$FF
        sta $DC00
        lda $DC00
        and $DC01
        eor #$FF
        and #$1F
        rts

; key_row: A = keyboard row select -> A = its keys, 1 = pressed (none while
; a joystick is used: it disturbs the keyboard)
key_row:
        pha
        jsr joy
        beq :+
        pla
        lda #0
        rts
:       pla
        sta $DC00
        lda $DC01
        ldx #$FF
        stx $DC00
        eor #$FF
        rts

read_input:
.ifdef AUTO
        jsr auto_input
        jmp @fire
.endif
        jsr joy
        sta inp
        bne @fire
        lda #$FD                ; a shift key?
        jsr key_row
        and #$80
        sta tmp
        lda #$BF
        jsr key_row
        and #$10
        ora tmp
        sta tmp
        lda #$FE                ; right: bit 2, down: bit 7
        jsr key_row
        tay
        and #$04
        beq :+
        lda #IN_RIGHT
        ldx tmp
        beq @h
        lda #IN_LEFT
@h:     sta inp
:       tya
        bpl :+
        lda #IN_DOWN
        ldx tmp
        beq @v
        lda #IN_UP
@v:     ora inp
        sta inp
:       lda #$7F                ; space
        jsr key_row
        and #$10
        ora inp
        sta inp
@fire:  lda inp                 ; fire_new: pressed since last taken
        and #IN_FIRE
        tax
        eor fire_old
        and #IN_FIRE
        and inp
        ora fire_new
        sta fire_new
        stx fire_old
        rts

.ifdef AUTO
; auto_input: a wandering player for the tests
auto_input:
        lda game
        cmp #G_PLAY
        beq @play
        lda #0
        ldx ticks
        cpx #200
        bcc :+
        lda #IN_FIRE
:       sta inp
.ifdef STRESS
        lda #4                  ; level 8: 11 or 12 robots
        sta mission
.endif
        rts
@play:
.ifdef TOUR
        jmp tour
.endif
.ifdef STRESS
        lda #5                  ; nothing hurts you
        sta inv_t
.endif
.ifdef WALK
        lda #5                  ; out of the first room on the right, then the
        sta inv_t               ; map for a while
        lda m_i
        cmp #ENT_I
        beq :+
        lda #0
        sta inp
        ldx au_max
        bne @rts
        inc au_max
        jmp map_open
:       ldx #IN_RIGHT
        lda px
        cmp #36
        bcc :+
        lda py
        cmp #13
        bcc :+
        ldx #IN_UP
:       stx inp
        rts
.endif
        lda ticks
        and #15
        bne @rts
        inc au_i
        ldx au_i
        lda au_i
        and #15
        tax
        lda au_tab,x
        sta inp
@rts:   rts
au_tab: .byte 0, 0, IN_UP, IN_LEFT | IN_FIRE, IN_LEFT, IN_RIGHT | IN_FIRE, IN_RIGHT, IN_UP | IN_FIRE
        .byte IN_UP, IN_RIGHT | IN_FIRE, 0, IN_LEFT | IN_FIRE, IN_DOWN, IN_RIGHT | IN_FIRE, IN_RIGHT, IN_UP | IN_FIRE
.ifdef TOUR
; tour (with CHEAT): a step every 64 frames: the laser; the terminal room; the
; data stolen; the entrance room; out through the outside door
tour:   lda #5
        sta inv_t
        lda #0
        sta inp
        inc au_i
        lda au_i
        and #63
        bne @go
        inc au_step
        ldx au_step
        cpx #1
        bne :+
        lda #$50
        sta laser
        lda #IN_FIRE
        sta inp
        jmp draw_laser
:       cpx #3
        beq @goal
        cpx #7
        bne :+
@goal:  jmp cheat_goal
:       cpx #5
        bne :+
        jmp term_touch
:       cpx #10
        bne @go
        ldy py                  ; to the outside door
        jsr cell_ptr
        ldy px
        lda #32
        sta (scr),y
        lda #19
        sta px
        lda #21
        sta py
        jmp draw_player
@go:    lda au_step
        cmp #10
        bcc @rts
        lda alert
        beq @rts
        lda #IN_DOWN
        sta inp
@rts:   rts
.endif
; auto_show: frames lost, sprites reused at most (hex, status row 27, 29)
auto_show:
        lda m_i                 ; (a new room: count again)
        asl a
        eor lives
        cmp au_room
        beq :+
        sta au_room
        lda #0
        sta lost
:       lda ticks               ; calls of sp_poll in 32 frames ($99 = 153)
        and #31
        bne :+
        lda au_poll
        sta au_p
        lda #0
        sta au_poll
:       lda au_p
        lsr a
        lsr a
        lsr a
        lsr a
        tax
        lda au_hex,x
        sta SCREEN + 32
        lda au_p
        and #15
        tax
        lda au_hex,x
        sta SCREEN + 33
        lda sp_errors
        ora #$30
        sta SCREEN + 39
        lda #COL_TEXT
        sta ATTR + 32
        sta ATTR + 33
        sta ATTR + 39
        lda sm_ev
        cmp au_max
        bcc :+
        sta au_max
:       lda lost
        lsr a
        lsr a
        lsr a
        lsr a
        tax
        lda au_hex,x
        sta SCREEN + 27
        lda lost
        and #15
        tax
        lda au_hex,x
        sta SCREEN + 28
        ldx au_max
        lda au_hex,x
        sta SCREEN + 30
        lda #COL_TEXT
        sta ATTR + 27
        sta ATTR + 28
        sta ATTR + 30
        rts
au_hex: .byte "0123456789", 1, 2, 3, 4, 5, 6
.endif

        .include "game.s"
        .include "title.s"
        .include "sprites.s"
        .include "sound64.s"
        .include "queue.s"
        .include "music64.s"
        .include "speech64.s"

.segment "BSS"
sp_lock:    .res 1
border:     .res 1
.ifdef AUTO
lost:       .res 1
au_i:       .res 1
au_step:    .res 1
au_max:     .res 1
au_poll:    .res 1
au_p:      .res 1
au_room:   .res 1
.endif

.segment "VIC"                  ; $4000
        .incbin "build/charset.bin"
        .res SPRITES - CHARSET - 2048, 32
        .incbin "build/sprites.bin"

.segment "DATA"
        .include "game_data.inc"
.ifdef REALMV                   ; -D REALMV: for a real Magic Voice
w_vice:     .incbin "words/real_clean.prg", 2
.else
w_vice:     .incbin "words/vice_slow.prg", 2
.endif
