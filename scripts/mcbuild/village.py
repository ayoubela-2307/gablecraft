"""Villages: houses that look related without being twins, plots cut into a slope, streets that follow the ground, and
the few steps from a door to its street.

    ground = land.read(b)
    ways = village.street(b, ground, [(-40, 0), (0, 4), (40, -2)], width=4)
    for k, (at, side) in zip(village.relatives(6), places):
        spot = village.settle(b, ground, *village.house(**k), at=at, side=side)
        village.doorstep(b, ground, spot, ways)

A house is drawn with its front to the south and the street at y = 0; `settle` turns it and finds its height."""
import math
from typing import Dict, List, NamedTuple, Optional, Sequence, Set, Tuple

from . import elements, interiors, land, paint, plans, roofs
from .blockstate import AIR
from .build import Build
from .families import family
from .material import Material, resolve
from .noise import hash01, value_noise3

Cell = Tuple[int, int]
SIDES = {"south": (0, 1), "west": (-1, 0), "north": (0, -1), "east": (1, 0)}
TURNS = {"south": 0, "west": 1, "north": 2, "east": 3}

STONE = Material([("stone_bricks", 6), ("andesite", 2), ("cobblestone", 1), ("cracked_stone_bricks", 1)], scale=2.5, seed=7,
                 gradient=(-2, 3, [("mossy_stone_bricks", 1), ("mossy_cobblestone", 1), ("cobblestone", 2)]))
RUBBLE = Material([("cobblestone", 4), ("andesite", 2), ("stone", 2), ("mossy_cobblestone", 1)], scale=2.5, seed=8)
BRICK = Material([("bricks", 4), ("mud_bricks", 1)], seed=5)
PAVING = Material([("cobblestone", 4), ("andesite", 3), ("stone_bricks", 2), ("gravel", 1)], scale=2.2, seed=4)
GROUNDS = {"stone": STONE, "rubble": RUBBLE, "brick": BRICK}
WALLS = {"white": ("calcite",), "cream": ("smooth_sandstone", "cut_sandstone", "sandstone")}
MARK = "minecraft:structure_void"                      # painted over at the end


class Spot(NamedTuple):
    """A building on its plot."""
    door: Cell                                         # the step before its door
    side: str                                          # where it looks
    y: int                                             # height of the ground around it
    foot: Set[Cell]                                    # what it covers


