"""Region designs for KSS DX's still screens (pictures, menu, Records, difficulty selects).
Coordinates are pixels (x, y) of the original screen."""

import pathlib
from collections import deque

from PIL import Image

import colorize as cz
from rombuild import tile_bytes
from sfc_palettes import (BG_COO, GOLD, KIRBY_INK, KIRBY_PINK, KIRBY_ROSE, KIRBY_TONGUE, MENU_BLUE,
                          STAR_BRIGHT, WHITE)

INK = KIRBY_INK
PAPER = "#fffbf0"  # every picture's white, so regions that meet on white share it
TAN = "#ffb45a"
BROWN = "#b8682a"
RED = "#dc1838"
ROSE = "#f27cbc"
TONGUE_EDGE = "#d8487a"

# Ramps: the color for each original gray (white, light gray, dark gray, black).
RAMPS = {
    "kirby": (KIRBY_PINK, ROSE, RED, INK),
    "kirby_soft": (KIRBY_PINK, ROSE, ROSE, INK),  # Kirby's gray edge pixels where red would read as a speck
}


def tile_data(st):
    """Tile ID -> 16 bytes for the BG, as LCDC addresses them."""
    vram = bytes.fromhex(st["vram"])
    out = {}
    for t in range(256):
        if st["lcdc"] & 0x10:
            a = t * 16
        else:
            a = 0x1000 + t * 16 if t < 128 else 0x800 + (t - 128) * 16
        out[t] = vram[a:a + 16]
    return out


def bank1_address(st, tid):
    if st["lcdc"] & 0x10:
        return 0x8000 + tid * 16
    return 0x9000 + tid * 16 if tid < 128 else 0x8800 + (tid - 128) * 16


# Regions that are scenery, not characters: where an overlay sprite can't go, these take the
# nearest color so the characters keep theirs.
SCENERY = {"rec_bg", "rec_art", "rec_star", "rec_logo", "rec_swirl", "menu_sky", "menu_box", "menu_star", "star_glow",
           "dance_back", "dance_spot", "dance_stage", "bunting"}

SPECS = {}
SPRITES = {}
COMMON = {}  # colors every palette of a screen keeps (ink, unless a design says otherwise)

# Cells whose tiles' bank-1 copies are drawn for them first. GREAT!'s top border band is the sky's
# own light gray tile, which its corners and sides share too: the copy draws the band's pink across
# the top, where it saves an overlay a cell (drawn for the corner, it left the band blocky).
BANK1_FIRST = {"15": [(1, 3)]}

OVERLAY_SHARES = {"15"}  # screens whose overlays may use the game sprites' palettes too
RECOLOR = {}  # key -> [fn(frames, canvases, spec)]: game sprite tiles redrawn in bank 1, [(palette, {tile: rows})]

# key -> (painting in design/, BG palettes, OBJ palettes, 8x16 sprites (x, y, palette)): the screen shows the painting.
# The palettes and sprites come from an exact solver run outside the build.
PAINTED = {}


def recolor(key):
    def wrap(fn):
        RECOLOR.setdefault(key, []).append(fn)
        return fn
    return wrap


def design(key, sprites=()):
    def wrap(fn):
        SPECS[key] = fn
        SPRITES[key] = list(sprites)
        return fn
    return wrap


def canvases(key, frames):
    cvs = []
    for st in frames:
        cv = cz.Canvas(st["ids"], tile_data(st), st["bgp"])
        if key in SPECS:  # a painted screen has no design
            SPECS[key](cv)
        cvs.append(cv)
    return cvs, {"ramps": RAMPS, "common": COMMON.get(key, (INK,))}


def game_lines(frames):
    """Most game sprites on each screen line over the frames (8x16 sprites; X=0 counts too)."""
    lines = [0] * 144
    for st in frames:
        oam = st["oam"]
        now = [0] * 144
        for k in range(40):
            y = oam[4 * k] - 16
            for ly in range(max(0, y), min(144, y + 16)):
                now[ly] += 1
        lines = [max(a, b) for a, b in zip(lines, now)]
    return lines


def load_painting(name, pals):
    """A 1x painting as rows of the palettes' (or the ramps') own colors, matched by their 15-bit GBC values."""
    gbc = lambda c: tuple(int(c.lstrip("#")[i:i + 2], 16) >> 3 for i in (0, 2, 4))
    color = {gbc(c): c for pal in [*RAMPS.values(), *pals] for c in pal}

    im = Image.open(pathlib.Path(__file__).with_name(name)).convert("RGB")
    return [[color[tuple(v >> 3 for v in im.getpixel((x, y)))] for x in range(160)] for y in range(144)]


def distinct(frames):
    """The frames whose background differs (map, BG tile data or BGP); sprites alone don't count."""
    seen, out = set(), []
    for st in frames:
        k = (str(st["ids"]), st["vram"][0x1000:0x3000], st["bgp"], st["lcdc"])
        if k not in seen:
            seen.add(k)
            out.append(st)
    return out


