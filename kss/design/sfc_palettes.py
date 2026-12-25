"""Full DX color designs for Kirby's Star Stacker DX, modeled on the Super Famicom game
(Kirby no Kirakira Kids, 1998).

Every palette is a 4-tuple of '#rrggbb' strings (shades 0, 1, 2, 3).
For OBJ palettes, shade 0 is transparent on hardware (written as '#000000').
"""

import os

# ============================================================================
# Shared color constants: one color, one exact hex everywhere
# ============================================================================
WHITE        = "#ffffff"
KIRBY_PINK   = "#ffa8dc"
KIRBY_ROSE   = "#e05090"
KIRBY_SHOE   = "#dc1838"
KIRBY_INK    = "#180820"
KIRBY_TONGUE = "#f0608c"  # his cheeks and his hand's shading on the title too: they share its palette
STAR_BRIGHT  = "#ffff5a"
STAR_ORANGE  = "#f69400"
GOLD         = "#ffd040"
MENU_BLUE    = "#244cc0"

# Title background (color 0 of every title palette but the copyright bar). KSS_TITLE_BG picks one.
TITLE_BACKGROUNDS = {
    "lavender": "#e0d6ff",  # twilight Dream Land: pink, blue and gold all stand out
    "sky": "#b8e2ff",       # daytime Dream Land sky (the default)
    "peach": "#ffe0cc",     # warm sunset
}
TITLE_SKY = TITLE_BACKGROUNDS[os.environ.get("KSS_TITLE_BG", "sky")]
TITLE_STAR_Y = "#ffe438"
TITLE_STAR_O = "#f47810"

# ============================================================================
# Core SFC character & block palettes (sampled from Kirby no Kirakira Kids SFC)
# ============================================================================

# Gameplay BG palettes shared by every board theme (slots 1..5):
BG_RICK  = ("#fff6d5", "#ff9431", "#c54100", "#201010")  # Rick the hamster (warm SFC orange-gold)
BG_COO   = ("#fff6ff", "#c594ff", "#7329a4", "#180029")  # Coo the owl (SFC lavender-violet)
BG_KINE  = ("#e6ffff", "#31b4ff", "#0052b4", "#001031")  # Kine the fish (SFC bright ocean blue)
BG_STAR  = (STAR_BRIGHT, "#ffde8b", "#e68b00", "#201000")  # Star block (glowing yellow star on gold)
BG_STONE = (WHITE, "#bdc5cd", "#5a6a7b", "#101020")  # Hard/stone block + HUD white/black text

# Gameplay OBJ palettes (identical across all gameplay stages so characters never shift):
OBJ_KIRBY  = ("#000000", KIRBY_PINK, KIRBY_ROSE, KIRBY_INK)    # pink Kirby, rose shading, ink outline
OBJ_RICK   = ("#000000", "#ffd56a", "#e65a00", "#201010")      # Falling/animated Rick
OBJ_COO    = ("#000000", "#e6c5ff", "#7b29b4", "#180029")      # Falling/animated Coo
OBJ_KINE   = ("#000000", "#8bdeee", "#0862d5", "#001031")      # Falling/animated Kine
OBJ_STAR   = ("#000000", STAR_BRIGHT, STAR_ORANGE, KIRBY_INK)  # Falling stars, sparkles, combo digits
OBJ_DEDEDE = ("#000000", "#fff2c0", "#3d74e6", "#101038")      # King Dedede: cream beak and eyes, blue skin, navy ink
OBJ_PALE   = ("#000000", "#a8b4e0", "#2448a8", "#101038")      # the same as he panics, on the original's dark frames
OBJ_STONE  = ("#000000", "#d5dede", "#5a6a7b", "#101020")      # Hard/stone block & HUD icons
OBJ_BOMB   = ("#000000", STAR_BRIGHT, "#ee2020", "#180818")    # Bomb, danger and the "!" effect

# Round Clear's RND bubble (pictures.py's "rnd" with OBP0 $D0), for the VS menu's name bubbles and cursor stars too.
MENU_BUBBLE = ("#000000", "#fff0a0", GOLD, KIRBY_INK)

