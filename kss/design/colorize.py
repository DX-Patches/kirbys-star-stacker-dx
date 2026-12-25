"""Region colorizer: each pixel takes its region's color for its original gray, so every edge
of the original stays an edge; cells that need it get a renumbered bank-1 copy of their tile."""

import random
from collections import Counter, defaultdict, deque
from itertools import combinations, permutations


def decode(data, off=0):
    return [[((data[off + 2 * y] >> (7 - x)) & 1) | (((data[off + 2 * y + 1] >> (7 - x)) & 1) << 1)
             for x in range(8)] for y in range(8)]


class Canvas:
    """One frame: 20x18 tile IDs, color numbers and displayed shades (0 white .. 3 black)."""

    def __init__(self, ids, tile_data, bgp=0xE4):
        self.ids = ids
        self.tile_data = tile_data                 # tile ID -> 16 bytes
        self.cn = [[0] * 160 for _ in range(144)]
        for cy in range(18):
            for cx in range(20):
                px = decode(tile_data[ids[cy][cx]])
                for y in range(8):
                    self.cn[cy * 8 + y][cx * 8:cx * 8 + 8] = px[y]
        self.shade = [[(bgp >> (2 * c)) & 3 for c in row] for row in self.cn]
        self.region = [[None] * 160 for _ in range(144)]

    def fill(self, name, box=(0, 0, 160, 144), shades=(0, 1, 2, 3), only=None):
        """Label pixels in box with one of the shades (and, if given, a current label in only)."""
        x0, y0, x1, y1 = box
        for y in range(max(0, y0), min(144, y1)):
            for x in range(max(0, x0), min(160, x1)):
                if self.shade[y][x] in shades and (only is None or self.region[y][x] in only):
                    self.region[y][x] = name

    def shape(self, name, mask, shades=(0, 1, 2, 3), only=None):
        """Label pixels of the shades where mask(x, y) holds."""
        for y in range(144):
            for x in range(160):
                if mask(x, y) and self.shade[y][x] in shades and (only is None or self.region[y][x] in only):
                    self.region[y][x] = name

    def flood(self, name, seeds, through=(0, 1, 2), box=(0, 0, 160, 144), only=None, mask=None):
        """Label the 4-connected area of the through shades reached from the seeds (inside the
        box and, if given, where mask(x, y) holds)."""
        x0, y0, x1, y1 = box
        seen = set()
        q = deque(s for s in seeds if self.shade[s[1]][s[0]] in through)
        while q:
            x, y = q.popleft()
            if (x, y) in seen:
                continue
            seen.add((x, y))
            self.region[y][x] = name
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                if (x0 <= nx < x1 and y0 <= ny < y1 and (nx, ny) not in seen
                        and self.shade[ny][nx] in through
                        and (only is None or self.region[ny][nx] in only)
                        and (mask is None or mask(nx, ny))):
                    q.append((nx, ny))
        return seen

    def grow(self, name, into, shades=(1, 2, 3), passes=1, box=(0, 0, 160, 144)):
        """Give pixels (of the shades, labeled one of into) that touch name to name."""
        x0, y0, x1, y1 = box
        for _ in range(passes):
            add = []
            for y in range(y0, y1):
                for x in range(x0, x1):
                    if self.region[y][x] in into and self.shade[y][x] in shades:
                        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                            nx, ny = x + dx, y + dy
                            if 0 <= nx < 160 and 0 <= ny < 144 and self.region[ny][nx] == name:
                                add.append((x, y))
                                break
            for x, y in add:
                self.region[y][x] = name

    def targets(self, ramps):
        out = []
        for y in range(144):
            row = []
            for x in range(160):
                r = self.region[y][x]
                if r is None:
                    raise ValueError(f"pixel {x},{y} has no region")
                row.append(ramps[r][self.shade[y][x]])
            out.append(row)
        return out


def ellipse(cx, cy, rx, ry):
    return lambda x, y: ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1


def poly(points):
    """Point-in-polygon mask (even-odd rule)."""
    def inside(x, y):
        x, y = x + 0.5, y + 0.5
        hit = False
        for (ax, ay), (bx, by) in zip(points, points[1:] + points[:1]):
            if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
                hit = not hit
        return hit

    return inside


def _rgb(c):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def _dist(a, b):
    """Redmean color distance, squared."""
    (r1, g1, b1), (r2, g2, b2) = _rgb(a), _rgb(b)
    rm = (r1 + r2) / 2
    return (2 + rm / 256) * (r1 - r2) ** 2 + 4 * (g1 - g2) ** 2 + (2 + (255 - rm) / 256) * (b1 - b2) ** 2


