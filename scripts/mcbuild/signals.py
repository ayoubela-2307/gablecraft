"""Redstone that sounds or flashes, inside a build: a noise machine, an alarm, lights that blink for ever, and the lines
between them. Tested in the real game. See references/machines.md.

    c = signals.Circuit(b)                       # draw everything first
    row = signals.noise(c, 10, -5, 0, "east")
    c.add(...)                                   # the lever and its block
    c.line((1, 1, 0), (1, -3, 4), row.start)     # corner by corner, from the lever to the machine: repeaters are set for you
    c.done()                                     # lays the dust, refuses a line that dies on the way, remembers it all
"""
from collections import deque
from typing import Dict, Iterable, List, Optional, Set, Tuple

from .blockstate import normalize, parse_state
from .build import AIR, Build
from .connect import is_full
from .machines import OPPOSITE, SIDES, _repeater, _short, dust, movable
from .transform import rotate_state

Pos = Tuple[int, int, int]
_EAST = {"east": 0, "south": 1, "west": 2, "north": 3}       # turns of a drawing that goes east
_WIRE = "wire"
_TAPS = ("redstone_lamp", "note_block", "bell")              # what takes its power from a block beside it
_REACH = 13                                                  # cells of dust after a repeater, two to spare
_AROUND = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))


def _add(p, d):
    return (p[0] + d[0], p[1] + d[1], p[2] + d[2])


def _turn(i, k, q):
    for _ in range(q % 4):
        i, k = -k, i
    return i, k


class Part:
    """What noise(), alarm(), busy() and blinkers() return. start: the cell where the line that feeds it ends; end: the cell
    where a line leaves it; voices, lamps: what sounds or lights up; cells: all of it."""

    def __init__(self, cells, start=None, end=None, voices=(), lamps=()):
        self.cells, self.start, self.end, self.voices, self.lamps = cells, start, end, list(voices), list(lamps)


