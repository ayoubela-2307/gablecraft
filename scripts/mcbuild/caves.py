"""Hollows and spans, where the land is more than one height per column: `land.cave` and `land.arch`."""
import heapq
import math
from typing import Dict, List, NamedTuple, Optional, Set, Tuple

from . import land, light, physics
from .blockstate import AIR
from .build import Build
from .nature import icicles
from .noise import hash01, value_noise3

Cell = Tuple[int, int]
N4, N8 = land.N4, land.N8
ROOF = 5                        # rock left over a cave, so that the land above does not move
DEEP = "no room for a cave here: the land in the file is not deep enough. Copy it from further down, or take a hill or a slope"
ROOM = "no room for a cave here: it needs about 24 x 24 blocks of land without buildings or water. Take a wider area"


class _Blob(NamedTuple):
    x: float
    z: float
    low: float                  # the first free cell above the floor
    high: float                 # free cells from floor to roof
    r: float
    mouth: bool = False         # in the open, at the way in


class _Rock:
    """Where one may dig."""

    def __init__(self, b: Build, ground: land.Ground, area: Set[Cell]):
        inside = area & ground.keys()
        if not inside:
            raise ValueError("no ground in this area: check its coordinates (they are those of the file)")
        shut = land._widen(ground.built, 3) | land._widen(ground.water, 3) | land._widen(ground._shelves, 2)
        self.free = {c for c in inside if c not in shut and all((c[0] + i, c[1] + j) in ground for i, j in N8)}
        if not self.free:
            raise ValueError("nothing can change here: the area holds only buildings, water, or the edge of the file")
        self.b, self.ground = b, ground
        self.limit = land._depth(self.free)
        self.trees = land._widen({(p[0], p[2]) for t in ground.trees for p in t.cells if p[1] <= t.base[1] + 1}, 2)

    def top(self, c: Cell) -> int:
        """The highest cell that may be free under this column."""
        around = [self.ground.get((c[0] + i, c[1] + j), -10 ** 6) for i in (-2, 0, 2) for j in (-2, 0, 2)]
        return min(min(around), self.ground[c]) - ROOF

    def bottom(self, c: Cell) -> int:
        cellar = max(self.ground._floor.get((c[0] + i, c[1] + j), -10 ** 6) for i, j in N8 + ((0, 0),))
        return max(self.ground._bottom + 2, cellar + 1)


def cave(b: Build, ground: land.Ground, area: Set[Cell], size: Optional[float], lush: bool, lit: bool, seed: int) -> Set[Cell]:
    rock = _Rock(b, ground, area)
    widest = max(rock.limit.values())
    if widest < 7:
        raise ValueError(ROOM)
    if size is not None and not 3 <= size <= 16:
        raise ValueError("size is the radius of the hall: from 3 to 16")
    r = float(size or min(9.0, max(4.5, .5 * widest)))
    plan = None
    while plan is None and r >= 3:
        plan = _from_a_slope(rock, r, seed) or _from_above(rock, r, seed)
        r = r if plan else r * .8 if r * .8 >= 3 or r == 3 else 3.0
    if plan is None:
        raise ValueError(DEEP if max(rock.top(c) - rock.bottom(c) for c, d in rock.limit.items() if d >= 5) < 12 else ROOM)
    way, hall = plan
    blobs = way + _hall(hall, seed)
    chambers = [hall]
    for k in range(int(min(3, len(rock.free) / 700))):
        more = _side_chamber(rock, chambers, blobs, k, seed)
        if more:
            blobs += more[0]
            chambers.append(more[1])
    low, high, open_ = _dig_out(rock, blobs, seed)
    changed = _empty(rock, low, high, open_)
    path = {(int(round(p.x)) + i, int(round(p.z)) + j) for p in way for i, j in N4 + ((0, 0),)}
    changed |= land._mend(b, ground, changed, changed)
    _dress(b, low, high, open_, path, lush, seed, physics.name(land._look(b, ground, rock.free).rock))
    if lit:
        _light(b, low, high, seed)
    land._again(b, ground)
    return changed


def _edge(r: float) -> float:
    return 1.2 * r + 1


def _hall_height(r: float) -> float:
    return max(5.0, min(11.0, .95 * r + 1))