def build(key, frames):
    """Everything build.py needs for one screen."""
    cvs, spec = canvases(key, distinct(frames))
    if key in PAINTED:
        name, bg_pals, ovl_pals, layout = PAINTED[key]
        bg_pals, ovl_pals = [list(p) for p in bg_pals], [list(p) for p in ovl_pals]
        cvs[0].painting = load_painting(name, bg_pals + ovl_pals)
    else:
        attrs, bank1, bg_pals, report = cz.colorize(cvs, spec["ramps"], common=spec["common"])

    st = frames[0]
    table, obj_pals = cz.sprite_palettes([(tids, RAMPS[r]) for tids, r in SPRITES.get(key, ())], st["obp0"])

    recol = {}
    for fn in RECOLOR.get(key, ()):
        for pal, tiles in fn(frames, cvs, spec):
            p = ["#000000"] + list(pal)
            if p not in obj_pals:
                obj_pals.append(p)
            for t, rows in tiles.items():
                assert t not in recol, f"{key}: game sprite tile {t:02X} redrawn twice"
                recol[t] = rows
                table[t] = obj_pals.index(p) | 0x08  # the tile's bank-1 copy

    most = max(sum(1 for k in range(40) if st["oam"][4 * k]) for st in frames)
    given = [p[1:] for p in obj_pals] if key in OVERLAY_SHARES else []
    if key in PAINTED:
        assert len(cvs) == 1 and len(layout) <= 40 - most and len(obj_pals) + len(ovl_pals) <= 8, key
        attrs, bank1, sprites, ovl_report = cz.paint(cvs[0], cvs[0].painting, bg_pals, given + ovl_pals, layout,
                                                     first=BANK1_FIRST.get(key, ()))
        # Past 10 sprites a line the PPU drops the later ones in OAM order: only where they draw nothing.
        lines = game_lines(frames)
        for ly in range(144):
            on = [n for n, (y, _, _, _) in enumerate(sprites) if y <= ly < y + 16]
            assert all(n in on[:10 - lines[ly]] for n in on if any(sprites[n][3][ly - sprites[n][0]])), \
                f"{key}: line {ly} drops a sprite that draws there"
    else:
        sprites, ovl_pals, ovl_report = cz.overlay(cvs, spec["ramps"], attrs, bank1, bg_pals,
                                                   8 - len(obj_pals), game_lines(frames), scenery=SCENERY,
                                                   max_sprites=40 - most)

    first = len(obj_pals)
    slot = lambda k: k if k < len(given) else first + k - len(given)
    obj_pals += [["#000000"] + p for p in ovl_pals]
    obj_pals += [obj_pals[0] if obj_pals else ("#000000", WHITE, "#a0a0a0", INK)] * (8 - len(obj_pals))

    tiles = [(bank1_address(st, tid), tile_bytes(rows)) for tid, rows in bank1.items()]
    tiles += [(0x8000 + 16 * t, tile_bytes(rows)) for t, rows in sorted(recol.items())]

    ovl = []
    assert len(sprites) <= 64, f"{key}: {len(sprites)} overlay sprites"
    base = (max(recol) + 2) & ~1 if recol else 0  # overlay tiles go past the redrawn game tiles
    for n, (y, x, k, rows) in enumerate(sprites):
        tiles.append((0x8000 + 16 * (base + 2 * n), tile_bytes(rows[:8])))
        tiles.append((0x8010 + 16 * (base + 2 * n), tile_bytes(rows[8:])))
        ovl.append((y + 16, x + 8, base + 2 * n, 0x08 | slot(k)))
    assert len({a for a, _ in tiles}) == len(tiles), f"{key}: two bank-1 tiles at one address"

    base = 0x9C00 if st["lcdc"] & 0x08 else 0x9800
    attr_bytes = bytearray()
    for row in attrs:
        attr_bytes += bytes(row) + bytes(12)

    spr = [0] * 256
    for t, p in table.items():
        spr[t] = p

    head = "painted" if key in PAINTED else f"{len(report)} cells approximated before overlays"
    return {
        "bg_pal": bg_pals,
        "obj_pal": obj_pals,
        "b1_tiles": sorted(tiles),
        "art_raw": [(base, bytes(attr_bytes))],
        "spr_tbl": spr,
        "overlay": ovl,
        "report": [f"{head}, {len(sprites)} overlay sprites (room for {40 - most})"] + ovl_report,
    }


RAMPS.update({
    "kirby_spr": (KIRBY_PINK, "#e8406a", "#c01838", INK),  # sprites: feet and blush are light gray
    "dance_back": (WHITE, "#7d6ad8", "#46369c", INK),
    "dance_spot": ("#fff9e8", "#ffe08a", "#f0a838", INK),
    "dance_stage": ("#fff9e8", "#7d6ad8", "#46369c", INK),
    "bunting": (WHITE, "#ffa8dc", "#d8489a", INK),
})


@design("0D", sprites=[(range(0x00, 0x100), "kirby_spr")])
def victory_dance(cv):
    """Three Kirbys dance in a spotlight; stars and swirls on the backdrop, bunting below."""
    cv.fill("dance_spot", (0, 0, 160, 116))
    cv.flood("dance_back", [(1, 1), (158, 1), (1, 100), (158, 100)], through=(1, 2, 3), box=(0, 0, 160, 116))
    cv.fill("dance_stage", (0, 116, 160, 121))
    cv.fill("bunting", (0, 121, 160, 144))


COMMON["0D"] = ()  # no black anywhere in it


# Normal: the picnic under the cherry blossoms.
PAINTED["16"] = ("picnic-painted.png",
                 [("#ffa8dc", "#f27cbc", "#b8682a", "#180820"), ("#fffbf0", "#ffb45a", "#b8682a", "#180820"),
                  ("#fffbf0", "#ffa8dc", "#88c868", "#180820"), ("#fffbf0", "#ffd040", "#b8682a", "#180820"),
                  ("#fffbf0", "#ffa8dc", "#f27cbc", "#180820"), ("#ffa8dc", "#e8406a", "#f27cbc", "#180820"),
                  ("#fffbf0", "#f27cbc", "#dc1838", "#180820"), ("#fffbf0", "#ffd040", "#88c868", "#180820")],
                 [("#88c868", "#b8682a", "#ffa8dc"), ("#b8682a", "#ffb45a", "#ffd040"),
                  ("#dc1838", "#f27cbc", "#ffa8dc"), ("#2c2c8c", "#88c868", "#ffb45a"),
                  ("#b8682a", "#ffa8dc", "#ffd040"), ("#f27cbc", "#ffd0dc", "#ffd0dc"),
                  ("#ffa8dc", "#ffb45a", "#fffbf0"), ("#88c868", "#e8406a", "#f27cbc")],
                 [(16, 94, 1), (22, 101, 4), (30, 107, 4), (39, 119, 1), (43, 108, 7), (47, 98, 1), (48, 127, 6),
                  (52, 85, 4), (55, 127, 7), (58, 88, 3), (62, 116, 7), (64, 115, 5), (65, 88, 3), (72, 80, 3),
                  (76, 123, 7), (85, 88, 6), (95, 64, 4), (103, 63, 4), (107, 104, 1), (107, 128, 4), (108, 92, 2),
                  (112, 75, 6), (112, 76, 0), (112, 96, 2), (114, 127, 4), (118, 110, 4), (124, 105, 4), (126, 92, 0),
                  (127, 53, 6), (127, 121, 4), (128, 38, 1), (133, 127, 0), (136, 28, 4), (136, 112, 0)])


# Hard: Kirby rides Kine under a pirate sail.
PAINTED["17"] = ("pirate-painted.png",
                 [("#dc1838", "#31b4ff", "#1c5cb4", "#180820"), ("#e4f6ff", "#4aa8f0", "#1c5cb4", "#180820"),
                  ("#eef8ff", "#b4dcff", "#5a9ce6", "#180820"), ("#fffbf0", "#31b4ff", "#222e7c", "#180820"),
                  ("#180820", "#31b4ff", "#4aa8f0", "#e4f6ff"), ("#ffd040", "#31b4ff", "#222e7c", "#180820"),
                  ("#fffbf0", "#ffa8dc", "#f27cbc", "#180820"), ("#ffd040", "#4aa8f0", "#1c5cb4", "#180820")],
                 [("#4aa8f0", "#f0608c", "#ffc0d0"), ("#222e7c", "#31b4ff", "#fffbf0"),
                  ("#c83860", "#ff8aa8", "#ffd040"), ("#1c5cb4", "#222e7c", "#e4f6ff"),
                  ("#2c2c8c", "#dc1838", "#d8487a"), ("#e4f6ff", "#f27cbc", "#ffa8dc"),
                  ("#222e7c", "#31b4ff", "#ffd040"), ("#1c5cb4", "#c83860", "#ff8aa8")],
                 [(56, 56, 5), (56, 61, 0), (61, 72, 5), (64, 65, 4), (64, 72, 0), (65, 54, 7), (67, 112, 1),
                  (68, 88, 4), (69, 91, 6), (72, 109, 6), (74, 55, 3), (75, 107, 2), (76, 107, 7), (78, 79, 6),
                  (80, 63, 5), (80, 118, 1), (88, 111, 3), (89, 72, 3), (96, 82, 6), (103, 98, 3), (104, 96, 6)])


