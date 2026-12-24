"""Gothic stonework: pointed arches, windows with tracery and coloured glass, rose windows, rib vaults, flying buttresses, pinnacles,
portals, arcades and spires, for cathedrals, abbeys, chapels, colleges and castles.

On a wall, (x, y, z) is a cell of its outer face and `facing` the side the wall looks to; the tools work inwards from there. Widths are odd:
an arch needs a middle. A pointed arch is given by its span and its rise, from the springing (where the curve starts) to the point."""
import math
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple

from . import elements
from .blockstate import AIR
from .build import Build
from .elements import OPPOSITE, _along, _dir
from .families import family
from .material import resolve

Cell = Tuple[int, int, int]
# ground of the window, second colour, medallions, sparks
GLASS = {"blue": ("blue", "light_blue", "red", "yellow"), "red": ("red", "orange", "blue", "yellow"), "green": ("green", "cyan", "yellow", "white"),
         "gold": ("yellow", "orange", "red", "white"), "purple": ("purple", "magenta", "light_blue", "yellow"),
         "pale": ("light_gray", "white", "light_blue", "yellow")}


# --- the curve -------------------------------------------------------------------------------------------------------------------------------

def rise_at(u: float, span: float, rise: float) -> float:
    """Height of a pointed arch above its springing, `u` blocks from its middle: `rise` in the middle, 0 at span / 2 and beyond."""
    if span <= 0 or rise < span / 2 - 1e-9:
        raise ValueError(f"a pointed arch {span} wide must rise by {span / 2} at least, not {rise}")
    r = (rise * rise + span * span / 4) / span
    d = min(abs(u), span / 2) + r - span / 2
    return math.sqrt(max(0.0, r * r - d * d))


def _heading(facing) -> Tuple[float, float]:
    """A side, or any direction (dx, dz), as a vector of length 1."""
    if isinstance(facing, str):
        return _dir(facing)
    n = math.hypot(*facing)
    if not n:
        raise ValueError("facing must be a side or a direction (dx, dz)")
    return facing[0] / n, facing[1] / n


def _sector(i: int, k: int, way: Tuple[float, float], bays: int) -> Tuple[float, float, float]:
    """For a cell (i, k) from the middle of a round end: how far ahead it lies, its distance, and its place in turns of one bay from the left end."""
    ahead, side = i * way[0] + k * way[1], k * way[0] - i * way[1]
    return ahead, math.hypot(i, k), (math.atan2(side, ahead) + math.pi / 2) / (math.pi / bays)


def _shape(width: int, height: int, rise: Optional[float]) -> Tuple[Dict[int, int], float]:
    """{offset from the middle: number of open cells above the sill}, and the rise."""
    if width < 1 or width % 2 == 0:
        raise ValueError(f"width must be odd, not {width}: a pointed arch has a middle")
    rise = float(math.ceil(width * .87) if rise is None else rise)
    if height < rise + 1:
        raise ValueError(f"height {height} is too low for an arch {width} wide that rises by {rise:g}: {math.ceil(rise) + 1} at least")
    half = width // 2
    return {a: math.ceil(height - rise + rise_at(a, width, rise) - .5) for a in range(-half, half + 1)}, rise


def _frame(x: int, y: int, z: int, facing: str):
    """(a, h, k) -> cell: a along the wall, h up, k inwards."""
    (dx, dz), (ax, az) = _dir(facing), _along(facing)
    return lambda a, h, k=0: (x + ax * a - dx * k, y + h, z + az * a - dz * k)


def _line(b: Build, at, shape: Dict[int, int], spec, k: int = 0) -> None:
    """Dress the stones round an opening, in layer k: only where there is a wall."""
    fn = resolve(spec)
    inside = {(a, h) for a, top in shape.items() for h in range(top)}
    for a, h in {(a + i, h + j) for a, h in inside for i in (-1, 0, 1) for j in (-1, 0, 1)} - inside:
        p = at(a, h, k)
        if h >= 0 and b.get(*p) != AIR:
            b.blocks[p] = fn(*p)


# --- openings -------------------------------------------------------------------------------------------------------------------------------