def _under_cover(rock: _Rock, way: List[_Blob]):
    """This way, in the open at its mouth only. None if it would come out again further on: under a valley, say."""
    top = lambda p: rock.top((int(round(p.x)), int(round(p.z)))) if (int(round(p.x)), int(round(p.z))) in rock.free else -10 ** 6
    covered = [top(p) >= p.low + 2.5 for p in way]
    inside = covered.index(True) if True in covered else len(way)
    if not all(covered[inside:]) or inside == len(way):
        return None
    return way[:inside + 1] + [p._replace(mouth=False) for p in way[inside + 1:]]


def _from_a_slope(rock: _Rock, r: float, seed: int):
    """A way in at the foot of a steep place, towards the hall behind it. (blobs of the tunnel, blob of the hall)"""
    ground, limit, found = rock.ground, rock.limit, []
    for c in sorted(rock.free):
        if limit[c] < 3 or c in rock.trees:
            continue
        for i, j in N4:
            behind = [ground.get((c[0] + i * k, c[1] + j * k), -99) for k in (5, 6, 7)]
            front = [ground.get((c[0] - i * k, c[1] - j * k)) for k in (1, 2, 3)]
            rise = min(behind) - ground[c]
            if rise < 6 or None in front or max(front) > ground[c] + 1 or min(front) < ground[c] - 3:
                continue
            for far in (r + 7, r + 11, r + 16):
                for side in (-.35, 0, .35):
                    h = (int(round(c[0] + far * (i - side * j))), int(round(c[1] + far * (j + side * i))))
                    if limit.get(h, 0) < .8 * r:
                        continue
                    low = min(ground[c] + 1, rock.top(h) - _hall_height(r) + 1)
                    if low < rock.bottom(h) or ground[c] + 1 - low > .75 * (far - _edge(r)):
                        continue
                    score = min(rise, 12) + min(limit[h], r + 3) - .5 * (ground[c] + 1 - low) - .15 * far + 3 * hash01(c[0], i + 2 * j, c[1], seed + 131)
                    found.append((score, c, h, low, (i, j)))
    for _, c, h, low, d in heapq.nlargest(300, found):
        way = _under_cover(rock, _tunnel((c[0] - d[0], c[1] - d[1], ground[c] + 1), (h[0], h[1], low), 2.6, 5.0, seed, True, (0, _edge(r))))
        if way:
            return way, _Blob(h[0], h[1], low, _hall_height(r), r)
    return None


def _from_above(rock: _Rock, r: float, seed: int):
    """On flat land: a ramp that goes down to the hall."""
    ground, limit = rock.ground, rock.limit
    tall = _hall_height(r)
    halls = sorted((c for c, d in limit.items() if d >= .8 * r and rock.top(c) - tall + 1 >= rock.bottom(c)),
                   key=lambda c: (min(limit[c], r + 2) - .1 * rock.top(c) + hash01(c[0], 1, c[1], seed + 132)), reverse=True)
    for h in halls[:200:7]:
        low = rock.top(h) - tall + 1
        ways = []
        for c, d in limit.items():
            far = math.hypot(c[0] - h[0], c[1] - h[1])
            down = ground[c] + 1 - low
            if d >= 3 and c not in rock.trees and far >= r + 4 and 0 <= down <= .8 * (far - _edge(r)) and far < 1.6 * down + 1.3 * r + 12:
                ways.append((far + 6 * hash01(c[0], 2, c[1], seed + 133), c))
        for _, c in heapq.nsmallest(40, ways):
            way = _under_cover(rock, _tunnel((c[0], c[1], ground[c] + 1), (h[0], h[1], low), 2.4, 4.6, seed, True, (0, _edge(r))))
            if way:
                return way, _Blob(h[0], h[1], low, tall, r)
    return None


def _tunnel(a, z, r: float, high: float, seed: int, mouth: bool = False, level=(0.0, 0.0)) -> List[_Blob]:
    """From one floor to another, winding a little. level: how much of it is flat at each end, inside the rooms."""
    far = max(1.0, math.hypot(z[0] - a[0], z[1] - a[1]))
    side = (-(z[1] - a[1]) / far, (z[0] - a[0]) / far)
    out = []
    n = int(math.ceil(far * 1.25))
    for k in range(n + 1):
        t = k / n
        bend = math.sin(math.pi * t) * 7 * (value_noise3(t * far, 61, a[0] + a[1], 8, seed + 134) - .5)
        drop = min(1.0, max(0.0, (t * far - level[0]) / max(1.0, far - level[0] - level[1])))
        out.append(_Blob(a[0] + (z[0] - a[0]) * t + side[0] * bend, a[1] + (z[1] - a[1]) * t + side[1] * bend, a[2] + (z[2] - a[2]) * drop,
                         high * (.85 + .4 * value_noise3(k, 63, 0, 5, seed + 135)), r * (.85 + .5 * value_noise3(k, 65, 0, 4, seed + 136)), mouth))
    return out