def house(width: int = 11, depth: int = 9, storeys: int = 2, wing=None, ground: str = "stone", jetty: Sequence[str] = ("south",),
          ridge: str = "x", roof: str = "mangrove", trim: str = "dark_oak", pitch: str = "swept", wall="white", wood: str = "dark_oak",
          colour: str = "spruce", dormers: int = 1, flowers: bool = True, shutters: bool = True, rooms=("living", "bedroom", "storage"),
          chimney: Optional[str] = "left", accent: str = "red", flip: bool = False, seed: int = 0) -> Tuple[Build, Cell]:
    """A furnished village house: (build, the cell of the step before its door). Front to the south, x 0..width-1, z 0..depth-1, the street
    at y = 0, floors at y = 1 and 7. storeys: 1, or 2 (10 wide at least with a jetty in the east, else 11: the stairs).
    wing: (x0, z0, x1, z1), a lower part that starts inside the house and comes out of one side. ground: "stone", "rubble", "brick"
    or "timber". jetty: the sides where the upper floor sticks out. ridge: "x" eaves to the street, "z" gable to the street.
    wall: "white", "cream", a block, or a palette from light to dark. colour: the wood of the door, the sills and the shutters. rooms: ground floor, upper floor,
    wing (None leaves a room empty). flip: mirrored, so that its chimney and its stairs change sides."""
    if storeys not in (1, 2):
        raise ValueError("a village house has 1 or 2 storeys: for more, build it with plans.storey")
    if storeys == 2 and width < (10 if "east" in jetty else 11):
        raise ValueError(f"a house {width} wide has no room for its stairs: 11 wide, or 10 with a jetty in the east")
    if ground != "timber" and ground not in GROUNDS:
        raise ValueError(f"unknown ground floor {ground!r} (use timber, {', '.join(GROUNDS)})")
    b, w, d = Build("house"), width, depth
    low, main = plans.Plan((0, 0, w - 1, d - 1), *([wing] if wing else [])), plans.Plan((0, 0, w - 1, d - 1))
    high = main.grown(**{s: 1 for s in jetty}) if storeys == 2 else main
    plans.base(b, low, -6, 1, STONE)
    bays = plans.storey(b, low, 2, 6, wood if ground == "timber" else None, MARK if ground == "timber" else GROUNDS[ground])
    plans.floor(b, low, 1, "spruce_planks")
    front = sorted((k for k in bays if k.facing == "south" and k.z >= d - 3), key=lambda k: abs(k.middle[0] - w / 2))
    entry = next((k for k in front if k.width % 2), front[0])
    for k in bays:
        if k != entry:
            plans.window(b, k, 3, width=2 if k.width > 3 else 1, wood=colour, shutters=shutters and k.facing == "south",
                         flowers=flowers and k.facing in ("south", "east"))
    gate = plans.door(b, entry, wood=colour)
    y, keep = 7, set()
    x0, z0, x1, z1 = high.rects[0]
    if storeys == 2:
        up = plans.storey(b, high, 7, 11, wood, MARK)
        for x, z in high.ring | high.inner:
            b.set(x, 7, z, f"{wood}_planks")
        plans.floor(b, high, 7, "spruce_planks")
        for i, k in enumerate(up):
            plans.window(b, k._replace(y0=8), 9, width=2 if k.width > 3 else 1, height=2 if k.width > 1 else 1, wood=colour, shutters=shutters,
                         flowers=flowers and k.facing in ("south", "east") and i % 2 == 0)
        plans.brackets(b, main, high, 6, wood)
        y = 12
    plans.roof(b, [(x0, z0, x1, z1, ridge)], y, roof, trim=trim, pitch=pitch, gable_fill=MARK, gable_frame=wood)
    side = _wing_side(wing, w, d) if wing else None
    if wing:                                           # its roof: only over what stands out of the main body
        a0, c0, a1, c1 = wing
        part = {"south": (a0, z1 + 1, a1, c1, "z"), "north": (a0, c0, a1, z0 - 1, "z"), "east": (x1 + 1, c0, a1, c1, "x"),
                "west": (a0, c0, x0 - 1, c1, "x")}[side]
        plans.roof(b, [part], 7, roof, trim=trim, gable_fill=MARK, gable_frame=wood)
    if dormers and ridge == "x":
        for x in [w // 2] if dormers == 1 else [w // 4, w - 1 - w // 4]:
            roofs.dormer(b, x, y + 1, z1 - 1, "south", roof, MARK, trim=trim)
    if chimney:
        left = chimney == "left"
        cx, cz = (2 if left else w - 3, 2) if ridge == "x" else (x0 + 2 if left else x1 - 2, 3)
        elements.chimney(b, cx, cz, None, None, BRICK, smoke=True)
    if storeys == 2:
        right = w - 3 + ("east" in jetty)
        keep = interiors.staircase(b, right - 6, 2, 2, "east", 6)
        if rooms[1]:
            interiors.furnish(b, x0 + 2, z0 + 2, x1 - 2, z1 - 2, 8, rooms[1], keep=keep, accent=accent, hearth=None, seed=seed + 1)
    if rooms[0]:
        clear = {(gate[0] + i, d - 3 + j) for i in (-1, 0, 1) for j in (0, -1)}
        interiors.furnish(b, 2, 2, w - 3, d - 3, 2, rooms[0], keep=set(keep) | clear, accent=accent, seed=seed)
    if wing:
        box, way = {"south": ((a0 + 2, d, a1 - 2, c1 - 2), [((a0 + a1) // 2, v) for v in (d - 2, d - 1)]),
                    "north": ((a0 + 2, c0 + 2, a1 - 2, -1), [((a0 + a1) // 2, v) for v in (0, 1)]),
                    "east": ((w, c0 + 2, a1 - 2, c1 - 2), [(v, (c0 + c1) // 2) for v in (w - 2, w - 1)]),
                    "west": ((a0 + 2, c0 + 2, -1, c1 - 2), [(v, (c0 + c1) // 2) for v in (0, 1)])}[side]
        i, j = SIDES[side]
        landing = {(way[k][0] + i * n, way[k][1] + j * n) for k in (0, 1) for n in (-2, -1, 0, 1, 2)}
        if len(rooms) > 2 and rooms[2]:
            interiors.furnish(b, *box, 2, rooms[2], keep=landing, hearth=None, seed=seed + 2)
        for x, z in landing:
            b.fill(x, 2, z, x, 3, z, "air") if (x, z) not in keep else None
    walls = list(WALLS.get(wall, (wall,)) if isinstance(wall, str) else wall)
    paint.weather(b, MARK, walls if len(walls) > 1 else walls * 2, reach=2, strength=.55, seed=seed)
    if flip:
        (left, _, _), (across, _, _) = b.bounds()
        b, gate = b.mirrored("x"), (2 * left + across - 1 - gate[0], gate[1])
    return b, gate


def _wing_side(wing, w: int, d: int) -> str:
    x0, z0, x1, z1 = wing
    out = {"south": z1 - (d - 1), "north": -z0, "east": x1 - (w - 1), "west": -x0}
    side = max(out, key=out.get)
    if out[side] < 5:
        raise ValueError(f"the wing {wing} must stand out of the house by 5 blocks at least on one side")
    return side


def relatives(n: int, wood: str = "dark_oak", seed: int = 0) -> List[dict]:
    """The arguments of n houses for `house`, one family: the same frame, the same stone and the same slope of roof; from one to the next at
    least two of these change: height, ridge, colour of the roof, wall, ground floor, colour of the woodwork."""
    pick = lambda options, *key: options[int(hash01(*key, seed) * len(options))]
    out: List[dict] = []
    for i in range(n):
        for tries in range(60):
            k = dict(width=11 + int(hash01(i, tries, 1, seed) * 3), depth=9 + int(hash01(i, tries, 2, seed) * 2),
                     storeys=1 if hash01(i, tries, 3, seed) < .3 else 2, ridge="x" if hash01(i, tries, 4, seed) < .65 else "z", wood=wood,
                     roof=pick(("mangrove", "dark_oak", "spruce", "mangrove", "deepslate_tile"), i, tries, 5), wall=pick(("white", "cream", "white"), i, tries, 6),
                     ground=pick(("stone", "timber", "rubble", "stone", "brick"), i, tries, 7), colour=pick(("spruce", "warped", "mangrove", "birch"), i, tries, 8),
                     dormers=int(hash01(i, tries, 9, seed) * 3), flip=hash01(i, tries, 10, seed) < .5, chimney=pick(("left", "right"), i, tries, 11), seed=seed * 101 + i)
            k["trim"] = "spruce" if k["roof"] == "dark_oak" else "dark_oak"
            k["accent"] = {"warped": "cyan", "mangrove": "red", "birch": "yellow"}.get(k["colour"], "green")
            told = ("roof", "wall", "ridge", "storeys", "ground", "colour")
            if not out or sum(out[-1][t] != k[t] for t in told) >= 2 and out[-1]["roof"] != k["roof"]:
                break
        out.append(k)
    return out


def _turned(part: Build, gate: Cell, turns: int) -> Tuple[Build, Cell]:
    (x0, _, z0), (w, _, l) = part.bounds()
    x, z = gate[0] - x0, gate[1] - z0
    for _ in range(turns):
        x, z = -z, x
    x, z = {0: (x, z), 1: (x + l - 1, z), 2: (x + w - 1, z + l - 1), 3: (x, z + w - 1)}[turns]
    return part.rotated(turns), (x0 + x, z0 + z)


def _level(b: Build, ground, cells, y: int) -> None:
    for x, z in cells:
        old = ground.get((x, z), y)
        for yy in range(y + 1, max(old, y) + 34):          # the tree that stood there too
            s = b.get(x, yy, z)
            if s != AIR and (yy <= max(old, y) or land._kind(s) not in (land.MADE, land.WATER)):
                b.blocks.pop((x, yy, z), None)
        for yy in range(min(old, y) - 1, y):
            b.set(x, yy, z, "dirt")
        b.set(x, y, z, "grass_block")
        ground[(x, z)] = y


def _join(b: Build, ground, cells, y: int) -> None:
    """From a level place back to the land around it, one block at a time."""
    around, done = cells, set(cells)
    for k in range(1, 30):
        fresh = {(x + i, z + j) for x, z in around for i, j in SIDES.values()} - done
        fresh = {c for c in fresh if c in ground and c not in ground.built and c not in ground.water and abs(ground[c] - y) > k}
        if not fresh:
            break
        for c in fresh:
            _level(b, ground, [c], y + k if ground[c] > y else y - k)
        done |= fresh
        around = fresh


def settle(b: Build, ground, part: Build, gate: Cell, at: Cell, side: str = "south", y: Optional[int] = None, margin: int = 2) -> Spot:
    """Set a building on its plot. part, gate: what `house` returns, or any build with its front to the south and the street at its y = 0,
    and the (x, z) in front of its door. at: where that cell goes, on the edge of the street; side: where the door looks. The plot is
    levelled at y (default: the middle height under it), `margin` blocks around, and joins the land one block at a time; trees give way. A ValueError
    when it would run into something built: nothing is changed then."""
    if side not in TURNS:
        raise ValueError(f"unknown side {side!r} (use south, west, north or east)")
    turned, (gx, gz) = _turned(part, gate, TURNS[side])
    dx, dz = at[0] - gx, at[1] - gz
    foot = {(x + dx, z + dz) for (x, yy, z), s in turned.blocks.items() if 0 <= yy <= 2 and s != AIR}
    if y is None:
        heights = sorted(ground[c] for c in foot if c in ground)
        if not heights:
            raise ValueError(f"no ground under a building at {at}")
        y = heights[len(heights) // 2]
    hits = [(x + dx, yy + y, z + dz) for (x, yy, z), s in turned.blocks.items() if yy > 0 and s != AIR
            and land._kind(b.get(x + dx, yy + y, z + dz)) == land.MADE and (x + dx, z + dz) in ground.built]
    if hits:
        raise ValueError(f"the building at {at} runs into another one on {len(hits)} blocks, first at {min(hits)}: leave a gap, roofs included")
    plot = {(x + i, z + j) for x, z in foot for i in range(-margin, margin + 1) for j in range(-margin, margin + 1)}
    plot = {c for c in plot if c in ground and c not in ground.built and c not in ground.water}
    _level(b, ground, {c for c in plot if ground[c] != y or c in foot}, y)
    _join(b, ground, plot, y)
    b.paste(turned, dx, y, dz)
    ground.built.update({(x + dx, z + dz) for (x, yy, z), s in turned.blocks.items() if yy > 0 and s != AIR})
    return Spot((at[0], at[1]), side, y, foot)


def _curve(points, step: float = .5) -> List[Tuple[float, float]]:
    p, out = [points[0], *points, points[-1]], []
    for a, c, d, e in zip(p, p[1:], p[2:], p[3:]):
        n = max(2, int(math.dist(c, d) / step))
        for i in range(n):
            t = i / n
            out.append(tuple(.5 * (2 * q + (r - o) * t + (2 * o - 5 * q + 4 * r - s) * t * t + (3 * q - o - 3 * r + s) * t ** 3) for o, q, r, s in zip(a, c, d, e)))
    return out + [(float(points[-1][0]), float(points[-1][1]))]


def street(b: Build, ground, points, width: float = 4, spec=PAVING, slab: str = "cobblestone", fray: float = .5, seed: int = 0) -> Dict[Cell, int]:
    """A paved street that curves through the points. Its height follows the ground along its length, and a slab of the family `slab` waits before
    each block to climb: one walks up without a jump, even across. fray: how much its rim wavers (0: straight). It leaves buildings and water alone.
    Returns {(x, z): y}, for `doorstep` and to keep plants off. For a footpath in the grass, take nature.trail."""
    line, paint_ = _curve(points), resolve(spec)
    raw, last = [], None
    for px, pz in line:
        last = ground.get((round(px), round(pz)), last)
        raw.append(last)
    first = next((v for v in raw if v is not None), None)
    if first is None:
        raise ValueError("no ground under this street")
    raw = [first if v is None else v for v in raw]
    level = [round(sum(raw[max(0, i - 9):i + 10]) / len(raw[max(0, i - 9):i + 10])) for i in range(len(raw))]
    since = 9                                              # a step, then two blocks flat at least
    for i in range(1, len(level)):
        up = max(-1, min(1, level[i] - level[i - 1])) if since >= 4 else 0
        level[i], since = level[i - 1] + up, 0 if up else since + 1
    near: Dict[Cell, Tuple[float, int]] = {}
    r = width / 2 + 1
    for i, (px, pz) in enumerate(line):
        for x in range(math.floor(px - r), math.ceil(px + r) + 1):
            for z in range(math.floor(pz - r), math.ceil(pz + r) + 1):
                away = math.hypot(x - px, z - pz)
                if away < near.get((x, z), (99, 0))[0]:
                    near[(x, z)] = (away, i)
    laid: Dict[Cell, int] = {}
    for (x, z), (away, i) in near.items():
        if (x, z) not in ground or (x, z) in ground.water or (x, z) in ground.built:
            continue
        if away > width / 2 + .15 + fray * 2 * (value_noise3(x, 0, z, 2.5, 71 + seed) - .35):
            continue
        _level(b, ground, [(x, z)], level[i])
        b.blocks[(x, level[i], z)] = paint_(x, level[i], z)
        laid[(x, z)] = level[i]
    for (x, z), y in laid.items():
        if any(laid.get((x + i, z + j)) == y + 1 for i, j in SIDES.values()):
            b.set(x, y + 1, z, f"{family(slab).slab}[type=bottom]")
    return laid


def square(b: Build, ground, x: int, z: int, radius: float = 11, spec=PAVING, ring: Optional[str] = "polished_andesite", y: Optional[int] = None,
           seed: int = 0) -> Dict[Cell, int]:
    """A level paved square round (x, z), not quite round and not quite square, that joins the slope around it. ring: the stone of two circles drawn in the
    paving, None for none. y: its height, by default the middle height under it. Returns {(x, z): y} like `street`: add it to the ways."""
    paint_, r = resolve(spec), int(radius) + 2
    cells = {(i, j) for i in range(x - r, x + r + 1) for j in range(z - r, z + r + 1)
             if ((abs(i - x) / radius) ** 4 + (abs(j - z) / radius) ** 4) ** .25 < 1 + .07 * (value_noise3(i, 0, j, 3, 72 + seed) - .5)
             and (i, j) in ground and (i, j) not in ground.built and (i, j) not in ground.water}
    if not cells:
        raise ValueError(f"no free ground for a square at ({x}, {z})")
    if y is None:
        y = sorted(ground[c] for c in cells)[len(cells) // 2]
    _level(b, ground, cells, y)
    _join(b, ground, cells, y)
    mark = resolve(ring) if ring else None
    for i, j in cells:
        d = math.hypot(i - x, j - z)
        circle = mark and (radius * .36 <= d < radius * .36 + 1 or radius * .8 <= d < radius * .8 + 1)
        b.blocks[(i, y, j)] = (mark if circle else paint_)(i, y, j)
    return {c: y for c in cells}


GOODS = {
    "fruit": (("barrel[facing=up]", "melon"), ("composter[level=8]", None), ("barrel[facing=up]", "pumpkin")),
    "fish": (("barrel[facing=up]", "dead_tube_coral_fan[waterlogged=false]"), ("barrel[facing=up]", "white_carpet"),
             ("barrel[facing=up]", "dead_horn_coral_fan[waterlogged=false]")),
    "flowers": (("spruce_slab[type=top]", "potted_red_tulip"), ("spruce_slab[type=top]", "potted_oxeye_daisy"), ("spruce_slab[type=top]", "potted_cornflower")),
    "bread": (("spruce_slab[type=top]", "cake[bites=0]"), ("hay_block[axis=y]", None), ("spruce_slab[type=top]", "candle[candles=3,lit=false]")),
    "cloth": (("red_wool", "red_carpet"), ("blue_wool", "yellow_carpet"), ("green_wool", "white_carpet")),
}


def stall(b: Build, x: int, y: int, z: int, facing: str = "south", goods: str = "fruit", colour: str = "red", wood: str = "spruce") -> None:
    """A market stall 5 wide and 3 deep under a striped awning. (x, y, z): the middle of its counter, y the first layer above the paving; the
    customers stand on the `facing` side. goods: fruit, fish, flowers, bread, cloth."""
    if goods not in GOODS:
        raise ValueError(f"unknown goods {goods!r} (use {', '.join(GOODS)})")
    if facing not in TURNS:
        raise ValueError(f"unknown side {facing!r} (use south, west, north or east)")
    p, fam = Build("stall"), family(wood)
    for i in (0, 4):
        p.fill(i, 1, 2, i, 2, 2, fam.fence)
        p.fill(i, 1, 0, i, 3, 0, fam.fence)
    for i in range(5):
        cloth = f"{colour if i % 2 == 0 else 'white'}_wool"
        for yy, k in ((3, 2), (4, 1), (4, 0)):
            p.set(i, yy, k, cloth)
    for i, (low, top) in zip((1, 2, 3), GOODS[goods]):
        p.set(i, 1, 2, low)
        if top:
            p.set(i, 2, 2, top)
    p.set(1, 1, 0, "barrel[facing=up]")
    p.set(3, 1, 0, "chest[facing=south]")
    p.set(2, 3, 1, "lantern[hanging=true]")
    turned, (cx, cz) = _turned(p, (2, 2), TURNS[facing])
    b.paste(turned, x - cx, y - 1, z - cz)


def doorstep(b: Build, ground, spot: Spot, ways, spec=PAVING, width: int = 3) -> Set[Cell]:
    """Pave the way from a door to the nearest cell of `ways` (what `street` returned). Returns the cells it paved."""
    if not ways:
        raise ValueError("no street to join")
    paint_, (x, z), (i, j) = resolve(spec), spot.door, SIDES[spot.side]
    ahead = lambda c: (c[0] - x) * i + (c[1] - z) * j
    goal = min((c for c in ways if ahead(c) >= 0), key=lambda c: (math.dist(c, (x, z)), c), default=min(ways, key=lambda c: math.dist(c, (x, z))))
    line = [(x, z)]
    while (x, z) != goal:
        if (goal[0] - x) * i + (goal[1] - z) * j > 0:      # first straight ahead, then along the street
            x, z = x + i, z + j
        elif goal[0] != x:
            x += 1 if goal[0] > x else -1
        else:
            z += 1 if goal[1] > z else -1
        line.append((x, z))
    laid = set()
    for px, pz in line:
        for k in range(-(width // 2), width - width // 2):
            c = (px + (k if j else 0), pz + (k if i else 0))
            if c in ground and c not in ways and c not in ground.water and (c not in ground.built or c == spot.door) and abs(ground[c] - spot.y) <= 1:
                b.blocks[(c[0], ground[c], c[1])] = paint_(c[0], ground[c], c[1])
                laid.add(c)
    return laid