# Falling pairs show each block's own colors: Rick and Kine fall with OBP0 $D0 (sprite colors 1-3
# are the block's white, light gray and black), Coo with OBP1 $E4 (light gray, dark gray, black).
FALL_RICK = ("#000000", BG_RICK[0], BG_RICK[1], BG_RICK[3])
FALL_COO  = ("#000000", BG_COO[1], BG_COO[2], BG_COO[3])
FALL_KINE = ("#000000", BG_KINE[0], BG_KINE[1], BG_KINE[3])

GAMEPLAY_OBJ = [
    OBJ_KIRBY,
    FALL_RICK,
    FALL_COO,
    FALL_KINE,
    OBJ_STAR,
    OBJ_DEDEDE,
    OBJ_STONE,
    OBJ_BOMB,
]
BOARD_OBJ = GAMEPLAY_OBJ[:7] + [OBJ_PALE]  # the boards draw their bomb in gray (OBJ_STONE)

# Each board's own colors (BG0 = pastel sky with clouds and stars, BG6 = checkered frame, BG7 = gems and accents)
BOARD_THEMES = {
    # Round Clear Normal ($09): Dream Land sky, sky-blue cloud edges, pink-magenta frame
    0x09: (
        ("#e8f8ff", "#52b4ff", "#207be6", "#102962"),  # BG0: pastel sky, sky-blue clouds, deeper accent, navy text
        (WHITE, "#ffa4ee", "#e641b4", "#390041"),  # BG6: SFC pink-magenta frame
        (WHITE, "#ffe641", "#ee1841", "#200818"),  # BG7: ruby & gold gems
    ),
    # Round Clear Hard ($0A): cream sky, apricot cloud outlines, coral-orange frame
    0x0A: (
        ("#fff6dc", "#ff9c41", "#e65a18", "#4a1800"),
        (WHITE, "#ffb473", "#e65218", "#391000"),
        (WHITE, "#ffff5a", "#ee1841", "#200818"),
    ),
    # Round Clear Very Hard ($0B): lavender sky, violet cloud outlines, royal violet frame
    0x0B: (
        ("#f0e8ff", "#9c6aff", "#6229c5", "#200852"),
        (WHITE, "#d59cff", "#7b29d5", "#20004a"),
        (WHITE, "#ffe641", "#ff3983", "#200818"),
    ),
    # Round Clear Super Hard ($0C): ice-indigo sky, indigo clouds, crimson-gold boss frame
    0x0C: (
        ("#dce8ff", "#4a73ee", "#2039b4", "#081041"),
        (WHITE, "#ff8b94", "#c51839", "#310010"),
        (WHITE, "#ffff5a", "#ee1841", "#200800"),
    ),
    # Challenge ($0F): mint-cream sky, emerald star wallpaper, emerald-mint frame
    0x0F: (
        ("#e6fff4", "#31c594", "#088b62", "#083929"),
        (WHITE, "#7bf6bd", "#109462", "#003120"),
        (WHITE, "#ffe641", "#ee2952", "#200818"),
    ),
    # Time Attack ($1C): azure sky, sky-blue wallpaper, gold-amber frame and matching clocks
    0x1C: (
        ("#e4f4ff", "#2994f6", "#0852c5", "#08295a"),
        (WHITE, "#ffd56a", "#d57300", "#391800"),
        (WHITE, "#ffd56a", "#ee1841", "#200818"),
    ),
    # Round Clear Insane ($21): ember sky, crimson frame
    0x21: (
        ("#fff0e6", "#ff8a62", "#d5311c", "#3a0a06"),
        (WHITE, "#ff9c8b", "#c41a2a", "#33000a"),
        (WHITE, "#ffe641", "#ee1841", "#200818"),
    ),
    # VS Mode ($27): rose sky, pink wallpaper, berry-magenta frame
    0x27: (
        ("#ffecf6", "#f662a4", "#b41862", "#4a0831"),
        (WHITE, "#ffa4ee", "#b42083", "#390031"),
        (WHITE, "#ffe641", "#209cff", "#100831"),
    ),
}


# The orb above Kirby's box (tiles $04-$07): the frame's two shades its corners show, besides its red and the outline.
ORB_CORNERS = {0x09: (2, 1), 0x0A: (2, 1)}
# A third shade a few of the corners' pixels have, drawn by an overlay sprite: (shade, sprite palette, color in it).
ORB_ODD_SHADE = {0x09: (0, 3, 1),   # Kine's near-white
                 0x1C: (2, 4, 2)}   # the stars' orange


