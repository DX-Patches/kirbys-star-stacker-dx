; Kirby's Star Stacker DX - minimal hooks into the original ROM.

INCLUDE "common.inc"
INCLUDE "banks.inc"

SECTION "header CGB flag", ROM0[$0143]
    db $C0                      ; Game Boy Color only

SECTION "header ROM size", ROM0[$0148]
    db $04                      ; 512 KB (32 banks, MBC1)

; Boot A is $11 on a color console, and only right after power-on: the game's button reset jumps to $0150 too.
SECTION "entry save model", ROM0[$0100]
    ld b, a
    jp DxPowerOn

; Original $0150..$0158 (9 bytes): di / ld a,$01 / ld [$2100],a / jp $4000
SECTION "restart hook", ROM0[$0150]
    di
    ld a, DX_ENGINE_BANK
    ld [rROMB], a
    jp DxRestart

; Original $0193..$01A2: copies $C700-$C702 to rBGP/rOBP0/rOBP1 and sets rLYC=0.
SECTION "vblank hook", ROM0[$0193]
    jp DxVBlankHook

; ROM $0068..$00FF is junk the game never runs or reads: changing it leaves every frame and all
; of WRAM identical over long runs of each mode.
SECTION "dx rom0", ROM0[$0068]
DxVBlankHook:
    ; Our bank stays in: the game's tile copier resumes next and now runs there ($0211 restores the game's).
    ld a, DX_ENGINE_BANK
    ld [rROMB], a
    call VBlankDX
    jp $01A3

; Sets CPU speed: A = $80 double, 0 single. Interrupts off; LCD off. Clobbers BC.
DxSetSpeed::
    ld b, a
    ldh a, [rKEY1]
    and $80
    cp b
    ret z

    or 1                        ; arm the switch; bit 7 written back as read
    ld b, a
    ldh a, [rIE]
    ld c, a
    xor a
    ldh [rIE], a

    ld a, $30
    ldh [rP1], a
    ld a, b
    ldh [rKEY1], a
    stop

    ld a, c
    ldh [rIE], a
    ret

; Copies BC times 4 bytes from bank A:HL to DE, then maps hCurBank's bank back (ApplyScreen's own).
DxFarCopy::
    di
    ld [rROMB], a
.loop:
    REPT 4
        ld a, [hl+]
        ld [de], a
        inc de
    ENDR
    dec bc
    ld a, b
    or c
    jr nz, .loop
    ldh a, [hCurBank]
    ld [rROMB], a
    ei
    ret

; The curtain sets replace the board's tiles $60-$7F, so the playfield's attributes switch with
; them, once the copier has drawn everything queued before.
DxUploadCurtain::
    push af
    ld a, HIGH(BgTbl_Zero)
    jr DxUploadSet
DxUploadBoard::
    push af
    ld a, [wDxFieldBase]
DxUploadSet:
    push hl
    push bc
    push af

.drain:
    ldh a, [hRingHead]
    ld hl, $D03B
    cp [hl]
    jr z, .empty
    call $13DB
    call $153D
    jr .drain

.empty:
    pop af
    ld [wDxFieldHi], a
    pop bc
    pop hl
    pop af
    jp $339C

; Dedede's challenge loads his message font into $D0-$FF, over the glint tiles of a board's own
; font; the board font loads again before play. ApplyScreen then picks the playfield table that
; fits ($F0-$FF as letters, or as the star blocks' glint). Both replace `ld de, $8D00`.
DxDialogFont:
    push af
    ld a, 1
    jr DxFontFlag
DxBoardFont:
    push af
    xor a
DxFontFlag:
    ld [wDxDialog], a
    pop af
    ld de, $8D00
    ret

; While the LCD is off the timer runs the music, so it must tick at single speed.
DxLcdOffHook:
    di
    push bc
    xor a
    call DxSetSpeed
    pop bc
    ld hl, rIF
    ret

DxPowerOn:
    di
    ld a, DX_ENGINE_BANK
    ld [rROMB], a
    jp BootCheck

; Original $01C4: header read of the VBlank tile copier; the copier body now lives in DxCopy.
SECTION "copier hook", ROM0[$01C4]
    jp DxCopy

; Original $030F..$0312 (di / ld hl,$FF0F) in LcdOff, right after the LCD has gone off.
SECTION "lcdoff hook", ROM0[$030F]
    call DxLcdOffHook
    nop

; Original $0330..$0338 (9 bytes): end of LcdOn. Resyncs dynamic gameplay BG
; attributes right before turning the LCD on.
SECTION "lcdon hook", ROM0[$0330]
    ld hl, OnLcdOn
    ld a, DX_ENGINE_BANK
    jp FarCall
    nop

; Original $036C..$0379 (14 bytes): publishes wOamDmaReq and flips wOamBufHi.
; Replaced by FarCall to ColorOAM (runs in main-loop time, before OAM DMA).
SECTION "oam hook", ROM0[$036C]
    ld hl, ColorOAM
    ld a, DX_ENGINE_BANK
    jp FarCall

; ---- Bank 2 SGB entry points redirected to our CGB DX engine ----
; All original Bank 2 SGB code ($4000-$7C9F) is unreachable on GBC-only.
; We keep 02:$7CA4 untouched (used by 06:$7A13).

SECTION "sgb border 1", ROMX[$41AA], BANK[2]
    ret

SECTION "sgb border 2", ROMX[$41E5], BANK[2]
    ret

SECTION "sgb detect", ROMX[$422A], BANK[2]
    xor a
    ld [wSgbFlag], a
    ret

SECTION "sgb mask", ROMX[$4234], BANK[2]
    ret

SECTION "sgb fade 1", ROMX[$424B], BANK[2]
    ret

SECTION "sgb fade 2", ROMX[$4255], BANK[2]
    ret

SECTION "sgb set screen", ROMX[$425A], BANK[2]
    ld hl, ApplyScreen
    ld a, DX_ENGINE_BANK
    jp FarCall

SECTION "sgb fade 3", ROMX[$4277], BANK[2]
    ret

SECTION "sgb border 3", ROMX[$42B6], BANK[2]
    ret

SECTION "sgb sound", ROMX[$42FB], BANK[2]
    ret

SECTION "dialog font", ROMX[$52E8], BANK[4]
    call DxDialogFont

SECTION "board font", ROMX[$4003], BANK[7]
    call DxBoardFont

SECTION "upload board set", ROMX[$54A1], BANK[1]
    call DxUploadBoard

SECTION "upload curtain set", ROMX[$6095], BANK[6]
    call DxUploadCurtain

SECTION "upload clear set", ROMX[$60B2], BANK[6]
    call DxUploadCurtain

; A star block's glint (bank 6's script at $7C25) sweeps over the star, then flashes a flat square and the whole
; star lit, 3 frames each, which read as flickering at speed: both show the plain star, so only the sweep is left.
SECTION "glint square", ROMX[$7C4A], BANK[6]
    db $01                      ; was $09, the flat square

SECTION "glint whole star", ROMX[$7C50], BANK[6]
    db $01                      ; was $13, the whole star lit
