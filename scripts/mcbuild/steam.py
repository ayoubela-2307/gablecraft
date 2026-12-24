"""Steam and copper: cog wheels, clocks, pipes, factory chimneys and airships, for steampunk works, clock towers, stations and mills.

The copper is waxed: plain copper turns green by itself in the game. Nothing here moves: the wheels are for the eye.
"""
import math
from typing import NamedTuple, Optional, Sequence, Tuple

from .blockstate import AIR
from .build import Build
from .elements import DIRS
from .families import family
from .material import resolve
from .transform import rotate_state

Cell = Tuple[int, int, int]
_QUARTERS = {"south": 0, "west": 1, "north": 2, "east": 3}
_COPPER = {"plate": "waxed_copper_block", "dull": "waxed_exposed_copper", "roof": "waxed_weathered_cut_copper", "chain": "waxed_copper_chain",
           "lamp": "waxed_copper_lantern", "rod": "waxed_lightning_rod"}


def _side(facing: str) -> Tuple[int, int]:
    if facing not in _QUARTERS:
        raise ValueError("facing must be north, south, east or west")
    dx, dz = DIRS[facing]
    return dx, dz


def _plane(axis: str, x: int, y: int, z: int):
    """(u, v) in the plane square to `axis` -> the cell."""
    try:
        return {"z": lambda u, v: (x + u, y + v, z), "x": lambda u, v: (x, y + v, z + u), "y": lambda u, v: (x + u, y, z + v)}[axis]
    except KeyError:
        raise ValueError("axis must be 'x', 'y' or 'z'") from None


def gear(b: Build, x: int, y: int, z: int, axis: str = "z", radius: float = 4, spec="waxed_cut_copper", tooth=None, teeth: Optional[int] = None,
         spokes: int = 4, hub="gold_block", rim: float = 1.2, turn: float = 0.0) -> int:
    """A cog wheel one block thick, (x, y, z) in its middle; it turns around `axis` ("y": it lies flat, in a floor for instance).
    radius: to the foot of the teeth, which stand one block out. teeth: how many (default: as many as fit). spokes=0 leaves it open, hub=None too:
    a ring round a window. turn: a part of a tooth, to mesh two wheels: their centres are radius + radius + 1 apart."""
    at, count = _plane(axis, x, y, z), max(6, round(math.pi * radius / 1.9)) if teeth is None else teeth
    if radius < 1 or count < 4 or spokes < 0 or rim <= 0:
        raise ValueError("a gear needs a radius of 1 or more, 4 teeth or more and a rim")
    body, tip = resolve(spec), resolve(tooth if tooth is not None else spec)
    middle = resolve(hub) if hub is not None else None
    n, reach = 0, int(radius) + 2
    for u in range(-reach, reach + 1):
        for v in range(-reach, reach + 1):
            d, a, cell, fill = math.hypot(u, v), math.atan2(v, u), at(u, v), None
            if radius + .35 - rim < d <= radius + .35:
                fill = body
            elif radius + .35 < d <= radius + 1.35:
                if (a / (2 * math.pi) * count + .25 - turn) % 1 < .5:
                    fill = tip
            elif middle is not None and d <= max(.5, radius * .24):
                fill = middle
            elif spokes and d <= radius:
                step = 2 * math.pi / spokes
                off = (a - turn * 2 * math.pi / count + step / 2) % step - step / 2
                if abs(math.sin(off) * d) <= .55 and math.cos(off) > 0:
                    fill = body
            if fill is not None:
                b.set(*cell, fill(*cell))
                n += 1
    return n