def _hall(hall: _Blob, seed: int) -> List[_Blob]:
    """A hall is a large round room and a few that overlap it."""
    out = [hall]
    for k in range(3):
        turn = 6.28 * (k / 3 + .3 * hash01(int(hall.x), k, int(hall.z), seed + 137))
        far = hall.r * (.55 + .35 * hash01(k, int(hall.x), int(hall.z), seed + 138))
        size = .5 + .25 * hash01(int(hall.z), int(hall.x), k, seed + 139)
        out.append(hall._replace(x=hall.x + far * math.cos(turn), z=hall.z + far * math.sin(turn), r=hall.r * size, high=max(4.0, hall.high * (.3 + size * .8))))
    return out


def _meets(way: List[_Blob], others: List[_Blob], start: _Blob) -> bool:
    """Does this way, once out of the room it starts from, touch another one at another height? The slope of rubble
    between the two would close it."""
    for p in way:
        if math.hypot(p.x - start.x, p.z - start.z) > start.r:
            for q in others:
                step = abs(p.low - q.low)
                if step > 1 and math.hypot(p.x - q.x, p.z - q.z) < 1.2 * (p.r + q.r) + step:
                    return True
    return False


def _side_chamber(rock: _Rock, chambers: List[_Blob], dug: List[_Blob], k: int, seed: int):
    found = []
    for q in sorted(rock.free):
        r = 3 + 2.5 * hash01(k, 3, seed, seed + 140)
        if rock.limit[q] < r or (q[0] + q[1]) % 2:
            continue
        gaps = [(math.hypot(q[0] - h.x, q[1] - h.z) - h.r - r, h) for h in chambers]
        gap, h = min(gaps, key=lambda g: g[0])
        if not 3 <= gap <= 14:
            continue
        low = max(rock.bottom(q), min(rock.top(q) - 4, h.low + round(.5 * gap * (hash01(k, 5, seed, seed + 141) - .6))))
        if low + 4 > rock.top(q) or abs(low - h.low) > .7 * gap:
            continue
        score = hash01(q[0], k, q[1], seed + 142) + .02 * min(rock.limit[q], 8)
        found.append((score, _Blob(q[0], q[1], low, min(6.0, rock.top(q) - low + 1), r), h))
    for _, room, h in heapq.nlargest(60, found):
        way = _under_cover(rock, _tunnel((h.x, h.z, h.low), (room.x, room.z, room.low), 1.9, 4.0, seed + 7 * k + 7, False, (h.r, room.r)))
        if way and not _meets(way + [room], [q for q in dug if q is not h], h):
            return way + [room], room
    return None


def _dig_out(rock: _Rock, blobs: List[_Blob], seed: int):
    """({column: first free cell}, {column: last free cell}, the columns open to the sky)."""
    low: Dict[Cell, int] = {}
    high: Dict[Cell, int] = {}
    may: Set[Cell] = set()
    ground = rock.ground
    for p in blobs:
        reach = int(p.r * 1.4) + 1
        for x in range(int(p.x) - reach, int(p.x) + reach + 1):
            for z in range(int(p.z) - reach, int(p.z) + reach + 1):
                c = (x, z)
                if c not in rock.free:
                    continue
                q = math.hypot(x - p.x, z - p.z) * (.75 + .55 * value_noise3(x, 67, z, 4, seed + 143)) / p.r
                if q >= 1:
                    continue
                under = int(math.floor(p.low + .5)) + (1 if q > .86 and p.high > 5 else 0)
                over = int(math.floor(p.low + p.high * math.sqrt(1 - q * q) * (.86 + .3 * value_noise3(x, 69, z, 3, seed + 144)) - .5))
                under = max(under, rock.bottom(c))
                if not p.mouth:
                    over = min(over, rock.top(c))
                if over - under < 1:
                    continue
                low[c] = min(under, low.get(c, under))
                high[c] = max(over, high.get(c, over))
                if p.mouth:
                    may.add(c)
    thin = {c for c in low if ground[c] - high[c] < ROOF - 1}
    mouth, todo = set(), [(int(round(blobs[0].x)), int(round(blobs[0].z)))]           # from the way in, and what follows it
    while todo:
        x, z = todo.pop()
        for c in [(x + i, z + j) for i in range(-3, 4) for j in range(-3, 4)]:
            if c in thin and c in may and c not in mouth:
                mouth.add(c)
                todo.append(c)
    open_ = set()
    for c in list(low):
        if c in thin:
            if c in mouth:
                open_.add(c)
                high[c] = max(high[c], ground[c])
            else:
                high[c] = min(high[c], ground[c] - ROOF + 1)
                if high[c] - low[c] < 1:
                    del low[c], high[c]
    for c in [c for c in open_ if low[c] > ground[c]]:          # in front of the way in: nothing to dig
        open_.discard(c)
        del low[c], high[c]
    todo = [(-y, c) for c, y in low.items()]                    # no step you cannot climb: a slope of rubble instead
    heapq.heapify(todo)
    while todo:
        y, c = heapq.heappop(todo)
        if low[c] == -y:
            for i, j in N4:
                n = (c[0] + i, c[1] + j)
                if low.get(n, 10 ** 6) < -y - 1:
                    low[n] = -y - 1
                    heapq.heappush(todo, (y + 1, n))
    for c in [c for c in low if high[c] - low[c] < 1]:
        open_.discard(c)
        del low[c], high[c]
    return low, high, open_