def arch(b: Build, x: int, y: int, z: int, facing: str, width: int = 5, height: int = 9, rise: Optional[float] = None, depth: int = 1,
         frame=None) -> Set[Cell]:
    """Cut a pointed opening `depth` blocks deep; (x, y, z) is its lowest middle cell, height goes to the point. frame: the stone round it on the
    face. Returns the cells it opened."""
    shape, _ = _shape(width, height, rise)
    at, cut = _frame(x, y, z, facing), set()
    if frame is not None:
        _line(b, at, shape, frame)
    for a, top in shape.items():
        for h in range(top):
            for k in range(depth):
                p = at(a, h, k)
                b.blocks[p] = AIR
                cut.add(p)
    return cut


def _colour(theme: Sequence[str], e: float, h: int) -> str:
    ground, second, medal, spark = theme
    d = e + abs(h % 6 - 3)
    return spark if d < 1 else medal if d < 2 else second if d < 3 else ground


def _theme(glass) -> Sequence[str]:
    if isinstance(glass, str):
        if glass not in GLASS:
            raise ValueError(f"unknown glass {glass!r} (use {', '.join(GLASS)}, or four colours)")
        return GLASS[glass]
    if len(glass) != 4:
        raise ValueError("glass needs four colours: ground, second, medallions, sparks")
    return tuple(glass)


def _lights(width: int, height: int, rise: Optional[float], theme):
    """What stands in a pointed window: {(a, h): colour, or None for the stone of its mullions and tracery}, its shape and its rise."""
    shape, rise = _shape(width, height, rise)
    half, spring, cells = width // 2, height - round(rise), {(a, h) for a, top in shape.items() for h in range(top)}
    bars, eye, radius = [], None, 0.0
    if width >= 5:
        bars = [0] if width <= 7 else [-2, 2]
        eye, radius = ((0, spring + 2.5), 1.2) if width == 5 else ((0, spring + round(rise * .55)), (width - 1) / 4 - .2)
    middles = [0.0] if not bars else [-(half + 1) / 2, (half + 1) / 2] if len(bars) == 1 else [-(half + 3) / 2, 0.0, (half + 3) / 2]
    out: Dict[Tuple[int, int], Optional[str]] = {}
    for a, h in cells:
        k, m = h - spring, min(middles, key=lambda c: abs(c - a))
        d = math.hypot(a - eye[0], h - eye[1]) if eye else 99
        solid = a in bars and k < 1
        if width == 5:
            solid = solid or k == 1 and abs(a) == 1
        elif eye and not solid and k >= 0 and d > radius:
            head = (half - 1) / 2 if len(bars) == 1 else 1
            light = k < 1 or abs(a - m) <= head + .5 - k * .8       # still under the point of one of the lights
            solid = not light and (d <= radius + 1.3 or any(abs(a + i - m) <= head + .5 - (k + j) * .8 for i, j in ((1, 0), (-1, 0), (0, -1))))
        if solid:
            out[(a, h)] = None
        elif eye and d <= radius + .1 and k >= 1:
            out[(a, h)] = theme[3] if d < .8 else theme[2]
        else:
            out[(a, h)] = _colour(theme, abs(a) - 1 if width == 5 else abs(a - m), h)
    return out, shape, rise


def window(b: Build, x: int, y: int, z: int, facing: str, width: int = 5, height: int = 12, rise: Optional[float] = None, depth: int = 2,
           frame="stone_bricks", glass="blue", sill: Optional[str] = None) -> int:
    """A pointed window with coloured glass, set back in the last of its `depth` layers. From 5 wide it has mullions, from 7 an eye above them, all in the
    stone of `frame`. glass: blue, red, green, gold, purple, pale, or four colours. sill: a family whose stairs make a sloping sill in front of the glass.
    Returns the number of panes."""
    lights, shape, rise = _lights(width, height, rise, _theme(glass))
    arch(b, x, y, z, facing, width, height, rise, depth, frame)
    at, stone, half, n = _frame(x, y, z, facing), resolve(frame), width // 2, 0
    for (a, h), c in lights.items():
        p = at(a, h, depth - 1)
        if c is None:
            b.blocks[p] = stone(*p)
        else:
            b.set(*p, f"{c}_stained_glass")
            n += 1
    if sill and depth > 1:
        for a in range(-half, half + 1):
            for k in range(depth - 1):
                b.set(*at(a, 0, k), f"{family(sill).stairs}[facing={OPPOSITE[facing]},half=bottom]" if k == 0 else family(sill).block)
    return n


