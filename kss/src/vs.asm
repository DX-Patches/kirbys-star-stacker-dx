; Kirby's Star Stacker DX - what only VS needs, in a bank of its own: the four result pictures and the second
; player's colors.

INCLUDE "common.inc"
INCLUDE "banks.inc"

DEF rHDMA1  EQU $FF51
DEF rHDMA2  EQU $FF52
DEF rHDMA3  EQU $FF53
DEF rHDMA4  EQU $FF54
DEF rHDMA5  EQU $FF55
DEF wPlayer EQU $D1FA           ; 1 = Kirby's console, 2 = Waddle Dee's

SECTION "vs", ROMX[$4000], BANK[DX_VS_BANK]

; Entry $4000: LoadPalettesForBgp's writer, the same as at the start of every palette bank. DE = 128 bytes here.
VsWritePal128:
    ld h, d
    ld l, e
    ld a, $80
    ldh [rBCPS], a
    ld c, LOW(rBCPD)
    REPT 64
        ld a, [hl+]
        ldh [c], a
    ENDR

    ld a, $80
    ldh [rOCPS], a
    ld c, LOW(rOCPD)
    REPT 64
        ld a, [hl+]
        ldh [c], a
    ENDR
    ret

; ============================================================================
; VsScreen - from ApplyScreen (LCD off), before it loads the palettes. E = screen ID, $23 or more.
; ============================================================================
VsScreen::
    ld a, e
    cp $27
    jr z, .board
    ret nc                      ; the VS menu

    ld hl, wDxOvlHi
    set 7, [hl]                 ; no overlays in the first two passes, the longest ones: the screen is still white

    sub $23
    add a, a
    ld e, a
    ld d, 0
    ld hl, VsPictures
    add hl, de
    ld a, [hl+]
    ld h, [hl]
    ld l, a

    ld a, 1
    ldh [rVBK], a
    ld a, [hl+]
    ld b, a

.block:                         ; the CPU stands still while each block copies
    ld a, [hl+]
    ldh [rHDMA1], a
    ld a, [hl+]
    ldh [rHDMA2], a
    ld a, [hl+]
    ldh [rHDMA3], a
    ld a, [hl+]
    ldh [rHDMA4], a
    ld a, [hl+]
    ldh [rHDMA5], a
    dec b
    jr nz, .block

    xor a
    ldh [rVBK], a

    ; Cells that share a tile in the original but not their colors here get tile numbers of their own.
    ld a, [hl+]
    and a
    ret z
    ld b, a
.stamp:
    ld a, [hl+]
    ld e, a
    ld a, [hl+]
    ld d, a
    ld a, [hl+]
    ld [de], a
    dec b
    jr nz, .stamp
    ret

.board:
    ld a, [wPlayer]
    cp 2
    ret nz

    ld a, DX_VS_BANK
    ld [wDxPalBank], a
    ld a, LOW(PalSet_SecondPlayer)
    ld [wDxPalLo], a
    ld a, HIGH(PalSet_SecondPlayer)
    ld [wDxPalHi], a
    ret

INCLUDE "vs_data.inc"

; The spotlight picture's leaves (0D:414D) start with one that spawns another, and both repeat by themselves. The first
; jumped back to its spawn, so every 15 seconds one more copy fell in the same place, until they filled the lines.
SECTION "one second leaf", ROMX[$42E2], BANK[$0D]
    dw $415D                    ; was $4157, the spawn
