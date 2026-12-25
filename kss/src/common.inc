; Kirby's Star Stacker DX - shared constants and WRAM layout.

DEF rSC   EQU $FF02
DEF rVBK  EQU $FF4F
DEF rLCDC EQU $FF40
DEF rBCPS EQU $FF68
DEF rBCPD EQU $FF69
DEF rOCPS EQU $FF6A
DEF rOCPD EQU $FF6B
DEF rKEY1 EQU $FF4D
DEF rIE   EQU $FFFF
DEF rP1   EQU $FF00
DEF rSCY  EQU $FF42
DEF rLY   EQU $FF44
DEF rSTAT EQU $FF41
DEF rLYC  EQU $FF45
DEF rTAC  EQU $FF07
DEF rIF   EQU $FF0F

DEF rROMB EQU $2100

; Original ROM routines / RAM
DEF hCurBank   EQU $FF9C
DEF hFarBank   EQU $FF96  ; FarCall's scratch: the bank it is about to map
DEF hRingHead  EQU $FF92
DEF wScrollY0  EQU $D002  ; SCY for the frame that shows OAM buffer $C000
DEF wScrollY1  EQU $D004  ; the same for $C100
DEF wOamBufHi  EQU $D006
DEF wOamLen    EQU $D007
DEF wOamDmaReq EQU $D00E
DEF wShadowBgp EQU $C700
DEF wSgbFlag   EQU $D1A0

DEF LcdOff      EQU $0306
DEF LcdOn       EQU $0326
DEF FarCall     EQU $042D
DEF FarCallNoDI EQU $0443
DEF SwitchNoDI  EQU $0451

; Free WRAM (reclaimed from the dead 16-byte SGB packet buffer $D1A1-$D1B1)
DEF wDxScreen    EQU $D1A1  ; current screen ID ($00-$28)
DEF wDxLastBgp   EQU $D1A2  ; last applied BGP value (for fade tracking)
DEF wDxDynMode   EQU $D1A3  ; bit 0 = gameplay attributes ride with the tile copier, bit 1 = double speed
DEF wDxFieldHi   EQU $D1A4  ; playfield attribute table (FieldLut, or BgTbl_Zero under a curtain)
DEF wDxPalBank   EQU $D1A5  ; ROM bank of current screen's fade palette table
DEF wDxPalLo     EQU $D1A6  ; pointer to 7-step fade palette table (7 * 128B)
DEF wDxPalHi     EQU $D1A7
DEF wDxOvlLo     EQU $D1A8  ; overlay sprite list in bank $10 (db count, then OAM entries)
DEF wDxOvlHi     EQU $D1A9  ; 0 = none
DEF wDxSprHi     EQU $D1AA
DEF wDxCompHi    EQU $D1AB  ; companion sprite table page (0 = none)
DEF wDxUsed      EQU $D1AC  ; ColorOAM: bytes of the OAM buffer in use (game + companions)
DEF wDxBgHi      EQU $D1AD
DEF wDxInitDone  EQU $D1AE  ; $A5 once DX state initialized
DEF wDxSavedLcd  EQU $D1AF  ; temp LCDC save during ApplyScreen
DEF wDxRiderAt   EQU $D1AF  ; ColorOAM, never at the same time: the last tile $40 in the OAM buffer (0 = none)
DEF wDxSgbMirror EQU $D1B1  ; original SGB screen ID mirror

; Tile copier scratch (WRAM the game never reads or writes; checked by scribbling on it)
DEF wDxN          EQU $D400  ; bytes in this sub-chunk
DEF wDxRem        EQU $D401  ; chunk bytes left after it
DEF wDxDialog     EQU $D402  ; nonzero while Dedede's message font fills $D0-$FF (not a board's own font)
DEF wDxE0         EQU $D403  ; its first destination low byte
DEF wDxL1         EQU $D404  ; ring index of its first byte pair
DEF wDxP          EQU $D405  ; byte pairs in it
DEF wDxSP         EQU $D406  ; saved SP (2 bytes)
DEF wDxFieldBase  EQU $D40D  ; the screen's own playfield table, for after a curtain
DEF wDxSprSplit   EQU $D40C  ; OAM X from which sprites use the HUD page of the sprite table
DEF wDxArtCount   EQU $D408  ; ApplyScreen: picture blocks left
DEF wDxArtBank    EQU $D409  ; ApplyScreen: bank of the current block
DEF wDxArtSrc     EQU $D40A  ; ApplyScreen: its source (2 bytes)
DEF wDxRepairRow  EQU $D40E  ; DxFieldRepair: the screen row it repaints (0-17)
DEF wDxRepairPart EQU $D40F  ; DxFieldRepair: which four of that row's twelve cells (0-2)

DEF DX_ENGINE_BANK EQU $10
