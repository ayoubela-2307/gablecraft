"""Cities in giant trees: trunks to live round, ramps, decks and hanging bridges one walks without a jump, round houses under
swept roofs. Angles in degrees: 0 = east, 90 = south. A height is always the height of the feet: a deck at 20 has its floor at 19."""
import math
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple

from . import physics
from .build import Build
from .families import family
from .material import resolve
from .noise import hash01, value_noise3
from .shapes import _disc

Cell = Tuple[int, int]
AIR = "minecraft:air"
BARK = ("acacia_wood", "pale_oak_wood", "dark_oak_wood")            # silver grey, from the light to the shade
GOLD = ("yellow_poplar_leaves", "yellow_poplar_leaves", "orange_poplar_leaves")
_N4 = ((1, 0), (-1, 0), (0, 1), (0, -1))
_N8 = _N4 + ((1, 1), (1, -1), (-1, 1), (-1, -1))


def _full(name: str) -> str:
    return name if ":" in name else "minecraft:" + name


def _turn(a: float) -> float:
    return (a + 180) % 360 - 180


# ---------------------------------------------------------------------------------------------- walks
class Walks:
    """Everything one walks on above the ground. Say where the decks, ramps and bridges go, then `build` lays them together: floors,
    holes where a ramp comes through a deck, and a railing at every edge one could fall from, open where two ways meet. trees: the Giants
    whose trunks go through the decks."""

    def __init__(self, trees: Sequence["Giant"] = (), floor="spruce_planks", rim="dark_oak_planks", slabs: str = "spruce", rail: str = "dark_oak", lamp: Optional[str] = "lantern"):
        self.floor, self.rim, self.slabs, self.rail, self.lamp = floor, rim, family(slabs).get("slab"), family(rail).get("fence"), lamp
        self.trees = list(trees)
        self.decks: Dict[Cell, Set[int]] = {}
        self.ways: Dict[Cell, Dict[int, str]] = {}                    # half blocks 
        self.spans: List[tuple] = []

    def deck(self, cx: float, cz: float, r: float, y: int, cells: Optional[Iterable[Cell]] = None) -> None:
        """A round platform at height y, or any shape with cells. Two that touch at the same height become one."""
        for c in (_disc(cx, cz, r) if cells is None else cells):
            self.decks.setdefault(c, set()).add(2 * y)

    def ramp(self, cx: float, cz: float, r: float, y0: int, y1: int, end: float = 90, width: float = 2, clockwise: bool = True) -> Cell:
        """A ramp of slabs round a trunk, from the ground at y0 to a deck at y1, `width` across outside the radius r. It arrives at the
        angle `end`. Returns the cell of the ground where it starts. A full turn climbs about 3 x r."""
        turn = 1 if clockwise else -1
        per = math.radians(1) * r * .97                               # half blocks a degree: never more than half a block from one cell to the next
        total = 2 * (y1 - y0) / per
        if y1 <= y0 or r < 3:
            raise ValueError("a ramp climbs (y1 > y0) round a trunk of radius 3 or more")
        if 360 * per < 8:
            raise ValueError("the turns of this ramp are too close to walk under: a larger r")
        n = math.ceil(r + width)
        for x in range(math.floor(cx - n), math.ceil(cx + n) + 1):
            for z in range(math.floor(cz - n), math.ceil(cz + n) + 1):
                if not r <= math.hypot(x - cx, z - cz) < r + width:
                    continue
                back = turn * (end - math.degrees(math.atan2(z - cz, x - cx))) % 360    # degrees before the arrival
                while back < total:
                    h = 2 * y1 - math.floor(back * per)
                    if h > 2 * y0:
                        self.ways.setdefault((x, z), {})[h] = "ramp"
                    back += 360
        a = math.radians(end - turn * (total + math.degrees(1.2 / r)))
        return round(cx + (r + width / 2 - .5) * math.cos(a)), round(cz + (r + width / 2 - .5) * math.sin(a))

    def bridge(self, p: Tuple[float, float, int], q: Tuple[float, float, int], width: float = 3, sag: float = 2) -> None:
        """A hanging bridge between two decks, from the middle of one to the middle of the other, in any direction. p and q: (x, z, height).
        Only what is outside the decks is laid. One block up needs two along: a bridge too steep to walk is refused."""
        self._steep(p, q, sag, math.hypot(q[0] - p[0], q[1] - p[1]))
        self.spans.append((p, q, width, sag))

    @staticmethod
    def _steep(p, q, sag, free) -> None:
        if free <= 0 or (abs(q[2] - p[2]) + 4 * sag) / free > .5:
            raise ValueError(f"the bridge from {p} to {q} is too steep to walk: {abs(q[2] - p[2])} up and a sag of {sag} over {max(0, free):.0f} blocks "
                             "(one block up needs two along)")

    def _span(self, p, q, width, sag) -> Dict[Cell, int]:
        (x0, z0, y0), (x1, z1, y1) = p, q
        length = math.hypot(x1 - x0, z1 - z0)
        ux, uz = (x1 - x0) / length, (z1 - z0) / length

        def leaves(x, z, y, sign):                                    # how far the deck goes that way
            d = 0.0
            while d < length and 2 * y in self.decks.get((round(x + sign * ux * d), round(z + sign * uz * d)), ()):
                d += .25
            return d
        a, e = leaves(x0, z0, y0, 1), leaves(x1, z1, y1, -1)
        free, out = length - a - e, {}
        self._steep(p, q, sag, free)
        for x in range(math.floor(min(x0, x1) - width), math.ceil(max(x0, x1) + width) + 1):
            for z in range(math.floor(min(z0, z1) - width), math.ceil(max(z0, z1) + width) + 1):
                along, off = (x - x0) * ux + (z - z0) * uz, (x - x0) * uz - (z - z0) * ux
                if max(0, a - width) <= along <= length - max(0, e - width) and abs(off) <= width / 2:
                    t = min(1.0, max(0.0, (along - a) / free))
                    out[(x, z)] = math.floor(2 * (y0 + (y1 - y0) * t - 4 * sag * t * (1 - t)) + .5)
        return out

    def cells(self) -> Dict[Cell, Dict[int, str]]:
        """The ways once put together: (x, z) -> {height in half blocks: "deck", "ramp", "bridge" or "under" (a floor
        too close under a ramp to stand on)}."""
        out: Dict[Cell, Dict[int, str]] = {}
        ramps = {c: [h for h, k in hs.items() if k == "ramp"] for c, hs in self.ways.items()}
        for c, hs in self.decks.items():
            for h in hs:
                if not any(h - 6 <= r < h for r in ramps.get(c, ())) and not any((c[0], h // 2 + k, c[1]) in t.core for t in self.trees for k in (0, 1)):
                    out.setdefault(c, {})[h] = "under" if any(h < r < h + 6 for r in ramps.get(c, ())) else "deck"
        for c, hs in self.ways.items():
            for h in hs:
                if not any(abs(h - o) < 6 for o, k in out.get(c, {}).items() if k != "under"):
                    out.setdefault(c, {})[h] = "ramp"
        for span in self.spans:
            for c, h in self._span(*span).items():
                if not any(abs(h - o) < 7 for o in out.get(c, ())):
                    out.setdefault(c, {})[h] = "bridge"
        return out

    def clear(self, room: int = 3) -> Set[Tuple[int, int, int]]:
        """The cells that must stay free above the ways, and those of the floors: keep leaves and branches out of them."""
        core, ways = {p for t in self.trees for p in t.core}, self.cells()
        return {p for (x, z), hs in ways.items() for h, k in hs.items() for i, j in ((0, 0),) + _N8
                for y in range((h + 1) // 2 - 1, h // 2 + (0 if k == "under" else room))
                for p in [(x + i, y, z + j)] if not (i or j) or p not in core}

    def build(self, b: Build, lamps: int = 8) -> int:
        """Lay it all: cuts the way through what stands there, then floors, railings and lamps every `lamps` blocks or so."""
        ways, floor, rim = self.cells(), resolve(self.floor), resolve(self.rim)
        before = len(b.blocks)
        for (x, z), hs in ways.items():
            for h in (h for h, k in hs.items() if k != "under"):
                for y in range((h + 1) // 2, (h + 1) // 2 + (3 if h % 2 else 2) + 1):
                    if b.get(x, y, z) != AIR and not any(abs(2 * y + 2 - o) < 2 for o in hs if o != h):
                        b.set(x, y, z, AIR)
        for (x, z), hs in ways.items():
            for h, kind in hs.items():
                if kind in ("deck", "under"):
                    b.set(x, h // 2 - 1, z, floor(x, h // 2 - 1, z))
                else:
                    b.set(x, (h + 1) // 2 - 1, z, f"{self.slabs}[type={'bottom' if h % 2 else 'top'}]")
        posts: List[Tuple[int, int, int]] = []
        solid = lambda x, y, z: not physics.passable(b.get(x, y, z)) and "fence" not in b.get(x, y, z)  # noqa: E731
        for (x, z), hs in sorted(ways.items()):
            for h, kind in sorted((h, k) for h, k in hs.items() if k != "under"):
                y = (h + 1) // 2 - 1                                   # the block one stands on
                for i, j in _N8:
                    c = (x + i, z + j)
                    near = ways.get(c, {})
                    if any(abs(h - o) <= (1 if not (i and j) else 2) for o in near):
                        continue
                    if any(h - 7 < o < h for o in near):               # the edge of a hole: the railing stands on the deck
                        if kind == "deck" and not (i and j) and b.get(x, y + 1, z) == AIR:
                            b.set(x, y + 1, z, self.rail)
                        elif kind != "deck" and all(o <= h - 4 for o in near if o < h):    # a ramp over a deck
                            for k in (0, 1):
                                if b.get(c[0], y + k, c[1]) == AIR:
                                    b.set(c[0], y + k, c[1], self.rail)
                        continue
                    if any(h < o < h + 6 for o in near) or solid(c[0], y + 1, c[1]) or solid(c[0], y, c[1]) and not self._ours(b, c, y):
                        continue
                    if solid(c[0], y - 1, c[1]) and not self._ours(b, c, y - 1) and h - 2 * y < 2:
                        continue
                    if kind == "deck":
                        b.set(c[0], y, c[1], rim(c[0], y, c[1]))
                    elif b.get(c[0], y, c[1]) == AIR:
                        b.set(c[0], y, c[1], self.rail)
                    b.set(c[0], y + 1, c[1], self.rail)
                    posts.append((c[0], y + 1, c[1]))
        lit: List[Tuple[int, int, int]] = []
        for p in sorted(set(posts), key=lambda p: (hash01(p[0], p[1], p[2], 5), p)) if self.lamp else ():
            if b.get(p[0], p[1] + 1, p[2]) == AIR and b.get(*p) == _full(self.rail) and all(math.dist(p, q) >= lamps for q in lit):
                b.set(p[0], p[1] + 1, p[2], f"{self.lamp}[hanging=false]")
                lit.append(p)
        return len(b.blocks) - before

    def _ours(self, b: Build, c: Cell, y: int) -> bool:
        s = b.get(c[0], y, c[1])
        return "slab" in s or s in (resolve(self.rim)(c[0], y, c[1]), resolve(self.floor)(c[0], y, c[1]))


# ---------------------------------------------------------------------------------------------- trees
class Giant:
    """A giant on paper: `centre(h)` and `girth(h)` of its trunk at a height above its foot, its boughs, its cells of wood and leaves."""

    def __init__(self, x: float, y: int, z: float, height: int, girth: float, seed: int = 0, lean: float = 1.0, twist: float = 1.2, ridges: int = 7):
        self.x, self.y, self.z, self.height, self.r, self.seed, self.lean, self.twist = x, y, z, height, girth, seed, lean, twist
        self.ridges = [(360 * (i + .55 * (self.rnd(i, 1) - .5)) / ridges, .7 + .6 * self.rnd(i, 2)) for i in range(ridges)]
        self.wood: Dict[Tuple[int, int, int], Tuple[str, float]] = {}
        self.core: Set[Tuple[int, int, int]] = set()                   # the trunk alone
        self.leaf: Set[Tuple[int, int, int]] = set()
        self.limbs: List[list] = []

    def rnd(self, *key) -> float:
        k = list(key) + [0, 0, 0]
        return hash01(k[0] + 31 * k[2], k[1], round(self.x * 7 + self.z), self.seed)

    def centre(self, h: float) -> Tuple[float, float]:
        """Where the middle of the trunk is, h above the foot: it bends one way, then back."""
        k, s = self.lean, 6.28 * self.rnd(9)
        w = min(1.0, max(0.0, h) / 14)
        return self.x + k * w * math.sin(h / 15 + s), self.z + k * w * math.cos(h / 19 + s)

    def girth(self, h: float) -> float:
        """Radius of the trunk h above the foot, without its ridges. It keeps two thirds of its width up to 60 % of the height."""
        t = min(1.0, max(0.0, h) / self.height)
        return self.r * (1 - .33 * t / .6 if t < .6 else .67 * max(.05, 1 - (t - .6) / .4) ** .75) + .45 * self.r * math.exp(-max(0, h) / (1.1 * self.r))

    def grow_trunk(self) -> None:
        for h in range(-3, self.height + 1):
            (cx, cz), g = self.centre(h), self.girth(h)
            n = math.ceil(g * 1.3)
            for x in range(math.floor(cx) - n, math.ceil(cx) + n + 1):
                for z in range(math.floor(cz) - n, math.ceil(cz) + n + 1):
                    d, a = math.hypot(x - cx, z - cz), math.degrees(math.atan2(z - cz, x - cx))
                    ridge = max(w * math.exp(-(_turn(a - r - self.twist * max(0, h)) / (75 / len(self.ridges))) ** 2) for r, w in self.ridges)
                    foot = math.exp(-max(0, h) / 5)
                    edge = g * (.86 + (.14 + .3 * foot) * ridge) + .35 * (value_noise3(x, h * .2, z, 2.2, self.seed) - .5)
                    if d <= edge:
                        self.wood[(x, self.y + h, z)] = ("y", .05 + .75 * ridge if d > edge - 1.5 else .3)
        self.core = set(self.wood)

    def stamp(self, p, r: float, axis: str, shade: float = 0) -> None:
        n = math.ceil(r)
        for x in range(math.floor(p[0] - n), math.ceil(p[0] + n) + 1):
            for y in range(math.floor(p[1] - n), math.ceil(p[1] + n) + 1):
                for z in range(math.floor(p[2] - n), math.ceil(p[2] + n) + 1):
                    if math.dist((x, y, z), p) <= r + .3:
                        self.wood.setdefault((x, y, z), (axis, .55 + .4 * (y - p[1]) / max(.8, r) - shade))
        self.wood.setdefault(tuple(math.floor(c + .5) for c in p), (axis, .55 - shade))

    def limb(self, points: Sequence, r0: float, r1: float = .3, collar: float = 0) -> list:
        """A round branch along a curve through control points, from radius r0 to r1, wider where it leaves the trunk."""
        length = sum(math.dist(p, q) for p, q in zip(points, points[1:]))
        n, pts = max(3, int(length * 1.7)), []
        for i in range(n + 1):
            t, ps = i / n, list(points)
            while len(ps) > 1:
                ps = [tuple(u + (v - u) * t for u, v in zip(p, q)) for p, q in zip(ps, ps[1:])]
            pts.append(ps[0])
        for i, p in enumerate(pts):
            q, o, t = pts[min(i + 1, n)], pts[max(i - 1, 0)], i / n
            run = [abs(q[k] - o[k]) for k in range(3)]
            self.stamp(p, r0 + (r1 - r0) * t ** .85 + collar * math.exp(-t * length / 2.2), "xyz"[run.index(max(run))])
        return pts

    def bough(self, angle: float, h: float, length: float, rise: float, r: float, tuft: float = 5) -> list:
        """A bough h above the foot: almost level, then up, with smaller ones on both sides and a cloud of leaves on each end."""
        i, a, (cx, cz) = len(self.limbs), math.radians(angle), self.centre(h)
        y, bend = self.y + h, .28 * (2 * self.rnd(len(self.limbs), 3) - 1)
        at = lambda f, g, k: (cx + math.cos(a + k) * length * f, y + rise * g, cz + math.sin(a + k) * length * f)  # noqa: E731
        pts = self.limb([(cx, y, cz), at(.35, .2, -bend), at(.7, .25, -bend), at(1, 1, bend)], r, .4, collar=.8)
        self.limbs.append(pts)
        self.cloud(pts[-1], tuft + .05 * length)
        n = max(2, round(length / 6))
        for k in range(n):
            t = .42 + .5 * (k + .5 * self.rnd(i, k, 4)) / n
            s, side = pts[int(t * (len(pts) - 1))], a + (1 if (k + i) % 2 else -1) * (.7 + .5 * self.rnd(i, k, 5))
            far = length * (.5 - .22 * t) * (.8 + .5 * self.rnd(i, k, 6))
            up = far * (.4 + .4 * self.rnd(i, k, 7))
            e = (s[0] + math.cos(side) * far, s[1] + up, s[2] + math.sin(side) * far)
            self.limb([s, (s[0] + math.cos(side) * far * .6, s[1] + up * .3, s[2] + math.sin(side) * far * .6), e], r * (1 - t) * .75 + .2)
            self.cloud(e, tuft * (.78 + .3 * self.rnd(i, k, 8)))
        return pts

    def root(self, angle: float, length: float, ground: Optional[Dict[Cell, int]] = None, r: float = 1.1) -> None:
        """A root that leaves the trunk, winds over the ground and dives into it."""
        a, i = math.radians(angle), round(angle)
        cx, cz = self.centre(0)
        x, z, phase = cx + math.cos(a) * self.r * .7, cz + math.sin(a) * self.r * .7, 6.28 * self.rnd(i, 11)
        for k in range(int(length * 2)):
            t = k / (length * 2)
            heading = a + .55 * (math.sin(phase + 6 * t) - math.sin(phase)) * min(1.0, 3 * t)
            x, z = x + math.cos(heading) * .5, z + math.sin(heading) * .5
            floor = self.y - 1 if ground is None else ground.get((math.floor(x + .5), math.floor(z + .5)))
            if floor is None:
                return
            w = r * (1 - t) ** .6 + .15
            self.stamp((x, floor + .5 + .3 * w + 2.4 * math.exp(-k / 5) - 2 * max(0.0, (t - .8) / .2), z), w, "x" if abs(math.cos(heading)) > .7 else "z")

    def brackets(self, y: int, r: float, n: int = 7, thick: float = .8) -> None:
        """Curved brackets that carry a deck at height y: they leave the trunk well below and reach under its rim, r from the middle."""
        for i in range(n):
            a, h = 360 / n * (i + .5) + self.twist * y, y - self.y
            (cx, cz), low = self.centre(h - .9 * r), self.girth(h - .9 * r) * .7
            at = lambda d, dy: (cx + math.cos(math.radians(a)) * d, y + dy, cz + math.sin(math.radians(a)) * d)  # noqa: B023,E731
            self.limb([at(low, -.95 * r), at(low + .12 * r, -.35 * r), at(r - .5, -2.2)], thick, .3, collar=.4)

    def crown(self, start: float = .6, spread: float = 15, boughs: int = 9, ground: Optional[Dict[Cell, int]] = None) -> None:
        """Roots, boughs that turn round the trunk from `start` (a share of the height) to the top, and their clouds of leaves."""
        for i, (a, _) in enumerate(self.ridges):
            self.root(a, self.r * (2.6 + 1.6 * self.rnd(i, 21)), ground, r=.55 + .16 * self.r)
        turn = 360 * self.rnd(22)
        for i in range(boughs):
            k = i / max(1, boughs - 1)
            far = spread * (1 - .55 * k) * (.85 + .3 * self.rnd(i, 23))
            self.bough(turn + 137.5 * i, self.height * (start + (.96 - start) * k), far, far * (.3 + .25 * self.rnd(i, 24)),
                       max(.6, .3 * self.r * (1 - .5 * k)), tuft=3 + .08 * spread)
        top = self.centre(self.height)
        self.cloud((top[0], self.y + self.height, top[1]), 3 + .1 * spread)

    def cloud(self, p, r: float) -> None:
        """A cloud of leaves, rounded above and flat below, with smaller lobes round it."""
        i = len(self.leaf)
        lobes = [(p[0], p[1] + .6, p[2], r)]
        for k in range(4):
            a, d = 1.57 * k + 6 * self.rnd(i, 12), r * (.55 + .35 * self.rnd(i, k, 13))
            lobes.append((p[0] + math.cos(a) * d, p[1] + 1.6 * self.rnd(i, k, 14) - .4, p[2] + math.sin(a) * d, r * (.5 + .2 * self.rnd(i, k, 15))))
        for cx, cy, cz, w in lobes:
            up, down = w * .55, w * .28
            for x in range(math.floor(cx - w - 1), math.ceil(cx + w + 1) + 1):
                for z in range(math.floor(cz - w - 1), math.ceil(cz + w + 1) + 1):
                    for y in range(math.floor(cy - down - 1), math.ceil(cy + up + 1) + 1):
                        d = math.hypot((x - cx) / (w + .35), (z - cz) / (w + .35), (y - cy) / ((up if y > cy else down) + .35))
                        if d <= 1 + .55 * (value_noise3(x, y, z, 2.4, self.seed) - .5) + .25 * (hash01(x, y, z, self.seed + 1) - .5):
                            self.leaf.add((x, y, z))

    def plant(self, b: Build, keep=(), bark: Sequence[str] = BARK, leaves: Sequence[str] = GOLD) -> None:
        """Into the build, except in the cells of `keep` and where something already stands. bark and leaves: from the light to the shade.
        Call it once for the bare trunk, build decks and houses, then add the crown and call it again."""
        keep, wood = set(keep), {}
        for p, (axis, lit) in self.wood.items():
            if p not in keep and physics.passable(b.get(*p)) or p[1] < self.y and p not in keep:
                v = lit + .4 * (value_noise3(p[0], p[1] * .4, p[2], 2.0, self.seed + 2) - .5)
                wood[p] = f"{_full(bark[0 if v > .46 else 1 if v > .1 or len(bark) < 3 else 2])}[axis={axis}]"
        b.blocks.update(wood)
        todo, seen = [p for p in self.wood if p in wood or "_wood" in b.get(*p)], set()    # leaves hold on to the wood, one to the next
        for x, y, z in todo:
            for q in ((x + 1, y, z), (x - 1, y, z), (x, y + 1, z), (x, y - 1, z), (x, y, z + 1), (x, y, z - 1)):
                if q in self.leaf and q not in seen and q not in wood and q not in keep and b.get(*q) == AIR:
                    seen.add(q)
                    todo.append(q)
        for x, y, z in sorted(seen):
            above = sum((x, y + k, z) in seen for k in (1, 2, 3, 4))
            v = above + 1.8 * (value_noise3(x, y, z, 3.0, self.seed + 3) - .5) + (0 if (x, y - 1, z) in seen else 1.2)
            b.blocks[(x, y, z)] = f"{_full(leaves[0 if v < 1.2 else min(1, len(leaves) - 1) if v < 3.4 else -1])}[persistent=true]"


def trunk(b: Build, x: float, y: int, z: float, height: int, girth: float, seed: int = 0, bark: Sequence[str] = BARK, **shape) -> Giant:
    """Only the trunk of a giant, planted at once: a column for halls and treeless heights. Returns the Giant."""
    t = Giant(x, y, z, height, girth, seed, **shape)
    t.grow_trunk()
    t.plant(b, bark=bark)
    return t


def giant(b: Build, x: float, y: int, z: float, height: int = 56, girth: float = 4, seed: int = 0, keep=(), ground: Optional[Dict[Cell, int]] = None,
          crown: float = .6, spread: float = 15, boughs: int = 9, bark: Sequence[str] = BARK, leaves: Sequence[str] = GOLD, plant: bool = True, **shape) -> Giant:
    """A giant tree made to be lived in: y is the first layer above the ground, girth the radius of its trunk, `crown` the share of the height
    where its boughs start, spread their length. Build the ways and the houses first and give their cells in `keep`
    (`Walks.clear`): the tree grows round them. plant=False: only on paper, to add boughs of your own before `plant`."""
    t = Giant(x, y, z, height, girth, seed, **shape)
    t.grow_trunk()
    t.crown(crown, spread, boughs, ground)
    if plant:
        t.plant(b, keep, bark, leaves)
    return t


# ---------------------------------------------------------------------------------------------- houses
def bower(b: Build, cx: int, y: int, cz: int, r: float = 5, doors: Sequence[float] = (90,), height: int = 4, bays: Optional[int] = None, wall: str = "pale_oak",
          frame: str = "stripped_dark_oak_log", roof: str = "dark_prismarine", rib: str = "waxed_oxidized_cut_copper", glass: Optional[str] = "glass",
          eaves: float = 2.4, pitch: float = 1.7, tip: Optional[str] = "lightning_rod", trunk: Optional[Giant] = None, floor=None) -> Set[Tuple[int, int, int]]:
    """A round elven house on a deck: slender posts, pointed windows between them, and a roof that sweeps down like a leaf and turns up at its
    edge. y: the first layer above the deck; r: the radius of its wall; doors: the angles of its open pointed doorways, 3 high; glass=None: an open
    pavilion. trunk: the Giant it is built round, whose bark is its inner wall and closes its roof. floor: another floor inside. Returns the cells it takes, rooms included: add them to the
    `keep` of the trees."""
    n = bays or max(6, round(2 * math.pi * r / 4.6))
    disc = set(_disc(cx, cz, r))
    ring = [c for c in disc if any((c[0] + i, c[1] + j) not in disc for i, j in _N4)]
    angle = lambda x, z: math.degrees(math.atan2(z - cz, x - cx))  # noqa: E731
    first = doors[0] if doors else 0
    ends = {i: first + 360 * (i + .5) / n for i in range(n)}
    posts = {min(ring, key=lambda c: (abs(_turn(angle(*c) - a)), c)) for a in ends.values()}
    mids = [first + 360 * i / n for i in range(n)]
    opened = {min(range(n), key=lambda i: abs(_turn(mids[i] - a))) for a in doors}
    planks, top = family(wall), y + height
    if floor is not None:
        fn = resolve(floor)
        for x, z in disc:
            if physics.name(b.get(x, y - 1, z)).endswith("planks"):             # not the steps of a ramp
                b.set(x, y - 1, z, fn(x, y - 1, z))
    for x, z in ring:
        if trunk is not None and "_wood" in b.get(x, y, z):
            continue
        i = min(range(n), key=lambda i: abs(_turn(mids[i] - angle(x, z))))
        off = abs(_turn(mids[i] - angle(x, z))) * math.pi * r / 180          # blocks from the middle of the bay
        half = math.pi * r / n
        for k in range(height + 1):
            if (x, z) in posts:
                s = f"{frame}[axis=y]"
            elif k == height:
                s = planks.block
            elif i in opened:
                s = AIR if off < half - .2 and (k < 3 or k == 3 and off < half * .45 and height > 3) else planks.block
            elif glass is None:
                s = f"{family(frame.replace('stripped_', '').replace('_log', '')).get('fence')}" if k == 0 else AIR if k < height - 1 or off < half * .5 else planks.block
            elif k == 0 or off > max(.9, half * .72) or k == height - 1 and off > half * .4:
                s = planks.block
            else:
                s = glass
            b.set(x, y + k, z, s)
    return _swept(b, cx, cz, top, r, eaves, pitch, roof, rib, n, first, tip, trunk, y)


def _swept(b: Build, cx, cz, y: int, r: float, eaves: float, pitch: float, roof: str, rib: str, n: int, first: float, tip, trunk, floor: int) -> Set[Tuple[int, int, int]]:
    """The roof: a height for every cell, low and turned up at the eaves, steep towards the point; a pale edge, and ribs over the posts of large ones."""
    far, fam, pale = r + eaves, family(roof), family(rib)
    inner = trunk.girth(y - trunk.y + pitch * r * .6) if trunk is not None else 0
    rise = pitch * (far - inner)

    def at(x, z):
        d, a = math.hypot(x - cx, z - cz), math.degrees(math.atan2(z - cz, x - cx))
        near = abs(_turn((a - first) * n - 180)) / 180                         # 0 over a post, 1 over the middle of a bay
        if d > far + .7 * (1 - near) ** 2 - .45:
            return None
        t = min(1.0, max(0.0, (far - d) / max(1.0, far - inner)))
        h = y + .5 + rise * t ** 1.75 + .9 * max(0.0, (d - r) / eaves) ** 2
        return round(2 * h), d * math.sin(math.radians(near * 180 / n)) < .5 and r >= 8 or d > far - 1.2

    m = math.ceil(far + 2)
    field = {(x, z): v for x in range(cx - m, cx + m + 1) for z in range(cz - m, cz + m + 1) for v in [at(x, z)] if v}
    field = {c: v for c, v in field.items() if sum((c[0] + i, c[1] + j) in field for i, j in _N4) > 1}
    for (x, z), (half, edge) in field.items():
        around = [field[c][0] for c in ((x + i, z + j) for i, j in _N4) if c in field]
        kind, top = pale if edge else fam, (half + 1) // 2 - 1
        dx, dz = cx - x, cz - z
        up = ((dx > 0) - (dx < 0), 0) if abs(dx) >= abs(dz) else (0, (dz > 0) - (dz < 0))
        climbs = field.get((x + up[0], z + up[1]), (half,))[0] - half
        for yy in range(min(top, (min(around, default=half) + 1) // 2 - 1), top + 1):
            if "_wood" in b.get(x, yy, z):
                continue
            s = kind.block
            if yy == top and climbs >= 2 and field.get((x - up[0], z - up[1]), (0,))[0] < half and up != (0, 0):
                s = f"{kind.get('stairs')}[facing={'east' if up[0] > 0 else 'west' if up[0] < 0 else 'south' if up[1] > 0 else 'north'}]"
            elif yy == top and half % 2:
                s = f"{kind.get('slab')}[type=bottom]"
            b.set(x, yy, z, s)
    if trunk is None and tip:
        h = (field[(cx, cz)][0] + 1) // 2
        b.set(cx, h - 1, cz, pale.block)
        b.set(cx, h, cz, f"{tip}[facing=up]" if tip == "lightning_rod" else tip)
    return {(x, yy, z) for (x, z), (half, _) in field.items() for yy in range(floor, half // 2 + 2)}