def colorize(canvases, ramps, npal=8, common=()):
    """Best of four tries (common colors kept in every palette or not; palettes clustered by
    error or chosen to fit the most cells exactly): fewest inexact cells, then least error."""
    runs = []
    for cover in (False, True):
        runs.append(_colorize(canvases, ramps, npal, common, cover))
        if common:
            runs.append(_colorize(canvases, ramps, npal, (), cover))
    return min(runs, key=lambda r: (len(r[3]), sum(float(line.rsplit(" ", 1)[1]) for line in r[3])))


def cover_palettes(sets, npal, common=()):
    """Pick npal palettes of 4 colors so the most cells (color sets) fit one exactly; cells that
    can't fit leave as few colors over as possible for an overlay."""
    count = Counter(sets)
    cand = set()
    for st in count:
        if len(st) <= 4:
            cand.add(st)
        elif len(st) <= 8:
            cand.update(frozenset(c) for c in combinations(sorted(st), 4))

    small = [st for st in count if len(st) <= 3]
    for a in small:
        for b in small:
            u = a | b
            if len(u) <= 4:
                cand.add(u)

    cand = [c for c in cand if all(x in c for x in common) or len(c | set(common)) <= 4]
    cand = [frozenset(c | set(common)) if len(c | set(common)) <= 4 else c for c in cand]
    cand = list(set(cand))

    def score(pals):
        exact = left = 0
        for st, n in count.items():
            if any(st <= p for p in pals):
                exact += n
            else:
                over = min((len(st - p) for p in pals), default=9)
                left += n * (over if over <= 3 else 6)
        return exact * 10 - left

    pals = []
    for _ in range(npal):
        best = max(cand, key=lambda c: (score(pals + [c]), -len(c), sorted(c)))
        pals.append(best)

    for _ in range(3):  # swap passes
        changed = False
        for i in range(len(pals)):
            rest = pals[:i] + pals[i + 1:]
            best = max(cand, key=lambda c: (score(rest + [c]), c == pals[i], -len(c), sorted(c)))
            if score(rest + [best]) > score(pals):
                pals[i] = best
                changed = True
        if not changed:
            break
    return [sorted(p) for p in pals]


