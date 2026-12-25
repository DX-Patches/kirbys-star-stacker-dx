; Kirby's Star Stacker DX - CGB color engine (Bank $10). Screen records, RLE attribute maps, Bank-1 tiles,
; stamps and the 256B OAM/BG lookup tables live here; the 7-step fade palette tables live in Banks $11-$13,
; each starting with WritePal128 at $4000.

INCLUDE "common.inc"
INCLUDE "banks.inc"

SECTION "dx engine", ROMX[$4000], BANK[DX_ENGINE_BANK]

; Entry from $0100 with B = boot model ($11 on CGB/GBA).
BootCheck::
    ld a, b
    cp $11
    jr z, .is_cgb
    ld a, DX_LOCKOUT_BANK
    ld [rROMB], a
    jp Lockout

.is_cgb:
    ld sp, $DFFF
    xor a
    ld [wDxDialog], a
    ; Bit 1 is a color game's fast serial clock, and the boot ROM leaves it on. The game never writes it, and at
    ; that clock its way of stopping the port (00:$114D) sends one stray bit, which the other console counts.
    ldh [rSC], a

    ld hl, $4000
    push hl
    ld a, $01
    jp SwitchNoDI               ; in Bank 0: sets ROM bank 1, then ret -> 01:$4000

; Entry from $0150: SELECT + START + A + B. The game's own boot clears the rest; this puts back what only a color
; console has. SC stays as it is: a byte on its way to the other console arrives, as in the original.
DxRestart::
    ld sp, $FFFF                ; the boot clears WRAM first
.wait:
    ldh a, [rLY]
    cp $91
    jr nz, .wait

    xor a
    ldh [rLCDC], a
    call DxSetSpeed

    ld a, $80
    ldh [rBCPS], a
    ldh [rOCPS], a
    ld a, $FF                   ; white
    ld b, 64
.palettes:
    ldh [rBCPD], a
    ldh [rOCPD], a
    dec b
    jr nz, .palettes

    ld a, 1
    ldh [rVBK], a
    ld hl, $8000
    xor a
    ld b, a
.vram:
    REPT $2000 / 256
        ld [hl+], a
    ENDR
    dec b
    jr nz, .vram

    ldh [rVBK], a
    ld hl, $400C                ; 01:$4000 with the LCD already off
    push hl
    inc a
    jp SwitchNoDI

; ============================================================================
; ApplyScreen - called from 02:$425A with E = screen ID ($00..$28).
; Runs via FarCall (interrupts enabled, current bank is DX_ENGINE_BANK).
; ============================================================================
ApplyScreen::
    push bc
    push de
    push hl

    ld a, e
    ld [wDxScreen], a
    ld [wDxSgbMirror], a
    ld a, $A5
    ld [wDxInitDone], a

    ldh a, [rLCDC]
    ld [wDxSavedLcd], a
    bit 7, a
    jr z, .lcd_already_off
    call LcdOff
.lcd_already_off:

    ld a, [wDxScreen]
    cp NUM_SCREENS
    jr c, .id_ok
    xor a
.id_ok:
    ld l, a
    ld h, 0
    add hl, hl
    ld de, ScreenTable
    ld a, [wDxDialog]
    and a
    jr z, .table_ok
    ld de, DialogScreenTable    ; a board while its opening message is up has a record of its own