# HURRAY YOU'RE NO.1!: Rick hugs Kirby in a spotlight, two stars and a heart.
PAINTED["12"] = ("hurray-painted.png",
                 [("#fffbf0", "#ffc8e4", "#a070d8", "#180820"), ("#fffbf0", "#ffa8dc", "#ffc8e4", "#180820"),
                  ("#dc1838", "#e8406a", "#f27cbc", "#180820"), ("#fffbf0", "#ffb45a", "#b8682a", "#180820"),
                  ("#ffa8dc", "#f27cbc", "#ffc8e4", "#180820"), ("#ffc8e4", "#ffa8dc", "#a070d8", "#180820"),
                  ("#ffa8dc", "#ffd040", "#a070d8", "#180820"), ("#ffb45a", "#fffbf0", "#ffc8e4", "#180820")],
                 [("#ffd040", "#ffff5a", "#ffb45a"), ("#f27cbc", "#2c2c8c", "#b8682a"),
                  ("#f27cbc", "#ffa8dc", "#b8682a"), ("#fffbf0", "#ffff5a", "#ffd040"),
                  ("#180820", "#ffb45a", "#e8406a"), ("#ffd0dc", "#dc1838", "#e8406a"),
                  ("#dc1838", "#f0608c", "#180820")],
                 [(30, 23, 0), (36, 5, 3), (37, 19, 0), (42, 21, 0), (45, 61, 1), (52, 36, 2), (77, 41, 1),
                  (85, 56, 1), (91, 70, 6), (93, 57, 1), (104, 55, 3), (108, 71, 2), (109, 54, 1), (115, 75, 5),
                  (117, 37, 0), (123, 38, 0), (129, 41, 0), (130, 34, 0), (138, 69, 2), (140, 40, 2), (140, 54, 2)])


# GOOD JOB! LET'S TAKE A BREAK!: Rick, Kirby and Kine in the water.
PAINTED["13"] = ("good-job-painted.png",
                 [("#fffbf0", "#a0e2f4", "#e8406a", "#180820"), ("#fffbf0", "#ffb45a", "#b8682a", "#180820"),
                  ("#fffbf0", "#ffa8dc", "#a0e2f4", "#180820"), ("#a0e2f4", "#fffbf0", "#180820", "#ffb45a"),
                  ("#ffa8dc", "#f27cbc", "#180820", "#e8406a"), ("#a0e2f4", "#ffa8dc", "#3a96c8", "#180820"),
                  ("#fffbf0", "#ffd040", "#3a96c8", "#180820"), ("#ffd040", "#31b4ff", "#0052b4", "#180820")],
                 [("#3a96c8", "#0052b4", "#31b4ff"), ("#f27cbc", "#3a96c8", "#ffa8dc"),
                  ("#2c2c8c", "#fffbf0", "#a0e2f4"), ("#31b4ff", "#0052b4", "#ffd040"),
                  ("#3a96c8", "#a0e2f4", "#fffbf0"), ("#3a96c8", "#e8406a", "#ffd040"),
                  ("#ffb45a", "#0052b4", "#ffb45a")],
                 [(23, 73, 6), (23, 82, 4), (24, 40, 4), (32, 29, 2), (50, 53, 2), (64, 20, 4), (67, 77, 1),
                  (68, 63, 1), (81, 56, 2), (87, 56, 2), (89, 42, 2), (95, 12, 0), (96, 59, 1), (100, 56, 5),
                  (103, 12, 0), (104, 23, 0), (107, 39, 0), (107, 55, 0), (109, 12, 0), (110, 22, 4), (115, 64, 3),
                  (117, 12, 0), (123, 65, 3), (125, 12, 3), (128, 49, 3), (130, 46, 5), (131, 42, 3), (135, 12, 4),
                  (136, 29, 3)])


SKY15 = "#a8d8ff"
RAMPS.update({
    "coo": (PAPER, BG_COO[1], BG_COO[2], INK),
    "rick": (PAPER, TAN, BROWN, INK),
    "sky15": (PAPER, SKY15, "#f09030", INK),
    "spark_sky": ("#fff4a0", SKY15, TAN, BG_COO[2]),  # the spark has no black: the overlays use its last color
})


# WOW! COOL!: Coo lands on Rick, Kirby and Kine sit beside them, a star.
PAINTED["14"] = ("wow-painted.png",
                 [("#fffbf0", "#ffd8a8", "#ffd040", "#180820"), ("#ffa8dc", "#f27cbc", "#ffd040", "#180820"),
                  ("#fffbf0", "#ffa8dc", "#ffd8a8", "#180820"), ("#fffbf0", "#ffb45a", "#b8682a", "#180820"),
                  ("#ffd040", "#31b4ff", "#0052b4", "#180820"), ("#fffbf0", "#c594ff", "#7329a4", "#180820"),
                  ("#fffbf0", "#ffa8dc", "#ffb45a", "#180820"), ("#fffbf0", "#ffd8a8", "#b8682a", "#ffa8dc")],
                 [("#b8682a", "#e8406a", "#dc1838"), ("#180820", "#e8406a", "#0052b4"),
                  ("#ffd040", "#ffff5a", "#fffbf0"), ("#b8682a", "#ffa8dc", "#ffd8a8"),
                  ("#7329a4", "#c594ff", "#b8682a"), ("#0052b4", "#ffa8dc", "#f27cbc"),
                  ("#b8682a", "#f27cbc", "#2c2c8c"), ("#ffff5a", "#0052b4", "#fffbf0")],
                 [(16, 16, 3), (16, 84, 3), (19, 32, 4), (19, 48, 4), (24, 64, 3), (30, 12, 4), (38, 12, 4),
                  (38, 64, 4), (45, 64, 4), (46, 12, 4), (48, 33, 2), (51, 13, 4), (57, 73, 0), (59, 81, 0),
                  (66, 85, 0), (70, 62, 6), (72, 47, 6), (74, 95, 6), (80, 64, 6), (83, 91, 0), (84, 82, 0),
                  (88, 50, 5), (88, 82, 0), (91, 87, 1), (93, 65, 5), (93, 76, 5), (94, 18, 2), (97, 31, 7),
                  (102, 15, 2), (104, 100, 3), (105, 26, 2), (110, 51, 7), (112, 98, 3), (116, 29, 7), (117, 48, 7),
                  (128, 84, 2), (129, 24, 3), (130, 40, 7), (134, 78, 2), (136, 61, 5)])


