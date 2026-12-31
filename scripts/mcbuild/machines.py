"""Redstone inside a build: a secret door in a wall, a tested circuit from a file, and what keeps both whole.

A machine works only as it was tested: one lantern hung in it, one tuft of grass, and it stops. So every machine set here
is remembered in `b.machines`. Call `keep(b)` last, after light, physics and planting: it puts back what they changed, and
the lint of finish() says when a machine is damaged.
"""
from collections import Counter
from typing import Dict, List, Optional, Tuple, Union

from .blockstate import normalize, parse_state
from .build import AIR, Build, Cells
from .connect import is_full
from .light import level as light_level
from .transform import mirror_state, rotate_state

Pos = tuple
SIDES = {"north": (0, -1), "south": (0, 1), "west": (-1, 0), "east": (1, 0)}
OPPOSITE = {"north": "south", "south": "north", "west": "east", "east": "west"}
_TURNS = {"south": 0, "west": 1, "north": 2, "east": 3}
_FIXED = ("obsidian", "bedrock", "anchor", "reinforced", "furnace", "smoker", "barrel", "chest", "dispenser", "dropper", "spawner", "jukebox",
          "lodestone", "beacon", "chiseled_bookshelf", "glazed_terracotta", "honey_block", "hopper", "beehive", "bee_nest", "command_block", "structure_block",
          "jigsaw", "barrier", "leaves", "pumpkin", "melon", "shulker", "sculk", "vault", "crafter", "enchanting", "_shelf", "observer", "piston",
          "pot", "glass", "grate", "copper_bulb", "redstone", "target", "note_block", "tnt", "soul_sand", "gravel", "concrete_powder", "grass_block",
          "moss_block", "glowstone", "lantern", "budding_amethyst", "creaking_heart", "test_")
_FIXED_ALONE = ("ice", "frosted_ice", "brittle_ice", "sand", "red_sand", "suspicious_sand", "mud", "slime_block")   # they melt, fall, stick or stop the power


def movable(state: str) -> bool:
    """A plain block: a sticky piston pushes it and pulls it back, it hides what is behind it and carries the power of dust."""
    return is_full(state) and _short(state) not in _FIXED_ALONE and not any(w in _short(state) for w in _FIXED)


def _short(state: str) -> str:
    return state.partition("[")[0].rpartition(":")[2]


def _joins(b: Build, x: int, y: int, z: int, side: str) -> str:
    """How dust at (x, y, z) meets what is on one side: "none", "side" or "up", as the game decides."""
    dx, dz = SIDES[side]
    there = b.get(x + dx, y, z + dz)
    n, props = _short(there), parse_state(there)[1]
    if not is_full(b.get(x, y + 1, z)) and is_full(there) and _short(b.get(x + dx, y + 1, z + dz)) == "redstone_wire":
        return "up"
    if n == "repeater":
        return "side" if props.get("facing") in (side, OPPOSITE[side]) else "none"
    if n == "observer":
        return "side" if props.get("facing") == side else "none"
    if n in ("redstone_wire", "comparator", "lever", "redstone_block", "redstone_torch", "redstone_wall_torch", "target", "daylight_detector",
             "trapped_chest", "lightning_rod", "sculk_sensor", "calibrated_sculk_sensor") or n.endswith(("_button", "_pressure_plate")):
        return "side"
    return "side" if not is_full(there) and _short(b.get(x + dx, y - 1, z + dz)) == "redstone_wire" else "none"


def dust(b: Build, cells, on="stone") -> int:
    """Redstone dust in `cells`, each with the connections the game gives it. Cells one step apart and one higher climb: the
    block below is laid in `on` where nothing holds the dust, and the cell over a lower step is cleared. A line gives its
    power to the block it points at; dust that bends next to a block does not, so end a bend with a repeater."""
    cells = [tuple(c) for c in cells]
    for x, y, z in cells:
        if not is_full(b.get(x, y - 1, z)):
            b.set(x, y - 1, z, on)
        b.set(x, y, z, "redstone_wire")
    for x, y, z in cells:
        if any((x + dx, y + 1, z + dz) in cells for dx, dz in SIDES.values()):
            b.set(x, y + 1, z, AIR)
    for c in cells:
        _join(b, *c)
    return len(cells)