def _empty(rock: _Rock, low: Dict[Cell, int], high: Dict[Cell, int], open_: Set[Cell]) -> Set[Cell]:
    b, ground, changed = rock.b, rock.ground, set()
    blocks = b.blocks
    look = land._look(b, ground, rock.free)
    for t in [t for t in ground.trees if any((p[0], p[2]) in open_ and p[1] <= t.base[1] for p in t.cells)]:
        for p in t.cells:
            blocks.pop(p, None)
            changed.add((p[0], p[2]))
        ground.trees.remove(t)
    fluid = lambda p: physics.name(blocks.get(p, AIR)) in ("water", "lava") or "waterlogged=true" in blocks.get(p, AIR)
    for c in sorted(low):
        x, z = c
        last = high[c] + (3 if c in open_ else 0)               # and the grass on it
        for y in range(low[c], last + 1):
            p = (x, y, z)
            s = blocks.get(p, AIR)
            if s == AIR or land._kind(s) in (land.MADE, land.LOG, land.LEAF):
                continue
            if any(fluid((x + i, y + k, z + j)) for i, k, j in physics.SIDES.values()):
                continue
            blocks[p] = AIR
            changed.add(c)
        for y in range(low[c] - 1, low[c] - 4, -1):             # a floor over what was hollow
            if land._kind(blocks.get((x, y, z), AIR)) in (land.NONE, land.PLANT):
                blocks[(x, y, z)] = look.rock
                changed.add(c)
    return changed


def _solid(b: Build, x, y, z) -> bool:
    return land._kind(b.blocks.get((x, y, z), AIR)) == land.EARTH


def _dress(b: Build, low, high, open_, path, lush: bool, seed: int, rock: str) -> None:
    """The floor, what hangs and what grows."""
    air = lambda p: b.blocks.get(p, AIR) == AIR
    for c in sorted(low):
        x, z = c
        if c in open_ or not air((x, low[c], z)) or not _solid(b, x, low[c] - 1, z):
            continue
        y, roof = low[c], low[c]
        while air((x, roof + 1, z)) and roof < high[c] + 2:
            roof += 1
        tall, chance, held = roof - y + 1, hash01(x, y, z, seed + 145), _solid(b, x, roof + 1, z)
        patch = value_noise3(x, 71, z, 4.5, seed + 146)
        if lush:
            if patch > .36:
                b.blocks[(x, y - 1, z)] = "minecraft:moss_block"
                plant = "moss_carpet" if chance < .16 else "short_grass" if chance < .27 else \
                    "azalea" if chance < .3 and c not in path else "flowering_azalea" if chance < .325 and c not in path else None
                if plant:
                    b.blocks[(x, y, z)] = "minecraft:" + plant
            elif patch < .25:
                b.blocks[(x, y - 1, z)] = "minecraft:clay"
            if held and tall >= 4 and hash01(x, 73, z, seed + 147) < .09:
                if hash01(x, 74, z, seed + 148) < .12:
                    b.blocks[(x, roof, z)] = "minecraft:spore_blossom"
                else:
                    n = 1 + int(hash01(x, 75, z, seed + 149) * (tall - 2.5))
                    for k in range(n):
                        berries = "true" if k == n - 1 or hash01(x, k, z, seed + 150) < .3 else "false"
                        b.blocks[(x, roof - k, z)] = f"minecraft:cave_vines[age=25,berries={berries}]" if k == n - 1 else \
                            f"minecraft:cave_vines_plant[berries={berries}]"
            continue
        if patch > .64 and rock not in ("sandstone", "red_sandstone"):
            b.blocks[(x, y - 1, z)] = "minecraft:gravel" if patch > .72 and _solid(b, x, y - 2, z) else "minecraft:tuff" if rock != "deepslate" else "minecraft:cobbled_deepslate"
        if tall >= 4 and c not in path and value_noise3(x, 77, z, 5, seed + 151) > .45:
            if held and chance < .16:
                icicles(b, x, roof, z, 1 + int(hash01(x, 78, z, seed + 152) * min(4, tall - 2.5)), kind="pointed_dripstone")
            elif chance > .92 and _solid(b, x, y - 1, z):
                icicles(b, x, y, z, 1 + int(hash01(x, 79, z, seed + 153) * min(3, tall - 2.5)), up=True, kind="pointed_dripstone")