def rose(b: Build, x: int, y: int, z: int, facing: str, radius: int = 6, depth: int = 2, stone="stone_bricks", glass="blue") -> int:
    """A round window; (x, y, z) is its middle. An eye, a ring of stone from 5 of radius, eight spokes and coloured petals, set back in the last of its `depth`
    layers. The stones round it are dressed too. Returns the number of panes."""
    if radius < 2:
        raise ValueError("a rose needs a radius of 2 at least")
    theme, at, fn, n = _theme(glass), _frame(x, y, z, facing), resolve(stone), 0
    for a in range(-radius - 1, radius + 2):
        for h in range(-radius - 1, radius + 2):
            d = math.hypot(a, h)
            if d >= radius + .5:
                p = at(a, h)
                if d < radius + 1.5 and b.get(*p) != AIR:
                    b.blocks[p] = fn(*p)
                continue
            for k in range(depth - 1):
                b.blocks[at(a, h, k)] = AIR
            p, i, j = at(a, h, depth - 1), abs(a), abs(h)
            big = radius >= 5
            if big and d < 1.5 or d < .5:
                c = theme[3] if d < .5 else theme[2]
            elif big and d < 2.5 or i == j or 0 in (i, j):
                b.blocks[p] = fn(*p)
                continue
            else:                                          # a petal: its heart, its foot, its rim
                off = abs(math.degrees(math.atan2(j, i)) % 45 - 22.5)
                t = (d - 2.5) / (radius - 2.5) if big else 0
                c = (theme[2] if d < 2.5 else theme[0]) if not big else theme[1] if t < .3 else theme[3] if t > .85 and off < 9 else theme[2] if off < 13 and .4 < t < .85 else theme[0]
            b.set(*p, f"{c}_stained_glass")
            n += 1
    return n


def arcade(b: Build, x: int, y: int, z: int, facing: str, arches: int, height: int = 4, stone: str = "stone_brick", post=None, back=None) -> int:
    """A row of small arches, 2 wide each between thin posts: a gallery, a triforium, one side of a cloister. (x, y, z): the foot of the first post; the row runs
    towards +x or +z over 3 * arches + 1 blocks. post: its block (default the wall of the family). back: what closes the arches one block behind."""
    if arches < 1 or height < 3:
        raise ValueError("an arcade needs 1 arch and a height of 3 at least")
    fam, at = family(stone), _frame(x, y, z, facing)
    post = post or fam.wall
    first, last = ("west", "east") if facing in ("north", "south") else ("north", "south")
    for a in range(3 * arches + 1):
        for h in range(height):
            if a % 3 == 0:
                s = post if h < height - 1 else fam.block
            else:
                s = AIR if h < height - 1 else f"{fam.stairs}[facing={first if a % 3 == 1 else last},half=top]"
            b.set(*at(a, h), s)
            if back is not None:
                b.set(*at(a, h, 1), back)
    return (3 * arches + 1) * height


def gable(b: Build, x: int, y: int, z: int, facing: str, width: int, height: int, stone: str = "stone_brick", fill=None) -> int:
    """A steep gable one block thick: two raking lines from (x, y, z) +- width / 2 up to a point, with crockets and a finial. fill: the stone between them (None: open).
    Over a portal or a window, stand it one block in front of the wall."""
    if width < 3 or height < 2:
        raise ValueError("a gable needs 3 wide and 2 high at least")
    fam, at, half, n = family(stone), _frame(x, y, z, facing), width // 2, 0
    fn = resolve(fill) if fill is not None else None
    edge = [round(half * (1 - h / height)) for h in range(height + 1)]
    for h in range(height + 1):
        inner = edge[h + 1] + 1 if h < height else 0
        for a in range(-edge[h], edge[h] + 1):
            p = at(a, h)
            if abs(a) >= min(inner, edge[h]):
                b.set(*p, fam.block)
                n += 1
            elif fn is not None:
                b.blocks[p] = fn(*p)
                n += 1
    for h in range(2, height, 3):
        for s in (-1, 1):
            p = at(s * (edge[h] + 1), h)
            if b.get(*p) == AIR:
                b.set(*p, fam.wall)
                n += 1
    b.set(*at(0, height + 1), fam.wall)
    return n + 1