.table_ok:
    add hl, de
    ld a, [hl+]
    ld h, [hl]
    ld l, a

    ; ScreenRecord layout (all pointers in Bank $10 except pal_bank:pal_ptr):
    ;   +0:  db dyn_mode
    ;   +1:  db pal_bank
    ;   +2:  dw pal_ptr         (7 fade steps * 128 bytes in pal_bank)
    ;   +4:  db spr_hi          (high byte of page-aligned 256B OAM table in Bank $10)
    ;   +5:  db bg_hi           (high byte of page-aligned 256B BG table in Bank $10)
    ;   +6:  db field_hi        (playfield table, boards)
    ;   +7:  db spr_split       (OAM X from which sprites use the table's second page; $FF = never)
    ;   +8:  dw attr_rle_ptr    (RLE for 32x18 BG attrs at $9800; 0 = none)
    ;   +10: dw stamps_ptr      (0 = none)
    ;   +12: dw art_ptr         (0 = none; bank-1 tiles and attribute maps from data banks)
    ;   +14: dw ovl_ptr         (0 = none; overlay sprites ColorOAM adds every frame)
    ;   +16: db comp_hi         (0 = none; the companion table's page in bank $10)
    ld a, [hl+]
    ld [wDxDynMode], a
    ld a, [hl+]
    ld [wDxPalBank], a
    ld a, [hl+]
    ld [wDxPalLo], a
    ld a, [hl+]
    ld [wDxPalHi], a
    ld a, [hl+]
    ld [wDxSprHi], a
    ld a, [hl+]
    ld [wDxBgHi], a
    ld a, [hl+]
    ld [wDxFieldHi], a
    ld [wDxFieldBase], a
    ld a, [hl+]
    ld [wDxSprSplit], a

    ; BG attribute map (RLE into $9800 in VBK=1)
    ld a, [hl+]
    ld e, a
    ld a, [hl+]
    ld d, a
    push hl                     ; save ptr to stamps_ptr
    ld a, d
    or e
    jr z, .skip_attr
    ld a, 1
    ldh [rVBK], a
    ld h, d
    ld l, e
    ld de, $9800
    call RleDecomp
    xor a
    ldh [rVBK], a
.skip_attr:

    ; Optional Bank 0 tilemap stamps (e.g. Title DX mark)
    pop hl
    ld a, [hl+]
    ld e, a
    ld a, [hl+]
    ld d, a
    push hl                     ; save ptr to art_ptr
    ld a, d
    or e
    jr z, .skip_stamps
    ld h, d
    ld l, e
    ld a, [hl+]
    ld b, a
    and a
    jr z, .skip_stamps
.stamp_loop:
    ld a, [hl+]
    ld e, a
    ld a, [hl+]
    ld d, a
    ld a, [hl+]
    ld [de], a
    dec b
    jr nz, .stamp_loop
.skip_stamps:

    ; Bank-1 tiles and attribute maps copied from a data bank
    ; (list: db count, then count x [db bank, dw src, dw dst, dw len / 4], all into VRAM bank 1)
    pop hl
    ld a, [hl+]
    ld e, a
    ld a, [hl+]
    ld d, a
    ld a, [hl+]
    ld [wDxOvlLo], a
    ld a, [hl+]
    ld [wDxOvlHi], a
    ld a, [hl]
    ld [wDxCompHi], a
    ld h, d
    ld l, e
    ld a, h
    or l
    jr z, .skip_art
    ld a, [hl+]
    ld [wDxArtCount], a
.art_loop:
    ld a, [hl+]
    ld [wDxArtBank], a
    ld a, [hl+]
    ld [wDxArtSrc], a
    ld a, [hl+]
    ld [wDxArtSrc + 1], a
    ld a, [hl+]
    ld e, a
    ld a, [hl+]
    ld d, a
    ld a, [hl+]
    ld c, a
    ld a, [hl+]
    ld b, a

    push hl
    ld hl, wDxArtSrc
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    ld a, 1
    ldh [rVBK], a
    ld a, [wDxArtBank]
    call DxFarCopy
    xor a
    ldh [rVBK], a
    pop hl
    ld a, [wDxArtCount]
    dec a
    ld [wDxArtCount], a
    jr nz, .art_loop
.skip_art:

    ; The VS screens' own data (src/vs.asm)
    ld a, [wDxScreen]
    cp $23
    jr c, .not_vs
    ld e, a
    ld hl, VsScreen
    ld a, DX_VS_BANK
    call FarCall
.not_vs:

    ld a, [wShadowBgp]
    ld [wDxLastBgp], a
    call LoadPalettesForBgp

    ld a, [wDxSavedLcd]
    bit 7, a
    jr z, .done
    call LcdOn
.done:
    pop hl
    pop de
    pop bc
    ret

; ============================================================================
; OnLcdOn - called from 00:$0330 via FarCall right before LCD turns on.
; On gameplay screens, paints the attributes of map columns 0..19 from the current tile IDs, on
; all 32 rows: screen shakes scroll rows 18+ into view.
; ============================================================================
OnLcdOn::
    ld a, [wDxInitDone]
    cp $A5
    jp nz, .turn_on
    ld a, [wDxDynMode]
    bit 0, a
    jp z, .turn_on

    push bc
    push de
    push hl

    ld hl, $9800
.row_loop:
    xor a
    ldh [rVBK], a
    ld a, l
    add a, 19
    ld l, a
    REPT 10                     ; the row's tiles, last pair first
        ld a, [hl-]
        ld d, a
        ld a, [hl-]
        ld e, a
        push de
    ENDR

    inc hl
    ld a, 1
    ldh [rVBK], a
    pop de
    ld a, [wDxBgHi]
    ld b, a
    ld c, e
    ld a, [bc]
    ld [hl+], a
    ld a, [wDxFieldHi]
    ld b, a
    ld c, d                     ; column 1: the playfield's first
    ld a, [bc]
    ld [hl+], a
    REPT 5
        pop de
        ld c, e
        ld a, [bc]
        ld [hl+], a
        ld c, d
        ld a, [bc]
        ld [hl+], a
    ENDR
    pop de
    ld c, e                     ; column 12: its last
    ld a, [bc]
    ld [hl+], a
    ld a, [wDxBgHi]
    ld b, a
    ld c, d
    ld a, [bc]
    ld [hl+], a
    REPT 3
        pop de
        ld c, e
        ld a, [bc]
        ld [hl+], a
        ld c, d
        ld a, [bc]
        ld [hl+], a
    ENDR

    ld a, l
    add a, 32 - 20
    ld l, a
    jr nc, .no_carry
    inc h
.no_carry:
    ld a, h
    cp HIGH($9C00)              ; past the map's 32 rows
    jp nz, .row_loop

    xor a
    ldh [rVBK], a
    pop hl
    pop de
    pop bc

.turn_on:
    xor a
    ldh [rTAC], a               ; as in the original
    ; Gameplay boards run at double speed so the tile copier has time for attributes too.
    push bc
    ld a, [wDxDynMode]
    and 2
    rrca
    rrca                        ; bit 1 -> $80
    di
    call DxSetSpeed
    ei
    pop bc

    ld hl, rLCDC
    set 7, [hl]                 ; original LCD on
    ret

; ============================================================================
; VBlankDX - called from DxVBlankHook (interrupts disabled).
; Also performs original 00:$01A0 (xor a / ldh [rLYC], a).
; ============================================================================
VBlankDX::
    xor a
    ldh [rLYC], a               ; as in the original
    ld a, [wDxInitDone]
    cp $A5
    ret nz

    ld a, [wShadowBgp]
    ld b, a
    ld a, [wDxLastBgp]
    cp b
    ret z

    ; From a later line, WritePal128 would run into line 0's mode 3: the next VBlank loads them instead.
    ldh a, [rLY]
    sub 144
    cp 4
    ret nc
    ld a, b
    ld [wDxLastBgp], a

    ; FarCallNoDI returns to hCurBank's bank and clobbers hFarBank, which a main-loop FarCall may be using.
    ldh a, [hFarBank]
    ld c, a
    ldh a, [hCurBank]
    push af
    push bc

    ld a, DX_ENGINE_BANK
    ldh [hCurBank], a
    ld a, b
    call LoadPalettesForBgpNoDI

    pop bc
    ld a, c
    ldh [hFarBank], a
    pop af
    ldh [hCurBank], a
    ret

; ============================================================================
; DxCopy - body of the game's VBlank tile copier (jumped to from 00:$01C4), a coroutine with interrupts on: the
; LYC=0 STAT interrupt can suspend it between any two instructions, saving only AF, DE, L and C (H is forced
; to $C2 and B to the ring head on resume). HL points at a chunk header [dst lo, dst hi, count, data...].
; ============================================================================
DxCopy::
    ld e, [hl]
    inc l
    ld d, [hl]
    inc l
    ld c, [hl]
    inc l

    ld a, [wDxDynMode]
    rra
    jr nc, .plain
    ld a, d
    and $FC
    cp $98
    jr nz, .plain
    ld a, c
    cp 3
    jr c, .short
    cp 8
    jr nz, .next

    ; CONTINUE, with QUIT right behind it: too late for both, they wait for the next VBlank.
    ldh a, [rLY]
    cp 150
    jr c, .next
    dec l
    dec l
    dec l
    jp .hold

.short:
    jp .halves

.plain:
    srl c
    jr nc, .pair
    ld a, [hl]
    ld [de], a
    inc l
    inc de
    inc c
    dec c
    jp z, $01C0

.pair:
    REPT 2
        ld a, [hl]
        ld [de], a
        inc l
        inc de
    ENDR
    dec c
    jr nz, .pair
    jp $01C0

; One byte: tile, then attribute from the playfield or HUD table by column.
.one:
    ld a, e
    and $1F
    dec a
    cp 12                       ; carry: playfield column 1..12
    ld a, [hl]
    di
    ld [de], a
    ld b, l
    ld l, a
    ld a, [wDxFieldHi]
    ld h, a
    jr c, .lut
    ld a, [wDxBgHi]
    ld h, a
.lut:
    ld a, 1
    ldh [rVBK], a
    ld a, [hl]
    ld [de], a
    xor a
    ldh [rVBK], a

    ld l, b
    ld h, $C2
    ei
    inc l
    inc de
    dec c
    jr z, .done
    ld a, c
    cp 3
    jr c, .one
    jr .next

.done:
    ldh a, [hRingHead]
    ld b, a
    jp $01C0

; A run inside one table region and one row goes out tiles-then-attributes under DI, which
; needs enough VBlank left. A 12-byte run takes ~440 cycles: started by LY 149 it ends before
; line 0's pixel transfer at single speed, and by LY 151 at double speed.
.next:
    ldh a, [rLY]
    sub 144
    cp 6
    jr c, .go
    cp 8
    jr nc, .one
    ldh a, [rKEY1]
    rlca
    jr nc, .one

.go:
    ld a, e
    and $1F
    dec a
    jr nz, .any
    ld a, c
    cp 12
    jr c, .any
    ld a, l
    cp 256 - 12 + 1
    jr c, .row

.any:
    di
    ld a, [wDxFieldHi]
    ld b, a
    ld a, e
    and $1F
    jr z, .col0
    cp 13
    jr nc, .hud
    cpl
    add a, 14                   ; 13 - column
    jr .limit

.col0:
    inc a
    jr .hud_page

.hud:
    cpl
    add a, 33                   ; 32 - column
.hud_page:
    ld h, a
    ld a, [wDxBgHi]
    ld b, a
    ld a, h

.limit:
    cp c
    jr c, .lim1
    ld a, c
.lim1:
    cp 13
    jr c, .lim2
    ld a, 12
.lim2:
    ld h, a
    ld a, l
    add a, h
    jr nc, .lim3
    jr z, .lim3
    ld a, l                     ; would run past $C2FF: stop at the ring's end
    cpl
    inc a
    ld h, a

.lim3:
    ld a, h
    ld h, $C2
    cp 3
    jp nc, .fast
    ei
    jp .one

; A whole playfield row (columns 1..12), the bulk of every board redraw.
.row:
    di
    ld a, c
    sub 12
    ld [wDxRem], a
    ld [wDxSP], sp

.row_body:
    ld sp, hl
    REPT 6
        pop hl
        ld a, l
        ld [de], a
        inc e
        ld a, h
        ld [de], a
        inc e
    ENDR

    ld a, e
    sub 12
    ld e, a
    ld hl, sp - 12
    ld sp, hl

    ld a, [wDxFieldHi]
    ld b, a
    ld a, 1
    ldh [rVBK], a
    REPT 6
        pop hl
        ld c, l
        ld a, [bc]
        ld [de], a
        inc e
        ld c, h
        ld a, [bc]
        ld [de], a
        inc e
    ENDR
    xor a
    ldh [rVBK], a

    ; A board redraw queues row after row: take the next one in the same DI window while it
    ; is another whole playfield row and the same VBlank budget allows it.
    ld hl, sp+0
    ld h, $C2
    ld a, [wDxRem]
    and a
    jr nz, .row_done
    ldh a, [hRingHead]
    cp l
    jr z, .row_done
    ld a, l
    cp 256 - 15 + 1
    jr nc, .row_done
    ldh a, [rLY]
    sub 144
    cp 6
    jr c, .row_peek
    cp 8
    jr nc, .row_done
    ldh a, [rKEY1]
    rlca
    jr nc, .row_done

.row_peek:
    ld e, [hl]
    inc l
    ld d, [hl]
    inc l
    ld c, [hl]
    inc l
    ld a, d
    and $FC
    cp $98
    jr nz, .row_unpeek
    ld a, e
    and $1F
    dec a
    jr nz, .row_unpeek
    ld a, c
    cp 12
    jp z, .row_body

.row_unpeek:
    dec l
    dec l
    dec l

.row_done:
    ld b, l
    jp .restore

; A = n (3..12), B = table page, HL = ring data, DE = destination, C = chunk bytes left.
.fast:
    ld [wDxN], a
    cpl
    inc a
    add a, c
    ld [wDxRem], a
    ld a, e
    ld [wDxE0], a
    ld [wDxSP], sp

    ld a, [wDxN]
    srl a
    ld [wDxP], a
    jr nc, .t_even
    ld a, [hl]
    ld [de], a
    inc l
    inc e

.t_even:
    ld a, l
    ld [wDxL1], a
    ld sp, hl
    ld a, [wDxP]
    cp 6
    jr z, .t_all
    ld c, a
    add a, a
    add a, a
    add a, a
    sub c                       ; 7 bytes per pair below
    ld c, a
    ld a, LOW(.t_end)
    sub c
    ld l, a
    ld a, HIGH(.t_end)
    sbc 0
    ld h, a
    jp hl

.t_all:
    REPT 6
        pop hl
        ld a, l
        ld [de], a
        inc e
        ld a, h
        ld [de], a
        inc e
    ENDR

.t_end:
    ld a, 1
    ldh [rVBK], a
    ld a, [wDxE0]
    ld e, a
    ld a, [wDxN]
    rra
    jr nc, .a_even
    ld a, [wDxL1]
    dec a
    ld l, a
    ld h, $C2
    ld c, [hl]
    ld a, [bc]
    ld [de], a
    inc e

.a_even:
    ld a, [wDxL1]
    ld l, a
    ld h, $C2
    ld sp, hl
    ld a, [wDxP]
    cp 6
    jr z, .a_all
    ld c, a
    add a, a
    add a, a
    add a, a
    add a, c                    ; 9 bytes per pair below
    ld c, a
    ld a, LOW(.a_end)
    sub c
    ld l, a
    ld a, HIGH(.a_end)
    sbc 0
    ld h, a
    jp hl

.a_all:
    REPT 6
        pop hl
        ld c, l
        ld a, [bc]
        ld [de], a
        inc e
        ld c, h
        ld a, [bc]
        ld [de], a
        inc e
    ENDR

.a_end:
    ld a, [wDxN]
    ld c, a
    ld a, [wDxE0]
    add a, c
    jr nc, .run_end
    inc d                       ; the run ended a row at a 256-byte boundary

.run_end:
    xor a
    ldh [rVBK], a
    ld hl, sp+0
    ld b, l                     ; ring index after the run ($C300 wraps to L=0)

.restore:
    ld hl, wDxSP
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    ld sp, hl
    ld l, b
    ld h, $C2
    ld a, [wDxRem]
    ld c, a
    ei
    and a
    jp nz, .next
    jp .done

; Two bytes that share an attribute table (its page is at \1): both tiles, then both attributes, in one DI window.
MACRO COPY_PAIR
    di
    ld a, [hl]
    ld [de], a
    inc l
    inc e
    ld b, a
    ld a, [hl]
    ld [de], a
    inc l
    ld c, l
    ld l, a
    ld a, [\1]
    ld h, a
    ld a, 1
    ldh [rVBK], a
    ld a, [hl]
    ld [de], a
    dec e
    ld l, b
    ld a, [hl]
    ld [de], a
    xor a
    ldh [rVBK], a
ENDM

; Block halves, two bytes each. A row that rises is twelve of them, and all twelve have to fit in one VBlank.
.halves:
    dec a
    jp z, .one

.half:
    ld a, e
    and $1F
    dec a
    cp 11                       ; carry: both bytes in playfield columns 1..12
    jp nc, .half_beside
    COPY_PAIR wDxFieldHi

.half_done:
    ld l, c
    ld h, $C2
    ldh a, [hRingHead]
    ld b, a
    ei
    cp l
    jp z, $01C0
    ld e, [hl]
    inc l
    ld d, [hl]
    inc l
    ld c, [hl]
    inc l
    ld a, d
    and $FC
    cp $98
    jr nz, .other
    ld a, c
    cp 2
    jr z, .half

.other:
    dec l
    dec l
    dec l
    ; The two rows of the counter beside the board (chunks of 3 or 4) change in one VBlank: too late for both,
    ; they wait for the next one.
    ldh a, [rLY]
    cp 150
    jr c, .other_done
    ld a, e
    and $1F
    cp 13
    jr c, .other_done
    ld a, c
    sub 3
    cp 2
    jr nc, .other_done

.hold:
    ldh a, [rLY]
    sub 144
    cp 6
    jr nc, .hold
.other_done:
    jp $01C0

; The next box's halves: a VS board runs at single speed, where .one can be too slow for all four in one VBlank.
.half_beside:
    sub 12
    cp 18                       ; carry: both bytes in columns 13..31
    jp nc, .one
    COPY_PAIR wDxBgHi
    jr .half_done

; ============================================================================
; DxFieldRepair - main-loop time, from ColorOAM. On a double-speed board, repaints four playfield attributes
; from their tiles per frame (all 18 rows in 54 frames), so a stale attribute heals. Each cell waits for
; HBlank or VBlank; never under a curtain. Clobbers AF, BC, DE, HL.
; ============================================================================
DxFieldRepair:
    ld a, [wDxInitDone]
    cp $A5
    ret nz
    ld a, [wDxDynMode]
    and 3
    cp 3
    ret nz
    ldh a, [rLCDC]
    add a, a
    ret nc

    ld a, [wDxFieldBase]
    ld d, a
    ld a, [wDxFieldHi]
    cp d
    ret nz

    ld a, [wDxRepairPart]
    inc a
    cp 3
    jr c, .same_row
    ld a, [wDxRepairRow]
    inc a
    cp 18
    jr c, .next_row
    xor a
.next_row:
    ld [wDxRepairRow], a
    xor a
.same_row:
    ld [wDxRepairPart], a
    add a, a
    add a, a
    inc a
    ld c, a                     ; first column: 1, 5 or 9

    ldh a, [rSCY]
    rrca
    rrca
    rrca
    and 31
    ld b, a
    ld a, [wDxRepairRow]
    add a, b
    and 31
    ld l, a
    ld h, 0
    add hl, hl
    add hl, hl
    add hl, hl
    add hl, hl
    add hl, hl
    ld a, l
    add a, c
    ld l, a

    ld de, $9800
    add hl, de
    ld a, [wDxFieldHi]
    ld d, a
    ld b, 4

.cell:
    di
    ldh a, [rSTAT]
    and 2
    jr z, .write                ; HBlank or VBlank: 80+ dots before the next pixel transfer
    ei
    jr .cell

.write:
    ld e, [hl]
    ld a, [de]
    ld e, a
    ld a, 1
    ldh [rVBK], a
    ld [hl], e
    xor a
    ldh [rVBK], a
    ei
    inc l
    dec b
    jr nz, .cell
    ret

; ============================================================================
; DxTitleArm - from ColorOAM, before the overlay sprites. In: C = high byte of the OAM buffer, L = bytes in use;
; out: L. Clobbers AF, B, DE, H.
; The game draws Kirby's raised arm (tiles $20-$29) only once the big star comes; until then this adds it
; (TitleArmEarly). On the all-clear title it comes with the crown, whose sprites then take the tiles build.py cuts
; again, with one sprite more (CrownEdge) for what none of them has room for.
; ============================================================================
DxTitleArm:
    ld a, [wDxScreen]
    and a
    jr z, .title
    cp $22
    ret nz

.title:
    ld b, l
    ld a, l
    and a
    jr z, .add
    ld h, c
    ld l, 2                     ; tile byte of the first entry
.scan:
    ld a, [hl]
    sub $20
    cp $2A - $20
    jr c, .drawn                ; the game draws his arm itself
    ld a, l
    add a, 4
    ld l, a
    cp b
    jr c, .scan

.add:
    ld de, TitleArmEarly
.add_list:
    ld l, b
    ld a, [de]
    inc de
    add a, a
    add a, a
    ld b, a                     ; bytes to add
    add a, l
    cp 40 * 4 + 1
    ret nc                      ; no room left
    ld h, c
.copy:
    ld a, [de]
    inc de
    ld [hl+], a
    dec b
    jr nz, .copy
    ret

.drawn:
    ld e, l
    ld l, b
    ld a, [wDxScreen]
    and a
    ret z
    ld a, e
    cp 2
    jr nz, .edge                ; his arm isn't first: ColorOAM has gone through the whole list
    ld d, c                     ; their places after it: $7E, $6E, $66 and $70
    ld e, 6 * 4 + 2
    call DxCompanion
    ld e, 7 * 4 + 2
    call DxCompanion
    ld e, 15 * 4 + 2
    call DxCompanion
    ld e, 19 * 4 + 2
    call DxCompanion

.edge:
    ld de, CrownEdge
    jr .add_list

; ============================================================================
; DxRider - from ColorOAM, when a sprite has tile $40. Kirby riding the Warp Star (onto a board, and off it after
; the last round) is six sprites, $40-$4A. Those IDs hold other pictures later, but only he has $40, $42 and $44
; in a row. All six take the star's palette, on both sides of the split, and two companions (make_rider_b1_tiles)
; right before them draw Kirby's own pixels over $44 and $48.
; In: A = offset of that tile byte, C = high byte of the OAM buffer. Clobbers AF, B, DE, HL.
; ============================================================================
DxRider:
    ld d, a
    add a, 4
    ld l, a
    ld h, c
    ld a, [wDxDynMode]
    rra
    ret nc                      ; not a board
    ld a, [wDxScreen]
    cp $27
    ret z                       ; VS has no rider, but a fist with these IDs

    ld a, [wOamLen]
    ld b, a
    cp 40 * 4 - 8 + 1
    ret nc                      ; no room for the companions

    ld a, [hl]
    cp $42
    ret nz
    ld a, l
    add a, 4
    ld l, a
    ld a, [hl]
    cp $44
    ret nz

    ld l, d
    ld e, 6
.palette:
    ld a, [hl+]
    sub $40
    cp $4C - $40
    jr nc, .move                ; part of him is off the screen
    ld a, [hl]
    and $F0
    or 4
    ld [hl+], a
    inc l
    inc l
    dec e
    jr nz, .palette

.move:                          ; his entries and those after them go up by two, last byte first
    dec d
    dec d
    push de
    ld a, b
    ld l, b
    dec l
    sub d
    ld b, a
    ld h, c
    ld d, c
    ld a, l
    add a, 8
    ld e, a
.move_loop:
    ld a, [hl-]
    ld [de], a
    dec e
    dec b
    jr nz, .move_loop

    pop de
    ld e, d
    ld d, c                     ; DE = the first companion
    ld h, c
    ld a, e
    add a, 8 + 8
    ld l, a                     ; HL = the sprite it goes over
    ld b, $44

.companion:
    ld a, [hl+]
    sub RIDER_UP
    ld [de], a
    inc e
    ld a, [hl+]
    ld [de], a
    inc e
    ld a, [hl+]
    cp b
    jr nz, .gone
    rrca                        ; $44 -> $22, $48 -> $24
    ld [de], a
    inc e
    ld a, [hl+]
    and $E0                     ; his flips
    or $08                      ; bank 1, Kirby's palette
    ld [de], a
    inc e
    ld a, l
    add a, 4                    ; past the sprite below that one
    ld l, a
    ld a, b
    add a, 4
    ld b, a
    cp $4C
    jr nz, .companion
    jr .done

.gone:                          ; $48 is off the screen, and so is its companion
    dec e
    dec e
    xor a
    ld [de], a

.done:
    ld a, [wOamLen]
    add a, 8
    ld [wDxUsed], a
    ret

; ============================================================================
; DxCompanion - from ColorOAM. In: DE = the tile byte of a sprite the companion table (build.py's companion_table)
; has an entry for. Gives it that entry's record: tile (bank 1), columns right, lines down, attribute mask.
; Clobbers AF, HL.
; ============================================================================
DxCompanion:
    ld a, [wDxCompHi]
    ld h, a
    ld a, [de]
    ld l, a
    ld l, [hl]
    ld a, [hl+]                 ; a record is in every other byte, between the entries of the even tiles
    inc l
    ld [de], a
    dec e
    ld a, [de]
    add a, [hl]
    ld [de], a
    inc l
    inc l
    dec e
    ld a, [de]
    add a, [hl]
    ld [de], a
    inc l
    inc l
    inc e
    inc e
    inc e

    ld a, [de]
    bit 4, a                    ; the game's second palette, which only Dedede's panic has: OBJ7, not OBJ5
    jr z, .mask
    or 2
.mask:
    and [hl]
    or $08
    ld [de], a
    dec e
    ret

; ============================================================================
; ColorOAM - called from 00:$036C via FarCall (main-loop time, before DMA).
; C = high byte of active OAM buffer ($C0 or $C1).
; ============================================================================
ColorOAM::
    push bc
    call DxFieldRepair
    pop bc
    ld a, [wDxInitDone]
    cp $A5
    jp nz, .publish

    ld a, [wOamLen]
    ld [wDxUsed], a
    and a
    jp z, .overlay

    rrca
    rrca
    and $3F
    jp z, .overlay
    push bc
    ld b, a                     ; B = active sprite count (1..40)
    ld h, c                     ; HL = OAM shadow buffer ($C000 or $C100)
    ld l, 2                     ; tile byte of sprite 0
    ld a, [wDxSprSplit]
    ld c, a
    ld a, [wDxSprHi]
    ld d, a
    xor a
    ld [wDxRiderAt], a

    ; Palette by tile ID; sprites right of the split (the HUD) read the table's second page.
.spr_loop:
    ld a, [hl-]
    ld e, a
    cp $40
    jr z, .maybe_rider
.x:
    ld a, [hl+]
    inc l
    cp c
    jr nc, .hud
    ld a, [de]
.palette:
    ld e, a
    ld a, [hl]
    and $F0                     ; strip DMG garbage bits 0..3
    or e
    ld [hl+], a
    inc l
    inc l
    dec b
    jr nz, .spr_loop
    pop bc
    jr .colored

.hud:
    inc d
    ld a, [de]
    dec d
    jr .palette

.maybe_rider:
    inc l
    ld a, l
    ld [wDxRiderAt], a
    dec l
    jr .x

.colored:
    ld a, [wDxRiderAt]
    and a
    call nz, DxRider

    ; Sprites whose tiles need a fourth color (DxCompanion): some change in place, for others a
    ; companion goes in front of the list.
    ld a, [wDxCompHi]
    and a
    jr z, .overlay
    ld h, a
    ld d, c
    ld e, 2
    ld a, [wDxScreen]
    cp $22
    jr nz, .comp_scan
    ld a, [de]
    sub $20
    cp $2A - $20
    jr c, .overlay              ; the all-clear title with the crown up: DxTitleArm knows where its sprites are

.comp_scan:
    ld a, [wDxUsed]
    ld b, a
    ld c, 0                     ; companions
.comp_count:
    ld a, [de]
    ld l, a
    ld a, [hl]
    and a
    jr z, .comp_counted
    rla
    jr nc, .comp_front
    call DxCompanion
    dec c
.comp_front:
    inc c
.comp_counted:
    ld a, e
    add a, 4
    ld e, a
    cp b
    jr c, .comp_count

    ld a, c
    ld c, d
    add a, a
    add a, a
    jr z, .overlay
    ld e, a
    add a, b
    cp 40 * 4 + 1
    jr nc, .overlay
    ld [wDxUsed], a

    ; Move the list up by the companions' bytes, last byte first.
    push de
    dec a
    ld l, a
    ld h, d
    ld e, b
    dec e
.comp_move:
    ld a, [de]
    dec e
    ld [hl-], a
    dec b
    jr nz, .comp_move
    pop de                      ; DE = a moved sprite, B = where the next companion goes

.comp_fill:
    inc e
    inc e
    ld a, [wDxCompHi]
    ld h, a
    ld a, [de]
    ld l, a
    ld a, [hl]
    and a
    jr z, .comp_next
    dec e
    dec e
    ld h, d
    ld l, b
    ld b, 4
.comp_copy:
    ld a, [de]
    inc e
    ld [hl+], a
    dec b
    jr nz, .comp_copy

    ld b, l
    push de
    ld e, l
    dec e
    dec e
    call DxCompanion
    pop de
    dec e
    dec e

.comp_next:
    inc e
    inc e
    ld a, [wDxUsed]
    cp e
    jr nz, .comp_fill

    ; Overlay sprites go after the game's and his arm, so those stay on top.
.overlay:
    ld a, [wDxUsed]
    ld l, a
    call DxTitleArm
    ld a, [wDxOvlHi]
    and a
    jr z, .ovl_full
    ld d, a
    rla
    jr c, .overlay_waits

    ld a, [wDxOvlLo]
    ld e, a
    ld a, [de]
    inc de
    ld b, a
    ld h, c
    ld a, [wDxDynMode]
    rra
    jr c, .board_overlay

.ovl_loop:
    ld a, l
    cp 40 * 4
    jr nc, .ovl_full
    REPT 4
        ld a, [de]
        inc de
        ld [hl+], a
    ENDR
    dec b
    jr nz, .ovl_loop
    jr .ovl_full

    ; A board has one, on its orb: it moves with the screen when that shakes.
.board_overlay:
    ld a, l
    cp 40 * 4
    jr nc, .ovl_full
    ld a, c
    rra
    ld a, [wScrollY0]
    jr nc, .scroll
    ld a, [wScrollY1]
.scroll:
    ld b, a
    ld a, [de]
    sub b
    ld [hl+], a
    REPT 3
        inc de
        ld a, [de]
        ld [hl+], a
    ENDR

.ovl_full:
    ; The game's old length for this buffer ($D008/$D009) now covers them, so it clears them
    ; once a screen without them takes over.
    ld a, c
    rra
    ld a, l
    ld hl, $D008
    jr nc, .old_len
    inc l
.old_len:
    ld [hl], a

.publish:
    ld a, c
    and $01
    inc a
    ld [wOamDmaReq], a
    ld a, c
    xor $01
    ld [wOamBufHi], a
    ret

.overlay_waits:                 ; VsScreen set bit 7: twice $40 less is the list's own address again
    ld a, d
    sub $40
    ld [wDxOvlHi], a
    jr .ovl_full

LoadPalettesForBgp:
    push bc
    push de
    push hl
    call ComputePalPtr          ; DE = pointer to 128B fade step in wDxPalBank
    ld hl, $4000                ; WritePal128 entry at $4000 of every palette bank
    ld a, [wDxPalBank]
    call FarCall
    pop hl
    pop de
    pop bc
    ret

LoadPalettesForBgpNoDI:
    push bc
    push de
    push hl
    call ComputePalPtr
    ld hl, $4000
    ld a, [wDxPalBank]
    call FarCallNoDI
    pop hl
    pop de
    pop bc
    ret

; In: A = BGP value. Out: DE = address of 128-byte fade step in wDxPalBank.
ComputePalPtr:
    call BgpToFadeIndex
    ; offset = A * 128
    rrca
    ld c, a
    and $80
    ld e, a
    ld a, c
    and $07
    ld d, a
    ld a, [wDxPalLo]
    add a, e
    ld e, a
    ld a, [wDxPalHi]
    adc a, d
    ld d, a
    ret

BgpToFadeIndex:
    cp $E4
    jr z, .step0
    cp $00
    jr z, .step3
    cp $FF
    jr z, .step6
    cp $40
    jr z, .step2
    cp $50
    jr z, .step2
    cp $90
    jr z, .step1
    cp $A4
    jr z, .step1
    cp $94
    jr z, .step1
    cp $F9
    jr z, .step4
    cp $E9
    jr z, .step4
    cp $FE
    jr z, .step5
    cp $FA
    jr z, .step5

    bit 7, a
    jr z, .step2
    bit 1, a
    jr nz, .step4

.step0:
    xor a
    ret
.step1:
    ld a, 1
    ret
.step2:
    ld a, 2
    ret
.step3:
    ld a, 3
    ret
.step4:
    ld a, 4
    ret
.step5:
    ld a, 5
    ret
.step6:
    ld a, 6
    ret

; RLE decompressor matching tools/dx/rombuild.py rle()
; HL = src, DE = dst
RleDecomp:
.next:
    ld a, [hl+]
    and a
    ret z
    bit 7, a
    jr nz, .lit
    ld b, a
    ld a, [hl+]
.run:
    ld [de], a
    inc de
    dec b
    jr nz, .run
    jr .next

.lit:
    and $7F
    ld b, a
.copy:
    ld a, [hl+]
    ld [de], a
    inc de
    dec b
    jr nz, .copy
    jr .next

INCLUDE "screen_data.inc"