def _light(b: Build, low, high, seed: int) -> None:
    """Glow lichen until no place to stand is at light 0, where monsters appear."""
    blocks = b.blocks
    passes = lambda p: land._kind(blocks.get(p, AIR)) in (land.NONE, land.PLANT)
    box = [f(c[i] for c in low) for i in (0, 1) for f in (min, max)]
    near = {p: s for p, s in blocks.items() if box[0] - 8 <= p[0] <= box[1] + 8 and box[2] - 8 <= p[2] <= box[3] + 8 and s != AIR}
    lights: Dict[tuple, int] = {}
    light._spread(near, lights, {p: light.level(s) for p, s in near.items() if light.level(s)})
    stand = []
    for (x, z), y in low.items():
        for yy in range(y, high[(x, z)] + 1):
            if passes((x, yy, z)) and passes((x, yy + 1, z)) and not passes((x, yy - 1, z)):
                stand.append((x, yy, z))
    for p in sorted(stand, key=lambda p: hash01(*p, seed + 154)):
        if lights.get(p):
            continue
        x, y, z = p
        spots = [(x, y + k, z, side) for k in (1, 2, 0) for side in ("north", "south", "east", "west")]
        spots += [(x, y + k, z, "up") for k in (2, 3, 4)] + [(x, y, z, "down")]
        for sx, sy, sz, side in spots:
            i, k, j = physics.SIDES[side]
            if near.get((sx, sy, sz), AIR) == AIR and all(passes((sx, v, sz)) for v in range(y, sy + 1)) and _solid(b, sx + i, sy + k, sz + j):
                q = (sx, sy, sz)
                blocks[q] = near[q] = f"minecraft:glow_lichen[{side}=true]"
                light._spread(near, lights, {q: 7})
                break


def _place_for_an_arch(free: Set[Cell], seed: int):
    """(points of its middle line {x, z, 0 at the feet to 1 at the top}, half its thickness, its length), as long as
    the area allows and in its middle if nothing is in the way there."""
    xs, zs = [c[0] for c in free], [c[1] for c in free]
    wide, deep = max(xs) - min(xs) + 1, max(zs) - min(zs) + 1
    middle = ((min(xs) + max(xs)) / 2, (min(zs) + max(zs)) / 2)
    for size in (1, .85, .7, .55, .42):
        for long_x in ((True, False) if wide >= deep else (False, True)):
            whole, short = (wide, deep) if long_x else (deep, wide)
            long = whole * size
            thick = max(1.9, min(.105 * long + .8, .25 * short, 6.0))
            span = long - 2 * thick - 2
            if long < 16 or short < 5 or span < 9:
                continue
            room = max(0.0, short / 2 - 1.7 * thick - 1)
            sway = min(room, .22 * long)
            n = int(span * 1.8)
            for aside in (0, .5, -.5, 1, -1):
                for ahead in (0,) if size == 1 else (0, .5, -.5, 1, -1):
                    at = ahead * (whole - long) / 2
                    curve = []
                    for k in range(n + 1):
                        a = math.pi * k / n
                        along = at - math.cos(a) * span / 2
                        side = aside * (room - .5 * sway) + sway * 1.6 * (value_noise3(k * span / n, 81, 0, 14, seed + 161) - .5)
                        curve.append((middle[0] + (along if long_x else side), middle[1] + (side if long_x else along), max(0.0, math.sin(a))))
                    core = int(math.ceil(.6 * thick))
                    if all((int(round(x)) + i, int(round(z)) + j) in free for x, z, _ in curve
                           for i, j in ((0, 0), (core, 0), (-core, 0), (0, core), (0, -core))):
                        return curve, thick, long
    return None