def portal(b: Build, x: int, y: int, z: int, facing: str, width: int = 3, height: int = 9, orders: int = 3, depth: Optional[int] = None,
           stones: Sequence = ("polished_andesite", "stone_bricks"), tympanum="chiseled_stone_bricks", doors: bool = True, wood: str = "dark_oak",
           rise: Optional[float] = None) -> Set[Cell]:
    """A deep doorway whose arches step inwards, `orders` of them, in the two `stones` by turns. (x, y, z): the lowest middle cell on the face, at walking height. The
    inner opening is `width` wide (3, 5 or 7) and `height` high; the outer one 2 * orders wider. With doors: a post in the middle, a door or a pair of doors on each side, and a
    carved tympanum above. depth: thickness of the wall (default orders + 1). Returns the cells it opened."""
    depth = orders + 1 if depth is None else depth
    if depth <= orders:
        raise ValueError(f"a portal with {orders} orders needs a wall {orders + 1} thick at least")
    if doors and width not in (3, 5, 7):
        raise ValueError("with doors, a portal is 3, 5 or 7 wide")
    at, cut = _frame(x, y, z, facing), set()
    for k in range(orders):
        w, h = width + 2 * (orders - k), height + orders - k
        r = None if rise is None else rise + orders - k
        shape, _ = _shape(w, h, r)
        cx, cy, cz = at(0, 0, k)
        cut |= arch(b, cx, cy, cz, facing, w, h, r, 1)
        _line(b, at, shape, stones[k % len(stones)], k)
    shape, _ = _shape(width, height, rise)
    _line(b, at, shape, stones[orders % len(stones)], orders)
    high, half, carve = 3 if doors else height, width // 2, resolve(tympanum)
    for a, top in shape.items():
        for h in range(top):
            for k in range(orders, depth):
                p = at(a, h, k)
                if h < high and not (doors and a == 0 and k == orders):
                    b.blocks[p] = AIR
                    cut.add(p)
                elif k == orders:
                    b.blocks[p] = carve(*p)
    if doors:
        beam = resolve(stones[0])
        for a in range(-half, half + 1):
            p = at(a, 2, orders)
            b.blocks[p] = beam(*p)
            cut.discard(p)
            if a:
                c = at(a, 0, orders)
                left = _left_hinge(facing, a, half)
                elements.door(b, *c, facing, wood=wood, hinge="left" if left else "right")
        for h in range(2):
            p = at(0, h, orders)
            b.blocks[p] = beam(*p)
    return cut


def _left_hinge(facing: str, a: int, half: int) -> bool:
    """Leaves of a pair open away from each other; a single leaf is hung on the jamb."""
    outer = abs(a) == half if half > 1 else True
    side = (a > 0) == outer                                 # the leaf is hung towards +a
    return side if facing in ("south", "west") else not side


# --- vaults ---------------------------------------------------------------------------------------------------------------------------------

def _raise(b: Build, y: int, high: Dict[Tuple[int, int], float], paths: Iterable[List[Tuple[int, int]]], web, rib) -> int:
    """The shell of a vault from the height of its underside at each cell, then ribs that hang one block below it along the paths."""
    top = {c: max(0, math.ceil(h - .5)) for c, h in high.items()}
    skin, bone, n = resolve(web), resolve(rib), 0
    for (x, z), t in top.items():
        up = max(top.get((x + i, z + j), 0) for i in (-1, 0, 1) for j in (-1, 0, 1))
        for k in range(t, max(t + 1, up)):
            b.blocks[(x, y + k, z)] = skin(x, y + k, z)
            n += 1
    for path in paths:
        path = [c for c in path if c in top]
        for i, (x, z) in enumerate(path):
            t = top[(x, z)]
            low = min([t - 1] + [top[c] for c in path[max(0, i - 1):i + 2]])
            for k in range(0 if i in (0, len(path) - 1) else max(0, low), t):
                b.blocks[(x, y + k, z)] = bone(x, y + k, z)
                n += 1
    return n


def _diagonal(x0: int, z0: int, x1: int, z1: int, turn: int) -> List[Tuple[int, int]]:
    """From corner to corner, the same seen from both ends and from the other diagonal."""
    long_x = x1 - x0 >= z1 - z0
    (a0, a1), (c0, c1) = ((x0, x1), (z0, z1)) if long_x else ((z0, z1), (x0, x1))
    mid, half, ca, ha = (c0 + c1) / 2, (c1 - c0) / 2, (a0 + a1) / 2, max(.5, (a1 - a0) / 2)
    out = []
    for a in range(a0, a1 + 1):
        o = (a - ca) / ha * half * turn
        s, whole = (1 if o > 0 else -1), (c1 - c0) % 2 == 0
        cells = [int(mid + s * math.floor(abs(o) + .5))] if whole else [int(mid + s * (math.floor(abs(o)) + .5))] if o else [int(mid - .5), int(mid + .5)]
        out += [(a, c) if long_x else (c, a) for c in cells if c0 <= c <= c1]
    return out


