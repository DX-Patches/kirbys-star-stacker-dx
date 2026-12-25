"""Capture the original game's still pictures (victory dance, endings, Challenge results, the
all-clear title) in PyBoy, for build.py to color. Cached in project-data/kss/snapshots."""

import hashlib
import io
import json
import random

PICTURES_VERSION = 3
BUTTONS = ("left", "right", "down", "a", "b")


class Game:
    def __init__(self, rom_path):
        from pyboy import PyBoy

        self.pb = PyBoy(str(rom_path), window="null", cgb=False, sound_emulated=False)
        self.pb.set_emulation_speed(0)
        self.m = self.pb.memory
        self.events = []
        self.pb.hook_register(2, 0x425A, lambda _: self.events.append(self.pb.register_file.E), None)

    def tick(self, n=1):
        for _ in range(n):
            self.pb.tick(1, False)

    def tap(self, button, wait=120):
        self.pb.button_press(button)
        self.tick(6)
        self.pb.button_release(button)
        self.tick(wait)

    def release(self):
        for b in BUTTONS + ("start",):
            self.pb.button_release(b)

    def save(self):
        buf = io.BytesIO()
        self.pb.save_state(buf)
        return buf.getvalue()

    def load(self, data):
        self.pb.load_state(io.BytesIO(data))

    def run_until_event(self, limit, play=None):
        n0 = len(self.events)
        for f in range(limit):
            if play:
                play(f)
            self.tick()
            if len(self.events) > n0:
                self.release()
                return self.events[-1]
        self.release()
        return None


def frame_state(m):
    """Visible BG tile IDs, every tile's data, and the OAM, for one frame."""
    lcdc = m[0xFF40]
    base = 0x9C00 if lcdc & 0x08 else 0x9800
    scx, scy = m[0xFF43] // 8, m[0xFF42] // 8
    ids = [[m[base + ((scy + y) & 31) * 32 + ((scx + x) & 31)] for x in range(20)] for y in range(18)]
    return {
        "lcdc": lcdc,
        "bgp": m[0xFF47],
        "obp0": m[0xFF48],
        "obp1": m[0xFF49],
        "ids": ids,
        "vram": bytes(m[0x8000:0x9800]).hex(),
        "oam": list(m[0xFE00:0xFEA0]),
    }


def frame_key(st):
    return hashlib.sha1(json.dumps([st["ids"], st["vram"], st["oam"]]).encode()).hexdigest()


def record(g, frames, sid, out=None):
    """Record a screen while it stays up: every distinct settled frame (tiles, map and sprites)."""
    out = [] if out is None else out
    seen = {frame_key(st) for st in out}

    for _ in range(frames):
        g.tick()
        if g.events and g.events[-1] != sid:
            break
        m = g.m
        if not m[0xFF40] & 0x80 or m[0xFF47] != 0xE4:
            continue

        st = frame_state(m)
        key = frame_key(st)
        if key not in seen:
            seen.add(key)
            out.append(st)
    return out


def record_moves(g, sid, moves, settle=40):
    """Record a menu screen through a list of button presses (cursor positions)."""
    out = record(g, settle, sid)
    for b in moves:
        g.pb.button_press(b)
        record(g, 6, sid, out)
        g.pb.button_release(b)
        record(g, settle, sid, out)
    return out


def enter(g, button, limit=900):
    """Press a button and wait for the next screen; returns its id."""
    n0 = len(g.events)
    g.tap(button, 0)
    for _ in range(limit):
        if len(g.events) > n0:
            g.tick(60)
            return g.events[-1]
        g.tick()
    raise RuntimeError(f"no new screen after {button}")


def capture_menus(rom_path, pics, alt=False):
    g = Game(rom_path)
    g.tick(300)
    if alt:
        g.m[0, 0xBC3E] = 0x6F  # all Round Clear difficulties cleared, Challenge and Time Attack INSANE! shown
    g.tick(160)
    enter(g, "start")
    if not alt:
        pics["02"] = record_moves(g, 0x02, ["down"] * 5 + ["up"] * 5, settle=60)

    sid = enter(g, "a")
    pics[f"{sid:02X}"] = record_moves(g, sid, ["down"] * 4 + ["up"] * 4 + ["right"] * 4)

    enter(g, "b")
    g.tick(60)
    g.tap("down", 30)
    g.tap("down", 30)
    sid = enter(g, "a")
    pics[f"{sid:02X}"] = record_moves(g, sid, ["down"] * 4 + ["up"] * 4)

    enter(g, "b")
    g.tick(60)
    g.tap("down", 30)
    enter(g, "a")  # Time Attack's opening message
    g.tick(120)
    sid = enter(g, "a")
    pics[f"{sid:02X}"] = record_moves(g, sid, ["down"] * 4 + ["up"] * 4)

    if not alt:
        enter(g, "b")
        g.tick(60)
        g.tap("down", 30)
        g.tap("down", 30)
        sid = enter(g, "a")
        pics[f"{sid:02X}"] = record_moves(g, sid, ["right"] * 2 + ["down"] * 2, settle=120)

    g.pb.stop(save=False)