def _colorize(canvases, ramps, npal, common, cover):
    """canvases: labeled frames of one screen. Returns (attrs[18][20], bank1 {tid: 8x8 indices},
    palettes[npal], report). Palettes are chosen so each cell's colors are matched exactly where
    four colors suffice, and as closely as possible where a cell needs more."""
    report = []
    need = defaultdict(dict)  # cell -> {(tid, cn, col): None}
    tile_versions = defaultdict(set)
    for cv in canvases:
        tgt = cv.targets(ramps)
        for cy in range(18):
            for cx in range(20):
                tid = cv.ids[cy][cx]
                tile_versions[tid].add(bytes(cv.tile_data[tid]))
                cn = tuple(tuple(cv.cn[cy * 8 + y][cx * 8:cx * 8 + 8]) for y in range(8))
                col = tuple(tuple(tgt[cy * 8 + y][cx * 8:cx * 8 + 8]) for y in range(8))
                need[(cy, cx)][(tid, cn, col)] = None

    cells = sorted(need)
    hist = {c: Counter(px for _, _, col in need[c] for row in col for px in row) for c in cells}
    dcache = {}

    def d(a, b):
        if (a, b) not in dcache:
            dcache[(a, b)] = dcache[(b, a)] = _dist(a, b)
        return dcache[(a, b)]

    def err(h, pal):
        return sum(n * min(d(c, q) for q in pal) for c, n in h.items())

    # Cluster cells into palettes (several starts, keep the best). A cell's cost counts how far
    # each pixel lands from its color, plus a penalty for each pair of its colors merged into one.
    def cost(h, pal):
        near = {c: min(pal, key=lambda q: d(c, q)) for c in h}
        e = sum(n * d(c, near[c]) for c, n in h.items())
        merged = len(h) - len(set(near.values()))
        return e + merged * 4e5

    def best_pal(members):
        total = Counter()
        for c in members:
            total.update(hist[c])
        chosen = [c for c in common]
        cand = list(total) + [c for c in common if c not in total]
        while len(chosen) < 4 and len(chosen) < len(cand):
            pick = min((c for c in cand if c not in chosen),
                       key=lambda c: sum(cost(hist[m], chosen + [c]) for m in members))
            chosen.append(pick)
        return chosen

    best_run = None
    if cover:
        best_run = (0, cover_palettes([frozenset(hist[c]) for c in cells], npal, common))
    for start in range(0 if cover else 6):
        rng = random.Random(start)
        pals = [best_pal([max(cells, key=lambda c: len(hist[c]))])] if start == 0 else \
            [best_pal([rng.choice(cells)])]
        while len(pals) < npal:
            costs = {c: min(cost(hist[c], p) for p in pals) for c in cells}
            worst = max(cells, key=lambda c: (costs[c], rng.random()))
            if costs[worst] == 0:
                break
            pals.append(best_pal([worst]))
        for _ in range(10):
            groups = defaultdict(list)
            for c in cells:
                groups[min(range(len(pals)), key=lambda i: (cost(hist[c], pals[i]), i))].append(c)
            new = [best_pal(groups[i]) if groups[i] else pals[i] for i in range(len(pals))]
            if new == pals:
                break
            pals = new
        total = sum(min(cost(hist[c], p) for p in pals) for c in cells)
        if best_run is None or total < best_run[0]:
            best_run = (total, pals)

    pals = best_run[1]

    # Spare slots take whatever colors help the most cells.
    every = Counter()
    for c in cells:
        every.update(hist[c])
    for p in pals:
        while len(p) < 4:
            options = [c for c in every if c not in p]
            if not options:
                break
            p.append(min(options, key=lambda q: sum(min(cost(hist[c], p + [q]), min(cost(hist[c], o) for o in pals))
                                                   for c in cells)))

    # Put each color in the slot its pixels' original color numbers favor, so most cells need no bank-1 tile.
    groups = defaultdict(list)
    for c in cells:
        groups[min(range(len(pals)), key=lambda i: (err(hist[c], pals[i]), i))].append(c)
    ordered = []
    for i, pal in enumerate(pals):
        votes = Counter()
        for c in groups[i]:
            for _, cn, col in need[c]:
                for y in range(8):
                    for x in range(8):
                        q = min(pal, key=lambda q: d(col[y][x], q))
                        votes[(q, cn[y][x])] += 1

        slots = list(pal) + [None] * (4 - len(pal))
        best = max(permutations(slots), key=lambda perm: sum(votes[(q, k)] for k, q in enumerate(perm) if q))
        ordered.append([q or "#ffffff" for q in best])

    pals = ordered + [["#ffffff"] * 4] * (npal - len(ordered))

    attrs = [[0] * 20 for _ in range(18)]
    bank1 = {}
    order = sorted(cells, key=lambda c: -sum(hist[c].values()) * len(hist[c]))
    for cell in order:
        variants = list(need[cell])
        still = all(len(tile_versions[t]) == 1 for t, _, _ in variants)
        best = None
        for i, pal in enumerate(pals):
            ramp_err = sum(d(col[y][x], pal[cn[y][x]]) for _, cn, col in variants for y in range(8) for x in range(8))
            cand = [(ramp_err, 0, i, None)]
            if still and ramp_err > 0:
                pats, e = {}, 0
                for t, cn, col in variants:
                    if t in bank1:
                        pat = bank1[t]
                    else:
                        pat = tuple(
                            tuple(min(range(4), key=lambda k: d(col[y][x], pal[k])) for x in range(8))
                            for y in range(8)
                        )
                    pats[t] = pat
                    e += sum(d(col[y][x], pal[pat[y][x]]) for y in range(8) for x in range(8))
                cand.append((e, 1, i, pats))
            for c in cand:
                if best is None or c[:2] < best[:2]:
                    best = c

        e, remap, i, pats = best
        if e > 0:
            report.append(f"cell {cell}: off by {e:.0f}")
        attrs[cell[0]][cell[1]] = i | (0x08 if remap else 0)
        if remap:
            for t, pat in pats.items():
                bank1.setdefault(t, pat)
    return attrs, {t: [list(r) for r in p] for t, p in bank1.items()}, pals, report