def arch(b: Build, ground: land.Ground, area: Set[Cell], height: Optional[float], seed: int, rock) -> Set[Cell]:
    free = land._free(ground, area, river=True)
    found = _place_for_an_arch(free, seed)
    if found is None:
        raise ValueError("no room for an arch here: it needs a strip of land or water about 18 blocks long and 7 wide, without buildings, "
                         "with the bed of the water in the file")
    curve, thick, long = found
    if height is not None and height < thick + 5:
        raise ValueError(f"no room to pass under an arch this low: height must be {int(math.ceil(thick + 5))} or more here")
    n, span = len(curve) - 1, long - 2 * thick - 2
    surface = lambda c: max(ground[c], ground.water.get(c, -10 ** 6))
    cell = lambda p: (int(round(p[0])), int(round(p[1])))
    feet = [ground[cell(curve[0])], ground[cell(curve[-1])]]
    level = max(surface(cell(p)) for p in curve)
    top = level + float(height or max(thick + 6, .55 * long)) - thick * .62
    parts: Set[Tuple[int, int, int]] = set()
    for k, (x, z, up) in enumerate(curve):
        t = k / n
        foot = feet[0] * (1 - t) + feet[1] * t - 2
        y = foot + (top - foot) * up ** .8
        r = thick * (1 - .38 * up) * (.85 + .35 * value_noise3(k * span / n, 83, 0, 6, seed + 162))
        reach = int(r * 1.5) + 1
        for i in range(-reach, reach + 1):
            for j in range(-reach, reach + 1):
                for h in range(-reach, reach + 1):
                    p = (int(round(x)) + i, int(round(y)) + h, int(round(z)) + j)
                    d = math.sqrt(((p[0] - x) / 1.12) ** 2 + (p[1] - y) ** 2 + ((p[2] - z) / 1.12) ** 2)
                    if d < 1.28 * r and p not in parts and (d < .72 * r or d < r * (.72 + .56 * value_noise3(*p, 3.2, seed + 163))):
                        parts.add(p)
    solid = {p for p in parts if (p[0], p[2]) in free and p[1] > ground[(p[0], p[2])]}           # its roots are in the ground
    gone = [t for t in ground.trees if any(p in solid for p in t.cells)]
    for t in gone:
        for p in t.cells:
            b.blocks.pop(p, None)
    changed = {(p[0], p[2]) for t in gone for p in t.cells}
    look = land._look(b, ground, free, 40 if any(cell(p) in ground.water for p in (curve[0], curve[-1])) else 12, green=True)     # at sea: the coast
    face = land._layers(look, rock, seed)
    green = land._family(look.top) == "soil" and rock is None
    for p in solid:
        b.blocks[p] = face(*p)
    for x, y, z in solid:                                       # no sea plant cut in two
        above, below = b.blocks.get((x, y + 1, z), AIR), b.blocks.get((x, y - 1, z), AIR)
        if "tall_seagrass" in above and "half=upper" in above:
            b.blocks[(x, y + 1, z)] = "minecraft:water"
        if "tall_seagrass" in below and "half=lower" in below:
            b.blocks[(x, y - 1, z)] = "minecraft:water"
        elif physics.name(below) == "kelp_plant":
            b.blocks[(x, y - 1, z)] = "minecraft:kelp[age=25]"
    tops = {}
    for x, y, z in solid:
        tops[(x, z)] = max(y, tops.get((x, z), y))
    for (x, z), y in tops.items():
        steep = max(y - tops.get((x + i, z + j), y - 1) for i, j in N4)
        if y <= ground.water.get((x, z), y - 1) or land._kind(b.blocks.get((x, y + 1, z), AIR)) not in (land.NONE, land.PLANT):
            continue
        if steep <= 2 and value_noise3(x, 85, z, 4, seed + 164) > .3 and (green or (x, y - 1, z) in solid and rock is None):
            b.blocks[(x, y, z)] = look.top
            if green and (x, y - 1, z) in solid and (x, y - 3, z) in solid:
                b.blocks[(x, y - 1, z)] = look.under
    changed |= {(p[0], p[2]) for p in solid}
    changed |= land._mend(b, ground, changed, changed)
    land._again(b, ground)
    return changed