def gameplay_bg_palettes(screen_id):
    bg0, bg6, bg7 = BOARD_THEMES[screen_id]
    if screen_id != 0x27:  # VS has no orb
        first, second = ORB_CORNERS.get(screen_id, (0, 1))
        bg7 = (bg6[first], bg6[second], bg7[2])
    bg7 = bg7[:3] + bg6[3:]  # the orb shares the frame's outline where they meet
    return [bg0, BG_RICK, BG_COO, BG_KINE, BG_STAR, BG_STONE, bg6, bg7]


def build_field_attr_table():
    """Attributes for playfield columns 1..12 on every board. Only the shared block tiles get a
    block palette; each board loads its own wallpaper into $20-$5F, so everything else is BG0."""
    tbl = [0] * 256
    for lo, hi, pal in (
        (0x00, 0x04, 4),  # star block
        (0x08, 0x10, 5),  # special and stone blocks
        (0x10, 0x14, 1),  # Rick
        (0x14, 0x18, 3),  # Kine
        (0x18, 0x1C, 2),  # Coo
        (0x1C, 0x20, 4),  # cleared star flash
        (0x60, 0x64, 1),  # matched Rick
        (0x64, 0x68, 3),  # matched Kine
        (0x68, 0x6C, 2),  # matched Coo
        (0x6C, 0x74, 5),  # top-out fill: hatched, then riveted stone
        (0x7C, 0x7F, 5),  # solid flashes (gray cleared cell)
    ):
        for t in range(lo, hi):
            tbl[t] = pal
    # A star block's glint ($F0-$F3 the whole block, $F6/$F7/$FE/$FF its half step) lights the
    # star's middle with shade 1: the star's own pale gold, not the wallpaper's blue.
    for t in (0xF0, 0xF1, 0xF2, 0xF3, 0xF6, 0xF7, 0xFE, 0xFF):
        tbl[t] = 4
    return tbl


def build_dialog_field_attr_table():
    """The playfield while Dedede's challenge is up: his message font fills $D0-$FF, glint IDs
    included, so every letter keeps the wallpaper's colors."""
    tbl = build_field_attr_table()
    for t in range(0xD0, 0x100):
        tbl[t] = 0
    return tbl


def build_gameplay_bg_attr_table():
    """Attributes for the HUD and frame, before each board's own changes: BG tile ID ($00..$FF, signed VRAM)
    -> CGB attribute byte."""
    tbl = [0] * 256
    for lo, hi, pal in (
        (0x00, 0x04, 4),   # star block
        (0x04, 0x08, 7),   # the orb above Kirby's box
        (0x08, 0x10, 5),   # special and stone blocks
        (0x10, 0x14, 1),   # Rick
        (0x14, 0x18, 3),   # Kine
        (0x18, 0x1C, 2),   # Coo
        (0x1C, 0x20, 4),   # cleared star flash
        (0x20, 0x2A, 0),   # wallpaper
        (0x2A, 0x30, 6),   # the playfield's side borders
        (0x30, 0x3C, 7),   # corner ornament and side gems
        (0x3C, 0x4F, 6),   # checkered frame, Kirby's box and the round counter's Kirby face
        (0x4F, 0x5F, 5),   # pause box and its letters
        (0x5F, 0x60, 3),   # the flat ground behind Dedede
        (0x60, 0x64, 1),   # matched Rick
        (0x64, 0x68, 3),   # matched Kine
        (0x68, 0x6C, 2),   # matched Coo
        (0x6C, 0x74, 4),   # top-out fill
        (0x74, 0x7C, 7),   # skull and crossbones
        (0x7C, 0xD0, 5),   # solid shades, the blank cell and the HUD's digits
        (0xD0, 0x100, 0),  # message letters
    ):
        for t in range(lo, hi):
            tbl[t] = pal
    return tbl


def build_time_attack_bg_attr_table():
    """256-byte BG LUT for Time Attack ($1C): the sidebar frame tiles ($57..$5B) and both animated sidebar
    clocks (left $28/$29/$5D/$5E, right $2A..$2D) share gold-and-white BG6.
    The playfield (cols 1..12) never uses those tile IDs.
    """
    tbl = build_gameplay_bg_attr_table()
    for t in (0x28, 0x29, 0x57, 0x58, 0x59, 0x5A, 0x5B, 0x5D, 0x5E):
        tbl[t] = 6
    return tbl