def rib_vault(b: Build, x0: int, z0: int, x1: int, z1: int, y: int, rise: float, web="calcite", rib="stone_bricks", boss="chiseled_stone_bricks",
              walls: str = "xz") -> int:
    """One bay of a rib vault over the free cells x0..x1, z0..z1: two pointed tunnels that cross, ribs along the diagonals, a boss in the middle. y: its first layer (the
    springing); the underside of the crown is at y + rise. walls: the directions in which a wall stands beside the bay: "xz" a closed room, "x" a nave along z (its bays share the rows
    z0 and z1, where an arch goes across), "z" a nave along x, "" a bay on four pillars. Returns the layer above the crown."""
    if x1 - x0 < 2 or z1 - z0 < 2:
        raise ValueError("a bay needs 3 cells each way at least")
    sx, sz = x1 - x0 + ("x" in walls), z1 - z0 + ("z" in walls)
    cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
    high = {(x, z): max(rise_at(x - cx, sx, rise), rise_at(z - cz, sz, rise)) for x in range(x0, x1 + 1) for z in range(z0, z1 + 1)}
    paths = [_diagonal(x0, z0, x1, z1, t) for t in (1, -1)]
    if "z" not in walls:
        paths += [[(x, z) for x in range(x0, x1 + 1)] for z in (z0, z1)]
    if "x" not in walls:
        paths += [[(x, z) for z in range(z0, z1 + 1)] for x in (x0, x1)]
    _raise(b, y, high, paths, web, rib)
    top = max(0, math.ceil(rise - .5))
    if boss:
        for x in {math.floor(cx), math.ceil(cx)}:
            for z in {math.floor(cz), math.ceil(cz)}:
                b.set(x, y + top - 1, z, boss)
    return y + top + 1


def apse_vault(b: Build, cx: int, cz: int, facing, radius: float, y: int, rise: float, web="calcite", rib="stone_bricks", boss="chiseled_stone_bricks",
               bays: int = 5, inner: float = 0.0) -> int:
    """The vault of a round end: a half circle round (cx, cz) towards `facing`, over the free cells nearer than `radius`, with one rib between two windows, all meeting in one boss.
    inner: the outside of the ring of pillars, for the walk round it (an ambulatory). Its straight side is the row of (cx, cz): end the last bay of the nave there."""
    way, step = _heading(facing), math.pi / bays
    span, mid = (radius - inner, (radius + inner) / 2) if inner else (2 * radius, 0.0)
    side = min(2 * rise, step * radius)
    high, reach = {}, math.ceil(radius)
    for i in range(-reach, reach + 1):
        for k in range(-reach, reach + 1):
            ahead, r, t = _sector(i, k, way, bays)
            if ahead > -.5 and inner <= r < radius:
                t = min(max(t, 0.0), float(bays))
                w = 2 * (t - min(bays - 1, math.floor(t + 1e-9))) - 1 if r else 0
                high[(cx + i, cz + k)] = max(rise_at(r - mid, span, rise), rise_at(w * side / 2, side, rise))

    def path(t0, r0, t1, r1):
        cells = []
        for s in range(65):
            r, t = r0 + (r1 - r0) * s / 64, (t0 + (t1 - t0) * s / 64) * step - math.pi / 2
            u, v = r * math.cos(t), r * math.sin(t)
            c = (cx + round(u * way[0] - v * way[1]), cz + round(u * way[1] + v * way[0]))
            if c in high and c not in cells:
                cells.append(c)
        return cells

    paths = [path(i, inner, i, radius) for i in range(bays + 1)]
    if inner:
        paths += [path(i, r0, i + 1, r1) for i in range(bays) for r0, r1 in ((inner, radius), (radius, inner))]
    _raise(b, y, high, paths, web, rib)
    top = max(0, math.ceil(rise - .5))
    if boss and not inner:
        b.set(cx, y + top - 1, cz, boss)
    return y + top + 1