COO15 = cz.poly([(40, 14), (78, 14), (80, 40), (68, 52), (44, 52), (38, 36)])  # Coo on GREAT!


EYE_BLUE = "#2c2c8c"  # the title Kirby's eye color
RAMPS.update({
    "eye_white": (PAPER, PAPER, PAPER, INK),
    "eye_dark": (EYE_BLUE, EYE_BLUE, EYE_BLUE, INK),
    "eye_rim": (KIRBY_PINK, KIRBY_PINK, EYE_BLUE, INK),
})


def kirby_eye(cv, box, white, ink):
    """One of Kirby's open eyes, drawn as on GREAT! and the title. Inside its black outline the white is its
    shine, and light gray beside the shine is shine too; any other gray inside is the title's eye blue. On its
    rim, dark gray is blue and light gray his pink. white lists shine pixels the outline leaves open to his body,
    which a flood can't tell from it. ink seeds the eye's own black, as other black lines pass through the box:
    only gray touching the eye takes the rim's colors, and his outline keeps its own."""
    x0, y0, x1, y1 = box
    white = set(white)
    black, q = set(ink), deque(ink)
    while q:
        x, y = q.popleft()
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                n = (x + dx, y + dy)
                if x0 <= n[0] <= x1 and y0 <= n[1] <= y1 and n not in black and cv.shade[n[1]][n[0]] == 3:
                    black.add(n)
                    q.append(n)

    seen = set()
    q = deque((x, y) for y in range(y0, y1 + 1) for x in range(x0, x1 + 1)
              if (x in (x0, x1) or y in (y0, y1)) and cv.shade[y][x] != 3 and (x, y) not in white)
    while q:
        x, y = q.popleft()
        if (x, y) in seen:
            continue
        seen.add((x, y))
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if (x0 <= nx <= x1 and y0 <= ny <= y1 and (nx, ny) not in seen and (nx, ny) not in white
                    and cv.shade[ny][nx] != 3):
                q.append((nx, ny))

    inside = {(x, y) for y in range(y0, y1 + 1) for x in range(x0, x1 + 1)
              if cv.shade[y][x] != 3 and (x, y) not in seen} | white
    shine = {p for p in inside if cv.shade[p[1]][p[0]] == 0} | white

    for x, y in inside:
        if (x, y) in shine:
            continue
        near = any(n in shine for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)))
        cv.region[y][x] = "eye_white" if cv.shade[y][x] == 1 and near else "eye_dark"
    for x, y in shine:
        cv.region[y][x] = "eye_white"

    for x, y in seen:
        if (cv.shade[y][x] in (1, 2) and cv.region[y][x] == "kirby"
                and any((x + dx, y + dy) in black for dx in (-1, 0, 1) for dy in (-1, 0, 1))):
            cv.region[y][x] = "eye_rim"


def kirby_specks(cv, most):
    """Kirby's lone dark gray pixels: where the original puts a few on his outline, his red reads as a speck, so
    parts of up to most pixels take the rose of his soft edges."""
    seen = set()
    for y in range(144):
        for x in range(160):
            if (x, y) in seen or cv.region[y][x] != "kirby" or cv.shade[y][x] != 2:
                continue
            part, q = [], [(x, y)]
            seen.add((x, y))
            while q:
                px, py = q.pop()
                part.append((px, py))
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        nx, ny = px + dx, py + dy
                        if (0 <= nx < 160 and 0 <= ny < 144 and (nx, ny) not in seen
                                and cv.region[ny][nx] == "kirby" and cv.shade[ny][nx] == 2):
                            seen.add((nx, ny))
                            q.append((nx, ny))

            if len(part) <= most:
                for px, py in part:
                    cv.region[py][px] = "kirby_soft"


# GREAT! PLAY WITH ME AGAIN!: Kirby waves in a meadow, Rick blinks, Coo flies under the sun.
# Kirby's arm, Rick's blink and the bubble can meet on lines 56-63, six sprites in all: four
# overlay sprites a line there.
PAINTED["15"] = ("great-painted.png",
                 [("#fffbf0", "#a8d8ff", "#c594ff", "#180820"), ("#ffa8dc", "#f27cbc", "#a8d8ff", "#180820"),
                  ("#fffbf0", "#ffb45a", "#58a848", "#180820"), ("#fffbf0", "#ffa8dc", "#58a848", "#180820"),
                  ("#fffbf0", "#ffb45a", "#b8682a", "#180820"), ("#fffbf0", "#a8d8ff", "#f09030", "#ffa8dc"),
                  ("#fffbf0", "#e8406a", "#58a848", "#180820"), ("#ffb45a", "#180820", "#a8d8ff", "#fffbf0")],
                 [("#f27cbc", "#ffa8dc", "#a8d8ff"), ("#0052b4", "#31b4ff", "#ffd040"),
                  ("#dc1838", "#2c2c8c", "#f0608c")],
                 [(15, 22, 2), (18, 10, 4), (39, 16, 0), (55, 28, 6), (63, 64, 5), (65, 16, 0), (70, 76, 2),
                  (74, 80, 5), (80, 62, 7), (82, 80, 5), (86, 65, 7), (96, 46, 5), (99, 71, 5), (111, 49, 6),
                  (115, 59, 6), (120, 43, 6), (122, 54, 6), (133, 3, 4), (135, 40, 1)])

SPRITES["15"] = [(range(0x26, 0x2A), "spark_sky")]