ROUND_CLEAR_BOARDS = (0x09, 0x0A, 0x0B, 0x0C, 0x21)


def build_hud_attr_table(screen_id):
    """HUD and frame attributes (BG columns 0 and 13..19) for one board."""
    if screen_id == 0x1C:
        tbl = build_time_attack_bg_attr_table()
        tbl[0x04] = tbl[0x05] = 7 | 0x08  # the orb's left half, redrawn (build.py's make_board_b1_tiles)
        return tbl

    tbl = build_gameplay_bg_attr_table()

    # The corner ornament and the side gems share their cells with the frame's checks.
    for t in range(0x30, 0x3C):
        tbl[t] = 6
    if screen_id in ROUND_CLEAR_BOARDS:
        tbl[0x5F] = 4  # Dedede's box: pale gold, so his blue skin stands out
        tbl[0x50] = 4 | 0x08  # its top, redrawn: the line above it pale gold too, not the stars' yellow
        if screen_id in ORB_CORNERS:
            for t in range(0x04, 0x08):
                tbl[t] = 7 | 0x08
        if screen_id in (0x0B, 0x0C):
            tbl[0x4F] = 6  # their round Kirby face is $4C-$4F, a tile later than the others'
        if screen_id == 0x09:
            tbl[0x40] = tbl[0x41] = 0  # Kirby's box in sky checks; pink ones swallow him
        if screen_id == 0x21:
            # Insane's Kirby box is $5F with the wallpaper's sparkles $20/$21: all of it, and
            # Dedede's box ($50/$5F) with it, in the ember sky's colors, so no cell turns gold.
            tbl[0x50] = tbl[0x5F] = 0
    elif screen_id == 0x0F:
        for t in range(0x50, 0x55):
            tbl[t] = 6  # rival face box: one band color, as in the original
        tbl[0x29] = 6  # its lower edge row
    elif screen_id == 0x27:
        for t in range(0x2A, 0x2E):
            tbl[t] = 5  # the gray panel up to its dark lines, and the round marks on it
    return tbl


PORTRAIT_TILES = range(0x64, 0xB0)
# The sprites of King Dedede's portrait with his frame's line in them, in bank 1 (build.py's make_portrait_b1_tiles).
DEDEDE_FRAME_TILES = (0x64, 0x66, 0x68, 0x6A, 0x74, 0x78, 0x94, 0x98, 0xA4, 0xA6, 0xA8, 0xAA)


def build_board_spr_tables(screen_id, message=False):
    """Sprite palettes by tile ID for one board: the playfield page, then the HUD page (OAM X >= $78).
    The two sides reuse tile IDs: $64-$AF are the message portrait on the left, Kirby's box on the right.
    message: Challenge or Time Attack while a message is up."""
    field = [4] * 256  # stars, sparkles, combo digits
    for lo, hi, pal in (
        (0x02, 0x06, 6),  # stone
        (0x10, 0x14, 1), (0x20, 0x24, 1), (0x30, 0x32, 1),  # Rick
        (0x14, 0x18, 3), (0x24, 0x28, 3),  # Kine
        (0x18, 0x1C, 2), (0x28, 0x2C, 2),  # Coo
        (0x32, 0x36, 6),  # cracked stone
        (0xD0, 0x100, 6),  # font
    ):
        for t in range(lo, hi):
            field[t] = pal

    round_clear = screen_id in ROUND_CLEAR_BOARDS
    for t in PORTRAIT_TILES:
        field[t] = 5 if round_clear else 0
    if round_clear:
        for t in DEDEDE_FRAME_TILES:
            field[t] = field[t + 1] = 5 | 0x08

    hud = [4] * 256
    for t in PORTRAIT_TILES:
        hud[t] = 0  # Kirby in his box
    if round_clear or screen_id == 0x1C:
        for t in list(range(0x36, 0x3A)) + list(range(0x40, 0x64)) + [0x76, 0x77, 0x86, 0x87]:
            hud[t] = 5  # Dedede, his fist
    if round_clear:
        for t in range(0x64, 0x68):
            hud[t] = 5  # his big laugh's right column; Kirby's box never uses these here
    else:
        for t in range(0x64, 0x68):
            hud[t] = 4  # the star mascot's stretch pose

    # A chain's spark ($9E) flies from the orb into the well: one palette on both pages.
    if not message:
        field[0x9E] = field[0x9F] = hud[0x9E] = hud[0x9F] = 4
    return field + hud