def clock(b: Build, x: int, y: int, z: int, facing: str = "south", radius: int = 4, hour: int = 10, minute: int = 10, dial="smooth_quartz",
          ring="waxed_cut_copper", hand="polished_blackstone", mark=None, hub="waxed_copper_block") -> int:
    """A clock set in a wall, (x, y, z) in the middle of its dial, in the wall itself; `facing` is the outside of the wall. The ring stands one block
    out. It shows hour:minute (it does not run). A tower wants four, radius 4 on a wall 11 wide."""
    dx, dz = _side(facing)
    if radius < 3:
        raise ValueError("a clock needs a radius of 3 or more: below that its hands cannot be read")
    if not (0 <= hour <= 24 and 0 <= minute < 60):
        raise ValueError("hour goes from 0 to 24 and minute from 0 to 59")
    right = (dz, -dx)                                # for someone who looks at it
    cells = {}

    def put(u, v, spec, out=0):
        p = (x + right[0] * u + dx * out, y + v, z + right[1] * u + dz * out)
        cells[p] = resolve(spec)(*p)

    for u in range(-radius - 1, radius + 2):
        for v in range(-radius - 1, radius + 2):
            d = math.hypot(u, v)
            if d <= radius + .35:
                quarter = d > radius - .65 and (u == 0) != (v == 0)
                put(u, v, (mark if mark is not None else hand) if quarter else dial)
            elif d <= radius + 1.35:
                put(u, v, ring)
                put(u, v, ring, 1)
    for part, length in (((hour + minute / 60) / 12, max(2, radius - 2)), (minute / 60, radius - 1)):
        a = math.pi / 2 - part * 2 * math.pi
        for k in range(1, 2 * length + 1):
            put(round(math.cos(a) * k / 2), round(math.sin(a) * k / 2), hand)
    put(0, 0, hub)
    for p, s in cells.items():
        b.set(*p, s)
    return len(cells)


def pipe(b: Build, points: Sequence[Cell], spec="waxed_copper_block", joint="waxed_exposed_copper", thin: bool = False) -> int:
    """A pipe through `points`, each leg along x, y or z, with a joint at both ends, at each bend and every 6 blocks. thin=True: a tube of lightning
    rods instead, for gauges, handrails and what runs along a boiler."""
    points = [tuple(p) for p in points]
    if len(points) < 2 or any(sum(p != q for p, q in zip(one, two)) != 1 for one, two in zip(points, points[1:])):
        raise ValueError("a pipe needs two points or more, and each leg must follow x, y or z")
    names = {(1, 0, 0): "east", (-1, 0, 0): "west", (0, 1, 0): "up", (0, -1, 0): "down", (0, 0, 1): "south", (0, 0, -1): "north"}
    tube, knot, cells = resolve(spec), resolve(joint), {}
    for one, two in zip(points, points[1:]):
        step, length = tuple((q > p) - (q < p) for p, q in zip(one, two)), max(abs(q - p) for p, q in zip(one, two))
        for k in range(length + 1):
            p = tuple(a + k * s for a, s in zip(one, step))
            if thin:
                cells[p] = f"{_COPPER['rod']}[facing={names[step]}]"
            else:
                cells[p] = (knot if k in (0, length) or k % 6 == 0 else tube)(*p)
    for p, s in cells.items():
        b.set(*p, s)
    return len(cells)


def smokestack(b: Build, x: int, z: int, y0: int, y1: int, radius: float = 3, top: Optional[float] = None, spec="bricks", band="waxed_cut_copper",
               cap="polished_blackstone_bricks", smoke: bool = True) -> int:
    """A round factory chimney from y0 to y1 that narrows from `radius` to `top`, with a thicker foot, copper bands and a crown. smoke=True hides
    signal campfires in its mouth: the smoke rises 24 blocks. Solid inside, so no monster lives there. Two of unequal height look better than one."""
    if top is None:
        top = max(1.5, radius * .65)
    if radius < 2 or not 1 <= top <= radius:
        raise ValueError("a smokestack needs a radius of 2 or more, and a top between 1 and its radius")
    if y1 - y0 < 12:
        raise ValueError("a smokestack is at least 12 blocks high (elements.chimney makes small ones)")
    wall, ring, crown = resolve(spec), resolve(band), resolve(cap)
    n, reach = 0, int(radius) + 2
    for y in range(y0, y1 + 1):
        left, r = y1 - y, radius + (top - radius) * (y - y0) / (y1 - y0)
        r += .8 if y - y0 < 4 else 1 if left in (1, 2) else .5 if left == 3 else 0
        fill = crown if left <= 2 else ring if left in (9, 10) or (y - y0) % 14 == 13 and left > 12 else wall
        for u in range(-reach, reach + 1):
            for v in range(-reach, reach + 1):
                d, p = math.hypot(u, v), (x + u, y, z + v)
                if d > r + .2:
                    continue
                s = fill(*p)
                if smoke and d <= top - .95 and left <= 4:
                    s = {4: "hay_block[axis=y]", 3: "campfire[facing=north,lit=true,signal_fire=true]"}.get(left, AIR)
                elif left <= 1 and d <= r - 1.15:                     # the mouth
                    s = AIR
                b.set(*p, s)
                n += s != AIR
    return n