@recolor("15")
def coo_wings(frames, cvs, spec):
    """Coo's wing-flap sprites ($14-$21) are boxes that draw him and the sky around him in one
    light gray. Their bank-1 copies tell the two apart: sky blue outside his outline, his lavender
    inside, ink; his white shows through from the picture below, which is white there too."""
    ramps = spec["ramps"]
    sky, coo, ink = ramps["sky15"][1], ramps["coo"][1], ramps["coo"][3]
    under = cvs[0].painting

    out, done, looked = {}, {}, set()
    for st in frames:
        wings = tuple(tuple(st["oam"][k:k + 4]) for k in range(0, 160, 4)
                      if st["oam"][k] and 0x14 <= st["oam"][k + 2] & 0xFE < 0x22)
        if (wings, st["vram"][0x280:0x440], st["obp0"], st["obp1"]) in looked:
            continue  # the same wing sprites as a frame already looked at
        looked.add((wings, st["vram"][0x280:0x440], st["obp0"], st["obp1"]))

        vram = bytes.fromhex(st["vram"])
        pix = {}
        for y, x, t, a in wings:
            assert not a & 0xE0, "Coo's wing sprites are never flipped or behind the picture"
            for r in range(16):
                tid = (t & 0xFE) + (r >> 3)
                for b, c in enumerate(cz.decode(vram, 16 * tid)[r & 7]):
                    pix[(x - 8 + b, y - 16 + r)] = (tid, r & 7, b, c, st["obp1" if a & 0x10 else "obp0"] >> (2 * c) & 3)
        if not pix:
            continue

        cv = cvs[0]
        seen = {(x, y): s for (x, y), (_, _, _, c, s) in pix.items() if c}
        shade = lambda x, y: seen.get((x, y), cv.shade[y][x])

        todo = deque((x, y) for y in range(144) for x in range(160) if not COO15(x, y) and shade(x, y) != 3)
        sky_px = set(todo)
        while todo:
            x, y = todo.popleft()
            for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if 0 <= nx < 160 and 0 <= ny < 144 and (nx, ny) not in sky_px and shade(nx, ny) != 3:
                    sky_px.add((nx, ny))
                    todo.append((nx, ny))

        for (x, y), (tid, r, b, c, s) in pix.items():
            if not c:
                v = 0
            elif s == 3:
                v = 3
            elif s == 1:
                v = 1 if (x, y) in sky_px else 2
            else:
                want = ramps["sky15" if (x, y) in sky_px else "coo"][s]
                assert under[y][x] == want, f"Coo's wings: {want} at {(x, y)} can't show through"
                v = 0
            assert done.setdefault((tid, r, b), v) == v, f"Coo's wings: tile {tid:02X} drawn two ways"
            out.setdefault(tid, [[0] * 8 for _ in range(8)])[r][b] = v
    return [((sky, coo, ink), out)]


KIRBY15 = (52, 34, 116, 104)  # the box around Kirby on GREAT!
KIRBY15_INSIDE = ((100, 76), (76, 60), (90, 90), (104, 70), (72, 64))  # points inside him, whatever the pose


@recolor("15")
def kirby_wave(frames, cvs, spec):
    """Kirby's waving-arm sprites ($00-$13, two poses over the picture's own) draw his white, his
    shading and the sky around his arm in the game's white and light gray. Their bank-1 copies:
    his pink inside his outline, his rose for the light gray touching that pink (his cheek, the
    line under his arm) and one pixel on, sky blue for the sky that covers where the picture's
    arm is, and the picture's own white where the arm's light gray rim lies on the white fence.
    Each 8x16 sprite takes the palette that draws the most of it."""
    ramps = spec["ramps"]
    pink, rose, ink = ramps["kirby"][0], ramps["kirby"][1], ramps["kirby"][3]
    sky, paper = ramps["sky15"][1], ramps["sky15"][0]
    pals = [(pink, rose, ink), (pink, sky, ink)]

    cv = cvs[0]
    under = cv.painting
    x0, y0, x1, y1 = KIRBY15
    nb = lambda x, y: ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1))

    want, looked = {}, set()  # (tile, row, bit) -> (color, the picture's color under it)
    sprite_of = {}
    for st in frames:
        spr = tuple(tuple(st["oam"][k:k + 4]) for k in range(0, 160, 4)
                    if st["oam"][k] and st["oam"][k + 2] & 0xFE < 0x14)
        if not spr or (spr, st["vram"][:0x140], st["obp0"]) in looked:
            continue
        looked.add((spr, st["vram"][:0x140], st["obp0"]))

        vram = bytes.fromhex(st["vram"])
        pix = {}
        for y, x, t, a in spr:
            assert not a & 0xF0, "Kirby's sprites are never flipped, behind the picture or on OBP1"
            for r in range(16):
                tid = (t & 0xFE) + (r >> 3)
                for b, c in enumerate(cz.decode(vram, 16 * tid)[r & 7]):
                    pix[(x - 8 + b, y - 16 + r)] = (tid, r & 7, b, c, st["obp0"] >> (2 * c) & 3)

        seen = {p: v[4] for p, v in pix.items() if v[3]}
        shade = lambda x, y: seen.get((x, y), cv.shade[y][x])

        inside = {p for p in KIRBY15_INSIDE if shade(*p) == 0}
        todo = deque(inside)
        while todo:
            for q in nb(*todo.popleft()):
                if x0 <= q[0] < x1 and y0 <= q[1] < y1 and q not in inside and shade(*q) == 0:
                    inside.add(q)
                    todo.append(q)

        shading = {p for p in seen if seen[p] == 1 and any(q in inside for q in nb(*p))}
        shading |= {q for p in shading for q in nb(*p) if seen.get(q) == 1}

        for (x, y), (tid, r, b, c, s) in pix.items():
            sprite_of[tid] = tid & 0xFE
            if not c:
                w = None
            elif s == 3:
                w = ink
            elif s == 0:
                w = pink if (x, y) in inside else paper
            elif s == 1:
                w = rose if (x, y) in shading else paper if under[y][x] == paper else sky
            else:
                raise AssertionError(f"Kirby's sprites have no dark gray, but {(x, y)} is")
            got = (w, under[y][x] if w else None)
            assert want.setdefault((tid, r, b), got) == got, f"Kirby: tile {tid:02X} drawn two ways"

    out = [{} for _ in pals]
    for base in sorted(set(sprite_of.values())):
        px = {k: v for k, v in want.items() if sprite_of[k[0]] == base}

        def miss(pal):
            return sum(cz._dist(w, min(pal + (u,), key=lambda c: cz._dist(w, c)))
                       for w, u in px.values() if w and w not in pal and w != u)

        i = min(range(len(pals)), key=lambda i: (miss(pals[i]), i))
        for (tid, r, b), (w, u) in px.items():
            if not w:
                v = 0
            elif w in pals[i]:
                v = pals[i].index(w) + 1
            else:  # this sprite's palette lacks it: the picture under it, or the nearest color
                v = min(range(4), key=lambda v: cz._dist(w, u if v == 0 else pals[i][v - 1]))
            out[i].setdefault(tid, [[0] * 8 for _ in range(8)])[r][b] = v

    assert sorted(set().union(*out)) == list(range(0x14)), "Kirby's sprite tiles: one not redrawn"
    return [(pal, tiles) for pal, tiles in zip(pals, out) if tiles]