def _join(b: Build, x: int, y: int, z: int, power=0) -> None:
    """Give the dust at (x, y, z) the connections of the game: a cross when it is alone, a straight line when it meets one thing."""
    joins = {s: _joins(b, x, y, z, s) for s in SIDES}
    some = [s for s in SIDES if joins[s] != "none"]
    if not some:
        joins = dict.fromkeys(SIDES, "side")
    elif len(some) == 1:
        joins[OPPOSITE[some[0]]] = "side"
    b.set(x, y, z, "redstone_wire[" + ",".join(f"{k}={v}" for k, v in sorted({**joins, "power": power}.items())) + "]")


def _remember(b: Build, cells: Dict[Pos, str]) -> Dict[Pos, str]:
    if not hasattr(b, "machines"):
        b.machines = []
    cells = Cells(cells)
    b.machines.append(cells)
    return cells


def _both(machine) -> Tuple[Dict[Pos, str], Dict[Pos, str]]:
    """The cells of a secret_door, secret_stairs or hidden_stairs, shut then open; the build is left as it is."""
    b, cells = machine.b, machine.cells
    now, there = dict(cells), {p: b.blocks.get(p) for p in cells}
    found = []
    for turn in ((machine.back, machine.out) if hasattr(machine, "out") else (machine.close, machine.open)):
        turn()
        found.append(dict(cells))
    cells.update(now)
    for p in found[1]:
        if there.get(p) is None:
            b.blocks.pop(p, None)
        else:
            b.blocks[p] = there[p]
    return found[0], found[1]


def _set_in(b: Build, part: Dict[Pos, str], x: int, y: int, z: int, facing: str) -> Dict[Pos, str]:
    """The cells of a part drawn facing south, turned to `facing` around (0, 0, 0) and laid at (x, y, z)."""
    if facing not in _TURNS:
        raise ValueError(f"facing must be one of {', '.join(_TURNS)}, not {facing!r}")
    q, out = _TURNS[facing], {}
    for (dx, dy, dz), s in part.items():
        for _ in range(q):
            dx, dz = -dz, dx
        out[(x + dx, y + dy, z + dz)] = rotate_state(s, q) if q else s
    b.blocks.update(out)
    return out


def fit(b: Build, machine: Union[str, Build], x: int, y: int, z: int, facing: str = "south", skin: Optional[dict] = None) -> Dict[Pos, str]:
    """Set a tested circuit (a file, or a Build) in the build, its corner (0, 0, 0) at (x, y, z). As it is in the file its
    front looks south; `facing` turns it. Its air is set too: pistons and dust need it. skin: other blocks for some of its
    own, e.g. {"light_gray_concrete": "stone"} for the leaves of a door; give a plain full block for a plain full block.
    Returns its cells, and remembers them for keep()."""
    if not isinstance(machine, Build):
        from .formats import load
        machine = load(machine)
    (x0, y0, z0), size = machine.bounds()
    skin = {normalize(k): normalize(v) for k, v in (skin or {}).items()}
    for old, new in skin.items():
        if not movable(new):
            raise ValueError(f"{new} cannot stand for {old}: a piston does not move it, or it is not a full block")
    part = {(i, j, k): skin.get(machine.get(x0 + i, y0 + j, z0 + k), machine.get(x0 + i, y0 + j, z0 + k))
            for i in range(size[0]) for j in range(size[1]) for k in range(size[2])}
    return _remember(b, _set_in(b, part, x, y, z, facing))


class SecretDoor:
    """What secret_door() returns. opening: its four cells; outside, inside: the buttons; cells: the whole machine."""

    def __init__(self, b, at, facing, cells, skins):
        self.b, self.at, self.facing, self.cells, self._skins = b, at, facing, cells, skins
        self.outside, self.inside = (self._cell(*p) for p in (_OUT, _IN))
        self.opening = [self._cell(i, j, 0) for j in (0, 1) for i in (0, 1)]
        self.cells.open = _both(self)[1]

    def _cell(self, i, j, k):
        for _ in range(_TURNS[self.facing]):
            i, k = -k, i
        return self.at[0] + i, self.at[1] + j, self.at[2] + k

    def _put(self, part):
        self.cells.update(_set_in(self.b, part, *self.at, self.facing))

    def close(self):
        """Shut, as it stands after a press: for a build that is delivered with its secret."""
        self._put(_leaves(self._skins, True))

    def open(self):
        self._put(_leaves(self._skins, False))