def build_intro_spr_attr_table():
    """Intro Dream Land sprites:
    - $00,$01,$08,$09,$10,$11,$16,$17: Bank-1 split tiles (OBJ2 | VBK1 = pink Kirby + yellow Warp Star)
    - $20..$25: chimney puffs (OBJ1 = white and sky blue)
    - all other tiles ($02..$07, $0a..$0f, $12..$15, $18..$1f, $30..$33): the Warp Star (OBJ7)
    """
    tbl = [7] * 256
    for t in (0x00, 0x01, 0x08, 0x09, 0x10, 0x11, 0x16, 0x17):
        tbl[t] = 2 | 0x08  # OBJ2 + VBK1: pink Kirby on the yellow Warp Star
    for t in range(0x20, 0x26):
        tbl[t] = 1  # chimney puff
    return tbl


# ============================================================================
# Title Screen ($00): Bank-1 Kirby body and the DX mark
# The same hexes are shared across BG0..BG7, so no yellow, pink or shoe seams show.
# ============================================================================
# The background stars take the Super Game Boy title's colors: each star the SGB color most of it has there.
# Orange stars and STAR STACKER share the logo's palette, as on the SGB; pink, green and blue stars
# share one of their own.
TITLE_STAR_PINK = "#ff8bff"
TITLE_STAR_GREEN = "#7bde00"
TITLE_STAR_BLUE = "#418bff"   # the SGB's deeper blue: its light one (#7bdeff) vanishes on the sky
TITLE_LOGO_PINK = "#ff6a9c"
TITLE_LOGO_ROSE = "#d51062"
TITLE_LOGO_ORANGE = "#ffa400"
TITLE_LOGO_INK = "#401808"
# Background star cells (row, col) by color; every other star cell is pink.
TITLE_ORANGE_STARS = {(1, 17), (1, 18), (2, 1), (2, 2), (2, 17), (2, 18), (3, 1), (3, 2), (5, 2), (5, 18),
                      (7, 5), (7, 6), (8, 4), (8, 5), (8, 19), (9, 4), (9, 5), (10, 7), (14, 3), (14, 4)}
TITLE_GREEN_STARS = {(0, 0), (0, 2), (1, 0), (6, 3), (6, 4), (7, 3), (7, 4), (13, 19), (14, 19)}
TITLE_BLUE_STARS = {(3, 19), (4, 19), (7, 0), (7, 1), (8, 0), (8, 1)}

TITLE_STARS = (TITLE_ORANGE_STARS, TITLE_GREEN_STARS, TITLE_BLUE_STARS)

TITLE_BG = [
    # BG0: sky + orange stars; the DX mark's coral (1) and gold (2)
    (TITLE_SKY, TITLE_STAR_O, TITLE_STAR_Y, KIRBY_INK),
    # BG1: "KIRBY'S" pink + deep rose shadow
    (TITLE_SKY, TITLE_LOGO_PINK, TITLE_LOGO_ROSE, KIRBY_INK),
    # BG2: Kirby body (Bank 1: black outline, pink, cheeks and tongue in the darker pink)
    (TITLE_SKY, KIRBY_PINK, KIRBY_TONGUE, KIRBY_INK),
    # BG3: "STAR STACKER" in the SGB's two oranges, and the orange stars beside it
    (TITLE_SKY, TITLE_STAR_O, TITLE_LOGO_ORANGE, TITLE_LOGO_INK),
    # BG4: Kirby's eyes, with their white shine
    (WHITE, KIRBY_PINK, KIRBY_TONGUE, KIRBY_INK),
    # BG5: Copyright ribbon (pale sky blue + navy text)
    ("#b4d5ff", "#5283d5", "#294aa4", "#101031"),
    # BG6: pink stars (1); green (2) and blue (3) ones from Bank-1 copies
    (TITLE_SKY, TITLE_STAR_PINK, TITLE_STAR_GREEN, TITLE_STAR_BLUE),
    # BG7: Kirby's crimson shoes + pink body (Bank-1 outline)
    (TITLE_SKY, KIRBY_PINK, KIRBY_SHOE, KIRBY_INK),
]

