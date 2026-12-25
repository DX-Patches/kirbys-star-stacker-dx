"""The pictures after a VS match: Kirby wins ($23) or loses ($24) on the first player's console,
Waddle Dee ($25, $26) on the second's. Their tiles and maps come straight from the original ROM."""

import colorize as cz
from pictures import BROWN, INK, PAPER, load_painting
from rombuild import tile_bytes
from sfc_palettes import GOLD, hal_lz_decomp

NIGHT = "#181848"
STAR = "#f8f858"
CREAM = "#f8e8b8"
DEE_FACE = "#f8d8a8"
DEE_BODY = "#e86030"

SPRITE_TILES = 0x48B0  # all four share them; every address here is in bank $0D
LEAF_TILES = range(0x00, 0x20)
STAR_TILES = range(0x20, 0x2C)
DIGIT_TILES = range(0x2C, 0x40)
FIRST_OVERLAY_TILE = 0x40

# OBJ palettes 0 to 2 are the score's, the stars' and the leaves' wherever a picture shows them.
SPRITE_PALETTES = {
    **dict.fromkeys(LEAF_TILES, 2),
    **dict.fromkeys(STAR_TILES, 1),
    **dict.fromkeys(DIGIT_TILES, 0 | 0x08),
}

# screen -> (painting in design/, tiles, map, BG palettes, OBJ palettes, 8x16 overlay sprites (x, y, palette)), like
# pictures.PAINTED: from the same kind of solver run, exact in every frame.
PICTURES = {
    0x23: ("vs-giant-painted.png", 0x4ECF, 0x72D3,
           [("#f8a8d8", "#f078b8", "#c84890", INK), (PAPER, GOLD, "#f8a8d8", INK),
            (PAPER, "#f8a8d8", "#c84890", INK), (INK, "#d84878", "#f06088", "#f078b8"),
            ("#f8a8d8", "#f078b8", "#282888", INK), (PAPER, "#a8d8f8", "#2878d8", INK),
            (INK, "#f078b8", "#f8a8d8", PAPER), (STAR, "#a8d8f8", BROWN, PAPER)],
           [(PAPER, PAPER, INK), (STAR, GOLD, INK),
            ("#d84878", "#c84890", "#f06088"), ("#f078b8", "#d84878", "#282888"),
            (STAR, PAPER, PAPER), ("#f06088", "#f078b8", PAPER),
            ("#7098f0", PAPER, "#282888"), (INK, "#f078b8", "#c84890")],
           [(152, 44, 0), (130, 92, 6), (85, 104, 0), (138, 84, 6), (117, 116, 2), (144, 43, 4),
            (113, 56, 7), (129, 114, 3), (134, 49, 5), (125, 117, 2), (121, 60, 3), (122, 76, 6),
            (91, 88, 5), (144, 68, 6), (102, 60, 1), (114, 84, 6), (109, 116, 2)]),
    0x24: ("vs-spotlight-painted.png", 0x576B, 0x7465,
           [(PAPER, "#f8e8a8", "#d8a048", NIGHT), ("#f8a8d8", PAPER, "#d8a048", INK),
            ("#f8a8d8", "#f078b8", "#d8a048", INK), ("#5898e0", "#f078b8", "#c84890", INK),
            (INK, "#e84068", "#f8e8a8", PAPER), (NIGHT, "#f8e8a8", "#d8a048", INK),
            ("#f8a8d8", "#a0e0f0", INK, "#f078b8"), ("#f8a8d8", "#f8e8a8", "#d8a048", INK)],
           [(PAPER, "#5898e0", NIGHT), (STAR, GOLD, NIGHT),
            ("#f8e8a8", "#e87038", NIGHT), (PAPER, "#5898e0", NIGHT),
            (PAPER, "#5898e0", NIGHT), (PAPER, "#5898e0", NIGHT),
            ("#c84890", "#f078b8", "#d8a048"), ("#f078b8", "#c84890", "#e84068")],
           [(76, 76, 6), (79, 103, 7), (83, 92, 6), (60, 72, 7), (76, 83, 0), (58, 97, 7),
            (83, 80, 6), (53, 83, 7), (51, 99, 7)]),
    0x25: ("vs-champ-painted.png", 0x5D09, 0x75AA,
           [(CREAM, "#f8b070", "#e86048", INK), (DEE_FACE, "#f8a8d8", "#f078b8", INK),
            (INK, "#f8b070", CREAM, PAPER), (PAPER, "#f8b070", "#5058b0", INK),
            (DEE_FACE, "#d8a080", INK, "#f8b838"), (DEE_FACE, DEE_BODY, "#a83018", INK),
            (DEE_FACE, "#f8b070", "#5058b0", INK), (CREAM, DEE_BODY, "#d8a080", INK)],
           [(CREAM, PAPER, INK), (STAR, GOLD, INK),
            ("#f8a8d8", "#f078b8", "#a83018"), (CREAM, PAPER, INK),
            ("#a83018", DEE_FACE, DEE_BODY), ("#a83018", "#f8b838", "#d8a080"),
            ("#f078b8", "#e84068", "#f8a8d8"), (DEE_BODY, "#f8a8d8", PAPER)],
           [(80, 72, 0), (26, 127, 6), (107, 96, 4), (70, 128, 6), (40, 116, 2), (64, 91, 4),
            (33, 60, 7), (71, 112, 5), (96, 123, 5), (111, 84, 4), (64, 107, 5), (56, 112, 2),
            (94, 75, 0), (48, 117, 6), (99, 59, 0), (62, 88, 0)]),
    0x26: ("vs-beach-painted.png", 0x67A8, 0x772A,
           [("#f8e8c0", DEE_BODY, "#a83018", INK), (STAR, "#f8b088", BROWN, INK),
            (PAPER, "#f8b088", "#5058b0", INK), (PAPER, "#c8a0f0", "#8048b0", INK),
            ("#f8e8c0", "#f8b088", "#5058b0", PAPER), ("#f8e8c0", "#f8b088", "#b88080", INK),
            (INK, "#8048b0", "#5058b0", "#c8a0f0"), ("#a83018", INK, "#f8b838", "#b88080")],
           [(PAPER, "#f8b088", INK), ("#f8b088", "#b88080", "#f8e8c0"),
            ("#a05080", "#e088a8", "#f8d0e0"), ("#f88058", "#e05038", "#b03028"),
            ("#f8b838", "#a83018", DEE_BODY), ("#f0a030", GOLD, "#c07020"),
            ("#f8b088", "#282888", PAPER), (DEE_FACE, "#f0a868", "#f8b088")],
           [(86, 111, 1), (23, 85, 6), (75, 127, 3), (41, 110, 4), (18, 111, 4), (38, 110, 4),
            (81, 123, 3), (58, 126, 5), (63, 121, 5), (40, 88, 6), (133, 128, 2), (93, 98, 0),
            (79, 103, 1), (101, 100, 6), (37, 88, 7), (104, 121, 1), (87, 126, 3), (14, 93, 0),
            (52, 123, 5), (40, 103, 7), (95, 125, 3), (74, 112, 3), (36, 99, 7), (141, 127, 2)]),
}