@recolor("15")
def rick_blink(frames, cvs, spec):
    """Rick's blink sprites ($22-$25) draw his tan and the sky by his ear in one light gray. Their bank-1 copies
    tell the two apart; his white shows through from the picture below, which is white there too."""
    ramps = spec["ramps"]
    sky, tan, ink = ramps["sky15"][1], ramps["rick"][1], ramps["rick"][3]
    under = cvs[0].painting

    st = next(st for st in frames if any(st["oam"][k] and st["oam"][k + 2] == 0x22 for k in range(0, 160, 4)))
    vram = bytes.fromhex(st["vram"])
    out = {}

    for k in range(0, 160, 4):
        y, x, t, _ = st["oam"][k:k + 4]
        if not y or t not in (0x22, 0x24):
            continue
        for r in range(16):
            tid = t + (r >> 3)
            row = []
            for b, c in enumerate(cz.decode(vram, 16 * tid)[r & 7]):
                shade = st["obp0"] >> (2 * c) & 3
                below = under[y - 16 + r][x - 8 + b]
                assert not c or shade in (0, 1, 3) and (shade or below == ramps["rick"][0]), "Rick's blink"
                row.append(0 if not c or not shade else 3 if shade == 3 else 1 if below == sky else 2)
            out.setdefault(tid, []).append(row)
    return [((sky, tan, ink), out)]


# Difficulty selects: one theme ramp for the checks, box, bars and corner art, Kirby's faces in
# pink, Round Clear's corner Dedede in his blue.
SELECT_THEMES = {
    "pink": ("#ffa4ee", "#e641b4"),
    "mint": ("#7bf6bd", "#109462"),
    "blue": ("#a4d5ff", "#2073e6"),
}
for _name, (_light, _mid) in SELECT_THEMES.items():
    RAMPS[f"sel_{_name}"] = (PAPER, _light, _mid, INK)
RAMPS.update({
    "face": (KIRBY_PINK, ROSE, RED, INK),
    "dedede_line": (PAPER, "#86aef2", "#3d74e6", INK),
    "rnd": ("#fff0a0", GOLD, "#f08800", INK),
})


def select_screen(cv, theme, face_cols, face_tops, dedede):
    cv.fill(f"sel_{theme}")
    if dedede:
        for box in ((0, 0, 32, 24), (128, 0, 160, 24)):
            cv.fill("dedede_line", box, shades=(1, 2, 3))
    for fx in face_cols:
        for top in face_tops:
            cv.shape("face", cz.ellipse(fx + 7.5, top + 7.5, 8.3, 8.3))


def _select(key, theme, face_cols, face_tops, dedede=False):
    design(key, sprites=[(range(0x00, 0x100), "rnd")])(
        lambda cv: select_screen(cv, theme, face_cols, face_tops, dedede))
    COMMON[key] = ()  # the faces' edge cells need all four colors


FOUR = (57, 75, 93, 111)
FIVE = (41, 59, 77, 95, 112)  # with INSANE! the list moves up; its last row sits a pixel closer
_select("10", "pink", (88,), FOUR, dedede=True)
_select("1E", "pink", (88,), FIVE, dedede=True)
_select("0E", "mint", (24, 120), FOUR)
_select("1F", "mint", (24, 120), FIVE)
_select("1B", "blue", (24, 120), FOUR)
_select("20", "blue", (24, 120), FIVE)


RAMPS["twinkle"] = (STAR_BRIGHT, GOLD, TAN, INK)

# INSANE!: Rick in a space helmet and Kirby on a saucer, a ringed planet, twinkling stars.
PAINTED["1A"] = ("space-painted.png",
                 [("#fffbf0", "#ffd040", "#222e7c", "#180820"), ("#fffbf0", "#ffa8dc", "#180820", "#2c2c8c"),
                  ("#ffa8dc", "#f27cbc", "#222e7c", "#180820"), ("#fffbf0", "#ffc07a", "#d06a3a", "#180820"),
                  ("#fffbf0", "#7484e0", "#222e7c", "#180820"), ("#180820", "#d06a3a", "#222e7c", "#ffc07a"),
                  ("#ffd040", "#31b4ff", "#222e7c", "#180820"), ("#fffbf0", "#ffb45a", "#b8682a", "#180820")],
                 [("#7484e0", "#f0608c", "#f27cbc"), ("#7329a4", "#c594ff", "#fffbf0"),
                  ("#31b4ff", "#ffb45a", "#b8682a"), ("#ffa8dc", "#ffd040", "#b8682a"),
                  ("#ffa8dc", "#fffbf0", "#f27cbc"), ("#7484e0", "#31b4ff", "#ffd040"),
                  ("#fffbf0", "#ffd040", "#222e7c")],
                 [(26, 61, 2), (28, 46, 2), (36, 39, 5), (36, 92, 6), (40, 55, 1), (42, 30, 4), (43, 81, 3),
                  (45, 71, 1), (48, 54, 1), (48, 97, 6), (52, 77, 1), (56, 57, 1), (60, 65, 1), (77, 47, 5),
                  (86, 86, 4), (87, 39, 0), (90, 70, 0), (95, 35, 4), (96, 58, 4), (112, 37, 0), (112, 64, 4)])

SPRITES["1A"] = [(range(0x00, 0x100), "twinkle")]


# Very Hard: Coo carries Kirby and Rick over the mountains.
PAINTED["18"] = ("balloon-painted.png",
                 [("#fffbf0", "#a8c8f8", "#5868b8", "#180820"), ("#fffbf0", "#c594ff", "#7329a4", "#180820"),
                  ("#fffbf0", "#ffb45a", "#b8682a", "#180820"), ("#fffbf0", "#ffd040", "#b8682a", "#180820"),
                  ("#fffbf0", "#a8c8f8", "#7329a4", "#180820"), ("#ffa8dc", "#f27cbc", "#b8682a", "#180820"),
                  ("#180820", "#a8c8f8", "#c594ff", "#fffbf0"), ("#fffbf0", "#ffa8dc", "#180820", "#f27cbc")],
                 [("#d8487a", "#f0608c", "#fffbf0"), ("#7329a4", "#b8682a", "#c594ff"),
                  ("#5868b8", "#a8c8f8", "#ffd040"), ("#b8682a", "#ffb45a", "#ffd040"),
                  ("#5868b8", "#7329a4", "#c594ff"), ("#a8c8f8", "#b8682a", "#ffd040"),
                  ("#5868b8", "#7329a4", "#a8c8f8"), ("#f27cbc", "#ffa8dc", "#ffd040")],
                 [(35, 41, 6), (37, 31, 4), (41, 60, 4), (44, 37, 4), (51, 59, 4), (54, 24, 6), (56, 71, 4),
                  (61, 14, 4), (64, 105, 5), (67, 103, 7), (68, 47, 7), (69, 75, 4), (69, 97, 5), (69, 119, 5),
                  (71, 61, 4), (72, 14, 6), (72, 109, 5), (73, 128, 6), (74, 98, 0), (82, 8, 4), (83, 94, 3),
                  (85, 80, 1), (88, 104, 7), (93, 16, 6), (93, 128, 2), (97, 68, 6), (97, 118, 3), (99, 105, 3),
                  (104, 89, 3), (109, 20, 6), (113, 61, 6), (120, 27, 4), (127, 40, 4), (128, 24, 4)])