TITLE_OBJ = [
    # OBJ0: the intro figure's companions
    ("#000000", KIRBY_ROSE, STAR_ORANGE, KIRBY_INK),
    # OBJ1: Kirby's waving arm (Bank-1 outline), shaded like his cheeks
    ("#000000", KIRBY_PINK, KIRBY_TONGUE, KIRBY_INK),
    # OBJ2: the intro's Kirby on his Warp Star (fades into the title)
    ("#000000", KIRBY_PINK, STAR_BRIGHT, KIRBY_INK),
    # OBJ3: Lavender sparkles
    ("#000000", "#e6c5ff", "#8339c5", "#180031"),
    # OBJ4: KIRBY'S last row and the right shoe's sole (overlay sprites)
    ("#000000", TITLE_LOGO_PINK, TITLE_LOGO_ROSE, KIRBY_INK),
    # OBJ5: his shoes' white shines and the star beside the left one (overlay sprites)
    ("#000000", WHITE, TITLE_STAR_O, KIRBY_INK),
    ("#000000", "#a4e6ff", "#1862e6", "#101041"),
    # OBJ7: gold bouncing stars around Kirby
    OBJ_STAR,
]


# The intro's close-up Kirby + Warp Star tiles, still on screen while the title fades in.
# Its flying-figure tiles ($08/$09, $16/$17) are the title swirl's gold stars there.
TITLE_FIGURE_TILES = (0x00, 0x01, 0x10, 0x11)


# Kirby's right arm, raised at the upper left once the big star comes: 8x16 sprite pairs at x 62 and
# 70, y 31, $20/$22 and $26/$28 in turn as he waves.
TITLE_ARM_TILES = (0x20, 0x22, 0x26, 0x28)
# The gap one row high in the line where the arm meets his head, closed in ink: (x, y) in the sprite.
TITLE_ARM_SEAM = {0x22: [(2, 10), (3, 10)], 0x28: [(2, 10), (3, 10)]}
# The gap in his head's outline where the arm goes, closed in ink (it shows while the game hasn't
# drawn the arm): screen (x, y).
TITLE_HEAD_GAP = [(72, 42), (71, 43), (70, 44)]
# The arm the title shows while the game doesn't draw it, as he holds it in $26/$28: OAM (y, x, tile).
TITLE_ARM_EARLY = [(31 + 16, 62 + 8, 0x26), (31 + 16, 70 + 8, 0x28)]


def title_spr_attr_table():
    """Title sprites: TITLE_ARM_TILES are Kirby's waving arm (OBJ1; from Bank 1, with the line where it meets his
    head closed); stars, and the all-clear title's crown, OBJ7 gold. The big star blinks between tiles $42-$51
    (white fill) and $34-$41 (gray fill), both OBJ7, so it stays yellow and only its size pulses."""
    tbl = [7] * 256
    for t in TITLE_FIGURE_TILES:
        tbl[t] = 2 | 0x08
    for t in TITLE_ARM_TILES:
        tbl[t] = 1 | 0x08
    return tbl


# The title once everything is cleared ($22), Kirby under a crown of stars, takes its own Super Game Boy colors:
# KIRBY'S gold with an orange shadow, STAR STACKER red, the stars red, gold, mint and blue as the SGB has them (blue
# the deeper one, as on the title), and a green copyright band. The red stars are STAR STACKER's light red.
CROWN_RED_LIGHT = "#ff5a1c"
CROWN_STAR_MINT = "#40c870"
# Star cells (row, col) by their SGB color; every other star is gold.
CROWN_RED_STARS = {(1, 17), (1, 18), (2, 1), (2, 2), (2, 17), (2, 18), (3, 1), (3, 2), (5, 2), (5, 18),
                   (7, 5), (7, 6), (8, 4), (8, 5), (8, 16), (9, 4), (9, 5), (10, 7), (14, 3), (14, 4)}