_OUT, _IN = (5, 1, 2), (1, 1, -3)                    # the buttons


def _leaves(skins, closed):
    """The parts that differ between the open and the closed door."""
    out = {}
    for j in (0, 1):
        for piston, near, far, way in ((-2, -1, 0, "east"), (3, 2, 1, "west")):
            out[(piston, j, 0)] = f"minecraft:sticky_piston[extended={'true' if closed else 'false'},facing={way}]"
            out[(near, j, 0)] = f"minecraft:piston_head[facing={way},short=false,type=sticky]" if closed else skins[(far, j)]
            out[(far, j, 0)] = skins[(far, j)] if closed else AIR
    on = "true" if closed else "false"
    out[(0, 3, -2)] = f"minecraft:waxed_copper_bulb[lit={on},powered=false]"
    out[(0, 3, -1)] = f"minecraft:comparator[facing=north,mode=compare,powered={on}]"
    for i in range(-2, 4):
        out[(i, 3, 0)] = f"minecraft:redstone_wire[east=side,north={'side' if i == 0 else 'none'},power={15 - abs(i) if closed else 0},south=none,west=side]"
    return out


def secret_door(b: Build, x: int, y: int, z: int, facing: str = "south", rock=None) -> SecretDoor:
    """A door two wide and two high that looks like the wall around it, with a button outside and one inside: each press
    opens it or closes it. No torch, no lever: a copper bulb remembers (Minecraft 1.21 or later).

    (x, y, z): the opening's lowest cell on the left of who looks at it from outside, one block behind the face of the wall,
    so that the closed door is one block deep in it; y is the first layer of air. facing: the outside. The machine needs a
    wall or a hill 10 wide (3 on the left of the opening, 5 on the right), 6 high from one below the floor, and 6 thick with its face.
    Holes there are filled with `rock` (default: what is most common there). The leaves wear the blocks of the face they
    stand behind. It comes with the first four blocks of the way behind it (the button is on their wall): go on from the
    fifth, two wide and two high at least. Call keep(b) at the end."""
    if facing not in _TURNS:
        raise ValueError(f"facing must be one of {', '.join(_TURNS)}, not {facing!r}")
    q = _TURNS[facing]

    def cell(i, j, k):
        for _ in range(q):
            i, k = -k, i
        return x + i, y + j, z + k
    box = [(i, j, k) for i in range(-3, 7) for j in range(-1, 5) for k in range(-4, 2) if not (i in (0, 1) and j in (0, 1))]
    around = Counter(s for s in (b.get(*cell(*p)) for p in box) if movable(s))
    rock = normalize(rock) if rock else around.most_common(1)[0][0] if around else "minecraft:stone"
    if not movable(rock):
        raise ValueError(f"rock must be a plain full block, not {rock}")
    skins = {}
    for i in (0, 1):
        for j in (0, 1):
            face = b.get(*cell(i, j, 1))
            face = "minecraft:dirt" if "grass_block" in face else face
            skins[(i, j)] = rotate_state(face, -q % 4) if movable(face) else rock
    part = Build("door")
    for p in box:
        s = b.get(*cell(*p))
        part.set(*p, rotate_state(s, -q % 4) if movable(s) or "grass_block" in s else rock)
    for i in (0, 1):
        for j in (0, 1):
            for k in (1, -1, -2, -3, -4):
                part.set(i, j, k, AIR)
    part.blocks.update(_leaves(skins, False))
    for i in (-2, -1, 0, 1, 2, 3):                   # what the dust of the lintel lies on must carry its power
        if not is_full(part.get(i, 2, 0)) or "redstone" in part.get(i, 2, 0):
            part.set(i, 2, 0, rock)
    wires = [(1, 3, -2), (2, 3, -2), (3, 3, -2), (4, 2, -2), (5, 1, -2), (5, 1, -1), (5, 1, 0), (5, 1, -3), (4, 1, -3), (3, 1, -3)]
    dust(part, wires, rock)
    part.set(*_OUT, "stone_button[face=wall,facing=south,powered=false]")
    part.set(*_IN, "stone_button[face=wall,facing=west,powered=false]")
    return SecretDoor(b, (x, y, z), facing, _remember(b, _set_in(b, part.blocks, x, y, z, facing)), skins)


