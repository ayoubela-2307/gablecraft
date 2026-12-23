"""Redstone inside a build: a secret door in a wall, a tested circuit from a file, and what keeps both whole.

A machine works only as it was tested: one lantern hung in it, one tuft of grass, and it stops. So every machine set here
is remembered in `b.machines`. Call `keep(b)` last, after light, physics and planting: it puts back what they changed, and
the lint of finish() says when a machine is damaged.
"""
from collections import Counter
from typing import Dict, List, Optional, Union

from .blockstate import normalize, parse_state
from .build import AIR, Build
from .connect import is_full
from .transform import rotate_state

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
    for x, y, z in cells:
        joins = {s: _joins(b, x, y, z, s) for s in SIDES}
        some = [s for s in SIDES if joins[s] != "none"]
        if not some:
            joins = dict.fromkeys(SIDES, "side")
        elif len(some) == 1:
            joins[OPPOSITE[some[0]]] = "side"
        b.set(x, y, z, "redstone_wire[" + ",".join(f"{k}={v}" for k, v in sorted({**joins, "power": 0}.items())) + "]")
    return len(cells)


def _remember(b: Build, cells: Dict[Pos, str]) -> Dict[Pos, str]:
    if not hasattr(b, "machines"):
        b.machines = []
    b.machines.append(cells)
    return cells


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
