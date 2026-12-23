"""A stream that drops from a curved cliff straight into a pool: `land.waterfall`."""
import math
from typing import Dict, List, NamedTuple, Optional, Set, Tuple

from . import land, nature, physics
from .blockstate import AIR
from .build import Build
from .material import Material, resolve
from .noise import hash01, value_noise3

Cell = Tuple[int, int]
N4, N8 = land.N4, land.N8
ROOM = ("no room for a waterfall here: it needs about 26 x 26 blocks of land without buildings or water, more for a high one. "
        "Take a wider area, or a lower height")
DEEP = "no room for a waterfall here: the land in the file is not deep enough for its pool. Copy it from further down"
# Seen from the front, the lip at (0, 0), in radii of the pool: across towards the gentle side, and forward.
STREAM = ((.9, -.76), (.53, -.71), (.18, -.53), (0, 0))
WAYS = (((3.2, 2.8), (3.2, 2.1), (2.9, 1.4), (2.4, .76), (2.05, .12), (1.6, -.35), (1.05, -.6)),
        ((1.3, 2.5), (1.8, 1.9), (2.1, 1.2), (2.1, .5), (1.85, 0), (1.5, -.4), (1.05, -.6)))
_ease = land._ease


class _Place(NamedTuple):
    """Where it stands, and the frame it is drawn in."""
    x: int
    z: int
    facing: Tuple[int, int]
    side: int                   # +1 or -1: where the gentle slope is
    a: float                    # the pool: half its width
    columns: Tuple[int, ...]    # of falling water, across
    way: Tuple[Tuple[float, float], ...] = ()

    def cell(self, p: float, q: float) -> Cell:
        i, j = self.facing
        p = int(round(p)) * self.side
        q = int(round(q))
        return self.x + i * q + abs(j) * p, self.z + j * q + abs(i) * p

    def local(self, c: Cell) -> Tuple[int, int]:
        i, j = self.facing
        x, z = c[0] - self.x, c[1] - self.z
        return (x * abs(j) + z * abs(i)) * self.side, x * i + z * j

    @property
    def middle(self) -> float:
        return (self.columns[0] + self.columns[-1]) / 2


def _near(p: float, q: float, line) -> Tuple[float, float, float]:
    """(distance to the line, how far along it, its length)."""
    best, at, run = 1e9, 0.0, 0.0
    for (a, c), (e, g) in zip(line, line[1:]):
        dx, dz = e - a, g - c
        long = math.hypot(dx, dz) or 1e-9
        t = max(0.0, min(1.0, ((p - a) * dx + (q - c) * dz) / (long * long)))
        d = math.hypot(p - a - t * dx, q - c - t * dz)
        if d < best:
            best, at = d, run + t * long
        run += long
    return best, at, run


def _line(points, a: float, dp: float = 0.0):
    return land._polyline([(p * a + dp, q * a) for p, q in points])