# Super Hard: everyone keeps warm behind the round window.
PAINTED["19"] = ("window-painted.png",
                 [("#fffbf0", "#c8e0ff", "#6a88c8", "#180820"), ("#fffbf0", "#ffb45a", "#b8682a", "#180820"),
                  ("#fffbf0", "#c594ff", "#7329a4", "#180820"), ("#fffbf0", "#31b4ff", "#0052b4", "#180820"),
                  ("#fffbf0", "#ffb45a", "#6a88c8", "#180820"), ("#ffd040", "#0052b4", "#6a88c8", "#180820"),
                  ("#fffbf0", "#ffa8dc", "#180820", "#f27cbc"), ("#180820", "#6a88c8", "#7329a4", "#c594ff")],
                 [("#7329a4", "#c594ff", "#ffd040"), ("#b8682a", "#ffb45a", "#ffd8a8"),
                  ("#0052b4", "#d8487a", "#ffd040"), ("#dc1838", "#f0608c", "#f27cbc"),
                  ("#31b4ff", "#ffd040", "#ffff5a"), ("#6a88c8", "#c8e0ff", "#ffd040"),
                  ("#f27cbc", "#ffa8dc", "#fffbf0"), ("#31b4ff", "#6a88c8", "#ffd8a8")],
                 [(53, 96, 6), (56, 63, 6), (56, 79, 5), (58, 80, 2), (61, 40, 2), (63, 101, 3), (64, 74, 6),
                  (65, 104, 2), (68, 42, 4), (69, 112, 6), (70, 61, 0), (72, 56, 5), (72, 72, 6), (75, 107, 6),
                  (76, 28, 4), (78, 79, 7), (81, 49, 5), (82, 22, 4), (82, 103, 7), (85, 83, 7), (88, 32, 7),
                  (89, 68, 4), (90, 57, 7), (91, 112, 1), (93, 50, 0), (102, 48, 0), (104, 35, 7), (106, 45, 6),
                  (111, 71, 1), (116, 24, 5), (118, 68, 1), (121, 102, 1), (123, 26, 5), (128, 35, 0), (128, 53, 0),
                  (128, 103, 1)])


RAMPS.update({
    "rec_bg": (PAPER, "#b8d8ff", "#4a7ce0", INK),
    "rec_logo": (PAPER, GOLD, "#f08800", INK),
    "rec_swirl": (PAPER, KIRBY_PINK, KIRBY_ROSE, INK),
    "rec_face": (PAPER, ROSE, RED, INK),  # white faces drawn in pink lines, so a cell needs no fifth color
    "mouth": (KIRBY_TONGUE, TONGUE_EDGE, RED, INK),
})
# The illustration's stars share the background's colors, as in the original (white on white):
# then a star cell needs no fifth color, and only Kirby's edge cells take an overlay sprite.
RAMPS["rec_art"] = RAMPS["rec_star"] = (PAPER, GOLD, TAN, INK)


@design("11", sprites=[(range(0x00, 0x100), "twinkle")])
def records(cv):
    """Records: GOOD JOB! over the two tables, Kirby faces by each row, Kirby among stars below."""
    cv.fill("rec_bg")
    cv.fill("rec_logo", (24, 6, 136, 34), shades=(1, 2, 3))
    cv.fill("rec_swirl", (0, 6, 24, 34), shades=(1, 2, 3))
    cv.fill("rec_swirl", (136, 6, 160, 34), shades=(1, 2, 3))

    for fx in (64, 144):
        for fy in (56, 72, 88):
            cv.shape("rec_face", cz.ellipse(fx + 7.5, fy + 7.5, 8.3, 8.3))

    art = (0, 104, 160, 144)
    edges = [(0, y) for y in range(104, 144)] + [(159, y) for y in range(104, 144)] + [(x, 104) for x in range(160)]
    cv.fill("rec_art", art)
    cv.fill("rec_star", art, shades=(0,))
    cv.flood("rec_art", edges, through=(0,), box=art)

    cv.flood("kirby", [(88, 126), (60, 130), (90, 120), (100, 136), (75, 136), (70, 128)], through=(0,),
             mask=cz.poly([(46, 112), (96, 108), (122, 110), (130, 144), (46, 144)]), only=("rec_star",))
    cv.flood("kirby", [(54, 108)], through=(0,), box=(48, 104, 62, 112), only=("rec_star",))
    cv.grow("kirby", ("rec_art", "rec_star"), shades=(1, 2), passes=2, box=(46, 104, 134, 144))
    cv.grow("rec_star", ("rec_art",), shades=(1, 2), passes=2, box=art)
    cv.shape("kirby", cz.poly([(62, 112), (84, 112), (84, 130), (78, 144), (62, 144), (60, 130)]), shades=(1, 2),
             only=("rec_star", "rec_art"))  # the eyes' and mouth's soft edges

    cv.flood("mouth", [(68, 136)], through=(0,), box=(64, 132, 75, 142))

    # His eyes as on GREAT!: white shine, gray edges in the title's blue; his outline's soft lines rose,
    # his mouth's edges red.
    kirby_eye(cv, (65, 115, 73, 128), white=[(69, 117), (70, 117), (69, 118), (70, 118), (68, 119), (69, 119)],
              ink=[(67, 122)])
    kirby_eye(cv, (73, 117, 82, 130), white=[(78, 120), (79, 120), (78, 121), (79, 121), (77, 122), (78, 122),
                                             (80, 120)], ink=[(76, 125)])
    kirby_specks(cv, most=4)


RAMPS.update({
    "menu_box": (PAPER, KIRBY_PINK, KIRBY_ROSE, INK),
    "eye": (WHITE, "#b8c4ec", "#6a72a8", INK),  # the eye: white inside, light gray at its top
})
# star_glow: the dark gray pixels just outside the Warp Star's outline are ink. In its rim's gold they read as dots
# around it, and in the sky's dark blue a cell of star and sky would need five colors.
RAMPS.update({
    "menu_sky": (STAR_BRIGHT, MENU_BLUE, "#16307a", INK),
    "menu_star": (STAR_BRIGHT, GOLD, TAN, INK),
    "star_glow": (STAR_BRIGHT, INK, INK, INK),
    "menu_kirby": (KIRBY_PINK, KIRBY_ROSE, RED, INK),
})