class _Site:
    """Where a machine goes: its drawing looks south, lies at `at`, may be mirrored (flip -1), and takes the rock of the place."""

    def __init__(self, b, at, facing, flip=1):
        self.b, self.at, self.facing, self.flip, self.rock = b, at, facing, flip, None

    def cell(self, i, j, k):
        i *= self.flip
        for _ in range(_TURNS[self.facing]):
            i, k = -k, i
        return self.at[0] + i, self.at[1] + j, self.at[2] + k

    def there(self, p):
        """What stands in a cell of the drawing, turned and mirrored as the drawing is."""
        state = rotate_state(self.b.get(*self.cell(*p)), -_TURNS[self.facing] % 4)
        return state if self.flip == 1 else mirror_state(state, "x")

    def look(self, cells, rock):
        """Choose the rock: the given one, or what is most common in these cells."""
        around = Counter(state for state in map(self.there, sorted(cells)) if movable(state))
        self.rock = normalize(rock) if rock else around.most_common(1)[0][0] if around else "minecraft:stone"
        if not movable(self.rock):
            raise ValueError(f"rock must be a plain full block, not {self.rock}")

    def solid(self, p):
        """The block of the place if it is a plain one, else rock."""
        state = self.there(p)
        return state if movable(state) else "minecraft:dirt" if "grass_block" in state else self.rock

    def lay(self, part):
        return _set_in(self.b, part if self.flip == 1 else {(-i, j, k): mirror_state(s, "x") for (i, j, k), s in part.items()}, *self.at, self.facing)

    def shell(self, part, works, near):
        """What closes the machine in: rock everywhere around it. A lawn above hides it as well as rock does."""
        for p in near | works:
            if p in works or "grass_block" not in self.there(p):
                part.set(*p, self.solid(p))


def _beside(cells):
    return {(i + a, j + c, k + e) for i, j, k in cells for a, c, e in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))}


def _plain(name, block):
    if block and not movable(normalize(block)):
        raise ValueError(f"{name} must be a plain full block that a piston moves, not {block}")
    return normalize(block) if block else None


def _repeater(to, delay=1, on=False):
    """A repeater that gives its power to one side."""
    return f"minecraft:repeater[delay={delay},facing={OPPOSITE[to]},locked=false,powered={'true' if on else 'false'}]"


def _wire(part, cells):
    """Set again the power of dust that has its shape: {cell: power}."""
    return {p: part[p].replace("power=0", f"power={v}") for p, v in cells.items()}


class SecretStairs:
    """What secret_stairs() returns. opening: the cells of the floor that open; steps: the cells of the steps that come out;
    top, foot: the levers; cells: the whole machine."""

    def __init__(self, site, shut, opened, count):
        self.b, self._site, self._shut, self._opened = site.b, site, shut, opened
        self.cells = _remember(site.b, site.lay({**opened, **shut}))
        self.opening = [site.cell(-n, count, k) for n in range(count - 1, count - 4, -1) for k in (1, 2)]
        self.steps = [site.cell(-n, n, k) for n in range(count - 2) for k in (1, 2)]
        self.top, self.foot = site.cell(-count - 3, count + 1, 5), site.cell(3, 1, 1)
        self.cells.open = _both(self)[1]

    def open(self):
        """The stairs are there: to draw them, to check the way on foot, or to deliver them open."""
        self.cells.update(self._site.lay(self._opened))

    def close(self):
        """Only the floor is left: this is how it is set, and how a secret is delivered."""
        self.cells.update(self._site.lay(self._shut))