def _find(ground: land.Ground, free: Set[Cell], facing, height: float, width: Optional[int], seed: int) -> _Place:
    """The place in the area where the pool, the cliff and the stream fit with the least earth moved."""
    open_ = free - land._widen(ground._floor, 1)
    depth = land._depth(open_) if open_ else {}
    if not depth:
        raise ValueError(ROOM)
    n = int(width or max(2, min(5, round(height / 3.5))))
    cols = tuple(range(-(n // 2), n - n // 2))
    i, j = facing
    along, across = (lambda c: c[0] * i + c[1] * j), (lambda c: c[0] * abs(j) + c[1] * abs(i))
    mid_q = sum(along(c) for c in free) / len(free)
    mid_p = sum(across(c) for c in free) / len(free)
    trunks = {(t.base[0], t.base[2]) for t in ground.trees}
    wanted = max(4.6, min(10.0, 3.2 + .38 * height))
    for a in (wanted, max(4.6, .85 * wanted), 4.6):
        rim = [(1.1 * a * math.cos(t * math.pi / 8), .8 * a + 1 + .85 * a * math.sin(t * math.pi / 8)) for t in range(16)]
        back = [(-n / 2 - 2, -5), (n / 2 + 2, -5), (.9 * a + 1, -.76 * a - 2), (.4 * a, -.76 * a - 2)]
        inner = [(.55 * a * u, .8 * a + 1 + .45 * a * v) for u in (-1, 0, 1) for v in (-1, 0, 1)]
        found = []
        for c in sorted(open_):
            if depth[c] < 5 or (c[0] + c[1]) % 2 or c[0] % 2:
                continue
            for side in (1, -1):
                place = _Place(c[0], c[1], facing, side, a, cols)
                at = [place.cell(*p) for p in rim + back]
                if any(depth.get(q, 0) < 1.5 for q in at):
                    continue
                front = [ground[q] for q in (place.cell(*p) for p in rim + inner) if q in ground]
                behind = [ground[q] for q in at[-4:]]
                way = next((w for w in WAYS if all(depth.get(place.cell(p * a, q * a), 0) >= 1.5 for p, q in w)), ())
                low = sorted(front)[len(front) // 3]
                score = -.1 * abs(across(c) - mid_p) - .1 * abs(along(c) - mid_q + .3 * a) + (6 if way else 0)
                score -= .5 * abs(sum(behind) / len(behind) - low - height) + .4 * (max(front) - min(front))
                score -= .8 * sum(-6 <= q <= 1.8 * a and abs(p) <= 1.1 * a for p, q in map(place.local, trunks))
                found.append((score + .8 * hash01(c[0], side, c[1], seed + 161), place._replace(way=way)))
        for _, place in sorted(found, key=lambda f: -f[0])[:40]:
            if all(place.cell(p, q) in open_ for p in range(cols[0] - 3, cols[-1] + 4) for q in range(-6, 5)):
                return place
    raise ValueError(ROOM)


def _beds(look, rock, seed: int):
    """Level beds of grey rock that bend a little, with a few broken places."""
    plain = land._layers(look, rock, seed)
    name = physics.name(look.rock)
    if rock is None and name == "sandstone":         # beds of terracotta look dyed in yellow sand
        return resolve(look.rock)
    if rock is not None or name not in ("stone", "deepslate"):
        return plain
    broken = "cobblestone" if name == "stone" else "cobbled_deepslate"
    mossy = "mossy_cobblestone" if name == "stone" and land._green(look) else broken

    def fn(x, y, z):
        if value_noise3(x, 1.6 * y, z, 3.2, seed + 163) > .77:
            return "minecraft:" + (broken if value_noise3(x, y, z, 2, seed + 164) > .45 else mossy)
        s = plain(x, y, z)
        return "minecraft:andesite" if s == "minecraft:granite" else s
    return fn


class _Fall:
    """The shape of the land around it, then the water, laid column by column."""

    def __init__(self, b: Build, ground: land.Ground, free: Set[Cell], place: _Place, height: float, seed: int, rock):
        self.b, self.ground, self.free, self.place, self.seed = b, ground, free, place, seed
        a = self.a = place.a
        self.height = height
        self.half = len(place.columns) / 2
        self.look = land._look(b, ground, free)
        self.face = _beds(self.look, rock, seed)
        self.soil = land._green(self.look)
        self.stream = _line(STREAM, a, place.middle)
        self.way = _line(place.way, a, place.middle) if place.way else []
        near = sorted(ground[c] for c in free if self.pool(c) < .25)
        self.base = near[len(near) // 3]
        self.level = self.base - 1                   # of the pool
        self.lip = self.base + int(round(height)) - 1       # of the stream
        self.sunk = min(2.4, self.base - 3 - ground._bottom)
        if self.sunk < .6:
            raise ValueError(DEEP)
        self.wet: Set[Cell] = set()
        self.high: Set[Cell] = set()                 # the stream above
        self.falling: Dict[Cell, bool] = {}
        self.inner = {(x, z) for x, z in free if all((x + i, z + j) in free for i, j in N4)}       # where a bank can be made

    def noise(self, c: Cell, k: int, size: float) -> float:
        """From -0.5 to 0.5."""
        return value_noise3(c[0], k, c[1], size, self.seed + 140 + k) - .5

    def pool(self, c: Cell) -> float:
        """Below 0 in the pool, above on its banks."""
        p, q = self.place.local(c)
        a = self.a
        edge = .34 * self.noise(c, 1, 5) + .16 * self.noise(c, 2, 2.5)
        return math.hypot((p - self.place.middle) / a, (q - .8 * a) / (.77 * a)) - 1 + edge

    # --- the land ---------------------------------------------------------------------------
    def shape(self) -> Tuple[Dict[Cell, float], Set[Cell]]:
        a, height, ground = self.a, self.height, self.ground
        k = a / 8.5
        limit = land._depth(self.free)
        new, bare = {}, set()
        for c in self.free:
            p, q = self.place.local(c)
            p -= self.place.middle
            g, u = ground[c], abs(p) / a
            if p < 0:                                # the cliff comes round the pool on one side
                rim, turn = .5 * a * u ** 1.35, .67 * u ** .35
            else:                                    # and goes back on the other
                rim, turn = .62 * a * math.exp(-((u - 1.8) / .8) ** 2) - .55 * a * max(0.0, u - 2.2), .5 * min(1.0, u)
            notch = math.exp(-(p / (self.half + 1.4)) ** 2)
            s = (rim - q) / math.hypot(1, turn) + 3.4 * k * self.noise(c, 5, 9) * (1 - notch) + 1.5 * self.noise(c, 6, 4) * (1 - notch) - 1.4 * notch
            far = math.hypot(p / a, (q - .8 * a) / (.77 * a))
            low = g + (self.base + .9 * self.noise(c, 4, 13) * min(1.0, far / 2) - g) * (1 - _ease((far - 1.35) / 1.5))
            crest = self.base + height + 1.5 * self.noise(c, 3, 14)
            fade = (1 - _ease((q - .7 * a) / (2 * a))) * (1 - _ease((-p - 2.3 * a) / (1.8 * a))) * (1 - _ease((p - 1.5 * a) / (2.2 * a)))
            top = g + (crest - g) * fade if crest > g else g
            brook = _near(p + self.place.middle, q, self.stream)[0]
            top = min(top, self.lip + 1 + max(0.0, brook - 2.2) ** 1.1)        # the valley of the stream
            top = max(top, low) if s < -1 else top
            rise, soft = top - low, _ease((p - .76 * a) / (1.4 * a))
            chip = value_noise3(c[0], 40, c[1], 2.6, self.seed + 13) * (1 - _ease((soft - .02) / .2))
            if s <= 0:                               # loose rock at the foot
                scree = max(0.0, 1 + s / 3.4) * (.3 + 2.4 * (self.noise(c, 7, 3.2) + .5)) * (1 - notch) if rise > 4 else 0
                want = low + (1 - soft) * scree
                if soft < .5 and s > -2.2 and chip > .5 and rise > 4:
                    bare.add(c)
            else:                                    # one ledge on the way, wide here and gone there
                ledge = max(0.0, (5.2 * (self.noise(c, 8, 8) + .5) - .6) * k * (1 - notch))
                part = .52 + .34 * self.noise(c, 9, 11)
                if s < ledge:
                    up = part - (.1 if chip > .6 else 0) * (1 - notch)
                elif s < ledge + 1.3 and chip > .55 and notch < .3:
                    up = part + (1 - part) * (.6 + .3 * self.noise(c, 41, 4))
                else:
                    up = 1.0
                want = low + rise * up
            if soft > 0:
                wide = (.98 + .36 * self.noise(c, 10, 9)) * max(6.0, rise) + 5
                want = want * (1 - soft) + soft * (low + rise * _ease((s + 5) / wide))
            core = 1 - _ease((min(far - 1, max(abs(p) / (self.half + 4), (abs(q + 3) - 3) / 3) - 1)) / .7)
            edge = (.45 + .8 * (self.noise(c, 14, 11) + .5)) * abs(want - g) + 1.5
            bend = min(1.0, limit[c] / 4) * (2 + 7 * self.noise(c, 12, 8) + 2.4 * self.noise(c, 13, 3))
            new[c] = g + (want - g) * max(core, _ease((limit[c] - .4 - max(-1.0, bend)) / edge))
        self._way_up(new, bare, limit)
        for c in self.free:
            v = self.pool(c)
            if v < 0 and new[c] < self.base + .5 * height:
                new[c] = self.level - 1 - self.sunk * _ease(-v / .5)
            elif v < .4 and new[c] < self.base + min(3.0, .3 * height):
                new[c] = max(self.level + 1, new[c] - (new[c] - self.base) * (1 - v / .4))
        return new, bare

    def _way_up(self, new, bare, limit) -> None:
        """The gentle side: never steeper than you can walk."""
        if not self.way:
            return
        start = self.place.cell(*self.way[0])
        y0, y1, room = new.get(start, self.base), self.lip + 1, 3 + .47 * self.a
        for c in self.free:
            d, run, full = _near(*self.place.local(c), self.way)
            if d < room:
                y = y0 + (y1 - y0) * (.5 * run / full + .5 * _ease(run / full))
                new[c] += (y - new[c]) * _ease((room - d) / (room - 1.9))
                if d < 3:
                    bare.discard(c)

    # --- the water --------------------------------------------------------------------------
    def column(self, c: Cell, h: int, top: Optional[str] = None) -> None:
        """Bring a column to this height, rock below its surface."""
        if c not in self.free:
            return
        (x, z), o, blocks = c, self.ground[c], self.b.blocks
        for y in range(h + 1, max(o, h) + 4):
            if blocks.get((x, y, z), AIR) != AIR:
                blocks[(x, y, z)] = AIR
        for y in range(min(o, h) - 3, h + 1):
            blocks[(x, y, z)] = self.face(x, y, z)
        if top:
            blocks[(x, h, z)] = top
        self.ground[c] = h

    def fell(self) -> Set[Cell]:
        """The trees that stand where the water goes, or lean over it."""
        def taken(c):
            p, q = self.place.local(c)
            return self.pool(c) < .4 or abs(p) <= self.half + 4 and -8 <= q <= 3 or _near(p, q, self.stream)[0] < 4
        gone = set()
        for t in list(self.ground.trees):
            if taken((t.base[0], t.base[2])) or any(abs(p) <= self.half + 1.5 and -5 <= q <= 4 for p, q in (self.place.local((x, z)) for x, _, z in t.cells)):
                for x, y, z in t.cells:
                    self.b.blocks[(x, y, z)] = AIR
                    gone.add((x, z))
                self.ground.trees.remove(t)
                self.ground._wood.difference_update(t.cells)
        return gone

    def pour(self) -> None:
        place, blocks, ground, level, lip = self.place, self.b.blocks, self.ground, self.level, self.lip
        reach = 1.5 * self.a
        self.wet = {c for c in self.inner if self.pool(c) < 0 and ground[c] <= level and abs(place.local(c)[0]) < reach and -2 < place.local(c)[1] < 2 * reach}
        bed = Material(land.LAVA_BED, scale=3, seed=self.seed) if ground.fluid == "minecraft:lava" else resolve(self.look.top) if not self.soil else None
        for x, z in self.wet:
            y = ground[(x, z)] = min(ground[(x, z)], level - 1)
            for yy in range(y + 1, level + 1):
                blocks[(x, yy, z)] = ground.fluid
            v = self.noise((x, z), 20, 4), self.noise((x, z), 21, 3), self.noise((x, z), 22, 3)
            blocks[(x, y, z)] = bed(x, y, z) if bed else "minecraft:" + ("sand" if v[0] > .05 else "gravel" if v[1] > 0 else "clay" if v[2] > .12 else "dirt")
        cols = place.columns
        front = {p: 1 if len(cols) > 2 and p not in (cols[0], cols[-1]) else 0 for p in cols}       # the middle comes a block forward
        for p in cols:
            for q in range(-5, front[p]):
                self.column(place.cell(p, q), lip - 1)
                if q >= -3:
                    self.high.add(place.cell(p, q))
            for q in range(front[p], 4):             # it lands in the pool
                c = x, z = place.cell(p, q)
                if c not in self.wet:
                    self.column(c, level - 2, "minecraft:gravel" if self.soil else None)
                    self.wet.add(c)
                for y in range(ground[c] + 1, level + 1):
                    blocks[(x, y, z)] = ground.fluid
            x, z = place.cell(p, front[p])
            blocks[(x, lip, z)] = ground.fluid + "[level=1]"
            for y in range(level + 1, lip):
                blocks[(x, y, z)] = ground.fluid + "[level=8]"
            self.falling[(x, z)] = True
        self._shoulders()
        self._stream(front)
        for c in sorted(self.wet):                   # the banks of the pool
            for i, j in N4:
                n = (c[0] + i, c[1] + j)
                if n not in self.wet and ground.get(n, level) < level:
                    self.column(n, level, self.look.top)

        self._seal()

    def _seal(self) -> None:
        """Rock where a cave opens under the water or beside it."""
        blocks, ground, wet = self.b.blocks, self.ground, {**{c: self.level for c in self.wet}, **{c: self.lip for c in self.high}}
        for (x, z), level in wet.items():
            y = ground[(x, z)]
            holes = [(x, y - 1, z), (x, y - 2, z)]
            holes += [(x + i, yy, z + j) for i, j in N4 for yy in range(y, level + 1) if (x + i, z + j) not in wet and (x + i, z + j) not in self.falling]
            for p in holes:
                if (p[0], p[2]) in self.free and p[1] <= ground[(p[0], p[2])] and blocks.get(p, AIR) == AIR:
                    blocks[p] = self.face(*p)

    def _shoulders(self) -> None:
        """Rock on both sides of the fall."""
        cols, lip = self.place.columns, self.lip
        for edge, out in ((cols[0], -1), (cols[-1], 1)):
            for k in (1, 2):
                for q in range(-3, 3):
                    c = self.place.cell(edge + out * k, q)
                    if c not in self.free:
                        continue
                    h = (lip + 2, lip + 1, lip + 1, lip + 1, lip - max(1, round(.2 * self.height)), self.level + max(1, round(.3 * self.height)))[q + 3]
                    h += int(4.4 * self.noise(c, 30, 2.5)) - (round(.2 * self.height) if k == 2 and q >= 0 else 0)
                    self.wet.discard(c)
                    self.column(c, max(h, lip + 1) if q < (1 if k == 1 else 0) else max(h, self.level + 1))

    def _stream(self, front) -> None:
        """The brook above, level from where it springs to the lip, between its banks."""
        place, ground, lip, blocks = self.place, self.ground, self.lip, self.b.blocks
        for c in self.inner:
            p, q = place.local(c)
            if -.76 * self.a - 1 <= q < -1 and _near(p, q, self.stream)[0] < 1.55 + .5 * self.noise(c, 31, 3):
                self.high.add(c)
        for c in sorted(self.high):
            v = hash01(c[0], 3, c[1], self.seed + 165)
            self.column(c, lip - 1, "minecraft:gravel" if self.soil and v < .4 else "minecraft:sand" if self.soil and v < .6 else None)
        for c in sorted(self.high):
            for i, j in N4:
                n = (c[0] + i, c[1] + j)
                if n not in self.high and n not in self.falling and ground.get(n, lip) < lip:
                    self.column(n, lip, self.look.top if place.local(n)[1] < -2 else None)
        p, q = self.stream[0]
        for dp, dq, r in ((1, -.5, 1.7), (-2, -1.6, 1.2), (3, 1, 1.1)):          # it comes out between rocks
            sx, sz = place.cell(p + dp, q + dq)
            for x in range(sx - 2, sx + 3):
                for z in range(sz - 2, sz + 3):
                    d = math.hypot(x - sx, z - sz) + .8 * (hash01(x, 11, z, self.seed + 166) - .5)
                    if d <= r and (x, z) in self.free and (x, z) not in self.falling and place.local((x, z))[1] < -3:
                        self.high.discard((x, z))
                        self.column((x, z), max(ground[(x, z)] if (x, z) not in self.high else lip, lip + 1 + (d < .45 * r)))
        for c in self.high:
            blocks[(c[0], lip, c[1])] = ground.fluid

    # --- what grows -------------------------------------------------------------------------
    def dress(self, path: bool) -> None:
        place, ground, blocks, level, seed = self.place, self.ground, self.b.blocks, self.level, self.seed
        water = self.wet | self.high
        laid = set()
        if path and self.way:
            mine = {c: ground[c] for c in self.free if c not in water}
            rock = self.look.rock
            mix = nature.PATH if self.soil else nature.NETHER_PATH if ground.fluid == "minecraft:lava" else (rock, rock, self.look.top if "sandstone" in rock else "gravel")
            nature.trail(self.b, [place.cell(*w) for w in self.way[::4] + self.way[-1:]], mine, width=3, mix=mix, seed=seed + 1)
            laid = {c for c in mine if _near(*place.local(c), self.way)[0] < 3.5}
        stones = [(place.columns[0] - 2, 3, min(1.5, .19 * self.a)), (place.columns[-1] + 2, 4, min(1.2, .16 * self.a))]
        if self.a > 7:
            stones.append((place.middle - .62 * self.a, .85 * self.a, 1.1))
        for p, q, r in stones:
            sx, sz = place.cell(p, q)                # stones where the water lands
            for x in range(sx - 2, sx + 3):
                for z in range(sz - 2, sz + 3):
                    d = math.hypot(x - sx, z - sz) + .7 * (hash01(x, 9, z, seed) - .5)
                    if d <= r and (x, z) in self.free and place.local((x, z))[0] not in place.columns:
                        h = level + (d < .75 * r) + (d < .3 * r and r > 1.1)       # the outer ones are awash
                        if ground[(x, z)] < h:
                            self.column((x, z), h)
                            self.wet.discard((x, z))
        shore = {(x + i, z + j) for x, z in self.wet for i in (-1, 0, 1) for j in (-1, 0, 1)} & self.free - self.wet - self.high
        for x, z in sorted(shore):                   # a low bank here and there, for the reeds
            c = (x, z)
            if ground[c] == level + 1 and c not in laid and self.noise(c, 50, 4) > .1 and all(
                    n in self.wet or ground.get(n, -99) >= level for n in ((x + i, z + j) for i, j in N4)):
                self.column(c, level, "minecraft:sand" if self.soil and hash01(x, 5, z, seed) < .5 else self.look.top)
        still = [c for c in sorted(self.wet) if self.soil and not (abs(place.local(c)[0] - place.middle) < self.half + 2 and place.local(c)[1] < 6)]
        nature._pond_life(self.b, still, [c for c in sorted(shore - laid) if ground[c] <= level + 1 and place.local(c)[1] > 1], ground, level, seed + 3)
        for x, z in shore:                           # no grass under a stone
            p = (x, ground[(x, z)], z)
            if physics.name(blocks[p]) == "grass_block" and land._kind(blocks.get((x, p[1] + 1, z), AIR)) == land.EARTH:
                blocks[p] = "minecraft:dirt"
        if self.soil:
            self._vines(water)

    def _vines(self, water) -> None:
        blocks, ground, seed = self.b.blocks, self.ground, self.seed
        names = {(0, -1): "north", (0, 1): "south", (1, 0): "east", (-1, 0): "west"}
        for c in sorted(self.free - water):
            x, z = c
            for (i, j), side in names.items():
                n = (x + i, z + j)
                if n in self.free and n not in water and ground[n] - ground[c] >= 5 and \
                        value_noise3(x, 51, z, 3.4, seed) > .64 and hash01(x, 52, z, seed) < .75:
                    high = ground[n] - int(2 * hash01(x, 53, z, seed))
                    for y in range(high, max(ground[c] + 1, high - 2 - int(5 * hash01(x, 54, z, seed))), -1):
                        if blocks.get((x, y, z), AIR) != AIR or land._kind(blocks.get((n[0], y, n[1]), AIR)) != land.EARTH:
                            break
                        blocks[(x, y, z)] = f"minecraft:vine[{side}=true]"
                    break


def waterfall(b: Build, ground: land.Ground, area: Set[Cell], height: Optional[float], facing: Optional[str], width: Optional[int],
              path: bool, seed: int, rock) -> Set[Cell]:
    if height is not None and height < 4:
        raise ValueError("a waterfall needs a height of 4 or more")
    if width is not None and not 1 <= width <= 9:
        raise ValueError("width is the number of columns of falling water: from 1 to 9")
    free = land._free(ground, area)
    facing = land._facing(ground, free, facing, "waterfall")
    if height is None:
        relief = land._relief(ground, free)
        height = min(24, relief) if relief >= 5 else max(6, min(12, .2 * math.sqrt(len(free))))
    place = _find(ground, free, land.FACING[facing], height, width, seed)
    fall = _Fall(b, ground, free, place, height, seed, rock)
    if path and not fall.way:
        raise ValueError("no room for a path up beside the waterfall: take a wider area, or leave path out")
    around = land._widen(free, 8)                    # trees that move or go reach further
    was = {p: s for p, s in b.blocks.items() if (p[0], p[2]) in around}
    gone = fall.fell()
    new, bare = fall.shape()
    changed = land._reshape(b, ground, area, free, new, seed, rock, bare, look=fall.look, face=fall.face)
    fall.pour()
    fall.dress(path)
    for c in fall.wet:
        ground.water[c] = fall.level
    land._mend(b, ground, changed | fall.wet | fall.high | gone, area)
    land._again(b, ground)
    now = b.blocks
    return {(p[0], p[2]) for p, s in now.items() if (p[0], p[2]) in around and was.get(p, AIR) != s} | \
        {(p[0], p[2]) for p, s in was.items() if now.get(p, AIR) != s}