def paint(cv, image, pals, obj, layout, first=()):
    """A painted screen: image is 144 rows of 160 colors, obj the OBJ palettes (3 colors each) the layout's 8x16
    sprites [(x, y, palette)] use. Each cell takes the palette that leaves the fewest pixels no sprite over them holds,
    then the fewest for the sprites. A tile has one bank-1 copy, drawn for the cells in first before the others: a cell
    that needs it drawn another way shows the game's own tile. Returns (attrs, bank1, sprites, report of the pixels
    shown in another color)."""
    def holder(x, y):
        for n, (sx, sy, k) in enumerate(layout):
            if sx <= x < sx + 8 and sy <= y < sy + 16 and image[y][x] in obj[k]:
                return n
        return None

    attrs = [[0] * 20 for _ in range(18)]
    bank1, drawn, report = {}, {}, []
    for cy, cx in [*first, *((cy, cx) for cy in range(18) for cx in range(20) if (cy, cx) not in first)]:
        px = [(cx * 8 + x, cy * 8 + y) for y in range(8) for x in range(8)]
        tid = cv.ids[cy][cx]
        held = {p: n for p in px if (n := holder(*p)) is not None}

        def best(wrong):
            """The palette with the fewest wrong pixels no sprite holds, then the fewest wrong ones."""
            return min(range(len(pals)), key=lambda i: (
                sum(p not in held for p in wrong(i)), len(wrong(i)), i))

        i = best(lambda i: [(x, y) for x, y in px if image[y][x] not in pals[i]])
        cn = {(x, y): cv.cn[y][x] for x, y in px}
        pat = {(x, y): pals[i].index(image[y][x]) if image[y][x] in pals[i]
               else min(range(4), key=lambda k: _dist(image[y][x], pals[i][k])) for x, y in px}

        sprite_px = {(x, y) for x, y in held if image[y][x] not in pals[i]}
        same = all(pat[p] == cn[p] or p in sprite_px for p in px)
        rows = [[pat[x, y] for x in range(cx * 8, cx * 8 + 8)] for y in range(cy * 8, cy * 8 + 8)]

        if not same and bank1.get(tid, rows) != rows:
            same, pat = True, cn
            i = best(lambda i: [(x, y) for x, y in px if image[y][x] != pals[i][cn[x, y]]])
            sprite_px = {(x, y) for x, y in held if image[y][x] != pals[i][cn[x, y]]}

        for x, y in px:
            if (x, y) in sprite_px:
                drawn[x, y] = held[x, y]
            elif image[y][x] != pals[i][pat[x, y]]:
                report.append(f"pixel {x},{y}: {image[y][x]} shown as {pals[i][pat[x, y]]}")

        if not same:
            bank1[tid] = rows
        attrs[cy][cx] = i | (0 if same else 0x08)

    sprites = []
    for n, (sx, sy, k) in enumerate(layout):
        rows = [[0] * 8 for _ in range(16)]
        for (x, y), m in drawn.items():
            if m == n:
                rows[y - sy][x - sx] = obj[k].index(image[y][x]) + 1
        sprites.append((sy, sx, k, rows))
    return attrs, bank1, sprites, report


def sprite_palettes(rules, obp0):
    """rules: list of (tile IDs, ramp). Returns (table {tid: palette}, palettes)."""
    pals = []
    table = {}
    for tids, ramp in rules:
        p = [ramp[0]] + [ramp[(obp0 >> (2 * c)) & 3] for c in (1, 2, 3)]
        if p not in pals:
            pals.append(p)
        for t in tids:
            table[t] = pals.index(p)
    if len(pals) > 8:
        raise ValueError(f"{len(pals)} sprite palettes")
    return table, pals


def _enclosed(region, scenery, most=400):
    """Scenery pixels closed in by one character (an eye's inside, a gap in its outline): they
    count as that character's."""
    seen, out = set(), set()
    for y in range(144):
        for x in range(160):
            if (x, y) in seen or region[y][x] not in scenery:
                continue

            comp, todo, around, open_ = [], [(x, y)], set(), False
            seen.add((x, y))
            while todo:
                px, py = todo.pop()
                comp.append((px, py))
                for nx, ny in ((px + 1, py), (px - 1, py), (px, py + 1), (px, py - 1)):
                    if not (0 <= nx < 160 and 0 <= ny < 144):
                        open_ = True
                    elif region[ny][nx] == region[py][px]:
                        if (nx, ny) not in seen:
                            seen.add((nx, ny))
                            todo.append((nx, ny))
                    elif region[ny][nx] in scenery:
                        open_ = True
                    else:
                        around.add(region[ny][nx])

            if not open_ and len(around) == 1 and len(comp) <= most:
                out.update(comp)
    return out