def secret_stairs(b: Build, x: int, y: int, z: int, going: str = "east", depth: int = 8, tread=None, rim=None, lamp="ochre_froglight",
                  rock=None, wall=None) -> SecretStairs:
    """A floor that opens on stairs: pull a lever, six blocks of the floor slide away and stairs two wide come out of both
    walls below; pull again, the steps go back in and the floor is whole. One lever above, one below, each works from either
    state, and both are held by a plain block. A copper bulb remembers (Minecraft 1.21 or later).

    (x, y, z): the first cell of the opening for who goes down, on the left hand; y is the layer of the floor itself.
    going: the side one goes to on the way down. The opening is 3 long and 2 wide, on the right of that cell. depth: 5 to 12,
    the passage below starts at y - depth, its first layer of air, `depth` blocks further; dig the room from there.
    On each side of the opening the floor slides under something two deep and three long: a wall, shelves, a counter, crates.
    What is there stays if it is full blocks; else a kerb of `rim` is set (default: the rock). Keep it covered.
    Under the floor the machine takes 17 blocks along the stairs for a depth of 8, 14 across: all rock when it is set.
    tread: the block of the steps, a plain full one (default: what the wall has there). lamp: a full block that shines, two in
    the walls of the stairwell and two at the end of the passage: no monster waits under the steps. Holes next to the machine
    are filled with `rock` (default: what is most common there). wall: a plain full block for all that shows of the stairwell,
    the steps too unless `tread` says otherwise; without it one sees the rock of the place. Call keep(b) at the end."""
    if going not in SIDES:
        raise ValueError(f"going must be one of {', '.join(SIDES)}, not {going!r}")
    if type(depth) is not int or not 5 <= depth <= 12:
        raise ValueError(f"depth must be from 5 to 12, not {depth!r}")
    wall = _plain("wall", wall)
    tread, rim, lamp, top = _plain("tread", tread) or wall, _plain("rim", rim), normalize(lamp), depth
    if light_level(lamp) < 14 or not is_full(lamp) or "redstone_lamp" in lamp:
        raise ValueError(f"lamp must be a full block that shines, not {lamp}")
    facing = {"east": "south", "south": "west", "west": "north", "north": "east"}[going]
    (i, k), (dx, dz) = (top - 1, 1), SIDES[going]        # the drawing starts at the lowest step, in the wall on the left hand
    site = _Site(b, (x + dx * i + dz * k, y - top, z + dz * i - dx * k), facing)
    level, end = top - 2, -top                           # the layer of most of the redstone; the line that feeds both sides
    slide = [-n for n in range(top - 3, top)]            # the columns that open

    # ---- one side: the wall on the left hand of who goes down
    line = [(-n, n + 1, -2) for n in range(top - 3)]                             # dust over the block behind each piston
    feed = [(end, level, -2), (end, level, -3)] + [(i, level, -3) for i in reversed(slide)] + [(-(top - 4), level, -3)]
    side = {(-n, n, -1): "minecraft:sticky_piston[extended=false,facing=south]" for n in range(top - 2)}
    side.update({(-n, n, k): None for n in range(top - 2) for k in (0, -2)})
    side.update({(-n, n + 2, -2): AIR for n in range(top - 3)})                  # the dust climbs through these
    side[(end, level, -1)] = _repeater("north")
    for i in slide:
        side[(i, level, -2)], side[(i, level, -1)] = _repeater("south"), None    # the last step is moved by this block too
        side[(i, top - 1, -1)] = "minecraft:redstone_torch[lit=true]"
        side[(i, top, -1)] = "minecraft:sticky_piston[extended=true,facing=south]"
        side[(i, top, 0)] = "minecraft:piston_head[facing=south,short=false,type=sticky]"
    both = lambda part: {**part, **{(i, j, 3 - k): s and mirror_state(s, "z") for (i, j, k), s in part.items()}}
    twice = lambda cells: cells + [(i, j, 3 - k) for i, j, k in cells]
    parts = both(side)

    # ---- the middle: what remembers, and the two levers
    bulb = end - 3
    middle = [(end, level, k) for k in (1, 0, 2, 3)]
    parts.update({(end - 1, level, 1): _repeater("east", 4), (end - 2, level, 1): "minecraft:comparator[facing=west,mode=compare,powered=false]",
                  (bulb, level, 1): "minecraft:waxed_copper_bulb[lit=false,powered=false]",
                  (bulb, level, 0): _repeater("south"), (bulb, level, 2): _repeater("north"),
                  (bulb, top - 1, 3): None, (bulb, top - 1, 4): "minecraft:observer[facing=south,powered=false]", (bulb, top, 5): None,
                  (3, 1, 0): None, (3, 1, -2): "minecraft:observer[facing=south,powered=false]", (6 - top - 1, level, -5): _repeater("west")})
    rise = [(3, 1, -3), (3, 1, -4)] + [(3 - n, 1 + n, -5) for n in range(top - 2)]
    pulses = rise + [(i, level, -5) for i in range(4 - top, bulb - 1, -1)] + [(bulb, level, k) for k in (-4, -3, -2, -1)]
    pulses += [(bulb, level, 3), (bulb, top - 1, 5), (3, 1, -1)]                 # and the dust that each observer watches
    wires = twice(line + feed) + middle + pulses

    # ---- the way: free over each step; the three last cells of the floor; what it is dug in
    free = {(-n, j, k) for n in range(top) for j in range(n + 1, n + 4) for k in (1, 2)} | {(i, top + d, k) for i in slide for d in (1, 2) for k in (1, 2)}
    dug = {(-n, j, k) for n in range(-3, top - 2) for j in range(max(n, 0) + 1) for k in (1, 2)} | {(i, j, k) for i in (1, 2, 3) for j in (1, 2) for k in (1, 2)}
    held = {(-n, n, k) for n in (top - 2, top - 1) for k in (1, 2)}
    works = set(parts) | set(wires)
    near = {p for p in _beside(works) if p[1] <= top} - free - dug - held
    site.look(works | near, rock)
    leaf = {(i, top, k): site.solid((i, top, k)) for i in slide for k in (1, 2)}
    walls = {(-n, n, k): tread or site.solid((-n, n, k)) for n in range(top) for k in (0, 3)}

    part = Build("stairs")
    site.shell(part, {p for p in works if p[1] < top or p in leaf}, near)
    for p, s in parts.items():
        part.set(*p, s or site.solid(p))
    for n in range(top - 2):
        for k in (0, 3):
            part.set(-n, n, k, walls[(-n, n, k)])
    for p in free | {p for p in dug if p[1] == -p[0] and p[0] <= 0}:
        part.set(*p, AIR)
    for i, j, k in held:
        part.set(i, j, k, walls[(i, j, 0 if k == 1 else 3)])
    dust(part, wires, site.rock)
    for i, j, k in dug:                                  # under the steps nothing stays that would do as stairs
        site.lay({(i, j, k): AIR})
        if j == 0 and not is_full(site.there((i, -1, k))):
            site.lay({(i, -1, k): site.rock})
    for i, j, k in held:
        site.lay({(i, d, k): site.solid((i, d, k)) for d in range(-1, j)})
    for i in slide:
        for k in (0, -1, 3, 4):
            if not is_full(site.there((i, top + 1, k))):
                site.lay({(i, top + 1, k): rim or site.rock})
    half = (top - 3) // 2
    for p in ((-half, half + 3, 0), (-half, half + 3, 3), (2 - top, 0, 1), (2 - top, 0, 2)):
        part.set(*p, lamp)
    part.set(3, 1, 1, "lever[face=wall,facing=south,powered=false]")
    part.set(bulb, top + 1, 5, "lever[face=floor,facing=south,powered=false]")

    # ---- shut and open
    opened = dict(part.blocks)
    power = dict(zip(middle, (15, 14, 14, 13)))
    for turn in (lambda k: k, lambda k: 3 - k):
        power.update({(i, j, turn(k)): 15 - n for n, (i, j, k) in enumerate(feed + line[::-1])})
    opened.update(_wire(opened, power))
    for p, s in parts.items():
        if s and "repeater" in s and p[2] in (-2, -1, 4, 5) or p in ((end - 1, level, 1), (end - 2, level, 1)):
            opened[p] = s.replace("powered=false", "powered=true")
    opened[(bulb, level, 1)] = "minecraft:waxed_copper_bulb[lit=true,powered=false]"
    head = "minecraft:piston_head[facing=%s,short=false,type=sticky]"
    for face, way, one in ((0, "south", 1), (3, "north", -1)):
        for n in range(top - 2):
            opened[(-n, n, face)], opened[(-n, n, face + one)] = head % way, walls[(-n, n, face)]
            opened[(-n, n, face - one)] = f"minecraft:sticky_piston[extended=true,facing={way}]"
        for i in slide:
            opened[(i, top - 1, face - one)] = "minecraft:redstone_torch[lit=false]"
            opened[(i, top, face - one)] = f"minecraft:sticky_piston[extended=false,facing={way}]"
            opened[(i, top, face)], opened[(i, top, face + one)] = leaf[(i, top, face + one)], AIR
            part.set(i, top, face + one, leaf[(i, top, face + one)])
    shut = dict(part.blocks)
    if wall:                                             # what one sees from the way, in either state; the floor above keeps its own blocks
        way = free | dug
        steps = {(-n, n, k) for n in range(top - 2) for k in (-1, 0, 1, 2, 3, 4)}
        for p in _beside(way) - way - steps:
            if 0 <= p[1] < top:
                for state in (shut, opened):
                    if movable(state.get(p) or site.there(p)) and state.get(p) != lamp:
                        state[p] = wall
    return SecretStairs(site, shut, opened, top)