class Circuit:
    """A circuit being drawn. Dust takes its shape from what stands beside it, so nothing works before done()."""

    def __init__(self, b: Build, on: str = "stone"):
        self.b, self.on = b, on
        self.cells: Set[Pos] = set()
        self._dust: List[Pos] = []
        self._lines: List[List[Pos]] = []
        self._notes: Dict[Pos, Set[Pos]] = {}               # what sounds, and the machine that may play it

    def _take(self, cells: Iterable[Pos]):
        cells = list(cells)
        for p in cells:
            if p in self.cells:
                raise ValueError(f"two parts of the circuit in one cell: {p}")
        self.cells.update(cells)

    def add(self, cells: Iterable[Pos]) -> None:
        """Blocks already in the build that belong to the circuit: a lever and its block, a lamp beside the block under a line."""
        self._take(set(map(tuple, cells)))

    def part(self, drawing: Dict[Pos, str], x: int, y: int, z: int, turns: int = 0) -> Dict[Pos, Pos]:
        """Lay a drawing {(i, j, k): block or "wire"} turned clockwise; returns where each cell went."""
        where = {}
        for (i, j, k) in drawing:
            a, c = _turn(i, k, turns)
            where[i, j, k] = (x + a, y + j, z + c)
        self._take(where.values())
        for q, p in where.items():
            if drawing[q] == _WIRE:
                self._dust.append(p)
            else:
                self.b.set(*p, rotate_state(normalize(drawing[q]), turns % 4) if turns % 4 else drawing[q])
        return where

    def lever(self, x: int, y: int, z: int, going: str = "south", block: str = "red_concrete", facing: str = "north") -> Pos:
        """A lever on a plain block that stands on the floor (a desk, a pillar), its wire hidden under that floor. Returns the
        cell, two lower and two away towards `going`, where the line begins. facing: the way it lies."""
        if not movable(normalize(block)):
            raise ValueError(f"a lever that must send its power stands on a plain full block, not {block}")
        dx, dz = SIDES[going]
        self.part({(0, 1, 0): f"minecraft:lever[face=floor,facing={facing},powered=false]", (0, 0, 0): normalize(block), (0, -1, 0): _WIRE, (0, -2, 0): normalize(self.on),
                   (dx, -2, dz): _repeater(going)}, x, y, z)
        return (x + 2 * dx, y - 2, z + 2 * dz)

    def line(self, *corners: Pos) -> List[Pos]:
        """Dust from corner to corner, in the direction the power goes; it may climb or go down one block a step. Start it
        beside what feeds it. Repeaters come by themselves, never where another line begins or where a lamp is fed."""
        cells = [tuple(corners[0])]
        for q in corners[1:]:
            p = cells[-1]
            d = [b - a for a, b in zip(p, q)]
            n = max(abs(d[0]), abs(d[2]))
            if d[0] and d[2] or not n or abs(d[1]) not in (0, n):
                raise ValueError(f"from {p} to {tuple(q)}: a line goes straight, flat or one up or down a step; add a corner")
            cells += [tuple(a + (m * v) // n for a, v in zip(p, d)) for m in range(1, n + 1)]
        self._take(cells)
        self._lines.append(cells)
        return cells

    def _straight(self, line, i, wires) -> Optional[str]:
        """The way a repeater would point in the i-th cell of a line; None where there can be none."""
        if not 0 < i < len(line) - 1:
            return None
        a, p, q = line[i - 1:i + 2]
        d = (p[0] - a[0], p[2] - a[2])
        if d != (q[0] - p[0], q[2] - p[2]) or not a[1] == p[1] == q[1]:
            return None
        for dx, dz in SIDES.values():
            beside = (p[0] + dx, p[1], p[2] + dz)
            if beside not in (a, q) and (beside in self.cells or {_add(beside, (0, 1, 0)), _add(beside, (0, -1, 0))} & wires):
                return None
        if any(_add(_add(p, (0, -1, 0)), d6) in self.cells and _short(self.b.get(*_add(_add(p, (0, -1, 0)), d6))) in _TAPS for d6 in _AROUND):
            return None
        return next(s for s, v in SIDES.items() if v == d)

    def _players(self, v: Pos) -> Iterable[Pos]:
        """The wires and repeaters that give their power to a note, or to a full block that touches it."""
        for q in [v] + [_add(v, d) for d in _AROUND]:
            if q != v and (not is_full(self.b.get(*q)) or "glass" in self.b.get(*q)):
                continue
            for d in _AROUND[2:3] + tuple((dx, 0, dz) for dx, dz in SIDES.values()):
                p = _add(q, d)
                n, props = parse_state(self.b.get(*p))
                if n == "minecraft:redstone_wire" and (d[1] or props.get(OPPOSITE[_side_of(d)], "none") != "none"):
                    yield p
                elif n == "minecraft:repeater" and not d[1] and props["facing"] == _side_of(d):
                    yield p

    def done(self) -> Dict[Pos, str]:
        """Lay the dust, the repeaters and what holds them; remember the machine. Raises ValueError where no power can reach."""
        b, wires = self.b, set(self._dust).union(*self._lines)
        for line in self._lines:
            last = None
            while len(line) - 1 - (last or 0) > 6:          # it arrives with power to spare
                far = range(last + _REACH, last, -1) if last is not None else range(1, _REACH)
                i, way = next(((i, w) for i in far for w in [self._straight(line, i, wires)] if w), (None, None))
                if i is None:
                    break
                b.set(*line[i], _repeater(way))
                wires.discard(line[i])
                last = i
        held = {}
        for p in self.cells:
            below = _add(p, (0, -1, 0))
            if p in wires or _short(b.get(*p)) in ("repeater", "comparator"):
                if below not in self.cells and not is_full(b.get(*below)):
                    b.set(*below, self.on)
                held[below] = b.get(*below)
        dust(b, sorted(wires), self.on)
        lost = starved(b, self.cells)
        if lost:
            raise ValueError(f"no power reaches {', '.join(map(str, lost[:6]))}{' ...' if len(lost) > 6 else ''}: begin the line beside what feeds "
                             "it, and leave it a straight cell, with nothing beside it, every 13 for a repeater")
        played = [(p, v) for v, own in self._notes.items() for p in self._players(v) if p not in own]
        if played:
            raise ValueError(f"the wire at {played[0][0]} plays the note at {played[0][1]} in passing: move that line one block away from the machine")
        cells = {**held, **{p: b.get(*p) for p in self.cells}}
        b.machines.append(cells)
        return cells


def _side_of(d) -> str:
    return next(s for s, v in SIDES.items() if v == (d[0], d[2]))


def starved(b: Build, cells: Iterable[Pos]) -> List[Pos]:
    """The dust, repeaters, lamps and notes among `cells` that no power reaches even when everything before them is on: dust
    carries 15 cells, no more."""
    cells = set(cells)
    names = {p: _short(b.get(*p)) for p in cells}
    wires = {p for p, n in names.items() if n == "redstone_wire"}
    lit: Dict[Pos, int] = {}
    todo, powered = deque(), set()

    def solid(p):
        return is_full(b.get(*p)) and "glass" not in b.get(*p)

    def give(p, v):
        if p in wires and v > lit.get(p, 0):
            lit[p] = v
            todo.append(p)

    def strong(q):                                          # a block with full power gives it to all the dust around it
        powered.add(q)
        for d in _AROUND:
            give(_add(q, d), 15)

    for p, n in names.items():
        if n in ("repeater", "comparator"):
            dx, dz = SIDES[OPPOSITE[parse_state(b.get(*p))[1]["facing"]]]
            q = _add(p, (dx, 0, dz))
            strong(q) if solid(q) else give(q, 15)
            powered.add(q)
        elif n in ("redstone_torch", "redstone_wall_torch"):
            strong(_add(p, (0, 1, 0)))
            for dx, dz in SIDES.values():
                give(_add(p, (dx, 0, dz)), 15)
                powered.add(_add(p, (dx, 0, dz)))
        elif n == "lever":
            props = parse_state(b.get(*p))[1]
            dx, dz = SIDES[OPPOSITE[props["facing"]]]
            strong(_add(p, {"floor": (0, -1, 0), "ceiling": (0, 1, 0)}.get(props["face"], (dx, 0, dz))))
        if n in ("lever", "redstone_block"):
            for d in _AROUND:
                give(_add(p, d), 15)
    while todo:
        p = todo.popleft()
        v, under = lit[p] - 1, _add(p, (0, -1, 0))
        powered.update({p, under})
        if v < 1:
            continue
        for dx, dz in SIDES.values():
            q = _add(p, (dx, 0, dz))
            give(q, v)
            if not solid(_add(p, (0, 1, 0))):
                give(_add(q, (0, 1, 0)), v)
            if not solid(q):
                give(_add(q, (0, -1, 0)), v)
    out = []
    for p, n in names.items():
        if n == "redstone_wire" and p not in lit:
            out.append(p)
        elif n == "repeater":
            dx, dz = SIDES[parse_state(b.get(*p))[1]["facing"]]
            if _add(p, (dx, 0, dz)) in wires - set(lit):
                out.append(p)
        elif n in _TAPS and p not in powered and not any(_add(p, d) in powered for d in _AROUND):
            out.append(p)
    return sorted(out)


# --- drawings: they go east, i=0 is where the power comes in ------------------------------------------
def _comparator():
    return "minecraft:comparator[facing=west,mode=subtract,powered=false]"


def _clock(j, k0, loop, always):
    """A comparator that takes its own beat away. It beats while it is fed, or for ever; its beat leaves at i=3. loop: the
    delays of the way back, two by two."""
    p = {(0, j, k0): "minecraft:redstone_block" if always else _repeater("east"), (1, j, k0): _comparator(), (2, j, k0): _WIRE, (3, j, k0): _repeater("east")}
    for n, (down, up) in enumerate(loop, 1):
        p[2, j, k0 + n] = _repeater("south", down) if down else _WIRE
        p[1, j, k0 + n] = _repeater("north", up) if up else _WIRE
    p[1, j, k0 + len(loop) + 1] = p[2, j, k0 + len(loop) + 1] = _WIRE
    if always:                                              # saved lit, it goes out in the dark: the change that starts the clock after a paste
        p[1, j + 1, k0] = "minecraft:daylight_detector[inverted=false,power=15]"
    return p


_UNDER = {"bit": "emerald_block", "iron_xylophone": "iron_block", "xylophone": "bone_block", "chime": "packed_ice", "bell": "gold_block", "cow_bell": "soul_sand",
          "didgeridoo": "pumpkin", "flute": "clay", "pling": "glowstone"}
_HEAD = {"dragon": "dragon_head", "creeper": "creeper_head", "piglin": "piglin_head"}
_VOICES = ((("bit", 24), ("bit", 23), ("pling", 24), ("bit", 23)),
           (("bit", 18), ("dragon", 0), ("bit", 17), ("iron_xylophone", 24)),
           (("flute", 24), ("bit", 12), ("creeper", 0), ("cow_bell", 24)),
           (("didgeridoo", 1), ("ring", 0), ("chime", 23), ("piglin", 0)))


def noise(c: Circuit, x: int, y: int, z: int, going: str = "east", long: int = 4) -> Part:
    """A machine that makes an unbearable noise as long as it is fed: four rows of clashing notes, bells, a dragon, a creeper and
    a piglin, ten strikes a second. 7 + long blocks along `going`, 12 across (one on the left of (x, y, z), ten on its right), 3 high.
    Bury it or box it in: it is heard 48 blocks away through any wall. Minecraft 1.20 or later."""
    if not 1 <= long <= 8:
        raise ValueError("long: 1 to 8 notes on each side of a row")
    p, voices = _clock(2, 0, [(0, 1)], False), []
    for k in range(10):                                     # each row strikes 2 ticks after the one before. Only repeaters of one
        p[4, 2, k] = _repeater("south") if k % 3 == 1 else _WIRE     # step: a slower one stays lit when the beat is 4 on, 4 off
    for r in range(4):
        k = 3 * r
        p[5, 2, k], p[6, 2, k] = _repeater("east"), _WIRE
        for i in range(7, 7 + long):
            p[i, 2, k] = _WIRE
            for side, m in ((-1, i - 7), (1, i - 5)):
                what, tone = _VOICES[r][m % 4]
                at = (i, 1, k + side)
                voices.append(at)
                p[i, 0, k + side] = "minecraft:" + _UNDER.get(what, "smooth_stone")
                p[i, 2, k + side] = f"minecraft:{_HEAD[what]}[powered=false,rotation={0 if side < 0 else 8}]" if what in _HEAD else AIR
                p[at] = "minecraft:bell[attachment=floor,facing=north,powered=false]" if what == "ring" else \
                    f"minecraft:note_block[instrument={what if what in _UNDER else 'harp'},note={tone},powered=false]"
    where = c.part(p, x, y, z, _way(going))
    c._notes.update({where[v]: set(where.values()) for v in voices})
    return Part(set(where.values()), start=_at(x, y, z, going, -1, 2, 0), voices=[where[v] for v in voices])


def alarm(c: Circuit, x: int, y: int, z: int, going: str = "east") -> Part:
    """A slow beat for red lamps, as long as it is fed: 1.2 seconds. Three blocks across on the right of (x, y, z), 4 long, 1 high.
    Bring a line to `.start`, take another from `.end` along the lamps: a lamp lights up beside the block under the dust."""
    where = c.part(_clock(0, 0, [(4, 1)], False), x, y, z, _way(going))
    return Part(set(where.values()), start=_at(x, y, z, going, -1, 0, 0), end=_at(x, y, z, going, 4, 0, 0))


def busy(c: Circuit, x: int, y: int, z: int, going: str = "east") -> Part:
    """An uneven beat that starts by itself after the paste and never stops, like a disk at work: two clocks that never agree.
    12 long, 8 across on the right of (x, y, z), 3 high. It must be in the dark, buried or under a full floor."""
    p = {**_clock(1, 0, [(4, 2)], True), **_clock(1, 4, [(0, 2), (4, 4)], True)}
    torch, e = "minecraft:redstone_wall_torch[facing=east,lit=true]", _repeater("east")
    rows = ((e, _WIRE, e, _WIRE, "stone", torch, _WIRE, None), (None, _WIRE, None, None, _WIRE, None, _WIRE, None),
            (None, "stone", torch, _WIRE, _WIRE, None, _WIRE, e), (None, _WIRE, None, None, _WIRE, None, _WIRE, None),
            (e, _WIRE, e, _WIRE, "stone", torch, _WIRE, None))
    p.update({(4 + i, 1, k): v for k, row in enumerate(rows) for i, v in enumerate(row) if v})
    where = c.part(p, x, y, z, _way(going))
    for (i, j, k), at in where.items():
        if j == 2 and not is_full(c.b.get(*_add(at, (0, 1, 0)))):
            c.b.set(*_add(at, (0, 1, 0)), c.on)
    return Part(set(where.values()), end=_at(x, y, z, going, 12, 1, 2))


def blinkers(c: Circuit, x: int, y: int, z: int, going: str = "south", length: int = 24, delays=(1, 2, 2, 3, 4), sides=(-1, 1),
             lamp=None, body: str = "black_concrete") -> Part:
    """The inside of a row of cabinets whose lights flash one after the other, 5 high on the floor at y + 2. (x, y, z): where
    the beat arrives, under that floor, in the second block of the row; the row goes on along `going`. Lamps stand on its sides (1 left, -1
    right) at heights 1 and 3: put coloured glass before them. lamp(n, high, side) -> bool leaves some out; delays: how the light runs."""
    if length < 9:
        raise ValueError("a row of lights is at least 9 long")
    wall, e, lamps = body, length - 3, []
    p = {(j, j, 0): _WIRE for j in range(5)}                # up from under the floor to the low line, at height 4 above (x, y, z)
    p.update({(j, j + 1, 0): AIR if j < 4 else wall for j in range(5)})
    for n in range(5, e + 1):
        i = n - 1
        p[i, 3, 0] = p[i, 5, 0] = wall
        if n > 5:
            p[i, 4, 0] = _repeater("east", delays[(n // 3) % len(delays)]) if n % 3 == 0 else _WIRE
        if n > 6:
            p[i, 6, 0] = _repeater("west", delays[(n // 3 + 3) % len(delays)]) if n % 3 == 0 else _WIRE
        for s in sides if n % 3 else ():
            for high in (0, 1) if n > 6 else (0,):
                if lamp is None or lamp(n, high, s):
                    p[i, 3 + 2 * high, -s] = "redstone_lamp[lit=false]"
                    lamps.append((i, 3 + 2 * high, -s))
    p.update({(e, 3, 0): wall, (e, 4, 0): wall, (e, 5, 0): "redstone_torch[lit=true]", (e, 6, 0): wall})
    where = c.part(p, x, y, z, _way(going))
    return Part(set(where.values()), start=_at(x, y, z, going, -1, 0, 0), lamps=[where[v] for v in lamps])


def _way(going: str) -> int:
    if going not in _EAST:
        raise ValueError(f"going must be one of {', '.join(_EAST)}, not {going!r}")
    return _EAST[going]


def _at(x, y, z, going, i, j, k) -> Pos:
    a, c = _turn(i, k, _way(going))
    return (x + a, y + j, z + c)