def overlay(canvases, ramps, attrs, bank1, pals, free_pals, game_lines, line_cap=10, scenery=(), max_sprites=40):
    """Cells the BG palettes can't show exactly get an 8x16 overlay sprite (bank-1 tile) drawing just their wrong
    pixels. Returns (sprites [(y, x, palette, rows)], obj palettes [3 colors each], report); edits attrs and bank1
    where a cell's BG changes. Characters get overlays first, within the line's sprite count."""
    B = bank1  # bank-1 patterns as the current solve sees them (options_for reads them)

    need = defaultdict(dict)
    weight = defaultdict(lambda: [[1] * 8 for _ in range(8)])
    for cv in canvases:
        inside = _enclosed(cv.region, scenery)
        for cy in range(18):
            for cx in range(20):
                w = weight[(cy, cx)]
                for y in range(8):
                    for x in range(8):
                        if cv.region[cy * 8 + y][cx * 8 + x] not in scenery or (cx * 8 + x, cy * 8 + y) in inside:
                            w[y][x] = 4

    tile_versions = defaultdict(set)
    for cv in canvases:
        tgt = cv.targets(ramps)
        for cy in range(18):
            for cx in range(20):
                tid = cv.ids[cy][cx]
                tile_versions[tid].add(bytes(cv.tile_data[tid]))
                cn = tuple(tuple(cv.cn[cy * 8 + y][cx * 8:cx * 8 + 8]) for y in range(8))
                col = tuple(tuple(tgt[cy * 8 + y][cx * 8:cx * 8 + 8]) for y in range(8))
                need[(cy, cx)][(tid, cn, col)] = None

    def shown(i, pat, cn):
        src = pat if pat is not None else cn
        return [[pals[i][src[y][x]] for x in range(8)] for y in range(8)]

    def cover(variants, i, pats):
        """Pixel -> overlay color for palette i, or None if the variants disagree there."""
        want = {}
        for t, cn, col in variants:
            img = shown(i, pats.get(t), cn)
            for y in range(8):
                for x in range(8):
                    if img[y][x] != col[y][x]:
                        want.setdefault((x, y), set()).add(col[y][x])
        for t, cn, col in variants:  # every frame must want the overlay's color there
            for (x, y), cs in want.items():
                cs.add(col[y][x])
        if any(len(cs) > 1 for cs in want.values()):
            return None
        return {p: next(iter(cs)) for p, cs in want.items()}

    memo = {}

    def options_for(cell, most=3):
        key = (cell, most, tuple((t, tuple(map(tuple, B[t])) if t in B else None) for t, _, _ in need[cell]))
        if key not in memo:
            memo[key] = _options_for(cell, most)
        return memo[key]

    def _options_for(cell, most):
        variants = list(need[cell])
        still = all(len(tile_versions[t]) == 1 for t, _, _ in variants)
        opts = []
        for i in range(len(pals)):
            tries = [({}, 0)]
            if still:
                pats = {}
                for t, cn, col in variants:
                    pats[t] = B.get(t) or tuple(tuple(min(range(4), key=lambda k: _dist(col[y][x], pals[i][k]))
                                                          for x in range(8)) for y in range(8))
                tries.append((pats, 8))
            for pats, bank in tries:
                ov = cover(variants, i, pats)
                if ov is not None and len(set(ov.values())) <= most:
                    opts.append((len(set(ov.values())), len(ov), i | bank, pats, ov))
        return sorted(opts, key=lambda o: o[:3])

    off = []
    for cell, vs in need.items():
        a = attrs[cell[0]][cell[1]]
        cur = {t: bank1[t] for t, _, _ in vs if a & 8 and t in bank1}
        if cover(list(vs), a & 7, cur) != {}:
            off.append(cell)

    # Vertical pairs of off cells share one 8x16 sprite, so they need one palette between them.
    offset = set(off)
    units = []
    for cx in range(20):
        run = []
        for cy in range(19):
            if (cy, cx) in offset:
                run.append((cy, cx))
                continue
            while len(run) >= 2:
                units.append((run.pop(0), run.pop(0)))
            if run:
                units.append((run.pop(0),))
            run = []

    def unit_options(unit):
        if len(unit) == 1:
            return [(o[1], [(unit[0],) + o[2:]], set(o[4].values())) for o in options_for(unit[0])]
        out = []
        for a in options_for(unit[0]):
            for b in options_for(unit[1]):
                cs = set(a[4].values()) | set(b[4].values())
                if len(cs) > 3 or any(a[3][t] != b[3][t] for t in set(a[3]) & set(b[3])):
                    continue
                out.append((a[1] + b[1], [(unit[0],) + a[2:], (unit[1],) + b[2:]], cs))
        return out

    # Overlay palettes: the color sets that let the most units (pairs count twice) take one.
    first = {u: unit_options(u) for u in units}
    singles = {(c,): unit_options((c,)) for u in units if len(u) == 2 for c in u}
    cand = {frozenset(cs) for opts in list(first.values()) + list(singles.values()) for _, _, cs in opts}
    for a, b in combinations(list(cand), 2):
        if len(a | b) <= 3:
            cand.add(a | b)
    cand = sorted(cand, key=sorted)  # a fixed order, so equal choices come out the same every build

    def served(pals):
        n = 0
        for u, opts in first.items():
            if any(cs <= p for _, _, cs in opts for p in pals):
                n += 2 * len(u)
            elif len(u) == 2:
                n += sum(1 for c in u if any(cs <= p for _, _, cs in singles[(c,)] for p in pals))
        return n

    sets = []
    while len(sets) < free_pals and cand:
        best = max(cand, key=lambda c: (served(sets + [c]), -len(c), sorted(c)))
        if served(sets + [best]) == served(sets) and sets:
            break
        sets.append(best)
    for _ in range(2):
        for i in range(len(sets)):
            rest = sets[:i] + sets[i + 1:]
            best = max(cand, key=lambda c: (served(rest + [c]), c == sets[i], sorted(c)))
            if served(rest + [best]) > served(sets):
                sets[i] = best

    def solve(sets):
        """Choose each unit's overlay from these palettes, lay the sprites, rescue what's left.
        Returns everything to keep, and the weighted error the picture still has."""
        nonlocal B
        B = dict(bank1)
        A = [list(r) for r in attrs]
        sets = [set(st) for st in sets]
        given = [set(st) for st in sets]
        report = []
        chosen = {}
        nofit = []
        err_total = 0
        placed = []  # (unit, k)

        queue = sorted(units, key=lambda u: (len(first[u]), u))
        while queue:
            unit = queue.pop(0)
            best = None
            for npx, parts, cs in unit_options(unit):
                for k, st in enumerate(sets):
                    if cs <= st and (best is None or npx < best[0]):
                        best = (npx, k, parts)

            if best is None and len(unit) == 2:
                queue[:0] = [(unit[0],), (unit[1],)]
                continue

            if best is None:
                # A cell with too many colors for one overlay takes two, stacked.
                cell = unit[0]
                for n, npx, a, pats, ov in options_for(cell, 6):
                    cs = set(ov.values())
                    pair = next(((k1, k2) for k1 in range(len(sets)) for k2 in range(k1 + 1, len(sets))
                                 if cs <= sets[k1] | sets[k2]), None)
                    if pair:
                        best = (npx, pair, [(cell, a, pats, ov)])
                        break

            if best is None:
                report.append(f"cell {unit[0]}: no overlay fits")
                nofit.append(unit[0])
                continue

            _, k, parts = best
            for cell, a, pats, ov in parts:
                A[cell[0]][cell[1]] = a
                if a & 8:
                    for t, pat in pats.items():
                        B.setdefault(t, [list(r) for r in pat])
                chosen[cell] = ov

            if isinstance(k, tuple):
                ov = chosen[unit[0]]
                placed.append((unit, [(k[0], {unit[0]: {p: c for p, c in ov.items() if c in sets[k[0]]}}),
                                      (k[1], {unit[0]: {p: c for p, c in ov.items() if c not in sets[k[0]]}})]))
            else:
                placed.append((unit, [(k, {c: chosen[c] for c in unit})]))

        obj = [sorted(st) for st in sets]

        def prio(unit, parts):
            return sum(weight[c][y][x] for _, ovs in parts for c in unit for (x, y) in ovs[c])

        def pix(cell, k, ov):
            return {(x, cell[0] * 8 + y): obj[k].index(c) + 1 for (x, y), c in ov.items()}

        # A sprite is [y, x, k, {(dx, screen y): color index}]; L counts sprites on each line.
        S, L = [], []

        def room(y, old=None):
            if old is None and len(S) >= max_sprites:
                return False
            return all(L[ly] < line_cap for ly in range(max(0, y), min(144, y + 16))
                       if old is None or not old <= ly < old + 16)

        def worst(y):
            return max(L[ly] for ly in range(max(0, y), min(144, y + 16)))

        def cover_lines(y, d):
            for ly in range(max(0, y), min(144, y + 16)):
                L[ly] += d

        def new_sprite(y, x, k, px):
            S.append([y, x, k, dict(px)])
            cover_lines(y, 1)
            s = S[-1]

            def undo():
                S.remove(s)
                cover_lines(s[0], -1)
            return undo

        def merge(s, y, px):
            old = s[0]
            cover_lines(old, -1)
            s[0] = y
            cover_lines(y, 1)
            s[3].update(px)

            def undo():
                for p in px:
                    del s[3][p]
                cover_lines(s[0], -1)
                s[0] = old
                cover_lines(old, 1)
            return undo

        def merges(x, k, px):
            """(y, sprite) for each sprite in this column and palette that can slide to take px too."""
            out = []
            for s in S:
                if s[1] != x or s[2] != k or any(p in s[3] for p in px):
                    continue
                ys = [Y for _, Y in list(s[3]) + list(px)]
                for y in range(max(0, max(ys) - 15), min(143, min(ys)) + 1):
                    if room(y, s[0]):
                        out.append((y, s))
            return out

        def place(x, k, px, rows, flexible):
            """Put px (one palette's pixels in one column) on screen; returns an undo, or None.
            rows are the plain places (a cell's own row, or the row above for a single cell). The
            flexible pass first lets px share a sprite above or below it in the same column and
            palette, then slides a new sprite to any line that keeps px inside it."""
            if flexible:
                ms = merges(x, k, px)
                if ms:
                    y, s = min(ms, key=lambda m: (abs(m[0] - m[1][0]), m[0]))
                    return merge(s, y, px)

            tries = [y for y in rows if room(y)]
            if not tries and flexible:
                ys = [Y for _, Y in px]
                tries = [y for y in range(max(0, max(ys) - 15), min(143, min(ys)) + 1) if room(y)]
            if not tries:
                return None
            return new_sprite(min(tries, key=worst), x, k, px)

        def lay(flexible):
            nonlocal S, L
            S, L = [], list(game_lines)
            dropped = []
            queue = sorted(placed, key=lambda p: (-prio(*p), p[0]))
            while queue:
                unit, parts = queue.pop(0)
                if len(unit) == 2:
                    k, ovs = parts[0]
                    px = {**pix(unit[0], k, ovs[unit[0]]), **pix(unit[1], k, ovs[unit[1]])}
                    if place(unit[0][1] * 8, k, px, [unit[0][0] * 8], flexible) is None:
                        queue[:0] = [((c,), [(k, {c: ovs[c]})]) for c in unit]
                    continue

                cy, cx = unit[0]
                undos = []
                for k, ovs in parts:
                    u = place(cx * 8, k, pix(unit[0], k, ovs[unit[0]]),
                              [cy * 8] + ([(cy - 1) * 8] if cy > 0 else []), flexible)
                    if u is None:
                        break
                    undos.append(u)
                if len(undos) < len(parts):
                    for u in reversed(undos):
                        u()
                    dropped.append(unit[0])
            return S, L, dropped

        def lost(dropped):
            return sum(prio((c,), [(0, {c: chosen[c]})]) for c in dropped)

        sprites, lines, dropped = lay(False)
        if dropped:
            plain = (sprites, lines, dropped)
            flex = lay(True)
            sprites, lines, dropped = flex if lost(flex[2]) < lost(plain[2]) else plain
            S, L = sprites, lines

        # Cells left without an overlay: the palette that keeps the characters' colors best, plus
        # whatever part of the cell one more sprite (or room in a sprite above or below) can still fix.
        def bg_options(cell):
            variants = list(need[cell])
            still = all(len(tile_versions[t]) == 1 for t, _, _ in variants)
            for i in range(len(pals)):
                yield i, {}
                if still:
                    yield i | 8, {t: B.get(t) or tuple(tuple(min(range(4), key=lambda q: _dist(col[y][x], pals[i][q]))
                                                                  for x in range(8)) for y in range(8))
                                  for t, cn, col in variants}

        def shown_px(a, pats, t, cn):
            return [[pals[a & 7][(pats.get(t) or cn)[y][x]] for x in range(8)] for y in range(8)]

        for cell in sorted(dropped, key=lambda c: (-prio((c,), [(0, {c: chosen[c]})]), c)):
            cy, cx = cell
            variants = list(need[cell])
            w = weight[cell]

            best = None
            for a, pats in bg_options(cell):
                imgs = [shown_px(a, pats, t, cn) for t, cn, _ in variants]
                err = sum(w[y][x] * _dist(col[y][x], img[y][x])
                          for img, (t, cn, col) in zip(imgs, variants) for y in range(8) for x in range(8))
                fix = {}
                for y in range(8):
                    for x in range(8):
                        if any(img[y][x] != col[y][x] for img, (_, _, col) in zip(imgs, variants)):
                            cs = {col[y][x] for _, _, col in variants}
                            if len(cs) == 1:
                                fix[(x, cy * 8 + y)] = (
                                    next(iter(cs)),
                                    sum(w[y][x] * _dist(col[y][x], img[y][x])
                                        for img, (_, _, col) in zip(imgs, variants)),
                                )

                rescue = (0, None)
                if fix:
                    ks = list(range(len(sets)))
                    if len(sets) < free_pals:
                        gain_by = defaultdict(int)
                        for c, g in fix.values():
                            gain_by[c] += g
                        ks.append(frozenset(sorted(gain_by, key=lambda c: -gain_by[c])[:3]))
                    for k in ks:
                        st = sets[k] if isinstance(k, int) else k
                        pk = {p: g for p, (c, g) in fix.items() if c in st}
                        if not pk:
                            continue
                        if isinstance(k, int):
                            for s in S:
                                if s[1] != cx * 8 or s[2] != k:
                                    continue
                                ys = [Y for _, Y in s[3]]
                                for y in range(max(0, max(ys) - 15), min(143, min(ys)) + 1):
                                    if room(y, s[0]):
                                        g = sum(v for p, v in pk.items() if y <= p[1] <= y + 15)
                                        if g > rescue[0]:
                                            rescue = (g, ("merge", k, s, y))
                        for y in range(max(0, cy * 8 - 15), min(143, cy * 8 + 7) + 1):
                            if room(y):
                                g = sum(v for p, v in pk.items() if y <= p[1] <= y + 15)
                                if g > rescue[0]:
                                    rescue = (g, ("new", k, None, y))

                if best is None or err - rescue[0] < best[0]:
                    best = (err - rescue[0], a, pats, rescue[1], fix)

            left, a, pats, how, fix = best
            err_total += left
            A[cy][cx] = a
            if a & 8:
                for t, pat in pats.items():
                    B.setdefault(t, [list(r) for r in pat])

            fixed = set()
            if how:
                kind, k, s, y = how
                if not isinstance(k, int):
                    sets.append(set(k))
                    obj.append(sorted(k))
                    k = len(sets) - 1
                px = {p: obj[k].index(c) + 1 for p, (c, _) in fix.items() if c in sets[k] and y <= p[1] <= y + 15}
                fixed = set(px)
                if kind == "merge":
                    merge(s, y, px)
                else:
                    new_sprite(y, cx * 8, k, px)

            exact = all(w[y][x] < 4 or (x, cy * 8 + y) in fixed
                        or col[y][x] == shown_px(a, pats, t, cn)[y][x]
                        for t, cn, col in variants for y in range(8) for x in range(8))
            report.append(f"cell {cell}: no room for {'all of ' if fixed else ''}an overlay; "
                          f"characters {'exact' if exact else 'APPROXIMATED'}")

        # Cells no overlay fits keep their background's best try; count what they still get wrong.
        for cell in nofit:
            variants = list(need[cell])
            a = A[cell[0]][cell[1]]
            pats = {t: B[t] for t, _, _ in variants if a & 8 and t in B}
            err_total += sum(weight[cell][y][x] * _dist(col[y][x], pals[a & 7][(pats.get(t) or cn)[y][x]])
                             for t, cn, col in variants for y in range(8) for x in range(8))

        sprites = []
        for y, x, k, px in S:
            rows = [[0] * 8 for _ in range(16)]
            for (dx, Y), v in px.items():
                rows[Y - y][dx] = v
            sprites.append((y, x, k, rows))
        return {"err": err_total, "attrs": A, "bank1": B, "sprites": sprites, "obj": obj, "report": report,
                "given": given, "dropped": dropped or nofit, "nofit": list(nofit)}

    best = solve(sets)
    # Palettes left over: try each color set the units could use, while one lowers the error.
    while best["dropped"] and len(best["given"]) < free_pals:
        trial = None
        for c in cand:
            if set(c) in best["given"]:
                continue
            r = solve(best["given"] + [set(c)])
            if r["err"] < (trial or best)["err"]:
                trial = r
        if trial is None:
            break
        best = trial

    # Every palette in use and a cell no palette fits: swap one palette for another color set,
    # while that lowers the error (a set serving many small cells can cost a character's eye).
    for _ in range(3):
        if not best["nofit"]:
            break
        # only sets that hold the colors of a cell no overlay palette fits
        useful = [c for c in cand if set(c) not in best["given"]
                  and any(cs <= c for cell in best["nofit"] for _, _, cs in unit_options((cell,)))]
        trial = None
        for i in range(len(best["given"])):
            for c in useful:
                r = solve(best["given"][:i] + [set(c)] + best["given"][i + 1:])
                if r["err"] < (trial or best)["err"]:
                    trial = r
        if trial is None:
            break
        best = trial

    B = bank1
    for r, row in zip(attrs, best["attrs"]):
        r[:] = row
    bank1.update({t: v for t, v in best["bank1"].items() if t not in bank1})
    sprites, obj, report = best["sprites"], best["obj"], best["report"]
    return sprites, [[c for c in st] + [st[-1]] * (3 - len(st)) for st in obj], report