# Hand-painted touch-up of Mode Select: blocks of (x, y, rows), where "-" keeps the design's color. The stars get ink
# outlines with gold inner corners, and the sky between Kirby and the Warp Star's points is rose and gold.
TOUCHUP_COLORS = {
    "K": INK,
    "P": PAPER,
    "p": KIRBY_PINK,
    "r": KIRBY_ROSE,
    "Y": STAR_BRIGHT,
    "g": GOLD,
    "d": "#dbb33c",  # the darker gold of the small star's inner corners
}

MENU_TOUCHUP = [
    (120, 24, [
        "---------KKK----",
        "--------Kg-K----",
        "--KKK--Kg--K----",
        "-K--gKKg---K----",
        "-Kg--------K----",
        "--K--------KK---",
        "--Kg---------KK-",
        "---K-----------K",
        "--Kg----------KK",
        "-KK---------KK--",
        "-K---------K----",
        "K-----g----K----",
        "K--gKKgg---K----",
        "-KKK--KKg--K----",
        "--------K--K----",
        "---------KKK----",
    ]),
    (105, 25, [
        "--YY-",
        "--YYY",
        "YYYYY",
        "-YYYY",
        "--YYY",
        "--Y--",
    ]),
    (128, 49, [
        "--g",
        "g--",
    ]),
    (143, 53, [
        "g",
    ]),
    (128, 55, [
        "--g",
        "---",
        "g--",
    ]),
    (116, 60, [
        "-g--",
        "---g",
        "g---",
    ]),
    (124, 61, [
        "-g",
        "--",
        "g-",
    ]),
    (135, 67, [
        "g-------",
        "-g------",
        "--g--g--",
        "-------g",
        "--------",
        "------g-",
        "--------",
        "------g-",
        "--------",
        "--------",
        "---g----",
        "--gg--g-",
        "-g------",
    ]),
    (118, 70, [
        "g",
    ]),
    (113, 84, [
        "----rr------------",
        "--rrrrr-----------",
        "rrrrrrr-----------",
        "------r--gggg--gg-",
        "---------g--------",
        "-------------r----",
        "-----------rrrr---",
        "-----------rrrrr--",
        "------------rrrr--",
        "-------------rrr--",
        "--------------r---",
        "-----------------g",
        "-----------------g",
    ]),
    (145, 87, [
        "--g--",
        "g----",
        "-----",
        "-g---",
        "-----",
        "-g---",
        "-----",
        "-----",
        "----g",
        "-g--g",
    ]),
    (95, 88, [
        "P",
    ]),
    (91, 89, [
        "P",
    ]),
    (81, 90, [
        "------P",
        "----P--",
        "--P----",
        "P------",
    ]),
    (80, 98, [
        "P",
    ]),
    (86, 104, [
        "P",
    ]),
    (96, 108, [
        "rp-----",
        "ppp----",
        "ppp----",
        "pppp---",
        "pppp---",
        "rppp---",
        "-pppp--",
        "-rppp--",
        "------g",
    ]),
    (109, 111, [
        "p",
    ]),
    (40, 112, [
        "---------KKK----",
        "--------Kd-K----",
        "--KKK--Kd--K----",
        "-K--gKKg---K----",
        "-Kd--------K----",
        "--K--------KK---",
        "--Kg---------KK-",
        "---K-----------K",
        "--Kg----------KK",
        "-KK---------KK--",
        "-K---------K----",
        "K-----g----K----",
        "K--dKKgg---K----",
        "-KKK--KKg--K----",
        "--------K--K----",
        "---------KKK----",
    ]),
    (122, 115, [
        "--g-",
        "--g-",
        "--g-",
        "----",
        "-g--",
        "-g--",
        "ggg-",
        "--gg",
    ]),
]

for _k, _c in TOUCHUP_COLORS.items():
    RAMPS["touchup_" + _k] = (_c,) * 4


def touch_up(cv, blocks):
    """Paint pixels exactly (every gray), as character pixels, so an overlay keeps them first."""
    for x0, y0, rows in blocks:
        for dy, row in enumerate(rows):
            for dx, ch in enumerate(row):
                if ch != "-":
                    cv.region[y0 + dy][x0 + dx] = "touchup_" + ch


@recolor("02")
def menu_eyes(frames, cvs, spec):
    """Kirby's eye sprites ($08/$09, both eyes), repainted: no light gray corners at the top (his pink
    shows there) and the white a pixel shorter, its last pixel ink."""
    eye = spec["ramps"]["eye"]
    st = frames[0]
    vram = bytes.fromhex(st["vram"])
    out = {}
    for tid in (0x08, 0x09):
        out[tid] = [[0 if not c else {0: 1, 1: 2, 3: 3}[st["obp0"] >> (2 * c) & 3] for c in row]
                    for row in cz.decode(vram, 16 * tid)]

    assert out[0x09][0][3] == out[0x09][0][5] == 2 and out[0x09][5][4] == 1, "the eye sprite moved"
    out[0x09][0][3] = out[0x09][0][5] = 0
    out[0x09][5][4] = 3
    return [((eye[0], eye[1], eye[3]), out)]


@design("02", sprites=[(range(0x00, 0x100), "twinkle")])
def main_menu(cv):
    """Main menu: the list in a checkered box; Kirby rides the Warp Star across a starry sky."""
    cv.fill("menu_sky")
    cv.fill("menu_box", (16, 8, 104, 112))
    under = ("menu_sky", "menu_box")

    cv.flood("menu_kirby", [(112, 104), (120, 110), (104, 110), (116, 96), (114, 90)], through=(0,),
             mask=cz.ellipse(116, 104, 18, 19), only=under)
    cv.grow("menu_kirby", under, shades=(1, 2), passes=2, box=(98, 88, 136, 124))

    cv.flood("menu_star", [(92, 98), (132, 88), (100, 128), (140, 118), (120, 80), (96, 112), (106, 126),
                           (100, 124), (110, 130), (104, 132), (98, 120)], through=(0,),
             mask=cz.poly([(80, 72), (150, 72), (150, 136), (80, 136)]), only=under)
    cv.grow("menu_star", under, shades=(1, 2), passes=2, box=(80, 72, 150, 136))
    cv.shape("star_glow", cz.poly([(80, 72), (149, 72), (149, 134), (80, 134)]), shades=(2,), only=("menu_sky",))

    # the white just inside the star's outline at his back (x 98) is his, not the box's cream
    cv.flood("menu_kirby", [(98, 101), (98, 105)], through=(0,), box=(95, 90, 101, 122), only=("menu_star", "menu_box"))
    cv.grow("menu_kirby", ("menu_star", "menu_box"), shades=(1,), passes=1, box=(95, 90, 101, 122))
    # the dark gray in the step of the star's left point's outline is the star's, not the box's rose
    cv.region[98][82] = "menu_star"
    touch_up(cv, MENU_TOUCHUP)