CROWN_MINT_STARS = {(0, 0), (0, 2), (1, 0), (6, 3), (6, 4), (7, 3), (7, 4), (11, 0), (12, 0), (13, 19), (14, 19)}
CROWN_BLUE_STARS = {(3, 19), (4, 19), (7, 0), (7, 1), (8, 0), (8, 1), (8, 19)}
CROWN_STARS = (CROWN_RED_STARS, CROWN_MINT_STARS, CROWN_BLUE_STARS)
CROWN_BG = [
    (TITLE_SKY, CROWN_RED_LIGHT, TITLE_STAR_Y, KIRBY_INK),              # red stars
    (TITLE_SKY, TITLE_STAR_Y, TITLE_STAR_O, KIRBY_INK),                 # KIRBY'S
    TITLE_BG[2],                                                        # Kirby
    (TITLE_SKY, CROWN_RED_LIGHT, KIRBY_SHOE, KIRBY_INK),                # STAR STACKER
    TITLE_BG[4],                                                        # his eyes
    (TITLE_SKY, "#8ee0a4", "#20a844", "#0c3816"),                       # copyright ribbon
    (TITLE_SKY, TITLE_STAR_Y, CROWN_STAR_MINT, TITLE_STAR_BLUE),        # gold, mint and blue stars
    TITLE_BG[7],                                                        # his shoes
]
CROWN_OBJ = list(TITLE_OBJ)
CROWN_OBJ[0] = ("#000000", KIRBY_ROSE, GOLD, KIRBY_INK)                 # the intro figure's companions
CROWN_HANDLE = 4
CROWN_OBJ[CROWN_HANDLE] = ("#000000", WHITE, KIRBY_SHOE, KIRBY_INK)     # the Star Rod's handle
CROWN_OBJ[5] = ("#000000", WHITE, CROWN_RED_LIGHT, KIRBY_INK)           # his shoes' shines and the star beside one
CROWN_OBJ[7] = ("#000000", STAR_BRIGHT, GOLD, KIRBY_INK)                # the crown and its stars


def title_dx_mark_art():
    """The 24x16 pixel (3x2 tiles) 'DX' mark for the top right (r3..4, c16..18).
    Pixel values: 0=sky, 1=gold, 2=coral-orange shading, 3=outline.
    """
    art = [
        "........................",
        "..3333333.....333..333..",
        ".3111111133..3111331113.",
        "311111111113311113311113",
        "311113331113311111111113",
        "31113...3113.3111111113.",
        "31113...3113..31111113..",
        "31113...3223...311113...",
        "32223...3223..32222223..",
        "32223..32223.3222222223.",
        "322223322223322222222223",
        "32222222223.322223322223",
        ".322222223...3223..3223.",
        "..3333333.....33....33..",
        "........................",
        "........................",
    ]
    cmap = {'.': 0, '1': 1, '2': 2, '3': 3}
    return [[cmap[ch] for ch in row] for row in art]


# ============================================================================
# Intro ($01): Dream Land opening
# One palette for the landscape (white clouds and house, green hills, azure sea, dark outline),
# so no color-block boundaries show.
# ============================================================================
INTRO_BG = [
    (WHITE, "#9ceeff", "#39a4ff", "#102962"),  # BG0: sky blue + white clouds
    (WHITE, "#62e639", "#208bff", "#103118"),  # BG1: Dream Land hills (green) + sea (azure) + white house
    (WHITE, "#62e639", "#18943a", "#103118"),  # BG2: same hills; trees and house outlines dark green
    (WHITE, "#62e639", "#208bff", "#103118"),
    ("#ffff73", "#ffde00", "#f68b00", "#291000"),
    (WHITE, "#c5d5ee", "#5a6a8b", "#101831"),
    ("#ffe6f6", "#ffa4de", "#ee2962", "#200818"),
    ("#e6d5ff", "#b483ff", "#6229b4", "#180831"),
]

INTRO_OBJ = [
    ("#000000", KIRBY_ROSE, STAR_ORANGE, KIRBY_INK),  # OBJ0: companions: Kirby's shading, the star's rim
    ("#000000", WHITE, "#9ceeff", "#2068b8"),         # OBJ1: white chimney puffs
    # OBJ2: Bank-1 split tile (OBJ7's STAR_BRIGHT and KIRBY_INK, so no box seam)
    ("#000000", KIRBY_PINK, STAR_BRIGHT, KIRBY_INK),
    OBJ_KIRBY,                                        # OBJ3: pink Kirby
    OBJ_RICK,
    OBJ_COO,
    OBJ_KINE,
    OBJ_STAR,                                         # OBJ7: the Warp Star
]