class Airship(NamedTuple):
    """What airship() returns: where one stands at the gate of each rail (`port` is the left side when one looks at the bow), behind the wheel, and
    the middle of the balloon."""
    port: Cell
    starboard: Cell
    helm: Cell
    balloon: Cell


def airship(b: Build, x: int, y: int, z: int, facing: str = "south", length: int = 60, radius: Optional[float] = None, canvas="smooth_sandstone",
            stripe="red_wool", metal: str = "waxed_cut_copper", wood: str = "spruce", frame: str = "dark_oak", emblem="gold_block") -> Airship:
    """An airship: a striped balloon with ribs and tail fins, and under it a wooden ship with a cabin, a hold, an engine and three propellers.
    (x, y, z): the middle of the floor of its deck; the bow looks to `facing`. length: of the balloon, 52 to 100; radius: of the balloon (length / 7).
    It is about 2 * radius + 13 high, from 6 below the deck. canvas, stripe, emblem: any blocks (emblem=None: no cog on its sides); metal: a family
    with slabs ("polished_andesite" for a game older than 1.21.9). Moor it to a tower: a gangway 5 long from the gate at `port` or `starboard`."""
    _side(facing)
    if not 52 <= length <= 100:
        raise ValueError("an airship is 52 to 100 long")
    r = length / 7 if radius is None else radius
    if not length / 10 <= r <= length / 4:
        raise ValueError("the radius of the balloon goes from a tenth to a quarter of its length")
    parts = _COPPER if "copper" in metal else {"plate": metal, "dull": metal, "roof": metal, "chain": "iron_chain", "lamp": "lantern", "rod": "end_rod"}
    ship = _Ship(length, r, dict(parts, metal=metal), canvas, stripe, emblem, wood, frame)
    turns = _QUARTERS[facing]

    def place(p: Cell) -> Cell:
        px, py, pz = p
        for _ in range(turns):
            px, pz = -pz, px
        return x + px, y + py, z + pz

    for p, s in ship.part.blocks.items():
        b.set(*place(p), rotate_state(s, turns))
    return Airship(place((3, 1, 0)), place((-3, 1, 0)), place((0, 1, ship.stern + 11)), place((0, ship.mid, 0)))