# The most of the game's own sprites on each line (runs of (lines, sprites)), with scores of three digits.
GAME_LINES = {
    0x23: [(6, 2), (2, 4), (12, 5), (4, 7), (12, 8), (4, 7), (11, 8), (9, 7), (12, 8), (4, 7), (8, 8),
           (4, 7), (12, 6), (12, 8), (4, 7), (11, 5), (11, 4), (6, 2)],
    0x24: [(40, 2), (2, 5), (16, 7), (4, 5), (10, 7), (19, 4), (13, 3), (6, 2), (25, 3), (7, 2), (2, 0)],
    0x25: [(6, 2), (2, 4), (12, 5), (4, 7), (12, 8), (4, 7), (11, 8), (9, 7), (12, 8), (4, 7), (8, 8),
           (4, 7), (12, 5), (4, 7), (8, 8), (4, 7), (11, 5), (11, 4), (6, 2)],
    0x26: [(56, 0), (32, 3), (56, 0)],
}


def even_digit(rows):
    """A score digit in one ink, with an outline one pixel wide and none of its gray pixels."""
    near = lambda x, y: any(rows[j][i] == 3 for j in range(max(0, y - 1), min(16, y + 2))
                            for i in range(max(0, x - 1), min(8, x + 2)))
    return [[3 if rows[y][x] == 3 else 1 if near(x, y) else 0 for x in range(8)] for y in range(16)]