def hold_one(g):
    def play(f):
        if f % 10 == 0:
            g.pb.button_press(RNG.choice(BUTTONS))
        elif f % 10 == 4:
            for b in BUTTONS:
                g.pb.button_release(b)
        if f > 400 and 1 < g.m[0xD2B2] < 0x80:
            g.m[0xD2B2] = 1

    return play


RNG = random.Random(7)


def capture_round_clear(rom_path, pics):
    g = Game(rom_path)
    g.tick(460)
    enter(g, "start")
    assert enter(g, "a") == 0x10
    enter(g, "a")
    g.tick(60)
    assert enter(g, "a") == 0x09

    for _ in range(40):
        ev = g.run_until_event(20000, hold_one(g))
        if ev == 0x0D:
            break
    assert ev == 0x0D, f"no victory dance (last screen {ev})"

    dance = g.save()
    pics["0D"] = record(g, 600, 0x0D)

    for diff in range(5):
        g.load(dance)
        g.m[0xD1F9] = diff
        ev = g.run_until_event(3000)
        pics[f"{ev:02X}"] = record(g, 900, ev)

    g.pb.stop(save=False)


CHALLENGE_RUNS = ((3, 60), (2, 320), (1, 1600), (0, 4100))


def capture_challenge(rom_path, pics):
    for diff, score in CHALLENGE_RUNS:
        g = Game(rom_path)
        g.tick(460)
        enter(g, "start")
        g.tap("down", 30)
        g.tap("down", 30)
        assert enter(g, "a") == 0x0E
        for _ in range(diff):
            g.tap("down", 30)
        enter(g, "a")
        g.tick(60)
        assert enter(g, "a") == 0x0F

        play = hold_one(g)

        def poke(f):
            play(f)
            if f > 200:
                g.m[0xD2B2] = score & 0xFF
                g.m[0xD2B3] = score >> 8

        n0 = len(g.events)
        f = 0
        while len(g.events) == n0 and f < 30000:
            poke(f)
            g.tick()
            f += 1
            if f > 2500 and f % 200 == 0:
                g.tap("a", 0)

        g.release()
        ev = g.events[-1]
        if not 0x12 <= ev <= 0x15:
            raise RuntimeError(f"Challenge {diff}: screen {ev:02X} after game over, not a result picture")

        pics[f"{ev:02X}"] = record(g, 900, ev)
        g.pb.stop(save=False)


def capture_all_clear(rom_path, pics):
    """With every unlock bit set at power-on, the attract loop shows the all-clear title ($22)."""
    g = Game(rom_path)
    g.tick(300)
    g.m[0, 0xBC3E] = 0x7F
    g.m[0xD21D] = 1  # the flag power-on derives from those bits

    for _ in range(12):
        ev = g.run_until_event(20000)
        if ev == 0x22:
            pics["22"] = record(g, 900, 0x22)
            break

    g.pb.stop(save=False)


def capture_boards(rom_path, snap_dir):
    """The tiles of Round Clear's and Time Attack's boards, as {screen: VRAM $8000-$97FF in hex}, and as "message" the
    two poses of King Dedede beside Round Clear's opening message (VRAM and OAM)."""
    cache = snap_dir / "boards.json"
    if cache.exists():
        return json.loads(cache.read_text())

    vram = lambda g: bytes(g.m[0x8000:0x9800]).hex()
    boards = {}
    for downs, diff in [(0, d) for d in range(4)] + [(3, 0)]:
        g = Game(rom_path)
        g.tick(460)
        enter(g, "start")
        for _ in range(downs):
            g.tap("down", 30)
        enter(g, "a")
        if downs:
            g.tick(120)
            enter(g, "a")
        for _ in range(diff):
            g.tap("down", 30)

        sid = enter(g, "a")

        if "message" not in boards:
            poses = {}
            for _ in range(120):
                g.tick()
                oam = list(g.m[0xFE00:0xFEA0])
                figure = tuple(oam[k + 2] for k in range(0, 160, 4) if oam[k] and 0x64 <= oam[k + 2] < 0xB0)
                if figure:
                    poses.setdefault(figure, {"vram": vram(g), "oam": oam})
            assert len(poses) == 2, f"{len(poses)} poses beside the opening message"
            boards["message"] = list(poses.values())

        g.tick(120)
        if not downs:
            enter(g, "a")
        g.tick(120)
        boards[f"{sid:02X}"] = vram(g)
        g.pb.stop(save=False)

    snap_dir.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(boards))
    return boards


def load_or_capture(rom_path, snap_dir):
    cache = snap_dir / "pictures.json"
    if cache.exists():
        data = json.loads(cache.read_text())
        if data.get("version") == PICTURES_VERSION:
            return data["pictures"]

    pics = {}
    capture_menus(rom_path, pics)
    capture_menus(rom_path, pics, alt=True)
    capture_round_clear(rom_path, pics)
    capture_challenge(rom_path, pics)
    capture_all_clear(rom_path, pics)

    snap_dir.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps({"version": PICTURES_VERSION, "pictures": pics}))
    return pics