def apse_openings(b: Build, cx: int, cz: int, facing, inner: float, outer: float, y: int, width: int = 3, height: int = 10, rise: Optional[float] = None, bays: int = 5,
                  glass=None, frame=None) -> int:
    """One arch in the middle of each bay of a round wall, whose cells lie between `inner` and `outer` from (cx, cz): the pillars of a choir, the door of each chapel, or, with `glass`, its
    windows. facing: the side of the round end, or any direction (dx, dz). Returns the number of cells opened or glazed."""
    way, n, dress = _heading(facing), 0, resolve(frame) if frame is not None else None
    lights, shape, _ = _lights(width, height, rise, _theme(glass or "blue"))
    reach, edge = math.ceil(outer), {(a + i, h + j) for a, h in lights for i in (-1, 0, 1) for j in (-1, 0, 1)} - set(lights)
    for i in range(-reach, reach + 1):
        for k in range(-reach, reach + 1):
            ahead, r, t = _sector(i, k, way, bays)
            if ahead < -.5 or not inner <= r < outer:
                continue
            bay = min(bays - 1, max(0, math.floor(t)))
            a = round(r * math.sin((t - bay - .5) * math.pi / bays))
            for h in range(height + 1):
                p = (cx + i, y + h, cz + k)
                if (a, h) in lights:
                    colour = lights[(a, h)]
                    if glass is None or r >= inner + 1:
                        b.blocks[p] = AIR
                    elif colour is None:
                        b.blocks[p] = (dress or resolve("stone_bricks"))(*p)
                    else:
                        b.set(*p, f"{colour}_stained_glass")
                    n += glass is None or r < inner + 1
                elif dress and (a, h) in edge and b.get(*p) != AIR:
                    b.blocks[p] = dress(*p)
    return n


# --- outside --------------------------------------------------------------------------------------------------------------------------------