class HiddenStairs:
    """What hidden_stairs() returns. steps: the cells where they stand when they are out, from the lowest; sill: the fixed
    one after them; foot, top: the levers; cells: the whole machine."""

    def __init__(self, site, part, count, skins, top):
        self.b, self._site, self._count, self._skins = site.b, site, count, skins
        self.cells = _remember(site.b, site.lay(part))
        self.steps = [site.cell(-n, n, 1) for n in range(count)]
        self.sill, self.foot, self.top = site.cell(-count, count, 1), site.cell(6, 1, 1), site.cell(*top)
        self.cells.open = _both(self)[1]

    def out(self):
        """The steps stand in front of the wall, as after a pull: to draw them, to check the way, or to deliver them out."""
        self.cells.update(self._site.lay(_moving(self._count, self._skins, True)))

    def back(self):
        """In the wall again: this is how it is set, and how a secret is delivered."""
        self.cells.update(self._site.lay(_moving(self._count, self._skins, False)))


_WELL = ((5, -3), (5, -4), (6, -4), (6, -3))         # the dust of the upper lever turns around these columns, from the lowest


def _moving(count, skins, out):
    """The parts that differ between the steps in the wall and the steps in front of it."""
    on, part = "true" if out else "false", {}
    for n in range(count):
        part[(-n, n, 1)] = skins[n] if out else AIR
        part[(-n, n, 0)] = "minecraft:piston_head[facing=south,short=false,type=sticky]" if out else skins[n]
        part[(-n, n, -1)] = f"minecraft:sticky_piston[extended={on},facing=south]"
        up = "up" if n < count - 1 else "side"
        part[(-n, n + 1, -2)] = f"minecraft:redstone_wire[east=side,north=none,power={15 - n if out else 0},south=none,west={up}]"
    part[(1, 1, -2)] = _repeater("west", 4, out)
    part[(2, 1, -2)] = f"minecraft:comparator[facing=east,mode=compare,powered={on}]"
    part[(3, 1, -2)] = f"minecraft:waxed_copper_bulb[lit={on},powered=false]"
    return part