class _Ship:
    """The airship with its bow to the south and the middle of its deck at (0, 0, 0)."""

    def __init__(self, length, r, metal, canvas, stripe, emblem, wood, frame):
        self.part, self.r, self.metal = Build("airship"), r, metal
        self.nose, self.tail = round(length * .48), length - 1 - round(length * .48)
        self.stern, self.bow, self.mid = -round(length * .25), round(length * .2), int(r + 6.5)
        self.planks, self.dark, self.frame = family(wood).block, family(frame).block, frame
        self._balloon(canvas, stripe, emblem)
        self._hull()
        self._cabin()
        self._deck()
        self._engines()

    def _at(self, name, **props):
        return self.metal[name] + ("[" + ",".join(f"{k}={v}" for k, v in props.items()) + "]" if props else "")

    def _girth(self, k: int) -> float:
        """Radius of the balloon at k blocks from the middle, towards the bow."""
        if k >= 0:
            return self.r * max(0, 1 - (k / (self.nose + .4)) ** 2.5) ** .5
        return self.r * max(0, 1 - (-k / (self.tail + .4)) ** 1.8) ** .85

    def _balloon(self, canvas, stripe, emblem):
        b, mid, n = self.part, self.mid, int(self.r) + 1
        cloth, line = resolve(canvas), resolve(stripe)
        inside = lambda x, y, z: -self.tail <= z <= self.nose and math.hypot(x, y - mid) <= self._girth(z)       # noqa: E731
        near = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))
        for z in range(-self.tail, self.nose + 1):
            for x in range(-n, n + 1):
                for y in range(mid - n, mid + n + 1):
                    if not inside(x, y, z) or all(inside(x + i, y + j, z + k) for i, j, k in near):
                        continue
                    gore = int((math.atan2(y - mid, x) / (2 * math.pi) * 16 + .5) % 16)
                    s = line(x, y, z) if gore % 4 == 2 else cloth(x, y, z)
                    if z % 11 == 0 and self._girth(z) > self.r * .45:
                        s = self.metal["metal"]
                    if z >= self.nose - 3:
                        s = self.metal["plate"]
                    if z <= 2 - self.tail:
                        s = self.metal["dull"]
                    if emblem is not None and abs(x) > self.r * .6:
                        d, a = math.hypot(z - 6, y - mid), math.atan2(y - mid, z - 6)
                        if d <= 4.6:
                            cog = 1 < d <= 2.7 or 1 < d <= 3.9 and (a / (2 * math.pi) * 8 + .25) % 1 < .5
                            s = resolve(emblem)(x, y, z) if cog else "brown_wool"
                    b.set(x, y, z, s)
        b.set(0, mid, self.nose + 1, self.metal["metal"])
        b.set(0, mid, self.nose + 2, self._at("rod", facing="south"))
        foot = -self.tail - 2
        for ux, uy in ((0, 1), (0, -1), (-1, 0), (1, 0)):                                         # tail fins
            for z in range(foot, foot + 15):
                reach = int(self.r + 1 - (2 if uy < 0 else 0) - self.r * max(0, (z - foot) / 14 - .25))
                for k in range(reach + 1):
                    p = (ux * k, mid + uy * k, z)
                    if not inside(*p):
                        b.set(*p, self.metal["metal"] if k == reach or z == foot else line(*p) if (z + k) % 7 else cloth(*p))

    def _half(self, z: int) -> float:
        """Half the width of the deck."""
        if z > self.bow - 8:
            return 3.4 * max(0, 1 - ((z - self.bow + 8) / 9.2) ** 2) ** .5
        return min(3.4, 2.6 + .16 * (z - self.stern))

    def _hull(self):
        b, stern, bow = self.part, self.stern, self.bow
        hold = range(stern + 11, bow - 8)
        for z in range(stern, bow + 1):
            for i, less in enumerate((0, 0, .7, 1.6, 2.8)):
                w = self._half(z) - less * (1 + .1 * max(0, z - 2))
                for x in range(-4, 5):
                    if w < 0 or abs(x) > w + .1:
                        continue
                    rim = abs(x) > w - .9 or z in (stern, bow)
                    s = self.planks
                    if i == 4:
                        s = self.metal["dull"]
                    elif rim and i in (1, 2):
                        s = self.dark if i == 1 else f"stripped_{self.frame}_log[axis=z]"
                    elif i in (1, 2) and z in hold:
                        s = AIR
                    b.set(x, -i, z, s)
            edge, up = int(self._half(z) + .1), 0 if z < bow - 6 else 1 if z < bow - 2 else 2
            for x in {-edge, edge} if z not in (stern, bow) else range(-edge, edge + 1):
                for y in range(1, 1 + up):
                    b.set(x, y, z, self.planks)
                b.set(x, 1 + up, z, f"{self.frame}_slab[type=bottom]" if up else f"{self.frame}_fence")
        for x, side in ((3, "east"), (-3, "west")):
            b.set(x, 1, 0, f"{self.frame}_fence_gate[facing={side}]")
        for k in range(5):
            b.set(0, 2 + k // 2, bow + 1 + k, f"stripped_{self.frame}_log[axis=z]")
        first = hold[0]                                                                           # the way down to the hold
        b.set(-1, 0, first, f"{self.frame}_trapdoor[facing=south,half=top]")
        for y in (-1, -2):
            b.set(-1, y, first, "ladder[facing=south]")
        b.set(1, -2, first, "barrel[facing=up]")
        b.set(1, -1, first, self._at("lamp", hanging="false"))
        for z in (hold[-1], hold[-1] - 1):
            b.set(0, -2, z, "barrel[facing=up]")
            b.set(1, -2, z, "barrel[facing=north]")
        b.set(0, -1, hold[-1], self._at("lamp", hanging="false"))

    def _cabin(self):
        b, z0, z1 = self.part, self.stern + 2, self.stern + 9
        post = f"stripped_{self.frame}_log[axis=y]"
        for x in range(-2, 3):
            for z in range(z0, z1 + 1):
                if abs(x) < 2 and z0 < z < z1:
                    continue
                corner = abs(x) == 2 and z in (z0, z0 + 3, z1)
                for y in (1, 2, 3):
                    glass = y == 2 and not corner and (abs(x) == 2 or z == z0)
                    b.set(x, y, z, "glass_pane" if glass else post if corner else self.planks)
        roof = family(self.metal["roof"])
        for x in range(-3, 4):
            for z in range(z0 - 1, z1 + 2):
                b.set(x, 4, z, roof.block if abs(x) < 2 and z0 < z < z1 else f"{roof.slab}[type=bottom]")
        for y, half in ((1, "lower"), (2, "upper")):
            b.set(0, y, z1, f"{self.frame}_door[facing=north,half={half}]")
        b.set(1, 1, z0 + 2, "red_bed[facing=north,part=foot]")
        b.set(1, 1, z0 + 1, "red_bed[facing=north,part=head]")
        b.set(-1, 1, z0 + 1, "cartography_table")
        b.set(-1, 1, z0 + 2, "barrel[facing=up]")
        b.set(-1, 2, z0 + 2, "candle[candles=2,lit=true]")
        b.set(-1, 1, z0 + 5, "chest[facing=east]")
        b.set(1, 1, z0 + 5, "bookshelf")
        b.set(0, 3, z0 + 4, self._at("lamp", hanging="true"))

    def _deck(self):
        b, stern, bow = self.part, self.stern, self.bow
        b.set(0, 1, stern + 12, f"stripped_{self.frame}_log[axis=y]")                             # the wheel
        b.set(0, 2, stern + 12, f"{self.frame}_trapdoor[facing=south,half=bottom,open=true]")
        b.fill(-1, 1, bow - 8, 1, 1, bow - 6, self.metal["metal"])                                # the engine
        b.set(0, 1, bow - 9, "blast_furnace[facing=north,lit=false]")
        b.set(0, 2, bow - 7, self.metal["plate"])
        b.set(0, 3, bow - 7, self._at("rod", facing="up"))
        b.set(2, 1, 2, "barrel[facing=up]")
        b.set(2, 2, 2, self._at("lamp", hanging="false"))
        for z in (stern + 4, stern + 11, bow - 9):                                                # lamps under the keel
            y = next(y for y in range(-5, 1) if b.get(0, y + 1, z) != AIR)
            b.set(0, y, z, self._at("chain", axis="y"))
            b.set(0, y - 1, z, self._at("lamp", hanging="true"))
        for z in (stern + 2, stern + 6, stern + 10, 2, bow - 6, bow - 3):                         # the ropes that carry the ship
            for x in (-int(self._half(z) + .1), int(self._half(z) + .1)):
                top = next(y for y in range(5, self.mid) if b.get(x, y, z) != AIR)
                for y in range(2, top):
                    if b.get(x, y, z) == AIR:
                        b.set(x, y, z, self._at("chain", axis="y"))

    def _propeller(self, x, y, z, r, turn):
        b = self.part
        for u in range(-r - 1, r + 2):
            for v in range(-r - 1, r + 2):
                d = math.hypot(u, v)
                a = (math.atan2(v, u) - turn) % (math.pi / 2)
                if .6 < d <= r + .3 and abs(math.sin(min(a, math.pi / 2 - a)) * d) < .62:
                    b.set(x + u, y + v, z, self.metal["metal"] if d > r - .7 else self.planks)
        b.set(x, y, z, self.metal["plate"])

    def _engines(self):
        b, stern = self.part, self.stern
        b.set(0, -1, stern - 1, self.metal["dull"])
        self._propeller(0, -1, stern - 2, 4, .3)
        for side in (-1, 1):
            for k in (4, 5, 6):
                b.set(side * k, -1, stern + 5, self.dark)
            for z in range(stern + 3, stern + 9):
                for u, v in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
                    b.set(side * 7 + u, v - 1, z, self.metal["dull" if z in (stern + 3, stern + 8) else "plate"])
            b.set(side * 7, 1, stern + 6, self._at("rod", facing="up"))
            b.set(side * 7, -1, stern + 9, self.metal["metal"])
            self._propeller(side * 7, -1, stern + 2, 3, .78)