def buttress(b: Build, x: int, y: int, z: int, facing: str, stages: Sequence[Tuple[int, int]], width: int = 3, spec="stone_bricks", cap: str = "stone_brick") -> int:
    """A buttress that steps back as it rises. (x, y, z): its middle cell at the foot, the first in front of the wall. stages: (top, depth) from the lowest and deepest to the
    highest; `top` is the layer of the sloping stones (stairs of the family `cap`) that end the stage. Returns the number of cells set."""
    if not stages or any(b1 <= a1 or b2 > a2 for (a1, a2), (b1, b2) in zip(stages, stages[1:])) or stages[0][0] <= y or stages[-1][1] < 1:
        raise ValueError("stages go up, (top, depth) each, and none is deeper than the one below")
    at, fn, n = _frame(x, 0, z, OPPOSITE[facing]), resolve(spec), 0
    for top, depth in stages:
        for a in range(-(width // 2), width - width // 2):
            for k in range(depth):
                for h in range(y, top + 1):
                    p = at(a, h, k)
                    if h == top and k == depth - 1:
                        b.set(*p, f"{family(cap).stairs}[facing={OPPOSITE[facing]},half=bottom]")
                    else:
                        b.blocks[p] = fn(*p)
                    n += 1
    return n


def flying_buttress(b: Build, x: int, y: int, z: int, facing, reach: int, drop: int, spec="stone_bricks", coping: Optional[str] = "stone_brick") -> int:
    """Half an arch that carries the push of a vault over the aisle. (x, y, z): the free cell against the wall under its highest point; it goes `reach` blocks towards `facing`, down by `drop`,
    and ends against a pier that you build there. facing: a side, or any direction (dx, dz) round an apse. coping: the family of the sloping stones on top."""
    if reach < 3 or drop < 0:
        raise ValueError("a flying buttress needs a reach of 3 at least and a drop of 0 or more")
    (dx, dz), fn, n = _heading(facing), resolve(spec), 0
    coping = coping if isinstance(facing, str) else None
    top = [y - round(drop * k / (reach - 1)) for k in range(reach)]
    foot = y - drop - math.ceil(reach * .7)
    for k in range(reach):
        low = min(top[k] - 1, round(foot + (y - 2 - foot) * math.sqrt(1 - ((k + .5) / reach) ** 2)))
        for yy in range(low, top[k] + 1):
            p = (x + round(dx * k), yy, z + round(dz * k))
            falls = yy == top[k] and k + 1 < reach and top[k + 1] < top[k]
            if coping and falls:
                b.set(*p, f"{family(coping).stairs}[facing={OPPOSITE[facing]},half=bottom]")
            else:
                b.blocks[p] = fn(*p)
            n += 1
    return n


def pinnacle(b: Build, x: int, y: int, z: int, height: int = 6, stone: str = "stone_brick", size: int = 1) -> int:
    """A small spire that weighs down a buttress or ends a corner: a shaft, a crown of little gables, a point. size: 1 or 3 blocks wide."""
    if size not in (1, 3) or height < (4 if size == 1 else 6):
        raise ValueError("a pinnacle is 1 wide and 4 high at least, or 3 wide and 6 high at least")
    fam, n0, r = family(stone), len(b.blocks), size // 2
    shaft = max(1, round(height * .4))
    point = max(1, round(height * .3))
    b.fill(x - r, y, z - r, x + r, y + shaft - 1, z + r, fam.block)
    b.fill(x, y + shaft, z, x, y + height - point - 1, z, fam.block)
    b.fill(x, y + height - point, z, x, y + height - 1, z, fam.wall)
    crown = y + shaft - 1 if size == 1 else y + shaft
    for f, (i, j) in elements.DIRS.items():
        for c in range(-r, r + 1):
            q = max(1, r)
            p = (x + i * q + (c if j else 0), crown, z + j * q + (c if i else 0))
            if size == 3 and c:
                b.set(*p, fam.wall)
            else:
                b.set(*p, f"{fam.stairs}[facing={OPPOSITE[f]},half=bottom]")
    return len(b.blocks) - n0


def round_roof(b: Build, cx: int, cz: int, facing: str, radius: float, y0: int, y1: Optional[int] = None) -> int:
    """Carry the roof of a nave round its apse, as half a cone with the same slope: every column takes what the straight roof has at the same distance from its ridge.
    (cx, cz): the centre of the round end, under the ridge, on the last row of the straight roof. y0, y1: the layers of the roof (y1: up to its top). Stairs become full
    blocks. Returns the number of cells set."""
    (dx, dz), (ax, az), n = _dir(facing), _along(facing), 0
    reach, high = math.ceil(radius), y1 if y1 is not None else max(p[1] for p in b.blocks)
    sample = {}
    for r in range(reach + 1):
        x, z = cx + ax * r - dx, cz + az * r - dz
        column = [(y, b.get(x, y, z)) for y in range(y0, high + 1)]
        sample[r] = [(y, family(s.split(":")[1].split("_stairs")[0]).block if "_stairs" in s else s) for y, s in column if s != AIR]
    widest = max(r for r in sample if sample[r])
    for a in range(-reach, reach + 1):
        for k in range(1, reach + 1):
            r = math.hypot(a, k)
            if r < radius:
                for y, s in sample[min(widest, round(r))]:
                    b.set(cx + ax * a + dx * k, y, cz + az * a + dz * k, s)
                    n += 1
    return n


def spire(b: Build, cx: int, cz: int, y: int, radius: float, height: int, spec="stone_bricks", rib="polished_andesite", crocket: Optional[str] = "stone_brick") -> int:
    """A hollow stone spire with eight sides, `height` layers from y to its point; ribs on its edges, crockets (small knobs) up the four corners that are seen most."""
    if radius < 1 or height < radius * 2:
        raise ValueError("a spire needs a radius of 1 at least and a height of twice its radius at least")
    fn, bone, n = resolve(spec), resolve(rib), 0

    def layer(r):
        lim = math.ceil(r)
        return {(i, j) for i in range(-lim, lim + 1) for j in range(-lim, lim + 1) if max(abs(i), abs(j)) <= r + .3 and abs(i) + abs(j) <= 1.42 * r + .35}

    r_at = lambda k: radius * (1 - k / (height - 1)) if k < height else 0
    for k in range(height):
        r, here = r_at(k), layer(r_at(k))
        inside = layer(r_at(k + 1) - 1.6) if r_at(k + 1) >= 2 else set()
        reach = max(abs(i) for i, _ in here)
        flat = max((abs(j) for i, j in here if abs(i) == reach), default=0)
        for i, j in here - inside:
            p, edge = (cx + i, y + k, cz + j), max(abs(i), abs(j)) == reach and min(abs(i), abs(j)) == flat
            b.blocks[p] = (bone if edge and r >= 1.5 else fn)(*p)
            n += 1
        if crocket and r >= 1.5 and k % 4 == 3:
            q = max(i for i, j in here if i == j)
            for si in (-1, 1):
                for sj in (-1, 1):
                    p = (cx + si * (q + 1), y + k, cz + sj * q)
                    if b.get(*p) == AIR:
                        b.set(*p, family(crocket).wall)
                        n += 1
    return n