def hidden_stairs(b: Build, x: int, y: int, z: int, facing: str = "south", up: str = "left", steps: int = 7, tread=None, rock=None) -> HiddenStairs:
    """Stairs hidden in one wall, up to a floor above that is already open (an attic, a gallery, a ledge): pull a lever and
    the steps come out, one block each; pull one again and they go back in. For a floor that closes too, see secret_stairs.
    One lever at the foot, one on the floor above, each works from either state, each held by a plain block; a copper bulb
    remembers (Minecraft 1.21 or later). Pulls that come too fast do not break it.

    (x, y, z): the block of the wall that is the lowest step; y is the first layer of air in front, facing: the side of that
    air. up: where they go up, "left" or "right" of who looks at the wall. steps: 2 to 12; the floor to reach is the layer
    y + steps + 1, above a fixed step (`sill`) set in front of the wall. The machine needs a wall 6 thick with its face, and
    9 blocks of it beyond the lowest step, on the other side; the room in front is cleared, three high over each step.
    tread: the block of the steps, a plain full one (default: what the wall has there, so that nothing shows). Holes next to
    the machine are filled with `rock` (default: what is most common there). Call keep(b) at the end."""
    if facing not in _TURNS:
        raise ValueError(f"facing must be one of {', '.join(_TURNS)}, not {facing!r}")
    if up not in ("left", "right"):
        raise ValueError(f"up must be left or right, not {up!r}")
    if type(steps) is not int or not 2 <= steps <= 12:
        raise ValueError(f"steps must be from 2 to 12, not {steps!r}: dust carries no further")
    tread, site = _plain("tread", tread), _Site(b, (x, y, z), facing, 1 if up == "left" else -1)
    well = [(_WELL[j % 4][0], j + 1, _WELL[j % 4][1]) for j in range(steps)]
    (i, j, k), out = well[-1], -1 if well[-1][0] == 5 else 1                     # the upper lever, its dust and its observer
    eye, seen, held = (i + out, j, k), (i + 2 * out, j, k), (i + 2 * out, j + 1, k)
    wires = well + [(6, 1, -3), (5, 1, -2), (6, 1, -1), seen]
    works = {(-n, n + d, m) for n in range(steps) for d, m in ((0, 0), (0, -1), (0, -2), (1, -2), (2, -2)) if n + d <= steps}
    works |= {(n, 1, -2) for n in range(1, 7)} | {(n, m + d, o) for n, m, o in well for d in (0, 1) if m + d <= steps} | set(wires) | {(6, 1, 0), eye, held}
    near = {p for p in _beside(works) if p[2] <= 0 and p[1] <= steps + 1}        # nothing of what stands on the floor above
    site.look(works | near, rock)
    skins = [tread or site.solid((-n, n, 0)) for n in range(steps)]
    part = Build("stairs")
    site.shell(part, works, near)
    for n in range(steps + 1):                       # free for who walks up, and for the steps
        for d in range(4):
            part.set(-n, n + d, 1, AIR)
    part.set(-steps, steps, 1, skins[-1])
    part.set(4, 1, -2, _repeater("west"))
    part.set(6, 1, -2, "observer[facing=south,powered=false]")
    part.set(6, 1, 1, "lever[face=wall,facing=south,powered=false]")
    part.set(*eye, f"observer[facing={'west' if out < 0 else 'east'},powered=false]")
    part.set(held[0], held[1] + 1, held[2], "lever[face=floor,facing=south,powered=false]")
    part.blocks.update(_moving(steps, skins, False))
    for n in range(steps - 1):                       # the dust climbs through these
        part.set(-n, n + 2, -2, AIR)
    dust(part, wires, site.rock)
    return HiddenStairs(site, part.blocks, steps, skins, (held[0], held[1] + 1, held[2]))


def _same(want: str, now: str) -> bool:
    """Rock may be painted; everything else must be what was tested."""
    return want == now or movable(want) and movable(now)


def damaged(b: Build) -> List[List[Pos]]:
    """For each machine that is no longer as it was set, the cells that changed."""
    found = ([p for p, s in cells.items() if not _same(s, b.get(*p))] for cells in getattr(b, "machines", ()))
    return [sorted(some) for some in found if some]


def keep(b: Build) -> int:
    """Put every machine back as it was set: call it last, after light.brighten, physics.mend and planting. Returns how
    many blocks had changed."""
    n = 0
    for cells in getattr(b, "machines", ()):
        for p, s in cells.items():
            if not _same(s, b.get(*p)):
                b.blocks[p] = s
                n += 1
    return n