def own_tiles(ids, bank1):
    """bank1: cell number -> the pixels it needs. Returns (tile ID -> pixels, [(cell, tile ID)] for the cells that
    can't keep their tile's own ID because another cell needs that tile to look different)."""
    tiles, moved = {}, []
    for cell, rows in bank1.items():
        if tiles.setdefault(ids[cell // 20][cell % 20], rows) != rows:
            moved.append(cell)

    stamps = []
    for cell in moved:
        tid = next((t for t, rows in tiles.items() if rows == bank1[cell]), None)
        if tid is None:
            tid = next(t for t in range(256) if t not in tiles)
            tiles[tid] = bank1[cell]
        stamps.append((cell, tid))
    return tiles, stamps


def build(rom):
    """screen ID -> everything build.py needs for it."""
    data = lambda address: hal_lz_decomp(rom, 0x0D * 0x4000 + address - 0x4000)
    sprites = data(SPRITE_TILES)
    digits = []
    for t in range(DIGIT_TILES.start, DIGIT_TILES.stop, 2):
        rows = even_digit(cz.decode(sprites, 16 * t) + cz.decode(sprites, 16 * t + 16))
        digits += [(0x8000 + 16 * t, tile_bytes(rows[:8])), (0x8010 + 16 * t, tile_bytes(rows[8:]))]

    out = {}
    for sid, (name, tiles_at, map_at, bg_pals, obj_pals, layout) in PICTURES.items():
        tiles, bgmap = data(tiles_at), data(map_at)
        ids = [list(bgmap[32 * r:32 * r + 20]) for r in range(18)]
        cv = cz.Canvas(ids, {t: tiles[16 * t:16 * t + 16] for t in range(256)})
        cv.ids = [list(range(20 * r, 20 * r + 20)) for r in range(18)]  # each cell its own bank-1 tile at first

        attrs, bank1, overlays, report = cz.paint(
            cv, load_painting(name, bg_pals + obj_pals), bg_pals, obj_pals, layout)
        assert not report, f"screen {sid:02X}: {report}"

        lines = [n for count, n in GAME_LINES[sid] for _ in range(count)]
        for ly in range(144):
            on = [n for n, (y, *_) in enumerate(overlays) if y <= ly < y + 16]
            assert all(n in on[:10 - lines[ly]] for n in on if any(overlays[n][3][ly - overlays[n][0]])), \
                f"screen {sid:02X}: line {ly} drops a sprite that draws there"

        copies, stamps = own_tiles(ids, bank1)
        blocks = digits + [(0x9000 + 16 * t if t < 128 else 0x8000 + 16 * t, tile_bytes(rows))
                           for t, rows in copies.items()]

        overlay = []
        for n, (y, x, pal, rows) in enumerate(overlays):
            t = FIRST_OVERLAY_TILE + 2 * n
            blocks += [(0x8000 + 16 * t, tile_bytes(rows[:8])), (0x8010 + 16 * t, tile_bytes(rows[8:]))]
            overlay.append((y + 16, x + 8, t, 0x08 | pal))

        blocks.append((0x9800, b"".join(bytes(row) + bytes(12) for row in attrs)))

        out[sid] = {
            "bg_pal": bg_pals,
            "obj_pal": [("#000000", *p) for p in obj_pals],
            "blocks": blocks,
            "stamps": [(0x9800 + 32 * (cell // 20) + cell % 20, t) for cell, t in stamps],
            "overlay": overlay,
            "report": f"painted, {len(overlays)} overlay sprites, {len(copies)} tiles redrawn",
        }
    return out


def sprite_page(pics):
    """The four pictures' shared table of sprite palettes, which ends with the score's last tile, and behind it in the
    same 256 bytes as many of their overlay lists as fit. Returns (page, screen ID -> offset of its list)."""
    page = bytearray(SPRITE_PALETTES.get(t, 0) for t in range(0x42))

    offsets = {}
    for sid, pic in pics.items():
        entries = bytes([len(pic["overlay"])]) + b"".join(map(bytes, pic["overlay"]))
        if len(page) + len(entries) <= 256:
            offsets[sid] = len(page)
            page += entries
    return bytes(page) + bytes(256 - len(page)), offsets


def second_player(palettes):
    """The VS board's sprite palettes on the second player's console: the first is Kirby's on the other one, and only
    Waddle Dee and the "!" over him use it here."""
    return [("#000000", DEE_FACE, DEE_BODY, INK), *palettes[1:]]


def asm(pics, second_player_set, db):
    """src/vs.asm's data: each picture's blocks for the DMA (16-byte aligned), its map stamps, and the palette set."""
    lists, data = ["VsPictures:", "    dw " + ", ".join(f"VsPicture_{sid:02X}" for sid in sorted(pics))], []
    for sid, pic in sorted(pics.items()):
        runs = []
        for address, block in sorted(pic["blocks"]):
            if runs and runs[-1][0] + len(runs[-1][1]) == address:
                runs[-1][1] += block
            else:
                runs.append([address, bytearray(block)])

        lists += [f"VsPicture_{sid:02X}:", f"    db {len(runs)}"]
        for n, (address, block) in enumerate(runs):
            label = f"VsData_{sid:02X}_{n}"
            lists.append(f"    db HIGH({label}), LOW({label}), ${address >> 8:02X}, ${address & 0xFF:02X}, "
                         f"{len(block) // 16 - 1}")
            data += [f"{label}:", db(bytes(block))]

        lists.append(f"    db {len(pic['stamps'])}")
        lists += [f"    dw ${address:04X}\n    db ${t:02X}" for address, t in pic["stamps"]]
    return "\n".join([*lists, "PalSet_SecondPlayer:", db(second_player_set), "    DS ALIGN[4]", *data, ""])