# ============================================================================
# Rules ($08)
# ============================================================================
RULES_BG = [
    ("#f6e6ff", "#c594ff", "#7b41c5", "#180831"),  # BG0: lavender ?-mark wallpaper
    BG_RICK,
    BG_COO,
    BG_KINE,
    BG_STAR,
    BG_STONE,
    (WHITE, "#ffa4ee", "#e641b4", "#310839"),  # BG6: pink frame and rulebook
    ("#f6e6ff", "#a4d5ff", "#3973d5", "#101831"),  # BG7: rule boxes and the HUD's boxes
]


def build_rules_spr_tables():
    """Rules: Round Clear's sprite tables, but Kirby's box uses $40-$4F for him."""
    tbl = build_board_spr_tables(0x09)
    for t in range(0x40, 0x50):
        tbl[256 + t] = 0
    return tbl


def build_rules_tables():
    """Rules ($08) is a demo board: blocks by tile ID like a board, the rule boxes ($20-$5F and
    their edges $D6-$D8) in BG7, the "?" wallpaper in BG0. Returns (field table, HUD table)."""
    field = build_field_attr_table()
    for t in list(range(0x20, 0x60)) + [0xD6, 0xD7, 0xD8]:
        field[t] = 7
    # A line too wide for the box ("LIKE FRIENDS", "COLLECT IT", "YOUR STACKS") and the "!" get their letters
    # in the free tiles above $D0 (the wallpaper keeps $D0-$D3, $D5 and $E4-$E8, the star blocks' glint $F0-$F3,
    # $F6, $F7, $FE and $FF); BG7 replaces the wallpaper's lavender behind those letters.
    for t in [0xD4] + list(range(0xDD, 0xE4)) + list(range(0xE9, 0xF0)) + [0xF4, 0xF5] + list(range(0xF8, 0xFE)):
        field[t] = 7

    hud = build_gameplay_bg_attr_table()
    for t in list(range(0x40, 0x60)) + [0x7F] + list(range(0xD9, 0x100)):
        hud[t] = 7
    for t in range(0xB0, 0xD0):
        hud[t] = 7  # the number, on the same ground as its box
    for t in list(range(0x42, 0x4A)) + list(range(0x50, 0x5C)) + [0xD9, 0xDA, 0xDB, 0xDC]:
        hud[t] = 6  # frame and the rulebook with its tabs
    return field, hud


def hal_lz_decomp(data, off):
    """Unpacks the game's own compressed data (the pictures after a VS match)."""
    out = bytearray()
    i = off
    while i < len(data):
        b = data[i]
        if b == 0xFF:
            break
        if (b & 0xE0) == 0xE0:
            cmd = (b << 3) & 0xE0
            ln = (((b & 3) << 8) | data[i + 1]) + 1
            i += 2
        else:
            cmd = b & 0xE0
            ln = (b & 0x1F) + 1
            i += 1

        if cmd == 0x00:
            out.extend(data[i : i + ln])
            i += ln
        elif cmd == 0x20:
            out.extend(bytes([data[i]]) * ln)
            i += 1
        elif cmd == 0x40:
            a, c = data[i], data[i + 1]
            for _ in range(ln):
                out.append(a)
                out.append(c)
            i += 2
        elif cmd == 0x60:
            v = data[i]
            i += 1
            for _ in range(ln):
                out.append(v & 0xFF)
                v += 1
        else:
            pos = (data[i] << 8) | data[i + 1]
            i += 2
            if cmd == 0x80:
                for k in range(ln):
                    out.append(out[pos + k])
            elif cmd == 0xA0:
                for k in range(ln):
                    v = out[pos + k]
                    out.append(int(f"{v:08b}"[::-1], 2))
            elif cmd == 0xC0:
                for k in range(ln):
                    out.append(out[pos - k])
            else:
                raise ValueError(f"Unknown HAL LZ cmd {cmd:#x}")
    return bytes(out)
