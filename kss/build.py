#!/usr/bin/env python3
"""Build script for Kirby's Star Stacker DX.

Usage:
    python3 kss/build.py [path/to/original.gb]

Outputs to project-data/kss/build/, or the folder KSS_BUILD_DIR names:
    kss-dx.gbc, kss-dx.ips, kss-dx.bps, kss-dx.map
"""

from collections import deque
import hashlib
import json
import os
import pathlib
import subprocess
import sys
import zlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "dx"))
sys.path.insert(0, str(ROOT / "kss" / "design"))
sys.path.insert(0, str(ROOT / "kss" / "tools"))

from colorize import decode
import lockout as dxlockout
import pal as dxpal
import patchfmt
import rombuild
import sfc_palettes as design
import capture
import pictures
import vs_pictures

DEFAULT_ROM = ROOT / "project-data/roms/kss/Kirby's Star Stacker (USA, Europe) (SGB Enhanced).gb"
SNAP_DIR = ROOT / "project-data/kss/snapshots"
BUILD_DIR = pathlib.Path(os.environ.get("KSS_BUILD_DIR", ROOT / "project-data/kss/build")).resolve()
SRC_DIR = ROOT / "kss/src"
NUM_SCREENS = 41  # screen IDs $00-$28
TABLES_ADDR = 0x5F00
ART_FIRST_BANK = 0x15
VS_BANK = 0x1F
RIDER_UP = 4  # the rider's companions sit this many lines higher than his sprites, where no line gets an 11th sprite


class ArtPacker:
    """Places bank-1 tiles and attribute maps in data banks, for ApplyScreen's art lists."""

    def __init__(self):
        self.banks = {}  # bank -> bytearray
        self.cache = {}

    def put(self, blob):
        blob = bytes(blob)
        if blob in self.cache:
            return self.cache[blob]

        bank = ART_FIRST_BANK
        while len(self.banks.get(bank, b"")) + len(blob) > 0x4000:
            bank += 1

        data = self.banks.setdefault(bank, bytearray())
        where = (bank, 0x4000 + len(data))
        data += blob
        self.cache[blob] = where
        return where

    def tile_blocks(self, tiles):
        """tiles: [(vram address, 16 bytes)] -> blocks of consecutive tiles."""
        blocks, run = [], []
        for addr, data in sorted(tiles):
            if run and addr != run[-1][0] + 16:
                blocks.append(run)
                run = []
            run.append((addr, data))
        if run:
            blocks.append(run)

        out = []
        for run in blocks:
            bank, src = self.put(b"".join(d for _, d in run))
            out.append((bank, src, run[0][0], 16 * len(run)))
        return out

    def raw_blocks(self, items):
        """items: [(vram address, bytes)] copied as they are."""
        out = []
        for addr, data in items:
            bank, src = self.put(data)
            out.append((bank, src, addr, len(data)))
        return out

    def asm(self):
        lines = []
        for bank, data in sorted(self.banks.items()):
            lines.append(f'SECTION "art {bank:02X}", ROMX[$4000], BANK[${bank:02X}]')
            lines.append(rombuild.db(bytes(data)))
        return "\n".join(lines) + "\n"


# the wording and spacing of the other DX notices
LOCKOUT_LINES = [
    "KIRBY'S STAR STACKER",
    "DX",
    "",
    "",
    "THIS GAME ONLY PLAYS",
    "",
    "ON A GAME BOY COLOR.",
]


def capture_snapshots(rom_path):
    """Capture Title, Intro, and Gameplay VRAM+BGMap once from original ROM via PyBoy."""
    SNAP_DIR.mkdir(parents=True, exist_ok=True)
    cache = SNAP_DIR / "vram_snaps.json"
    if cache.exists():
        return json.loads(cache.read_text())

    from pyboy import PyBoy

    pb = PyBoy(str(rom_path), window="null", sound_emulated=False, cgb=False)
    pb.set_emulation_speed(0)

    def tick(n):
        for _ in range(n):
            pb.tick(1, False)

    def press(btn, hold=6, wait=45):
        pb.button_press(btn)
        tick(hold)
        pb.button_release(btn)
        tick(wait)

    def grab():
        vram = [pb.memory[0x8000 + i] for i in range(0x1800)]
        bgmap = [pb.memory[0x9800 + i] for i in range(0x400)]
        return {"vram": vram, "bgmap": bgmap}

    snaps = {}
    tick(180)
    snaps["intro"] = grab()
    tick(280)
    snaps["title"] = grab()
    press("start", 6, 60)
    press("a", 6, 60)
    press("a", 6, 120)
    press("a", 6, 200)
    tick(100)
    snaps["gameplay"] = grab()
    pb.stop(save=False)

    cache.write_text(json.dumps(snaps))
    return snaps


def decode_tile(vram, tile_id):
    """A BG tile of a VRAM snapshot ($8000..$97FF): its pixels and its address."""
    addr = 0x1000 + tile_id * 16 if tile_id < 128 else (tile_id - 128) * 16 + 0x0800
    return decode(vram, addr), 0x8000 + addr


def decode_sprite(vram, tile_id):
    """An 8x16 sprite's 16 rows of pixels."""
    return decode(vram, 16 * tile_id) + decode(vram, 16 * tile_id + 16)


def build_screen_pixels(snap):
    """Render full 160x144 pixel grid of color indices (0..3) from BGMap+VRAM."""
    vram = snap["vram"]
    bgmap = snap["bgmap"]
    grid = [[0] * 160 for _ in range(144)]
    for r in range(18):
        for c in range(20):
            px, _ = decode_tile(vram, bgmap[r * 32 + c])
            for y in range(8):
                grid[r * 8 + y][c * 8:c * 8 + 8] = px[y]
    return grid


def flood(grid, seeds, allowed, bounds):
    """The 4-connected pixels of the allowed values reached from the seeds within bounds (x0, y0, x1, y1)."""
    x0, y0, x1, y1 = bounds
    inside = lambda x, y: x0 <= x < x1 and y0 <= y < y1 and grid[y][x] in allowed
    seen = {seed for seed in seeds if inside(*seed)}
    q = deque(seen)
    while q:
        x, y = q.popleft()
        for n in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
            if n not in seen and inside(*n):
                seen.add(n)
                q.append(n)
    return seen


def make_title_assets(snap, stars, crowned=False):
    """Build the Title screen ($00), or the one once everything is cleared ($22, crowned: the same background, with
    neither the DX mark nor room for sprites under KIRBY'S). stars: the cells of BG0's stars and of BG6's second and
    third color; every other star is BG6's first. Bank-1 tiles for Kirby (outline, belly, cheeks, mouth, eyes, shoes),
    the arm sprites, the DX mark ($EC..$F1) on BG0 at r=3..4, c=16..18, and the STAR STACKER letters."""
    vram = snap["vram"]
    bgmap = snap["bgmap"]
    grid = build_screen_pixels(snap)

    # Kirby's pink body, up to his outline
    masked_grid = [row[:] for row in grid]
    for y in range(40, 48):
        for x in range(62, 74):
            if x - 62 + y - 40 <= 12:
                masked_grid[y][x] = 3
    kirby_seeds = [
        (80, 56), (88, 52), (96, 56), (80, 68), (92, 68),
        (76, 60), (104, 62), (96, 48), (88, 76), (84, 39),
    ]
    # the bounds reach x 119 for his hand by the big star
    kirby_inside = flood(masked_grid, kirby_seeds, {0}, (58, 36, 120, 88))
    assert (60, 38) not in kirby_inside and (110, 40) not in kirby_inside, "Title Kirby flood leaked!"

    # The grays (1/2) that the outlines of his shoes and mouth enclose, so no rose anti-alias speckles are left there
    left_shoe_px = flood(grid, [(58, 70), (62, 74)], {1, 2}, (50, 64, 66, 80))
    right_shoe_px = flood(grid, [(82, 72), (82, 82)], {1, 2}, (72, 64, 92, 88))
    shoe_px = left_shoe_px | right_shoe_px
    assert (50, 65) not in left_shoe_px and (72, 87) not in right_shoe_px, "Title shoe flood leaked!"

    # open mouth interior ((7,9): x=73..79, y=56..60)
    mouth_px = flood(grid, [(76, 58)], {1, 2}, (72, 55, 80, 61))

    # blush cheeks: left (6,8), right (7,11)
    def in_blush_cheek(gx, gy):
        return (66 <= gx <= 71 and 48 <= gy <= 51) or (88 <= gx <= 95 and 56 <= gy <= 60)

    # his eyes (x=73..95, y=43..54)
    def in_kirby_eye(gx, gy):
        return (73 <= gx <= 82 and 43 <= gy <= 52) or (83 <= gx <= 95 and 45 <= gy <= 54)

    kirby_body_all = set(kirby_inside)
    for (x, y) in list(kirby_inside):
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nx, ny = x + dx, y + dy
            if 58 <= nx < 120 and 36 <= ny < 88 and grid[ny][nx] in (1, 2):
                kirby_body_all.add((nx, ny))

    # the big star behind him shares cells (8,6) and (9,7) with his left shoe: overlay sprites draw its pixels there
    star_shoe_cells = {(8, 6), (9, 7)}
    star_px = []
    # the shines of his eyes, and their cells: a palette of their own, with white for the sky
    eye_shines = {(79, 43), (80, 42), (80, 43), (81, 43), (80, 44), (86, 47), (87, 46), (87, 47), (88, 47), (87, 48)}
    eye_cells = {(y // 8, x // 8) for x, y in eye_shines}
    under_arm = {(72, 40), (72, 41)}  # the only sky in those cells, always beneath his raised arm

    def in_left_star(gx, gy):
        return (48 <= gx <= 52 and 64 <= gy <= 67) or (56 <= gx <= 60 and 78 <= gy <= 79)

    # Top-of-head row 4 cells where "KIRBY'S" logo sits on rows 0..3 (y < 36)
    kirby_logo_overlap = {(4, 9), (4, 11), (4, 12)}

    # On his lower right the line's dark-gray half sits outside the black; it stays part of the line.
    def heavy_line(gx, gy):
        return gy >= 36 and not in_blush_cheek(gx, gy) and any(
            grid[gy + dy][gx + dx] == 3 for dx in (-1, 0, 1) for dy in (-1, 0, 1))

    # Body pixels the grays wall off from the flood (one, by the left cheek).
    walled_body = {(x, y) for y in range(36, 88) for x in range(58, 114)
                   if grid[y][x] == 0 and (x, y) not in kirby_inside and not in_kirby_eye(x, y)
                   and all(grid[y + dy][x + dx] for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))}

    bank1_tiles = {}  # vram_addr -> 16 bytes
    kirby_cells = set()
    shoe_cells = set()
    mouth_cells = set()

    for r in range(4, 11):
        for c in range(6, 15):
            # column 14 holds his left hand's edge by the big star: his body there is pink too, not the sky
            if c == 14 and r not in (6, 7, 8):
                continue
            if (r, c) in ((4, 6), (4, 7), (4, 8), (4, 13), (5, 6), (5, 7), (6, 6), (7, 6), (10, 6), (10, 7), (10, 13)):
                continue
            tid = bgmap[r * 32 + c]
            px, vram_addr = decode_tile(vram, tid)
            if tid == 0x00:
                # solid Kirby interior cells ((7,8), (6,12), (7,12), (8,12)): Bank-1 tile $00 becomes all color 1
                if any((c * 8 + x, r * 8 + y) in kirby_inside for y in range(8) for x in range(8)):
                    kirby_cells.add((r, c))
                    bank1_tiles[vram_addr] = rombuild.tile_bytes([[1] * 8 for _ in range(8)])
                continue

            new_px = [row[:] for row in px]
            has_body = False
            has_shoe = False
            for y in range(8):
                for x in range(8):
                    gx, gy = c * 8 + x, r * 8 + y
                    v = px[y][x]
                    if gy == 32 and c < 12 and crowned:
                        new_px[y][x] = 0  # KIRBY'S last row under the R and the B: no color for it in his palette
                    elif (r, c) in kirby_logo_overlap and gy < 36:
                        new_px[y][x] = v  # the logo's bottom rows stay as drawn
                    elif (r, c) == (4, 10) and gy == 32:
                        # row 0 of (4,10) is the deep-rose shadow under the B of KIRBY'S: color 2
                        new_px[y][x] = 2 if v != 0 else 0
                    elif (r, c) == (4, 10) and gy >= 38:
                        # rows 6..7 of (4,10) are inside his forehead: plain KIRBY_PINK, no dark-rose smudge
                        has_body = True
                        new_px[y][x] = 1
                    elif (r, c) in star_shoe_cells and in_left_star(gx, gy) and v == 1:
                        star_px.append((gx, gy))
                        new_px[y][x] = 0
                    elif (gx, gy) in under_arm:
                        new_px[y][x] = 1
                    elif (gx, gy) in shoe_px:
                        has_shoe = True
                        # the shoe's shine (1 in the original): an overlay sprite's white, pink where a line drops it
                        new_px[y][x] = 1 if v == 1 else 2
                    elif (gx, gy) in mouth_px:
                        has_body = True
                        new_px[y][x] = 2 if v == 1 else 3  # rose inside, its dark rim with the outline
                    elif in_kirby_eye(gx, gy):
                        has_body = True
                        if v == 0 and (gx, gy) not in kirby_inside:
                            new_px[y][x] = 0  # eye shine
                        elif (gx, gy) in kirby_inside:
                            new_px[y][x] = 1
                        elif v == 1:
                            new_px[y][x] = 2  # the eye's soft lower edge
                        else:
                            new_px[y][x] = 3
                    elif in_blush_cheek(gx, gy) and v == 1:
                        has_body = True
                        new_px[y][x] = 2  # rose blush cheek
                    elif (gx, gy) in kirby_body_all:
                        has_body = True
                        new_px[y][x] = 1 if v == 0 else 2  # body pink; the original's gray edge pixels stay, in rose
                    elif (gx, gy) in walled_body:
                        has_body = True
                        new_px[y][x] = 1
                    elif v == 3:
                        new_px[y][x] = 3  # shade 3 stays the black outline
                    elif v == 2 and (r, c) not in star_shoe_cells and heavy_line(gx, gy):
                        new_px[y][x] = 3
                    else:
                        # Outside the outline: the light soft edge stays, in rose
                        new_px[y][x] = 0 if v == 0 else 2
                    if (r, c) == (4, 12) and gy >= 36 and new_px[y][x] == 2:
                        # KIRBY'S palette: its pink is the nearest to his rose; the crowned one's gold isn't
                        new_px[y][x] = 0 if crowned else 1

            if any((c * 8 + x, r * 8 + y) in mouth_px for y in range(8) for x in range(8)):
                mouth_cells.add((r, c))
                near_mouth = {(mx + dx, my + dy) for mx, my in mouth_px for dx in range(-2, 3) for dy in range(-2, 3)}
                stray = [(c * 8 + x, r * 8 + y) for y in range(8) for x in range(8)
                         if new_px[y][x] == 2 and (c * 8 + x, r * 8 + y) not in near_mouth]
                assert not stray, f"title mouth cell {(r, c)}: rose away from the mouth at {stray}"

            if (r, c) in eye_cells:
                assert {(c * 8 + x, r * 8 + y) for y in range(8) for x in range(8) if new_px[y][x] == 0} \
                    - set(design.TITLE_HEAD_GAP) == {(x, y) for x, y in eye_shines if (y // 8, x // 8) == (r, c)}, \
                    f"title eye cell {(r, c)}"

            if (r, c) in star_shoe_cells:
                bank1_tiles[vram_addr] = rombuild.tile_bytes(new_px)
            elif (r, c) in kirby_logo_overlap:
                bank1_tiles[vram_addr] = rombuild.tile_bytes(new_px)
            elif has_shoe or has_body or any(v == 3 for row in px for v in row):
                if has_shoe:
                    shoe_cells.add((r, c))
                kirby_cells.add((r, c))
                bank1_tiles[vram_addr] = rombuild.tile_bytes(new_px)

    # Cells the star's tip shares with STAR's letters: Bank-1 copies on BG3, where the tip stays 1 (a star's color)
    # and the letters' bevel goes from 1 to 2 (the logo's).
    star_letter_b1_cells = {
        (11, 4): 1,  # rows 0..1 are the big outline star's line; the rest is 'T'/'A'
        (11, 5): 0,  # row 0 col 0 is star tip; rows 2..7 are 'A'
        (11, 6): 0,  # row 0 col 7 is star tip; rows 1..7 are 'A'/'R'
        (11, 7): 1,  # rows 0..1 are star point; rows 3..7 are 'R'
    }
    for (r, c), max_star_y in star_letter_b1_cells.items():
        tid = bgmap[r * 32 + c]
        px, vram_addr = decode_tile(vram, tid)
        new_px = [row[:] for row in px]
        for y in range(8):
            for x in range(8):
                if y > max_star_y and new_px[y][x] == 1:
                    new_px[y][x] = 2
        bank1_tiles[vram_addr] = rombuild.tile_bytes(new_px)

    # DX mark: 24x16 pixels, 3x2 tiles, in the unused slots $EC..$F1
    dx_grid = design.title_dx_mark_art()
    orange_stars, green_stars, blue_stars = stars
    dx_tile_ids = list(range(0xEC, 0xF2))
    stamps = []
    idx = 0
    for mr in range(0 if crowned else 2):
        for mc in range(3):
            # BG0's color 1 is the orange stars' (the coral), color 2 the gold
            sub = [[{1: 2, 2: 1}.get(v, v) for v in dx_grid[mr * 8 + y][mc * 8 : mc * 8 + 8]] for y in range(8)]
            tid = dx_tile_ids[idx]
            vram_addr = 0x8000 + tid * 16
            bank1_tiles[vram_addr] = rombuild.tile_bytes(sub)
            r, c = 3 + mr, 16 + mc
            stamps.append((0x9800 + r * 32 + c, tid))
            idx += 1

    # His raised right arm is drawn only once the big star comes: until then his head's outline has a gap there, and
    # the arm's own line has one where it meets his head. Both are closed in ink, in Bank-1 tiles.
    visible_map = [bgmap[r * 32 + c] for r in range(18) for c in range(20)]
    for gx, gy in design.TITLE_HEAD_GAP:
        r, c = gy // 8, gx // 8
        tid = bgmap[r * 32 + c]
        _, vram_addr = decode_tile(vram, tid)
        assert (r, c) in kirby_cells and vram_addr in bank1_tiles, f"title head gap: cell {(r, c)} isn't Kirby's"
        assert visible_map.count(tid) == 1, f"title head gap: tile ${tid:02X} is in more than one cell"
        px = decode(bank1_tiles[vram_addr])
        assert px[gy % 8][gx % 8] == 0, f"title head gap: {(gx, gy)} isn't the sky"
        px[gy % 8][gx % 8] = 3
        bank1_tiles[vram_addr] = rombuild.tile_bytes(px)

    for t0 in design.TITLE_ARM_TILES:
        rows = decode_sprite(vram, t0)
        for x, y in design.TITLE_ARM_SEAM.get(t0, ()):
            assert rows[y][x] == 1 and rows[y - 1][x + 1] in (1, 3) and 3 in rows[y + 1][x - 2:x], \
                f"title arm seam: ${t0:02X} {(x, y)} isn't the gap in its line"
            rows[y][x] = 3
        for half in (0, 1):
            addr = 0x8000 + (t0 + half) * 16
            assert addr not in bank1_tiles, f"title arm: Bank-1 ${addr:04X} is taken"
            bank1_tiles[addr] = rombuild.tile_bytes(rows[8 * half:8 * half + 8])

    # background star tiles only; $5F, $99, $C1 and $C7 belong to the E and R of STACKER
    BG_STAR_TILES = {
        0x00, 0x0F, 0x1F, 0x2F, 0x3F, 0x53, 0x54, 0x55,
        0x68, 0x6A, 0x7A, 0x7B, 0x82, 0x8B, 0x8C,
    }

    attrs = [[0] * 20 for _ in range(18)]
    star_copies = {}
    for r in range(18):
        for c in range(20):
            tid = bgmap[r * 32 + c]
            if r >= 15:
                attrs[r][c] = 5  # Copyright bar
            elif (r, c) in star_shoe_cells:
                attrs[r][c] = 7 | 0x08
            elif (r, c) in eye_cells:
                attrs[r][c] = 4 | 0x08
            elif (r, c) in kirby_logo_overlap:
                # Two of them are mostly Kirby's head: his palette, so his pink doesn't take the logo's.
                attrs[r][c] = (2 if c in (9, 11) else 1) | 0x08
            elif (r, c) in shoe_cells:
                attrs[r][c] = 7 | 0x08  # crimson shoes and pink body (BG7)
            elif (r, c) in mouth_cells:
                # The tongue's darker pink is BG2's shade (KIRBY_TONGUE), shared with his cheeks.
                attrs[r][c] = 2 | 0x08
            elif (r, c) in kirby_cells:
                attrs[r][c] = 2 | 0x08  # pink body (BG2)
            elif 3 <= r <= 4 and 16 <= c <= 18 and not crowned:
                attrs[r][c] = 0 | 0x08  # DX mark (BG0 + VBK1)
            elif (0 <= r <= 4 and 3 <= c <= 15) or (r, c) in ((1, 16), (2, 16)):
                attrs[r][c] = 1  # "KIRBY'S" logo
            elif r == 14 and 17 <= c <= 18:
                attrs[r][c] = 3  # "TM"
            elif (r, c) in ((10, 4), (10, 5), (10, 6)):
                attrs[r][c] = 3  # shared star-tip and letter tiles: orange star tip (1), the logo's orange (2/3)
            elif (r, c) in star_letter_b1_cells:
                # Bank-1 shared star-tip and 'A'/'R' tiles: orange star tip (1), the logo's orange (2/3)
                attrs[r][c] = 3 | 0x08
            elif (
                (r == 9 and c in (15, 16, 17))
                or ((r, c) in ((12, 18), (13, 18)))
                or (10 <= r <= 14 and 2 <= c <= 17 and tid not in BG_STAR_TILES)
            ):
                attrs[r][c] = 3  # "STAR STACKER" letters, including (9,17) $5F at the top right of the R
            elif (r, c) in orange_stars or tid == 0x00:
                attrs[r][c] = 0  # orange stars (and the empty sky)
            else:
                # Pink, green and blue stars share BG6:
                # green and blue ones are Bank-1 copies drawn in its colors 2 and 3.
                to = 2 if (r, c) in green_stars else 3 if (r, c) in blue_stars else None
                if to is None:
                    attrs[r][c] = 6
                else:
                    px, _ = decode_tile(vram, tid)
                    tile = rombuild.tile_bytes([[to if v == 1 else v for v in row] for row in px])
                    if tile not in star_copies:  # a free Bank-1 slot of its own, stamped into the map like the DX mark
                        free = next(t for t in range(0xC0, 0x100) if 0x9000 + (t - 256) * 16 not in bank1_tiles)
                        bank1_tiles[0x9000 + (free - 256) * 16] = tile
                        star_copies[tile] = free
                    stamps.append((0x9800 + r * 32 + c, star_copies[tile]))
                    attrs[r][c] = 6 | 0x08

    # 8x16 overlay sprites, after the game's, so a full line drops ours, the last ones first. The sole shares its
    # cells with STACKER, and the logo's last row with Kirby's head.
    shine = {p: 1 for p in ((55, 69), (55, 70), (56, 69), (56, 70), (82, 70), (83, 70), (82, 71), (83, 71))}
    shine_star = {**shine, **{p: 2 for p in star_px}}
    logo_row = {(x, 32): grid[32][x] for x in range(72, 96) if grid[32][x]}
    sole = {(x, y): 3 for y in (88, 89) for x in range(80, 88) if grid[y][x] == 3}
    layout = [(49, 64, 5, shine_star), (82, 56, 5, shine), (56, 72, 5, {p: 2 for p in star_px if p[0] >= 56})]
    if not crowned:
        layout += [(80, 74, 4, sole), (72, 17, 4, logo_row), (80, 17, 4, logo_row), (88, 17, 4, logo_row)]
    overlay = []
    for n, (sx, sy, pal, pts) in enumerate(layout):
        rows = [[pts.get((sx + x, sy + y), 0) for x in range(8)] for y in range(16)]
        bank1_tiles[0x8600 + 32 * n] = rombuild.tile_bytes(rows[:8])
        bank1_tiles[0x8610 + 32 * n] = rombuild.tile_bytes(rows[8:])
        overlay.append((sy + 16, sx + 8, 0x60 + 2 * n, 0x08 | pal))
    return attrs, sorted(bank1_tiles.items()), stamps, overlay


# The all-clear title's crown and Star Rod: (tile, x, y) of the sprites that are cut again, so that one is free for the
# rod's handle, in colors of its own, and no line has a sprite more.
CROWN = [(0x70, 85, 23), (0x66, 85, 39), (0x6E, 117, 31), (0x7E, 117, 47)]
CROWN_CUTS = [(0x72, 85, 29), (0x74, 85, 13), (0x76, 117, 35), (0x78, 117, 47)]  # the last is the handle
CROWN_EDGE = (0x7A, 117, 19)  # what's left, two pixels of the star's soft edge: a sprite of its own (DxTitleArm)


def make_crown_b1_tiles(vram):
    """(tiles, companion_table's records for the sprites in place)"""
    px = sprite_canvas(vram, CROWN)
    tiles = cut_sprites(px, CROWN_CUTS)
    assert sorted(px) == [(123, 34), (124, 34)]
    tiles += cut_sprites(px, [CROWN_EDGE])
    return tiles, {old: (new, x - ox, y - oy, 0xF0 | design.CROWN_HANDLE if new == CROWN_CUTS[-1][0] else 0xFF)
                   for (old, ox, oy), (new, x, y) in zip(CROWN, CROWN_CUTS)}


def make_intro_b1_tiles(rom_path):
    """Build Bank-1 split OAM sprite tiles for Intro Dream Land ($01): separates Kirby (shade 1, KIRBY_PINK) from
    the Warp Star (shade 2, STAR_BRIGHT) inside the 4 shared 8x16 pairs ($00/$01, $08/$09, $10/$11, $16/$17).
    """
    cache = SNAP_DIR / "intro_oam_vram.json"
    if cache.exists():
        data = json.loads(cache.read_text())
        v280, v426 = data["v280"], data["v426"]
    else:
        from pyboy import PyBoy
        pb = PyBoy(str(rom_path), window="null", sound_emulated=False, cgb=False)
        pb.set_emulation_speed(0)
        for _ in range(280):
            pb.tick(1, False)
        v280 = [pb.memory[0x8000 + i] for i in range(0x400)]
        for _ in range(146):
            pb.tick(1, False)
        v426 = [pb.memory[0x8000 + i] for i in range(0x400)]
        pb.stop(save=False)
        cache.write_text(json.dumps({"v280": v280, "v426": v426}))

    # Six 8x16 sprites sit as [L M R] over [L M R]; L and M of the top row hold both figures. kirby_edge is the last
    # Kirby column on each figure row. In flight the light pixels under his lower outline and feet are the star's, as
    # is its top point (rim included) beyond their shared outline; the shading inside his head's right edge is his.
    kirby_edge = {
        "fly": [12, 12, 10, 10, 11, 12, 12, 10, 9, 7, 6],
        "close": [12, 12, 13, 14, 14, 15, 15, 15, 14, 13, 12],
    }
    base, comp, companions = [], [], {}
    for n, (vram, phase, left, mid) in enumerate(((v280, "fly", 0x16, 0x08), (v426, "close", 0x00, 0x10))):
        edge = kirby_edge[phase]
        for col, t0 in ((0, left), (1, mid)):
            grid = decode_sprite(vram, t0)
            b_rows, c_rows = [], []
            for y in range(16):
                b_row, c_row = [], []
                for x in range(8):
                    v = grid[y][x]
                    kirby = y < len(edge) and col * 8 + x <= edge[y]
                    if v in (0, 3):
                        b_row.append(v)
                        c_row.append(0)
                    elif v == 1:  # white: pink Kirby or yellow star
                        b_row.append(1 if kirby else 2)
                        c_row.append(0)
                    else:  # light gray: Kirby's rose shading or the star's orange rim, from the companion
                        b_row.append(1 if kirby else 2)
                        c_row.append(1 if kirby else 2)
                b_rows.append(b_row)
                c_rows.append(c_row)
            base.append((0x8000 + t0 * 16, rombuild.tile_bytes(b_rows[:8])))
            base.append((0x8000 + (t0 + 1) * 16, rombuild.tile_bytes(b_rows[8:])))

            ct = 0x40 + 2 * (2 * n + col)
            comp.append((0x8000 + ct * 16, rombuild.tile_bytes(c_rows[:8])))
            comp.append((0x8000 + (ct + 1) * 16, rombuild.tile_bytes(c_rows[8:])))
            companions[t0] = (ct, 0, 0, 0xF0)
    return sorted(base + comp), companions


def make_rider_b1_tiles(vram):
    """Kirby riding the Warp Star on and off the boards (sprites $40-$4B, 24x32) is all in the star's palette. Two of
    his six 8x16 sprites, $44 and $48, hold both figures: a companion over each (DxRider) draws Kirby's own pixels."""
    # The first column of Kirby's, inside his outline, on each row of the unflipped figure.
    kirby = {2: 14, 3: 12, 4: 12, 5: 11, 6: 11, 7: 11, 8: 12, 9: 14, 10: 19}

    tiles = []
    for col, t0 in ((1, 0x44), (2, 0x48)):
        px = decode_sprite(vram, t0)
        rows = [[0] * 8 for _ in range(16)]
        for y, first in kirby.items():
            for x, v in enumerate(px[y]):
                if v != 3 and col * 8 + x >= first:
                    rows[y + RIDER_UP][x] = v

        addr = 0x8000 + (t0 >> 1) * 16
        tiles += [(addr, rombuild.tile_bytes(rows[:8])), (addr + 16, rombuild.tile_bytes(rows[8:]))]
    return tiles


def make_board_b1_tiles(screen_id, vram):
    """Bank-1 copies of the HUD tiles whose grays need another color than their palette has for them, and an overlay
    sprite for the pixels of the orb's corners that even the copies have no color for."""
    bg_px = lambda t: decode(vram, 0x1000 + 16 * t)
    tiles, sprite = [], None
    hud = design.build_hud_attr_table(screen_id)
    if hud[0x50] & 0x08:  # the line over Dedede's box: its first row
        rows = bg_px(0x50)
        assert rows[0] == [0] * 8 and rows[1] == [3] * 8
        tiles.append((0x9500, rombuild.tile_bytes([[1] * 8] + rows[1:])))

    if hud[0x04] & 0x08:
        orb = [a + b for a, b in zip(bg_px(4) + bg_px(5), bg_px(6) + bg_px(7))]
        disc = flood(orb, [(8, 8)], {2}, (0, 0, 16, 16))

        shades = design.ORB_CORNERS.get(screen_id, (0, 1))
        odd = design.ORB_ODD_SHADE.get(screen_id)
        spr = [[0] * 16 for _ in range(16)]
        for y in range(16):
            for x in range(16):
                v = orb[y][x]
                if v == 3 or (x, y) in disc:
                    continue
                if v in shades:
                    orb[y][x] = shades.index(v)
                else:
                    assert odd and v == odd[0], f"screen {screen_id:02X}: the orb's corners have shade {v}"
                    spr[y][x] = odd[2]
                    orb[y][x] = 1

        for n in range(4):
            if hud[0x04 + n] & 0x08:
                rows = [row[n // 2 * 8:n // 2 * 8 + 8] for row in orb[n % 2 * 8:n % 2 * 8 + 8]]
                tiles.append((0x9040 + 16 * n, rombuild.tile_bytes(rows)))

        cols = [c for c in (0, 8) if any(any(row[c:c + 8]) for row in spr)]
        if cols:
            assert len(cols) == 1
            sprite = (88 + 16, 128 + cols[0] + 8, 0x26, 0x08 | odd[1])
            for n in (0, 1):
                rows = [row[cols[0]:cols[0] + 8] for row in spr[8 * n:8 * n + 8]]
                tiles.append((0x8260 + 16 * n, rombuild.tile_bytes(rows)))
    return tiles, [sprite] if sprite else []


def make_portrait_b1_tiles(poses):
    """King Dedede beside Round Clear's opening message, in two poses: his sprites draw the white just inside his
    frame's line, which would take his cream. Bank-1 copies leave it out."""
    out = {}
    for pose in poses:
        vram = bytes.fromhex(pose["vram"])
        px = {}
        for k in range(156, -1, -4):
            oy, ox, t, _ = pose["oam"][k:k + 4]
            if oy and ox < 0x78 and t in design.PORTRAIT_TILES:
                for y, row in enumerate(decode_sprite(vram, t)):
                    for x, v in enumerate(row):
                        if v:
                            px[ox - 8 + x, oy - 16 + y] = (v, t, y, x)

        seen, todo = set(), [(9, 115), (9, 128), (42, 115), (42, 142)]  # just inside the frame's line
        while todo:
            x, y = todo.pop()
            if (x, y) in seen or not (9 <= x <= 42 and 115 <= y < 144) or px.get((x, y), (0,))[0] > 1:
                continue
            seen.add((x, y))
            todo += [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]

        for p in seen & set(px):
            _, t, y, x = px[p]
            data = out.setdefault(t, bytearray(vram[16 * t:16 * t + 32]))
            data[2 * y] &= ~(0x80 >> x)

    assert set(out) == set(design.DEDEDE_FRAME_TILES), f"his frame is in sprites {sorted(out)}"
    return [(0x8000 + 16 * t + 16 * n, bytes(d[16 * n:16 * n + 16])) for t, d in out.items() for n in (0, 1)]


def companion_table(front, in_place=None):
    """ColorOAM's page for sprites whose tiles need a fourth color. front: game tile -> (bank-1 tile, columns right,
    lines down, attribute mask) of the companion that goes in front of the list; in_place: the same for sprites that
    change themselves. The records lie in the page's odd bytes, those in place in its upper half."""
    page = [0] * 256
    for first, entries in ((0x01, front), (0x81, in_place or {})):
        for n, (tile, record) in enumerate(entries.items()):
            at = first + 8 * n
            assert tile % 2 == 0 and at + 6 < first + 0x7F
            page[tile] = at
            page[at:at + 8:2] = [v & 0xFF for v in record]
    return page


def sprite_canvas(vram, sprites):
    """The pixels of a figure of 8x16 sprites [(tile, x, y)]: {(x, y): shade}."""
    px = {}
    for tile, sx, sy in sprites:
        for y, row in enumerate(decode_sprite(vram, tile)):
            for x, v in enumerate(row):
                if v:
                    px[sx + x, sy + y] = v
    return px


def cut_sprites(px, cuts):
    """Take each cut's pixels [(bank-1 tile, x, y)] out of px, the first cut first: the tiles."""
    tiles = []
    for tile, sx, sy in cuts:
        rows = [[px.pop((sx + x, sy + y), 0) for x in range(8)] for y in range(16)]
        tiles += [(0x8000 + 16 * tile, rombuild.tile_bytes(rows[:8])),
                  (0x8010 + 16 * tile, rombuild.tile_bytes(rows[8:]))]
    return tiles


# King Dedede in his box, panicking: sprites (tile, x, y), and the light gray of his tongue {row: columns}. His face is
# narrow down there, so another cut of him leaves one of the five free for the tongue, and no line has a sprite more.
PANIC = [(0x58, 8, 0), (0x5C, 16, 0), (0x86, 0, 15), (0x5A, 8, 16), (0x5E, 16, 16)]
PANIC_TONGUE = {24: (15, 18), 25: (12, 18), 26: (11, 17), 27: (11, 15)}
PANIC_CUTS = [(0x2A, 8, 8), (0x2C, 16, 9), (0x2E, 5, 15), (0x30, 13, 24), (0x32, 11, 24)]
# Laughing, his tongue is two companions, one below the other, so that no line has both; beside the opening
# message, one.
LAUGH = [(0x54, 0, 0), (0x64, 8, 0)]
LAUGH_TONGUE = {10: (4, 8), 11: (2, 9), 12: (0, 6)}
LAUGH_CUTS = [(0x34, 1, -4), (0x28, 0, 12)]
TALK = [(0x86, 0, 0), (0x96, 8, 0)]
TALK_TONGUE = {9: (4, 11), 10: (5, 12), 11: (8, 11)}
TALK_CUTS = [(0x28, 4, 9)]


def make_tongue_b1_tiles(vram, pose, rows, cuts):
    """The light gray of a pose's tongue, for Kirby's rose: (its pixels, its tiles, companion_table's records)."""
    tongue = {(x, y): 2 for y, (first, end) in rows.items() for x in range(first, end)}
    canvas = sprite_canvas(vram, pose)
    assert all(canvas[p] == 2 for p in tongue)

    left = dict(tongue)
    tiles = cut_sprites(left, cuts)
    assert not left
    return tongue, tiles, {old: (new, x - ox, y - oy, 0xF0) for (old, ox, oy), (new, x, y) in zip(pose, cuts)}


def make_panic_b1_tiles(vram):
    """His panic in PANIC_CUTS: (tiles, companion_table's records for its sprites in place)."""
    tongue, tiles, _ = make_tongue_b1_tiles(vram, PANIC, PANIC_TONGUE, PANIC_CUTS[-1:])

    px = {p: v for p, v in sprite_canvas(vram, PANIC).items() if p not in tongue}
    tiles += cut_sprites(px, PANIC_CUTS[:-1])
    assert not px
    return tiles, {old: (new, x - ox, y - oy, 0xF0 if new == PANIC_CUTS[-1][0] else 0xFF)
                   for (old, ox, oy), (new, x, y) in zip(PANIC, PANIC_CUTS)}


def make_intro_attrs(snap):
    """Intro ($01): sky rows 0-3 BG0; land BG1 (green hills, blue sea). Cells whose dark pixels are
    trees or houses rather than the sea (or its dithered shore) use BG2, where that shade is dark green."""
    grid = build_screen_pixels(snap)
    sea = flood(grid, [(150, 60)], {2}, (0, 32, 160, 144))
    near_sea = {(x + dx, y + dy) for x, y in sea for dx in range(-3, 4) for dy in range(-3, 4)}

    attrs = [[1] * 20 for _ in range(18)]
    for r in range(18):
        for c in range(20):
            if r < 4:
                attrs[r][c] = 0
                continue
            dark = [(c * 8 + x, r * 8 + y) for y in range(8) for x in range(8) if grid[r * 8 + y][c * 8 + x] == 2]
            if dark and not any(p in near_sea for p in dark):
                attrs[r][c] = 2

    attrs[5][1] = 0  # the small cloud below the others
    attrs[6][9] = attrs[14][13] = 2  # two trees right by the water

    return attrs


def pad_32x18(grid20x18):
    """Expand 18x20 attribute grid to 18x32 (576 bytes) for linear RLE into $9800."""
    out = bytearray()
    for row in grid20x18:
        out.extend(row)
        out.extend([row[-1]] * 12)
    return bytes(out)


def pal_list_to_15bit(pals):
    return [[dxpal.rgb555(c) for c in p] for p in pals]


def main():
    rom_path = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_ROM
    orig_rom = rom_path.read_bytes()
    if len(orig_rom) != 262144:
        raise SystemExit(f"Expected 262144-byte KSS ROM, got {len(orig_rom)}")

    snaps = capture_snapshots(rom_path)
    captured = capture.load_or_capture(rom_path, SNAP_DIR)
    boards = capture.capture_boards(rom_path, SNAP_DIR)

    crown = captured["22"][0]
    crown_snap = {"vram": bytes.fromhex(crown["vram"]), "bgmap": [t for row in crown["ids"] for t in row + [0] * 12]}
    titles = {
        0x00: make_title_assets(snaps["title"], design.TITLE_STARS),
        0x22: make_title_assets(crown_snap, design.CROWN_STARS, crowned=True),
    }
    crown_b1_tiles, crown_comp = make_crown_b1_tiles(crown_snap["vram"])
    titles[0x22][1].extend(crown_b1_tiles)
    intro_b1_tiles, intro_comp = make_intro_b1_tiles(rom_path)
    # The title's swirl reuses the intro's tile IDs, so only the close-up figure gets companions.
    title_comp = {t: record for t, record in intro_comp.items() if t in design.TITLE_FIGURE_TILES}

    rider_b1_tiles = make_rider_b1_tiles(snaps["gameplay"]["vram"])
    portrait_b1_tiles = make_portrait_b1_tiles(boards["message"])
    panic_b1_tiles, panic = make_panic_b1_tiles(bytes.fromhex(boards["09"]))
    _, laugh_b1_tiles, laugh = make_tongue_b1_tiles(bytes.fromhex(boards["09"]), LAUGH, LAUGH_TONGUE, LAUGH_CUTS)
    _, talk_b1_tiles, talk = make_tongue_b1_tiles(
        bytes.fromhex(boards["message"][0]["vram"]), TALK, TALK_TONGUE, TALK_CUTS)

    art = ArtPacker()
    extra_tables = [
        ("CompTbl_Intro", companion_table(intro_comp)),
        ("CompTbl_Dedede", companion_table(laugh, panic)),
        ("CompTbl_Talk", companion_table(talk)),
    ]

    # Shared lookup tables (256 bytes each, page-aligned in Bank $10)
    field_tbl = design.build_field_attr_table()
    extra_tables.append(("FieldLut_Dialog", design.build_dialog_field_attr_table()))
    hud_tbls = {sid: design.build_hud_attr_table(sid) for sid in design.BOARD_THEMES}
    intro_spr_tbl = design.build_intro_spr_attr_table()
    title_spr_tbl = design.title_spr_attr_table()
    zero_bg_tbl = [0] * 256

    vs = vs_pictures.build(orig_rom)
    vs_page, vs_lists = vs_pictures.sprite_page(vs)
    extra_tables.append(("SprTbl_VsPictures", vs_page))

    screens = {}
    messages = {}  # a board while its opening message is up
    for sid in range(NUM_SCREENS):
        if sid in titles:  # the title, and the one once everything is cleared
            attrs, b1_tiles, stamps, overlay = titles[sid]
            screens[sid] = dict(
                dyn=0,
                bg_pal=design.CROWN_BG if sid else design.TITLE_BG,
                obj_pal=design.CROWN_OBJ if sid else design.TITLE_OBJ,
                spr_tbl="SprTbl_Title",
                bg_tbl="BgTbl_Zero",
                b1_tiles=b1_tiles,
                attrs=attrs,
                stamps=stamps,
                comp_tbl="CompTbl_Title",
                overlay=overlay,
            )
        elif sid == 0x01:  # Intro Dream Land
            screens[sid] = dict(
                dyn=0,
                bg_pal=design.INTRO_BG,
                obj_pal=design.INTRO_OBJ,
                spr_tbl="SprTbl_Intro",
                bg_tbl="BgTbl_Zero",
                b1_tiles=intro_b1_tiles,
                attrs=make_intro_attrs(snaps["intro"]),
                stamps=[],
                comp_tbl="CompTbl_Intro",
            )
        elif sid in design.BOARD_THEMES:  # the 7 gameplay modes/difficulties
            bg_name = f"BgTbl_Hud{sid:02X}"
            hud_tiles, hud_sprites = [], []
            if any(v & 0x08 for v in hud_tbls[sid]):
                hud_tiles, hud_sprites = make_board_b1_tiles(sid, bytes.fromhex(boards[f"{sid:02X}"]))
            screens[sid] = dict(
                dyn=1 if sid == 0x27 else 3,  # VS stays single speed for the link cable
                bg_pal=design.gameplay_bg_palettes(sid),
                obj_pal=design.BOARD_OBJ,
                spr_tbl=f"SprTbl_Board{sid:02X}",
                spr_split=0x78,
                bg_tbl=bg_name,
                b1_tiles=rider_b1_tiles + hud_tiles,
                overlay=hud_sprites,
                attrs=None,  # OnLcdOn paints directly from live $9800
                stamps=[],
            )

            if sid in design.ROUND_CLEAR_BOARDS:
                messages[sid] = dict(
                    screens[sid],
                    b1_tiles=screens[sid]["b1_tiles"] + portrait_b1_tiles + talk_b1_tiles,
                    comp_tbl="CompTbl_Talk",
                )
                screens[sid].update(
                    b1_tiles=screens[sid]["b1_tiles"] + laugh_b1_tiles + panic_b1_tiles,
                    comp_tbl="CompTbl_Dedede",
                )
            elif sid != 0x27:  # Kirby's portrait has a tile $9E too, which is a chain's spark in play
                extra_tables.append((f"SprTbl_Message{sid:02X}", design.build_board_spr_tables(sid, message=True)))
                messages[sid] = dict(screens[sid], spr_tbl=f"SprTbl_Message{sid:02X}")

            if sid in messages:
                messages[sid]["field_tbl"] = "FieldLut_Dialog"
        elif sid == 0x08:  # Rules: a demo board, so attributes ride with the tiles
            rules_field, rules_hud = design.build_rules_tables()
            extra_tables.append(("FieldLut_Rules", rules_field))
            extra_tables.append(("BgTbl_HudRules", rules_hud))
            extra_tables.append(("SprTbl_Rules", design.build_rules_spr_tables()))
            screens[sid] = dict(
                dyn=3,
                bg_pal=design.RULES_BG,
                obj_pal=design.GAMEPLAY_OBJ,
                spr_tbl="SprTbl_Rules",
                spr_split=0x78,
                bg_tbl="BgTbl_HudRules",
                field_tbl="FieldLut_Rules",
                b1_tiles=laugh_b1_tiles,
                attrs=None,
                stamps=[],
                comp_tbl="CompTbl_Dedede",
            )
        elif f"{sid:02X}" in pictures.SPECS | pictures.PAINTED:
            pic = pictures.build(f"{sid:02X}", captured[f"{sid:02X}"])
            for line in pic["report"]:
                print(f"  screen {sid:02X}: {line}")
            extra_tables.append((f"SprTbl_Pic{sid:02X}", pic["spr_tbl"]))
            screens[sid] = dict(
                dyn=0,
                bg_pal=pic["bg_pal"],
                obj_pal=pic["obj_pal"],
                spr_tbl=f"SprTbl_Pic{sid:02X}",
                bg_tbl="BgTbl_Zero",
                b1_tiles=pic["b1_tiles"],
                art_raw=pic["art_raw"],
                overlay=pic["overlay"],
                attrs=None,
                stamps=[],
            )
        elif sid in vs:  # the pictures after a match: src/vs.asm loads their tiles and attributes
            print(f"  screen {sid:02X}: {vs[sid]['report']}")
            screens[sid] = dict(
                dyn=0,
                bg_pal=vs[sid]["bg_pal"],
                obj_pal=vs[sid]["obj_pal"],
                spr_tbl="SprTbl_VsPictures",
                bg_tbl="BgTbl_Zero",
                overlay=vs[sid]["overlay"],
                overlay_at=f"SprTbl_VsPictures + {vs_lists[sid]}" if sid in vs_lists else None,
                attrs=None,
                stamps=[],
            )
        elif sid == 0x28:
            # VS menu: one rose ramp over the whole screen, in VS's colors, can't put a block anywhere.
            screens[sid] = dict(
                dyn=0,
                bg_pal=[design.BOARD_THEMES[0x27][0]] * 8,
                obj_pal=[design.MENU_BUBBLE] * 8,
                spr_tbl="BgTbl_Zero",
                bg_tbl="BgTbl_Zero",
                b1_tiles=[],
                attrs=[[0] * 20 for _ in range(18)],
                stamps=[],
            )

    # Pack 7-step fade palettes into Banks $11, $12, $13 (each screen = 7 * 128 = 896 bytes; 17 per bank)
    gen_dir = BUILD_DIR / "gen"
    gen_dir.mkdir(parents=True, exist_ok=True)

    pal_bank_assignments = {}  # sid -> (bank, label)
    pal_banks = {}  # bank -> list of (sid, bytes)
    cur_bank = 0x11
    cur_size = 0x200  # reserve $4000..$41FF for the unrolled WritePal128
    for sid, s in screens.items():
        pdata = dxpal.palette_set_bytes(pal_list_to_15bit(s["bg_pal"]), pal_list_to_15bit(s["obj_pal"]))
        assert len(pdata) == 7 * 128
        if cur_size + len(pdata) > 0x4000:
            cur_bank += 1
            cur_size = 0x200
        pal_banks.setdefault(cur_bank, []).append((sid, pdata))
        pal_bank_assignments[sid] = (cur_bank, f"PalSet_{sid:02X}")
        cur_size += len(pdata)

    lockout_bank = cur_bank + 1
    assert lockout_bank < 32, f"Overflowed 32 banks: lockout_bank={lockout_bank}"

    (gen_dir / "banks.inc").write_text(
        f"DEF NUM_SCREENS EQU {NUM_SCREENS}\n"
        f"DEF DX_LOCKOUT_BANK EQU ${lockout_bank:02X}\n"
        f"DEF RIDER_UP EQU {RIDER_UP}\n"
        f"DEF DX_VS_BANK EQU ${VS_BANK:02X}\n"
    )

    (gen_dir / "lockout_data.inc").write_text(dxlockout.data(LOCKOUT_LINES))

    lockout_asm = (
        f'INCLUDE "common.inc"\n'
        f'SECTION "lockout", ROMX[$4000], BANK[${lockout_bank:02X}]\n'
        f'INCLUDE "lockout.inc"\n'
        f'EXPORT Lockout\n'
    )
    (gen_dir / "lockout.asm").write_text(lockout_asm)

    # Palette bank asm files. The writer is fully unrolled because a slower one, begun late in VBlank, runs
    # into line 0, where mode 3 drops its last bytes.
    pal_asm_files = []
    for bk, entries in sorted(pal_banks.items()):
        lines = [
            'INCLUDE "common.inc"',
            f'SECTION "pal bank {bk:02X}", ROMX[$4000], BANK[${bk:02X}]',
            f"WritePal128_{bk:02X}:",
            "    ; Entry $4000: writes the 128 bytes at DE (in this bank); LCD off, or VBlank with 5 lines left",
            "    ld h, d",
            "    ld l, e",
            "    ld a, $80",
            "    ldh [rBCPS], a",
            "    ld c, LOW(rBCPD)",
            "    REPT 64",
            "        ld a, [hl+]",
            "        ldh [c], a",
            "    ENDR",
            "    ld a, $80",
            "    ldh [rOCPS], a",
            "    ld c, LOW(rOCPD)",
            "    REPT 64",
            "        ld a, [hl+]",
            "        ldh [c], a",
            "    ENDR",
            "    ret",
            "",
        ]
        for sid, pdata in entries:
            lines.append(f"PalSet_{sid:02X}::")
            lines.append(rombuild.db(pdata))
        pfile = gen_dir / f"pal_bank_{bk:02X}.asm"
        pfile.write_text("\n".join(lines))
        pal_asm_files.append(pfile)

    board = screens[0x27]
    second_player = dxpal.palette_set_bytes(pal_list_to_15bit(board["bg_pal"]),
                                            pal_list_to_15bit(vs_pictures.second_player(board["obj_pal"])))
    (gen_dir / "vs_data.inc").write_text(vs_pictures.asm(vs, second_player, rombuild.db))

    # Write screen_data.inc (included into Bank $10)
    sd = []
    sd.append("ScreenTable:")
    for sid in range(NUM_SCREENS):
        sd.append(f"    dw ScreenRec_{sid if sid in screens else 0:02X}")  # $03-$07 and $1D: no code sends them
    sd.append("DialogScreenTable:")
    for sid in range(NUM_SCREENS):
        sd.append(f"    dw {'MessageRec' if sid in messages else 'ScreenRec'}_{sid if sid in screens else 0:02X}")
    sd.append("")

    for sid in titles:
        sd.append(f"Stamps_{sid:02X}:")
        sd.append(f"    db {len(screens[sid]['stamps'])}")
        for maddr, tid in screens[sid]["stamps"]:
            sd.append(f"    dw ${maddr:04X}")
            sd.append(f"    db ${tid:02X}")
    sd.append("")
    # His right arm while the title comes in (DxTitleArm): OAM entries, OBJ1 from Bank 1.
    sd.append("TitleArmEarly:")
    sd.append(f"    db {len(design.TITLE_ARM_EARLY)}")
    for oy, ox, t in design.TITLE_ARM_EARLY:
        sd.append(f"    db ${oy:02X}, ${ox:02X}, ${t:02X}, ${title_spr_tbl[t]:02X}")

    tile, x, y = CROWN_EDGE
    sd.append(f"CrownEdge:\n    db 1, {y + 16}, {x + 8}, ${tile:02X}, ${title_spr_tbl[tile] | 0x08:02X}")

    # Screen records and the lists they point to (identical ones share a label)
    shared = {}

    def share(label, lines):
        text = "\n".join(lines)
        if text not in shared:
            shared[text] = label
            sd.extend([f"{label}:", text])
        return shared[text]

    records = [(sid, s, "Screen") for sid, s in screens.items()] + [(sid, s, "Message") for sid, s in messages.items()]
    for sid, s, rec in records:
        pbank, plabel = pal_bank_assignments[sid]
        st_lbl = f"Stamps_{sid:02X}" if s["stamps"] else "0"
        art_lbl = rle_lbl = ovl_lbl = "0"
        blocks = art.tile_blocks(s.get("b1_tiles") or []) + art.raw_blocks(s.get("art_raw") or [])
        assert all(n % 4 == 0 for _, _, _, n in blocks)

        if blocks:
            art_lbl = share(f"ArtList_{rec}{sid:02X}", [f"    db {len(blocks)}"] + [
                f"    db ${bank:02X}\n    dw ${src:04X}, ${dst:04X}, {n // 4}" for bank, src, dst, n in blocks])

        if s["attrs"] is not None:
            rle_lbl = share(f"AttrRle_{sid:02X}", [rombuild.db(rombuild.rle(pad_32x18(s["attrs"])))])

        if s.get("overlay_at"):
            ovl_lbl = s["overlay_at"]
        elif s.get("overlay"):
            ovl_lbl = share(f"Overlay_{rec}{sid:02X}", [f"    db {len(s['overlay'])}"] + [
                "    db " + ", ".join(f"${v:02X}" for v in entry) for entry in s["overlay"]])

        sd.append(f"{rec}Rec_{sid:02X}:")
        sd.append(f"    db {s['dyn']}")
        sd.append(f"    db ${pbank:02X}")
        sd.append(f"    dw {plabel}")
        sd.append(f"    db HIGH({s['spr_tbl']})")
        sd.append(f"    db HIGH({s['bg_tbl']})")
        sd.append(f"    db HIGH({s.get('field_tbl', 'FieldLut')})")
        sd.append(f"    db ${s.get('spr_split', 0xFF):02X}")
        sd.append(f"    dw {rle_lbl}")
        sd.append(f"    dw {st_lbl}")
        sd.append(f"    dw {art_lbl}")
        sd.append(f"    dw {ovl_lbl}")
        sd.append(f"    db {'HIGH(' + s['comp_tbl'] + ')' if s.get('comp_tbl') else 0}")

    # Page-aligned lookup tables in Bank $10 (identical ones share a label)
    sd.append(f'\nSECTION "dx tables", ROMX[${TABLES_ADDR:04X}], BANK[DX_ENGINE_BANK]')
    extra_tables.append(("CompTbl_Title", companion_table(title_comp, crown_comp)))
    emitted = {}
    for lbl, tbl in [
        ("FieldLut", field_tbl),
        ("BgTbl_Zero", zero_bg_tbl),
        *((f"BgTbl_Hud{sid:02X}", tbl) for sid, tbl in sorted(hud_tbls.items())),
        *((f"SprTbl_Board{sid:02X}", design.build_board_spr_tables(sid)) for sid in sorted(design.BOARD_THEMES)),
        ("SprTbl_Intro", intro_spr_tbl),
        ("SprTbl_Title", title_spr_tbl),
        *extra_tables,
    ]:
        key = bytes(tbl)
        if key in emitted:
            sd.append(f"DEF {lbl} EQU {emitted[key]}")
            continue
        emitted[key] = lbl
        sd.append(f"{lbl}::")
        sd.append(rombuild.db(key))
    if (len(emitted) + sum(len(k) // 256 - 1 for k in emitted)) * 256 + TABLES_ADDR > 0x8000:
        raise SystemExit("bank $10 tables overflow")

    (gen_dir / "screen_data.inc").write_text("\n".join(sd))

    art_asm = gen_dir / "art.asm"
    art_asm.write_text(art.asm())
    asm_inputs = [
        SRC_DIR / "hooks.asm",
        SRC_DIR / "engine.asm",
        SRC_DIR / "vs.asm",
        gen_dir / "lockout.asm",
        art_asm,
        *pal_asm_files,
    ]
    objs = []

    inc_flags = [
        "-I", str(SRC_DIR),
        "-I", str(gen_dir),
        "-I", str(ROOT / "tools" / "dx"),
    ]

    for src in asm_inputs:
        obj = gen_dir / (src.stem + ".o")
        cmd = ["rgbasm", *inc_flags, "-o", str(obj), str(src)]
        subprocess.run(cmd, check=True)
        objs.append(obj)

    # Expand original ROM to 512 KB (zero-padded banks 16..31) for rgblink overlay
    base_512 = gen_dir / "base512.gb"
    base_512.write_bytes(orig_rom + bytes(524288 - len(orig_rom)))

    out_rom_path = BUILD_DIR / "kss-dx.gbc"
    map_path = BUILD_DIR / "kss-dx.map"
    subprocess.run(
        ["rgblink", "-O", str(base_512), "-m", str(map_path), "-o", str(out_rom_path), *(str(o) for o in objs)],
        check=True,
    )

    built = bytearray(out_rom_path.read_bytes())
    rombuild.fix_checksums(built)
    built_bytes = bytes(built)
    out_rom_path.write_bytes(built_bytes)

    ips_bytes = patchfmt.ips(orig_rom, built_bytes)
    bps_bytes = patchfmt.bps(orig_rom, built_bytes)
    (BUILD_DIR / "kss-dx.ips").write_bytes(ips_bytes)
    (BUILD_DIR / "kss-dx.bps").write_bytes(bps_bytes)

    assert patchfmt.apply_ips(orig_rom, ips_bytes) == built_bytes, "IPS round-trip mismatch!"
    assert patchfmt.apply_bps(orig_rom, bps_bytes) == built_bytes, "BPS round-trip mismatch!"

    crc = zlib.crc32(built_bytes) & 0xFFFFFFFF
    sha1 = hashlib.sha1(built_bytes).hexdigest()
    print(f"Built {out_rom_path}: {len(built_bytes)} B, CRC32={crc:08X}, SHA1={sha1}")
    print(f"  IPS: {len(ips_bytes)} B (verified)  BPS: {len(bps_bytes)} B (verified)")
    print(f"  Palette banks: $11..${cur_bank:02X}, Lockout bank: ${lockout_bank:02X}")


if __name__ == "__main__":
    main()
