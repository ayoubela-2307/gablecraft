"""Changing land that is already there (a world the user copied, a finished scene): hills, mountains, cliffs, hollows,
canyons, caves, arches, waterfalls, lakes, islands, gentle slopes, level places. Every change joins the land around it and leaves
buildings and rivers alone.

    ground = land.read(b)
    changed = land.hill(b, ground, area, 8)

`ground` is the dict {(x, z): y} the tools of `nature` use, so rivers, trails and plants can follow."""
import heapq
import math
from collections import Counter
from typing import Dict, List, NamedTuple, Optional, Set, Tuple

from . import erosion, physics
from .build import Build
from .blockstate import AIR
from .material import Material, resolve
from .noise import fbm2, hash01, value_noise3

Cell = Tuple[int, int]
N4 = ((1, 0), (-1, 0), (0, 1), (0, -1))
N8 = N4 + ((1, 1), (1, -1), (-1, 1), (-1, -1))
FACING = {"south": (0, 1), "north": (0, -1), "east": (1, 0), "west": (-1, 0)}

SOIL = physics.SOIL - {"farmland"} | {"dirt_path", "clay", "snow_block", "powder_snow", "crimson_nylium", "warped_nylium", "soul_soil"}
NETHER = {"netherrack", "crimson_nylium", "warped_nylium", "soul_sand", "soul_soil", "blackstone", "basalt", "smooth_basalt", "magma_block"}
LAVA_BED = [("blackstone", 3), ("netherrack", 2), ("magma_block", 2), ("basalt[axis=y]", 1)]
LOOSE = {"sand", "red_sand", "gravel", "suspicious_sand", "suspicious_gravel", "soul_sand"}
ROCK = {"stone", "andesite", "diorite", "granite", "tuff", "deepslate", "cobblestone", "mossy_cobblestone", "cobbled_deepslate", "calcite",
        "dripstone_block", "sandstone", "red_sandstone", "blackstone", "basalt", "smooth_basalt", "netherrack", "end_stone", "obsidian",
        "magma_block", "bedrock", "terracotta", "white_terracotta", "orange_terracotta", "yellow_terracotta", "brown_terracotta",
        "red_terracotta", "light_gray_terracotta", "ice", "packed_ice", "blue_ice", "amethyst_block", "budding_amethyst", "ancient_debris"}
PLANTS = physics.FLOWERS | {"vine", "glow_lichen", "snow", "leaf_litter", "moss_carpet", "pale_moss_carpet", "dead_bush", "cactus", "cactus_flower",
                            "sugar_cane", "bamboo", "bamboo_sapling", "cocoa", "bee_nest", "hanging_roots", "spore_blossom", "stone_button",
                            "short_dry_grass", "tall_dry_grass", "sweet_berry_bush", "brown_mushroom", "red_mushroom", "crimson_roots",
                            "warped_roots", "nether_sprouts", "crimson_fungus", "warped_fungus", "mangrove_propagule", "azalea",
                            "flowering_azalea", "pale_hanging_moss", "resin_clump", "lily_pad", "small_dripleaf", "big_dripleaf",
                            "big_dripleaf_stem", "pointed_dripstone", "cave_vines", "cave_vines_plant", "weeping_vines", "weeping_vines_plant",
                            "twisting_vines", "twisting_vines_plant", "fire", "soul_fire"}
WATERY = {"water", "kelp", "kelp_plant", "seagrass", "tall_seagrass", "bubble_column", "sea_pickle"}
CANOPY = {"brown_mushroom_block", "red_mushroom_block", "nether_wart_block", "warped_wart_block", "shroomlight"}
PEBBLE = "minecraft:mossy_cobblestone_slab[type=bottom"            # as nature.trail lays them
NONE, PLANT, LEAF, LOG, WATER, FLOW, EARTH, MADE = range(8)

SKIN = 4                    # layers laid again under a new surface
MARGIN = 2                  # blocks left alone around a building
FACES = {"stone": (("stone", .5), ("andesite", .68), ("cobblestone", .8), ("mossy_cobblestone", 9)),
         "deepslate": (("deepslate", .55), ("tuff", .72), ("cobbled_deepslate", 9)),
         "netherrack": (("netherrack", .62), ("blackstone", .8), ("basalt", 9))}

LAYERS = {"stone": ("stone", "stone", "andesite", "stone", "tuff", "stone", "granite", "stone", "andesite"),
          "deepslate": ("deepslate", "tuff", "deepslate", "deepslate", "cobbled_deepslate"),
          "netherrack": ("netherrack", "netherrack", "blackstone", "netherrack", "basalt", "netherrack", "smooth_basalt"),
          "sandstone": ("sandstone", "sandstone", "white_terracotta", "sandstone", "sandstone", "yellow_terracotta"),
          "red_sandstone": ("terracotta", "orange_terracotta", "terracotta", "yellow_terracotta", "orange_terracotta", "red_terracotta",
                            "white_terracotta", "orange_terracotta", "brown_terracotta", "light_gray_terracotta")}

_KINDS: Dict[str, int] = {}


def _kind(state: str) -> int:
    k = _KINDS.get(state)
    if k is None:
        n = physics.name(state)
        if n in ("air", "cave_air", "void_air", "structure_void", "light"):
            k = NONE
        elif n in WATERY or "coral" in n and not n.endswith("_block"):
            k = FLOW if n == "water" and "level=" in state and "level=0]" not in state else WATER
        elif n in SOIL or n in LOOSE or n in ROCK or n.endswith(("_ore", "coral_block")) or n.startswith(("raw_", "infested_")):
            k = EARTH
        elif n in PLANTS or n.endswith(("_sapling", "_eyeblossom")):
            k = PLANT
        elif n.endswith("_leaves") or n in CANOPY:
            k = LEAF
        elif (n.endswith(("_log", "_wood", "_stem", "_hyphae")) or n == "mangrove_roots") and not n.startswith("stripped_"):
            k = LOG
        else:
            k = MADE
        _KINDS[state] = k
    return k


def _family(state: str) -> str:
    n = physics.name(state)
    return "soil" if n in SOIL else "loose" if n in LOOSE else "rock"


class Tree(NamedTuple):
    """A tree or a fallen trunk: its lowest log and all its blocks."""
    base: Tuple[int, int, int]
    cells: tuple


class Ground(dict):
    """{(x, z): y of the highest block of the ground}. Under water it is the bed.

    `water`: {(x, z): y of the surface}, of lava when the land is the Nether (`fluid`); `built`: columns with a building, never changed; `trees`: what
    follows the ground when it moves."""

    def __init__(self, *a):
        super().__init__(*a)
        self.water: Dict[Cell, int] = {}
        self.fluid = "minecraft:water"
        self.built: Set[Cell] = set()
        self.trees: List[Tree] = []
        self._flowing: Set[Cell] = set()
        self._shelves: Set[Cell] = set()            # thin rock over air: an arch, an overhang
        self._floor: Dict[Cell, int] = {}           # what a deep cellar allows
        self._wood: Set[tuple] = set()              # every block of the trees
        self._bottom = self._top = 0                # of the whole build


def columns(area, grow: int = 0) -> Set[Cell]:
    """The (x, z) columns of an area: cells (x, z), cells (x, y, z) such as the selection of the editor, or two
    opposite corners. grow: that many blocks wider on every side."""
    cells = [tuple(c) for c in area]
    flat = {(c[0], c[-1]) for c in cells}
    if len(cells) == 2 and isinstance(area, (tuple, list)):
        (x0, z0), (x1, z1) = ((c[0], c[-1]) for c in cells)
        flat = {(x, z) for x in range(min(x0, x1), max(x0, x1) + 1) for z in range(min(z0, z1), max(z0, z1) + 1)}
    for k in range(grow):                            # crosses and squares in turn: an octagon
        flat |= {(x + i, z + j) for x, z in flat for i, j in (N4 if k % 2 else N8)}
    return flat


# --- reading -----------------------------------------------------------------

def read(b: Build) -> Ground:
    """The ground of a build: its height under plants and trees, its water, and where the buildings are. Call it
    once, then give it to the tools below: they keep it up to date."""
    cols: Dict[Cell, Dict[int, int]] = {}
    logs, leaves, made, pebbles = set(), set(), set(), []
    earth = Counter()
    for s, n in Counter(b.blocks.values()).items():
        if _kind(s) == EARTH:
            earth[physics.name(s) in NETHER] += n
    fluid = "lava" if earth[True] > earth[False] else "water"             # in the Nether water dries up: there the seas are lava
    for p, s in b.blocks.items():
        k = _kind(s)
        if fluid == "lava" and k in (WATER, FLOW, MADE) and s.startswith(("minecraft:lava", "minecraft:water")):
            k = MADE if "water" in s else FLOW if "level=" in s and "level=0]" not in s else WATER
        if k:
            cols.setdefault((p[0], p[2]), {})[p[1]] = k
            if k == LOG:
                logs.add(p)
            elif k == LEAF:
                leaves.add(p)
            elif k == MADE:
                made.add((p[0], p[2]))
                if s.startswith(PEBBLE):
                    pebbles.append(p)
    for x, y, z in pebbles:                          # alone on the grass: laid by nature.trail, not by a builder
        cells = cols[(x, z)]
        if cells.get(y - 1) == EARTH and y + 1 not in cells and not any(
                cols.get((x + i, z + j), {}).get(y + d) == MADE for i, j in N8 for d in (-1, 0, 1)):
            cells[y] = PLANT
            if MADE not in cells.values():
                made.discard((x, z))
    ground = Ground()
    ground.fluid = "minecraft:" + fluid
    ground.trees, beams = _trees(cols, logs, leaves)
    ground._wood = {p for t in ground.trees for p in t.cells}
    for x, y, z in beams:
        cols[(x, z)][y] = MADE
        made.add((x, z))
    for c, cells in cols.items():
        _column(b, ground, c, cells, c in made)
    ground._bottom = min((min(cells) for cells in cols.values()), default=0)
    ground._top = max((max(cells) for cells in cols.values()), default=0)
    return ground


def _column(b: Build, ground: Ground, c: Cell, cells: Dict[int, int], has_made: bool) -> None:
    lowest, y = min(cells), max(cells)
    level, built = None, False
    while y >= lowest:
        k = cells.get(y, NONE)
        if k == MADE:
            built = True
        elif k in (WATER, FLOW) and level is None:
            level = y
            if k == FLOW:
                ground._flowing.add(c)
        elif k == EARTH:
            t = y
            while cells.get(t) == EARTH:
                t -= 1
            if y - t >= SKIN or t < lowest or _family(b.blocks[(c[0], y, c[1])]) != "rock":
                break
            if not (has_made and any(cells.get(v) == MADE for v in range(lowest, t + 1))):
                ground._shelves.add(c)
                break
            built, y = True, t + 1                   # a roof of stone: the ground is further down
        y -= 1
    else:                                            # no ground in the file here: open water, or a floor down to the bottom
        if built:
            ground.built.add(c)
        return
    if has_made:
        cellar = max((v for v in cells if v < y and cells[v] == MADE), default=None)
        if cellar is not None:
            built = built or y - cellar <= SKIN
            ground._floor[c] = cellar + SKIN
    ground[c] = y
    if built:
        ground.built.add(c)
    if level is not None:
        ground.water[c] = level


def _trees(cols, logs, leaves):
    """Trees (and trunks lying about), and the logs that belong to a building."""
    near = [(i, j, k) for i in (-1, 0, 1) for j in (-1, 0, 1) for k in (-1, 0, 1) if i or j or k]
    kind = lambda p: cols.get((p[0], p[2]), {}).get(p[1], NONE)
    groups, beams, left = [], [], set(logs)
    while left:
        group, todo = [], [left.pop()]
        green = touches = 0
        while todo:
            p = todo.pop()
            group.append(p)
            for i, j, k in near:
                q = (p[0] + i, p[1] + j, p[2] + k)
                if q in left:
                    left.discard(q)
                    todo.append(q)
                elif q in leaves:
                    green += 1
                elif abs(i) + abs(j) + abs(k) == 1 and kind(q) == MADE:
                    touches += 1
        if touches or green < 3 and len(group) > 12:
            beams += group
        else:
            groups.append(sorted(group, key=lambda p: (p[1], p[0], p[2])))
    owner = {p: i for i, group in enumerate(groups) for p in group}
    edge = sorted(owner)
    for _ in range(6):                               # as far as leaves live from a trunk
        grown = []
        for p in edge:
            for d in physics.SIDES.values():
                q = (p[0] + d[0], p[1] + d[1], p[2] + d[2])
                if q in leaves and q not in owner:
                    owner[q] = owner[p]
                    grown.append(q)
        edge = grown
    for p in sorted(owner):                          # vines, cocoa, snow: whatever holds on to it
        for d in physics.SIDES.values():
            q = (p[0] + d[0], p[1] + d[1], p[2] + d[2])
            while kind(q) == PLANT and q not in owner and kind((q[0], q[1] - 1, q[2])) != EARTH:
                owner[q] = owner[p]
                q = (q[0], q[1] - 1, q[2])
    parts: List[list] = [[] for _ in groups]
    for p, i in owner.items():
        parts[i].append(p)
    return [Tree(group[0], tuple(sorted(cells))) for group, cells in zip(groups, parts)], beams


# --- where a change may go ---------------------------------------------------------

def _widen(cells, n: int) -> Set[Cell]:
    out = set(cells)
    for _ in range(n):
        out |= {(x + i, z + j) for x, z in out for i, j in N8}
    return out


def _free(ground: Ground, area: Set[Cell], river: bool = False) -> Set[Cell]:
    """The columns of the area that may change: not the buildings and what is right beside them, not the water and
    its banks (unless `river`), not the edge of the file, which has to meet the world."""
    inside = area & ground.keys()
    if not inside:
        raise ValueError("no ground in this area: check its coordinates (they are those of the file)")
    shut = _widen(ground.built, MARGIN) | ground._shelves
    shut |= _widen(ground._flowing, 1) if river else _widen(ground.water, 1)
    free = {c for c in inside if c not in shut and all((c[0] + i, c[1] + j) in ground for i, j in N8)}
    if not free:
        raise ValueError("nothing can change here: the area holds only buildings, water, or the edge of the file")
    return free


def _depth(free: Set[Cell], doors=lambda c: False) -> Dict[Cell, float]:
    """How far each column is from the nearest one that stays (those for which `doors` is true do not count)."""
    out = {}
    for x, z in free:
        for i, j in N8:
            c = (x + i, z + j)
            if c not in free and not doors(c):
                out[(x, z)] = min(out.get((x, z), 9.0), 1.0 if not (i and j) else 1.4)
    todo = [(v, c) for c, v in out.items()]
    heapq.heapify(todo)
    while todo:
        v, c = heapq.heappop(todo)
        if v > out[c]:
            continue
        for i, j in N8:
            n = (c[0] + i, c[1] + j)
            w = v + (1.4 if i and j else 1.0)
            if n in free and w < out.get(n, 1e9):
                out[n] = w
                heapq.heappush(todo, (w, n))
    return {c: out.get(c, 99.0) for c in free}


def _dome(free: Set[Cell]) -> Dict[Cell, float]:
    """0 at the limits of the area, 1 at its heart, with round contours whatever its outline (a membrane)."""
    cells = sorted(free)
    index = {c: i for i, c in enumerate(cells)}
    none = len(cells)
    around = [tuple(index.get((x + i, z + j), none) for i, j in N4) for x, z in cells]
    depth = _depth(free)
    top = max(depth.values())
    u = [depth[c] * (2 * top - depth[c]) / 4 for c in cells] + [0.0]
    speed = 2 / (1 + math.sin(math.pi / (2 * top + 1)))
    for _ in range(int(2.5 * top) + 10):
        for i, (e, w, s, n) in enumerate(around):
            u[i] += speed * ((u[e] + u[w] + u[s] + u[n] + 1) / 4 - u[i])
    high = max(u)
    return {c: max(0.0, u[i]) / high for c, i in index.items()}


def _ease(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def _form(free: Set[Cell], seed: int) -> Dict[Cell, float]:
    """The dome of an area with a natural outline: spurs, coves and a heart that is not quite in the middle, so that
    the square of a selection does not show in the land."""
    dome = _dome(free)
    wide = max(5.0, .3 * math.sqrt(len(free)))
    form = {}
    for (x, z), t in dome.items():
        broad = min(1.0, max(0.0, 2.4 * (fbm2(x, z, wide, 2, seed + 7) - .5) + .5))
        fine = value_noise3(x, 5, z, max(3.5, wide / 3), seed + 8)
        cut = .42 * broad + .13 * fine
        form[(x, z)] = max(0.0, t - cut) / (1 - cut)
    high = max(form.values()) or 1.0
    return {c: t / high for c, t in form.items()}


def _grain(x, z, seed: int) -> float:
    """Small unevenness, so that slopes are not made with a ruler."""
    return 1.5 * (value_noise3(x, 3, z, 4.5, seed + 71) - .5) + (value_noise3(x, 4, z, 2.2, seed + 72) - .5)


def _tidy(ground: Ground, new: Dict[Cell, int]) -> Dict[Cell, int]:
    """No single column standing up or sunk in, and no new step where the area meets what stays."""
    at = lambda c: new.get(c, ground.get(c))
    for c in sorted(new):
        for i, j in N4:
            n = (c[0] + i, c[1] + j)
            if n not in new and n not in ground.water:
                gap = max(1, abs(ground[c] - ground[n]))
                new[c] = max(ground[n] - gap, min(ground[n] + gap, new[c]))
    for _ in range(2):
        for c in sorted(new):
            if new[c] < ground.water.get(c, -10 ** 6):               # a pool of one block is no hole
                continue
            beside = [at((c[0] + i, c[1] + j)) for i, j in N4]
            if new[c] > max(beside):
                new[c] = max(beside)
            elif new[c] < min(beside):
                new[c] = min(beside)
    return new


# --- the change itself ---------------------------------------------------------

class _Look(NamedTuple):
    top: str
    under: str
    rock: str


def _green(look: _Look) -> bool:
    """Earth where grass grows: not bare rock or sand, not the Nether."""
    return _family(look.top) == "soil" and physics.name(look.top) not in NETHER


def _ore(n: str) -> bool:
    """Found in the rock, never the rock itself: servers that hide their ores fill the ground with false ones."""
    return n.endswith("_ore") or n.startswith(("raw_", "infested_")) or n == "ancient_debris"


def _look(b: Build, ground: Ground, free: Set[Cell], reach: int = 4, green: bool = False) -> _Look:
    """What the land is made of here: its surface, the layers under it, the rock below. green: soil when there is
    some, although most of the land around is a beach."""
    x0, x1 = min(c[0] for c in free) - reach, max(c[0] for c in free) + reach
    z0, z1 = min(c[1] for c in free) - reach, max(c[1] for c in free) + reach
    tops, unders, rocks = Counter(), Counter(), Counter()
    for (x, z), y in ground.items():
        if not (x0 <= x <= x1 and z0 <= z <= z1) or (x, z) in ground.water or (x, z) in ground.built:
            continue
        tops[b.blocks[(x, y, z)]] += 1
        for d, count in ((2, unders), (6, rocks), (8, rocks)):
            s = b.blocks.get((x, y - d, z), AIR)
            if _kind(s) == EARTH and not _ore(physics.name(s)) and (d == 2 or _family(s) == "rock"):
                count[s] += 1
    families = Counter()
    for s, n in tops.items():
        families[_family(s)] += n
    main = families.most_common(1)[0][0] if families else "soil"
    if green and families["soil"] > .15 * sum(families.values()):
        main = "soil"
    nether = ground.fluid == "minecraft:lava"
    top = next((s for s, _ in tops.most_common() if _family(s) == main), "minecraft:crimson_nylium" if nether else "minecraft:grass_block[snowy=false]")
    under = next((s for s, _ in unders.most_common() if _family(s) == main and "grass_block" not in s), None)
    sandy = {"minecraft:sand": "minecraft:sandstone", "minecraft:red_sand": "minecraft:red_sandstone"}
    rock = rocks.most_common(1)[0][0] if rocks else sandy.get(top, "minecraft:netherrack" if nether else "minecraft:stone")
    return _Look(top, under or ("minecraft:netherrack" if physics.name(top) in NETHER else "minecraft:dirt" if main == "soil" else top), rock)


def _rock_face(look: _Look, rock, seed: int):
    if rock is not None:
        return resolve(rock)
    mix = FACES.get(physics.name(look.rock))
    if not mix:
        return lambda x, y, z: look.rock

    def fn(x, y, z):
        v = value_noise3(x, y, z, 4, seed + 51) + .25 * (hash01(x, y, z, seed + 5) - .5)
        n = next(n for n, limit in mix if v < limit)
        return "minecraft:" + n + ("[axis=y]" if n in ("deepslate", "basalt") else "")
    return fn


def _layers(look: _Look, rock, seed: int):
    """Rock in level beds of one to three blocks that bend a little, as a canyon shows them."""
    beds = LAYERS.get(physics.name(look.rock))
    if rock is not None or not beds:
        return _rock_face(look, rock, seed)
    pile: List[str] = []
    k = 0
    while len(pile) < 64:
        n = beds[int(hash01(k, 7, 0, seed + 53) * len(beds))]
        pile += [n] * (1 + int(2.6 * hash01(k, 8, 0, seed + 54)))
        k += 1

    def fn(x, y, z):
        n = pile[int(math.floor(y + 3 * value_noise3(x, 0, z, 22, seed + 55))) % len(pile)]
        return "minecraft:" + n + ("[axis=y]" if n in ("deepslate", "basalt") else "")
    return fn


class _Coat(NamedTuple):
    """What a column is made of, when it is not what the place is made of."""
    top: str
    under: Optional[str] = None                      # None: rock
    bare: bool = False                               # nothing grows on it
    over: Optional[str] = None                       # a layer of snow


def _reshape(b: Build, ground: Ground, area: Set[Cell], free: Set[Cell], new: Dict[Cell, float], seed: int, rock=None, bare=(),
             flood: bool = False, lake: Optional[int] = None, look: Optional[_Look] = None, paint=None, face=None) -> Set[Cell]:
    """Give the columns their new heights: surface and layers, rock where it is steep, water where it comes in,
    plants and trees moved with the ground. Returns the columns that changed.
    paint: from {column: new height}, the _Coat of those that get one."""
    old = {c: ground[c] for c in free}
    new = _tidy(ground, {c: int(math.floor(v + .5)) for c, v in new.items()})
    for c in new:
        floor = max((ground._floor.get((c[0] + i, c[1] + j), -10 ** 6) for i, j in N8 + ((0, 0),)))
        new[c] = max(new[c], min(old[c], floor))
    wet = _flood(ground, new, lake) if flood else {}
    new = {c: v for c, v in new.items() if v != old[c] or c in wet}
    if not new:
        return set()
    look, blocks = look or _look(b, ground, free), b.blocks
    face = face or _rock_face(look, rock, seed)
    bed = resolve(look.top)
    if ground.fluid == "minecraft:lava":
        bed = Material(LAVA_BED, scale=4, seed=seed)
    elif _family(look.top) == "soil":
        bed = Material([("sand", 4), ("gravel", 3), ("dirt", 2), ("clay", 1)], scale=5, seed=seed, grain=.12)

    coats = paint(new) if paint else {}
    for c, y in new.items():
        if ground.water.get(c, y + 1) <= y:          # it comes out of the water
            del ground.water[c]

    def clear(p, state=AIR):
        if p in blocks or state != AIR:
            blocks[p] = state

    moved = [t for t in ground.trees if (t.base[0], t.base[2]) in new]
    lifted = [(t, [(p, blocks[p]) for p in t.cells]) for t in moved]
    for t in moved:
        for p in t.cells:
            clear(p)
    covers = {}
    for (x, z), y in new.items():
        o, level = old[(x, z)], wet.get((x, z), ground.water.get((x, z)))
        covers[(x, z)] = cover = []
        yy = o + 1
        while len(cover) < 16 and (x, yy, z) not in ground._wood:
            s = blocks.get((x, yy, z), AIR)
            if not (_kind(s) in (PLANT, LEAF) or s.startswith(PEBBLE) or _kind(s) == WATER and s != "minecraft:water"):
                break
            cover.append(s)
            clear((x, yy, z))
            yy += 1
        top = blocks[(x, o, z)]
        below = blocks.get((x, o - 1, z), AIR)
        own = abs(y - o) <= 2 or _family(top) == _family(look.top)
        under = below if own and _kind(below) == EARTH and _family(below) == _family(top) and "grass_block" not in below else \
            look.under if _family(top) != "rock" or not own else look.rock
        coat = coats.get((x, z))
        if coat:
            top, under = coat.top or face(x, y, z), coat.under
        elif not own:
            top = look.top
        for yy in range(y + 1, o + 1):
            clear((x, yy, z))
        for yy in range(o, y - SKIN + 1):
            blocks[(x, yy, z)] = look.rock
        for yy in range(y - SKIN + 1, y):
            blocks[(x, yy, z)] = under or face(x, yy, z)
        if level is not None:
            for yy in range(y + 1, level + 1):
                blocks[(x, yy, z)] = ground.fluid
            if (x, z) in wet and _family(top) != "loose":
                top = bed(x, y, z)
        blocks[(x, y, z)] = top
    ground.update(new)
    ground.water.update(wet)
    ground._bottom = min(ground._bottom, min(new.values()) - SKIN + 1)
    ground._top = max(ground._top, max(new.values()) + 40)               # and the trees that went up with it
    changed = set(new)
    white = {c for c, coat in coats.items() if "snow" in coat.top}
    stony = _steep(b, ground, free, changed, face, bare, seed, white) | {c for c, coat in coats.items() if coat.bare}
    _shore(b, ground, wet, changed, bed, seed)
    for c, cover in covers.items():
        y, level = ground[c], ground.water.get(c)
        if c in wet or c in stony or not cover:
            continue
        if _kind(cover[0]) == WATER:
            cover = _cut(cover, (level or y) - y)
        for i, s in enumerate(cover):
            p = (c[0], y + 1 + i, c[1])
            here = blocks.get(p, AIR)
            if _kind(s) == WATER and (level is None or p[1] > level):
                break
            if here == AIR or _kind(s) == WATER:
                blocks[p] = s
    for (x, z), coat in coats.items():
        p = (x, ground[(x, z)], z)
        if coat.over and blocks.get((x, p[1] + 1, z), AIR) == AIR and _kind(blocks[p]) == EARTH:
            blocks[(x, p[1] + 1, z)] = coat.over
            if physics.name(blocks[p]) in ("grass_block", "podzol", "mycelium"):
                blocks[p] = f"minecraft:{physics.name(blocks[p])}[snowy=true]"
    _replant(b, ground, lifted, old, wet, stony)
    changed |= _mend(b, ground, changed, area)
    return changed


def _cut(cover: List[str], room: int) -> List[str]:
    """Sea plants in the water that is left above them."""
    cover = cover[:max(0, room)]
    if cover and physics.name(cover[-1]) == "kelp_plant":
        cover[-1] = "minecraft:kelp[age=25]"
    elif cover and "half=lower" in cover[-1]:
        cover[-1] = "minecraft:seagrass"
    return cover


def _flood(ground: Ground, new: Dict[Cell, int], lake: Optional[int]) -> Dict[Cell, int]:
    """Where the water comes in: {column: level}. Without a lake it is the river beside, if there is one."""
    wet, todo, leaks = {}, [], set()
    if lake is not None:
        wet = {c: lake for c, y in new.items() if y < lake and c not in ground.water}
    else:
        level = _river(ground, new)
        if level is None:
            return {}
        leaks = _leaks(ground, new, level)
        todo = [c for c, y in ground.water.items() if y == level and c not in ground._flowing]
    while todo:
        x, z = todo.pop()
        for i, j in N4:
            c = (x + i, z + j)
            if c in new and c not in wet and c not in leaks and c not in ground.water and new[c] < level:
                wet[c] = level
                todo.append(c)
    for x, z in sorted(wet):                         # a bank stays before lower land
        beside = [(x + i, z + j) for i, j in N4]
        if any(c not in wet and c not in ground.water and new.get(c, ground[c]) < wet[(x, z)] for c in beside):
            new[(x, z)] = wet.pop((x, z))
    for x, z in sorted(new):                         # higher water keeps its bank
        c = (x, z)
        high = max((ground.water.get((x + i, z + j), -10 ** 6) for i, j in N4))
        if c not in ground.water and high > max(new[c], wet.get(c, -10 ** 6)):
            new[c] = high
            wet.pop(c, None)
    return wet


def _leaks(ground: Ground, new: Dict[Cell, int], level: int) -> Set[Cell]:
    """Low land that goes on outside the area: a river let in there would run away."""
    low = lambda c: c not in ground.water and ground[c] < level
    todo = [c for c in new if low(c) and any((c[0] + i, c[1] + j) not in new and low((c[0] + i, c[1] + j)) for i, j in N4)]
    out = set(todo)
    while todo:
        x, z = todo.pop()
        for i, j in N4:
            c = (x + i, z + j)
            if c in new and c not in out and low(c):
                out.add(c)
                todo.append(c)
    return out


def _river(ground: Ground, cells) -> Optional[int]:
    """The level of the lowest still water in these columns or right beside them."""
    levels = [ground.water[c] for c in {(x + i, z + j) for x, z in cells for i, j in N4 + ((0, 0),)}
              if c in ground.water and c not in ground._flowing]
    return min(levels, default=None)


def _steep(b: Build, ground: Ground, free, changed: Set[Cell], face, bare, seed: int, white=()) -> Set[Cell]:
    """Bare rock on the faces the change uncovers. Returns the columns whose surface is now rock. white: under snow."""
    stony = set()
    for c in sorted({(x + i, z + j) for x, z in changed for i, j in N4 + ((0, 0),)} & free):
        (x, z), y = c, ground[c]
        beside = [ground[(x + i, z + j)] for i, j in N4]
        low = min(beside)
        if y - low >= 3:
            for yy in range(low + 1, y):
                b.blocks[(x, yy, z)] = face(x, yy, z)
            changed.add(c)
        ledge = max(beside) - y >= 3
        if y - low >= 3 and c not in white and (ledge or value_noise3(x, y, z, 3.5, seed + 61) > .56) or c in bare and c in changed:
            b.blocks[(x, y, z)] = face(x, y, z)
            stony.add(c)
    return stony


def _shore(b: Build, ground: Ground, wet, changed: Set[Cell], bed, seed: int) -> None:
    for x, z in sorted({(x + i, z + j) for x, z in wet for i, j in N4} & changed):
        y, level = ground[(x, z)], max(wet.get((x + i, z + j), -10 ** 6) for i, j in N4)
        if (x, z) not in ground.water and y <= level + 1 and value_noise3(x, 0, z, 4, seed + 81) > .5:
            b.blocks[(x, y, z)] = bed(x, y, z)


def _replant(b: Build, ground: Ground, lifted, old, wet, stony) -> None:
    """Put the trees back at their new height; one that has no room or no soil left is gone."""
    for t, cells in lifted:
        ground.trees.remove(t)
        ground._wood.difference_update(t.cells)
        x, y, z = t.base
        feet = [(p[0], p[2]) for p, s in cells if p[1] == y and _kind(s) == LOG and (p[0], p[2]) in ground]
        dy = min(ground[c] - old.get(c, ground[c]) for c in feet)
        if any(c in wet or c in stony for c in feet):
            continue
        there = [((p[0], p[1] + dy, p[2]), s) for p, s in cells]
        shut = sum(_kind(b.blocks.get(p, AIR)) not in (NONE, PLANT, LEAF) for p, _ in there)
        if shut > .08 * len(there):
            continue
        kept = [(p, s) for p, s in there if _kind(b.blocks.get(p, AIR)) in (NONE, PLANT, LEAF)]
        b.blocks.update(kept)
        ground.trees.append(Tree((x, y + dy, z), tuple(sorted(p for p, _ in kept))))
        ground._wood.update(p for p, _ in kept)


def _mend(b: Build, ground: Ground, changed: Set[Cell], area: Set[Cell]) -> Set[Cell]:
    """What the game would drop now (a vine without its wall, sand over a cave) goes or is made firm."""
    blocks, cells, lowest = b.blocks, [], {}
    for c in sorted(_widen(changed, 1)):
        x, z = c
        for y in range(ground._bottom, ground._top + 1):
            s = blocks.get((x, y, z), AIR)
            if s == AIR:
                continue
            lowest.setdefault(c, y)
            k = _kind(s)
            if k == PLANT or k == LEAF and c in area or k == EARTH and c in changed:
                cells.append((x, y, z))
    return {(p[0], p[2]) for p in physics._settle(blocks, cells, lowest)}


# --- the tools -------------------------------------------------------------------

def smooth(b: Build, ground: Ground, area, amount: float = 1.0, steepest: Optional[int] = None, seed: int = 0, rock=None) -> Set[Cell]:
    """Soften the land: bumps, steps and holes melt into gentle slopes. amount: 0.5 a touch, 1 clearly, 3 hardly any
    relief left. steepest=1: no step higher than one block, so that you can walk up everywhere."""
    if amount <= 0:
        raise ValueError("amount must be more than 0")
    area = columns(area)
    free = _free(ground, area)
    cells = sorted(free)
    index = {c: i for i, c in enumerate(cells)}
    height = [float(ground[c]) for c in cells]
    fixed = {}
    around = []
    for x, z in cells:
        beside = []
        for i, j in N4:
            c = (x + i, z + j)
            if c not in index:
                if c in ground.built:
                    continue
                index[c] = len(height)
                height.append(float(ground[c]))
                fixed[c] = ground[c]
            beside.append(index[c])
        around.append(beside)
    for _ in range(max(1, int(round(14 * amount)))):
        height = [(height[i] + sum(height[n] for n in beside)) / (1 + len(beside)) for i, beside in enumerate(around)] + height[len(cells):]
    new = {c: height[i] for i, c in enumerate(cells)}
    if steepest is not None:
        new = _gentle(new, fixed, max(1, int(steepest)))
    return _reshape(b, ground, area, free, new, seed, rock)


def _gentle(new: Dict[Cell, float], fixed: Dict[Cell, int], step: int) -> Dict[Cell, float]:
    """The nearest surface whose steps are no higher than `step`."""
    def spread(start, sign):
        best = dict(start)
        todo = [(sign * v, c) for c, v in best.items()]
        heapq.heapify(todo)
        while todo:
            v, c = heapq.heappop(todo)
            if v > sign * best[c]:
                continue
            for i, j in N4:
                n = (c[0] + i, c[1] + j)
                if n in new and (n not in best or v + step < sign * best[n]):
                    best[n] = sign * (v + step)
                    heapq.heappush(todo, (v + step, n))
        return best
    over, under = spread(new, 1), spread(new, -1)
    most, least = spread(fixed, 1), spread(fixed, -1)
    out = {}
    for c in new:
        v, lo, hi = (over[c] + under[c]) / 2, least.get(c, -1e9), most.get(c, 1e9)
        out[c] = math.floor(min(hi, max(lo, v)) if lo <= hi else (lo + hi) / 2)
    return out


def hill(b: Build, ground: Ground, area, height: float = 8, seed: int = 0, rock=None) -> Set[Cell]:
    """Raise a hill (or, on a slope, a shoulder) `height` blocks high in the middle of the area. It is round whatever
    the outline of the area, and flat at its limits. A tall hill in a small area turns to rock."""
    if height <= 0:
        raise ValueError("height must be more than 0 (use dig to go down)")
    area = columns(area)
    free = _free(ground, area)
    rise = {c: _ease(t) for c, t in _form(free, seed).items()}
    rough = min(1.0, height / 6)
    return _reshape(b, ground, area, free, {c: ground[c] + min(height, height * v + rough * min(1.0, 1.5 * v) * _grain(*c, seed))
                                      for c, v in rise.items()}, seed, rock)


def mountain(b: Build, ground: Ground, area, height: Optional[float] = None, seed: int = 0, rock=None, snow=None) -> Set[Cell]:
    """A mountain worn by the rain: a crest, spurs, and valleys that come down to the limits of the area, to the rivers
    and to the houses. A long area makes a range. height: by default what the area allows (about a third of its width).
    snow: True, False, or the y where it begins; by default on the top of high ones, never in a desert."""
    area = columns(area)
    free = _free(ground, area)
    if height is not None and height <= 0:
        raise ValueError("height must be more than 0 (use dig to go down)")
    radius = max(_depth(free).values())
    if radius < 9:
        raise ValueError("no room for a mountain here: it needs about 20 x 20 blocks without buildings or water. Take a wider area, or use hill")
    height = float(height or max(10, .75 * radius))
    form = _form(free, seed)
    push = lambda x, z: _ease(1.5 * form[(x, z)]) * (.35 + 1.3 * value_noise3(x, 21, z, max(7.0, .4 * radius), seed + 91))
    shape, rain = erosion.carve(free, push, seed)
    rise = _slopes(shape, height, radius, seed)
    look = _look(b, ground, free)
    base = sorted(ground[c] for c in free)[len(free) // 2]
    line = _snow_line(snow, look, base, height, 26)
    paint = lambda new: _alpine(ground, new, look, seed, base, height, line, rain)
    return _reshape(b, ground, area, free, {c: ground[c] + v for c, v in rise.items()}, seed, rock, look=look, paint=paint)


def _snow_line(snow, look: _Look, base: float, height: float, high: float) -> Optional[float]:
    """The y where the snow begins, or None. By itself it comes on mountains at least `high`, not in a desert."""
    if snow is None:
        snow = height >= high and _green(look)
    return base + .55 * height if snow is True else None if snow is False else float(snow)


def island(b: Build, ground: Ground, area, height: Optional[float] = None, seed: int = 0, rock=None, snow=None) -> Set[Cell]:
    """An island in the open water of the area (sea, lake, wide river): beaches here, rocky coast there, green inside,
    shallow water around. height: above the water; by default about a quarter of its width. Tall ones are mountains
    that stand in the sea. The water stays open all around, so the area is wider than the island."""
    area = columns(area)
    if height is not None and height < 2:
        raise ValueError("height must be 2 or more")
    inside = _free(ground, area, river=True)
    levels = Counter(ground.water[c] for c in inside if c in ground.water and c not in ground._flowing)
    level = levels.most_common(1)[0][0] if levels else 0
    wet = lambda c: ground.water.get(c) == level
    free = {(x, z) for x, z in inside if wet((x, z)) and all(wet((x + i, z + j)) for i, j in N8)}
    limit = _depth(free)
    if max(limit.values(), default=0) < 7:
        raise ValueError("an island needs open water around it, with its bed in the file: at least 16 x 16 blocks of it in the area")
    shore, cove = .15 + .1 * min(1.0, 200 / len(free)), max(6.0, .16 * math.sqrt(len(free)))
    coves = lambda c: 1.1 * max(-.1, fbm2(*c, cove, 3, seed + 100) - .46)
    form = _form(free, seed + 20)
    dry = _pieces({c for c, t in form.items() if limit[c] > 3 and t > shore + coves(c)}, 12) or {c for c in free if limit[c] > 4}
    inland = _depth(dry)
    radius = max(inland.values())
    height = float(height or max(4, min(40, .5 * radius)))
    low = min(1.0, height / 9)                       # low islands have beaches all around
    sandy = {c: max(0.0, (8 + .25 * radius) * (value_noise3(c[0], 31, c[1], max(9.0, .5 * radius), seed + 101) - .42 * low)) for c in dry}
    core = {c for c, d in inland.items() if d > min(sandy[c], .45 * radius) + .5}
    depth = _depth(core)
    broad = max(depth.values())
    push = lambda x, z: _ease(1.3 * depth[(x, z)] / broad) * (.3 + 1.4 * value_noise3(x, 33, z, max(6.0, .5 * radius), seed + 102))
    shape, rain = erosion.carve(core, push, seed)
    round_ = .65 * max(0.0, 1 - height / 24)         # and the relief of a pillow rather than of the Alps
    cape = {c: min(9.0, .27 * height) * _ease(1 - 1.4 * sandy[c]) * (.5 + value_noise3(c[0], 35, c[1], 6, seed + 103)) for c in core}
    rise = {c: (1 - round_) * shape[c] + round_ * _ease(depth[c] / broad) for c in core}
    high = max(rise.values())
    want = {c: min(1.0, inland[c] / 4) for c in dry}
    for c, v in rise.items():
        rough = min(1.0, height / 14) * min(1.0, 6 * v) * _grain(*c, seed)
        want[c] = 1 + cape[c] * min(1.0, .5 + depth[c] / 5) + (height - 1 - cape[c]) * v / high + rough
    steep = max(2.2, 2.4 * height / radius)
    want = erosion.drain(want, lambda x, z: steep + 6 * (sandy[(x, z)] < .4))
    grow = height / max(want.values())
    new = {c: level + (v if v < 1.5 else v * grow) for c, v in want.items()}
    new.update(_sea_floor(ground, free, dry, level, seed))
    look = _look(b, ground, free, 40, green=True)
    line = _snow_line(snow, look, level, height, 45)
    paint = lambda n: _coast(ground, n, look, seed, level, height, line, rain, sandy)
    return _reshape(b, ground, area, free, new, seed, rock, look=look, paint=paint)


def _pieces(cells: Set[Cell], least: int) -> Set[Cell]:
    """The cells without the specks: groups of fewer than `least`."""
    left, out = set(cells), set()
    while left:
        group = [left.pop()]
        for x, z in group:
            for i, j in N4:
                c = (x + i, z + j)
                if c in left:
                    left.discard(c)
                    group.append(c)
        if len(group) >= least:
            out.update(group)
    return out


def _sea_floor(ground: Ground, free: Set[Cell], dry: Set[Cell], level: int, seed: int) -> Dict[Cell, float]:
    """The bed around an island: a shallow shelf, then a slope down to the bed that is there."""
    under = free - dry
    away, limit = _depth(under, lambda c: c not in dry), _depth(under, lambda c: c in dry)
    new = {}
    for c, d in away.items():
        x, z = c
        shelf = 1 + 9 * value_noise3(x, 37, z, 12, seed + 104)
        deep = .8 + .28 * min(d, shelf) + 1.1 * max(0.0, d - shelf) + .8 * (value_noise3(x, 39, z, 4, seed + 105) - .5)
        deepest = level - ground[c]
        reach = _ease(limit[c] / max(2.0, min(limit[c] + d, 1.2 * deepest)))
        new[c] = level - max(1.0, deepest + (min(deep, deepest) - deepest) * reach)
    return new


def _coast(ground: Ground, new: Dict[Cell, int], look: _Look, seed: int, level: int, height: float, snow: Optional[float],
           rain, sandy) -> Dict[Cell, _Coat]:
    """Sand on the beaches and in the shallows, gravel here and there, and the land above as on a mountain."""
    coats = _alpine(ground, {c: y for c, y in new.items() if y > level}, look, seed, level, height, snow, rain)
    sand, gravel = "minecraft:red_sand" if physics.name(look.top) == "red_sand" else "minecraft:sand", "minecraft:gravel"
    if ground.fluid == "minecraft:lava":
        sand, gravel = "minecraft:blackstone", "minecraft:magma_block"
    for (x, z), y in new.items():
        patch = value_noise3(x, 41, z, 6, seed + 106)
        if y < level:
            coats[(x, z)] = _Coat(gravel if patch > .5 + .05 * (level - y) or hash01(x, 2, z, seed) < .04 else sand, sand)
        elif y <= level + 1 + (patch > .62) and (sandy.get((x, z), 0) > .4 or y == level):
            coats[(x, z)] = _Coat(sand, sand)
    return coats


def sea(b: Build, area, y: int = 62, depth: int = 12, seed: int = 0, fluid: str = "water") -> Ground:
    """Open water with its bed, to start a scene of islands: the surface at y, the bed about `depth` lower. fluid: "water",
    or "lava" for the sea of the Nether, on blackstone and netherrack. Returns the ground, like `read`."""
    if fluid not in ("water", "lava"):
        raise ValueError("fluid must be 'water' or 'lava'")
    coarse, fine, deep = ("magma_block", "blackstone", "netherrack") if fluid == "lava" else ("gravel", "sand", "stone")
    if depth < 3:
        raise ValueError("depth must be 3 or more")
    for x, z in sorted(columns(area)):
        bed = y - depth + int(round(.5 * depth * (fbm2(x, z, 26, 3, seed + 110) - .5)))
        top = "minecraft:" + (coarse if value_noise3(x, 43, z, 7, seed + 111) > .55 else fine)
        for yy in range(y - depth - depth // 3 - 5, y + 1):
            b.blocks[(x, yy, z)] = "minecraft:" + fluid if yy > bed else top if yy > bed - 3 else "minecraft:" + deep
    return read(b)


def _slopes(shape: Dict[Cell, float], height: float, radius: float, seed: int, coast=None) -> Dict[Cell, float]:
    """The shape at its height, a little uneven, without closed hollows; needles are cut down to slopes rock can hold."""
    most = max(2.4, 2.6 * height / radius)
    steep = lambda x, z: (coast(x, z) if coast else 0) + most * (.8 + .9 * value_noise3(x, 23, z, 7, seed + 93))
    rough = min(1.0, height / 14)
    want = {c: height * v + rough * min(1.0, 6 * v) * _grain(*c, seed) for c, v in shape.items()}
    rise = erosion.drain(want, steep)
    grow = height / max(1.0, sorted(rise.values())[-4])                  # a summit of a few blocks, not a needle
    return {c: min(height, v * grow) for c, v in rise.items()}


def _alpine(ground: Ground, new: Dict[Cell, int], look: _Look, seed: int, base: float, height: float, snow: Optional[float],
            rain) -> Dict[Cell, _Coat]:
    """Grass on the gentle slopes below, rock where it is steep and high, gravel in the gullies, snow on the top."""
    at = lambda x, z: new.get((x, z), ground.get((x, z), base))
    coats = {}
    for (x, z), y in new.items():
        lean = math.hypot(at(x + 2, z) - at(x - 2, z), at(x, z + 2) - at(x, z - 2)) / 4
        share = min(1.0, max(0.0, (y - base) / height))
        patch = value_noise3(x, 25, z, 5, seed + 95) - .5
        tall = min(1.0, height / 30)
        white = snow is not None and y - snow + min(7.0, .22 * height) * patch + 2 * (hash01(x, 1, z, seed + 96) - .5)
        if white is not False and white > 0 and lean < 2.2 + min(2.0, 7 * white / height) + 1.5 * patch:
            coats[(x, z)] = _Coat("minecraft:snow_block", "minecraft:snow_block", True)
        elif lean > 1.9 - 1.3 * share * tall + patch or share * tall > .75 + .5 * patch:
            gully = rain.get((x, z), 0) > 18 and lean > .6 and patch > -.2
            coats[(x, z)] = _Coat("minecraft:gravel" if gully and _green(look) else "", None, True,
                                  "minecraft:snow[layers=1]" if white is not False and white > -3 and lean < 1.6 else None)
        elif white is not False and white > -3:
            coats[(x, z)] = _Coat(look.top, look.under, False, "minecraft:snow[layers=1]")
    return coats


def dig(b: Build, ground: Ground, area, depth: float = 4, water: bool = False, seed: int = 0, rock=None) -> Set[Cell]:
    """Hollow the area out, `depth` blocks deep in the middle, with sloping sides. Beside a river or the sea the water
    comes in at its own level (this is how to widen a river or cut a bay). water=True makes a lake, held by its banks."""
    if depth <= 0:
        raise ValueError("depth must be more than 0 (use hill to go up)")
    area = columns(area)
    free = _free(ground, area, river=True)
    fall = {c: _ease(1.25 * t) for c, t in _form(free, seed + 10).items()}
    new = {}
    for c, v in fall.items():
        v *= depth
        new[c] = min(ground[c], ground.water[c] + 1 - v) if c in ground.water else ground[c] - v
    level = None
    if water:
        down = {c for c, y in new.items() if math.floor(y + .5) < ground[c]}
        rim = [ground[(x + i, z + j)] for x, z in down for i, j in N4 if (x + i, z + j) not in down and (x + i, z + j) not in ground.water]
        level, beside = min(rim, default=0) - 1, _river(ground, free)
        if beside is not None:
            level = min(level, beside)               # one water with the river, or a lower one behind its bank
        if sum(y < level - .5 for c, y in new.items() if c not in ground.water) < 6:
            raise ValueError("no room for a lake: the ground slopes too much here. Dig deeper, or flatten the area first")
    return _reshape(b, ground, area, free, new, seed, rock, flood=True, lake=level)


def canyon(b: Build, ground: Ground, area, depth: Optional[float] = None, width: Optional[float] = None, path=None, water: bool = False,
           seed: int = 0, rock=None) -> Set[Cell]:
    """A gorge that winds along the area, with walls in steps and level beds of rock, and a floor you walk on. It comes
    up gently at its ends, or opens where the land falls. path: its middle line [(x, z), ...] instead of the length of
    the area; width: from rim to rim; water=True: a stream at the bottom."""
    area = columns(area)
    if depth is not None and depth < 3:
        raise ValueError("depth must be 3 or more")
    free = _free(ground, area)
    line, room = _winding(free, seed) if path is None else (_polyline(path), 0)
    wide = float(width or max(7, min(30, .62 * room if path is None else 14)))
    line = _bends(line, room, wide, seed) if path is None else line
    line = [p for p in line if (int(round(p[0])), int(round(p[1]))) in ground]
    if len(line) < 16 or path is None and room < 9:
        raise ValueError("no room for a canyon here: it needs a strip of land about 10 blocks wide and 20 long, without buildings or water")
    depth = float(depth or max(5, min(28, .8 * wide)))
    heights = [ground[(int(round(x)), int(round(z)))] for x, z in line]
    top = sorted(heights)[len(heights) // 2]
    floor = int(round(top - depth))
    near: Dict[Cell, Tuple[float, int]] = {}
    reach = int(wide * .75) + 3
    for k, (px, pz) in enumerate(line):
        for x in range(int(px) - reach, int(px) + reach + 1):
            for z in range(int(pz) - reach, int(pz) + reach + 1):
                d = math.hypot(x - px, z - pz)
                if d < near.get((x, z), (reach, 0))[0]:
                    near[(x, z)] = (d, k)
    run = min(1.7 * depth, .36 * len(line))
    open_ = [min(heights[:4]) <= floor + 2, min(heights[-4:]) <= floor + 2]
    limit, steps = _depth(free), max(1, int(round(depth / 6)))
    new, bed, bottom = {}, set(), set()
    for c in free & near.keys():
        (x, z), (d, k) = c, near[c]
        half = .5 * wide * (.72 + .62 * value_noise3(k, 45, 0, 11, seed + 121))
        d += 2.6 * (value_noise3(x, 47, z, 6, seed + 122) - .5)
        flat = max(1.6, .34 * half)
        u = (d - flat) / max(1.0, half - flat)
        if u >= 1:
            continue
        rise = 0.0
        if u > 0:                                    # cliffs and ledges in turn
            f = u * steps
            f = min(steps - .01, max(0.0, f + min(1.0, 3 * u) * .8 * (value_noise3(x, 49, z, 8, seed + 123) - .5)))
            rise = (int(f) + _ease((f - int(f)) / .4)) / steps
        end = min(k if not open_[0] else 10 ** 6, len(line) - 1 - k if not open_[1] else 10 ** 6)
        ramp = 1 - _ease(end / run)
        low = floor + ramp * (heights[k] - floor)
        want = max(low + (ground[c] - low) * rise, ground[c] - 3.4 * (limit[c] - .4))
        if want < ground[c] - .5:
            new[c] = want
            if u <= 0 and want < floor + .5:
                bottom.add(c)
                if water and d < min(flat - .4, 1.3 + 1.2 * value_noise3(k, 51, 0, 6, seed + 124)):
                    bed.add(c)
    for c in bed:
        if all((c[0] + i, c[1] + j) in bottom for i, j in N8):
            new[c] = floor - 3
    look = _look(b, ground, free)

    def paint(now):
        at = lambda x, z: now.get((x, z), ground.get((x, z), top))
        coats = {}
        for (x, z), y in now.items():
            lean = max(at(x + 1, z), at(x - 1, z), at(x, z + 1), at(x, z - 1)) - min(at(x + 1, z), at(x - 1, z), at(x, z + 1), at(x, z - 1))
            patch = value_noise3(x, 53, z, 5, seed + 125)
            if (x, z) in bottom:
                if patch > .56:
                    coats[(x, z)] = _Coat("minecraft:gravel" if patch > .66 or not _green(look) else "minecraft:coarse_dirt", look.under)
            elif lean > 2 + 1.6 * patch or patch > .7:
                coats[(x, z)] = _Coat("", None, True)
            elif lean > 1:
                coats[(x, z)] = _Coat(look.top, None)
        return coats
    return _reshape(b, ground, area, free, new, seed, rock, flood=water, lake=floor - 1 if water else None, look=look, paint=paint,
                    face=_layers(look, rock, seed))


def _winding(free: Set[Cell], seed: int):
    """The middle line of an area, along its length, and how wide the area is there (its narrow places count)."""
    xs, zs = [c[0] for c in free], [c[1] for c in free]
    long_x = max(xs) - min(xs) >= max(zs) - min(zs)
    rows: Dict[int, List[int]] = {}
    for x, z in free:
        t, s = (x, z) if long_x else (z, x)
        rows.setdefault(t, []).append(s)
    line, widths = [], []
    for t in range(min(rows), max(rows) + 1):
        row = sorted(rows.get(t, ()))
        if len(row) > 5:
            best, start = (0, 0), 0                  # its longest piece
            for k in range(1, len(row) + 1):
                if k == len(row) or row[k] != row[k - 1] + 1:
                    best, start = max(best, (k - start, start)), k
            line.append((t, row[best[1]] + (best[0] - 1) / 2))
            widths.append(best[0])
    middle = [sum(s for _, s in line[max(0, k - 5):k + 6]) / len(line[max(0, k - 5):k + 6]) for k in range(len(line))]
    room = sorted(widths)[len(widths) // 5] if widths else 0
    return [(t, s, long_x) for (t, _), s in zip(line, middle)], room


def _bends(line, room: float, wide: float, seed: int):
    """The line with the meanders the room allows, as (x, z) points about a block apart."""
    sway = max(0.0, .5 * (room - .8 * wide) - 1)
    wave = max(30.0, 2.8 * wide)
    turn = 6.28 * hash01(3, 1, 4, seed + 126)
    out = []
    for t, s, long_x in line:
        s += sway * (.8 * math.sin(6.28 * t / wave + turn) + .9 * (value_noise3(t, 55, 0, 13, seed + 127) - .5))
        out.append((float(t), s) if long_x else (s, float(t)))
    return _polyline(out)


def _polyline(points) -> List[Tuple[float, float]]:
    """The points of a line a block apart, its corners rounded."""
    pts = [(float(p[0]), float(p[-1])) for p in points]
    for _ in range(3 if 2 < len(pts) < 24 else 0):
        pts = [pts[0]] + [q for a, c in zip(pts, pts[1:]) for q in ((.75 * a[0] + .25 * c[0], .75 * a[1] + .25 * c[1]),
                                                                    (.25 * a[0] + .75 * c[0], .25 * a[1] + .75 * c[1]))] + [pts[-1]]
    out = pts[:1]
    for p in pts[1:]:
        far = math.hypot(p[0] - out[-1][0], p[1] - out[-1][1])
        x, z = out[-1]
        for k in range(1, int(far) + 1):
            out.append((x + (p[0] - x) * k / far, z + (p[1] - z) * k / far))
    return out


def cave(b: Build, ground: Ground, area, size: Optional[float] = None, lush: bool = False, lit: bool = True, seed: int = 0) -> Set[Cell]:
    """A cave you walk into, with a way in from a slope (or a ramp where the land is flat), a hall and side chambers.
    The land above does not move; it never goes under a building or near water. size: the radius of the hall, 5 to 12.
    lush: moss, azaleas and glow berries instead of dripstone. lit: glow lichen wherever a monster could appear."""
    from . import caves
    return caves.cave(b, ground, columns(area), size, lush, lit, seed)


def arch(b: Build, ground: Ground, area, height: Optional[float] = None, seed: int = 0, rock=None) -> Set[Cell]:
    """A natural arch of rock along the length of the area, its feet at the two ends (on land or on the bed of the
    water), green on top. height: of its top above the land or the water; by default a bit more than half its length."""
    from . import caves
    return caves.arch(b, ground, columns(area), height, seed, rock)


def _again(b: Build, ground: Ground) -> None:
    """Read it anew, in place."""
    fresh = read(b)
    ground.clear()
    ground.update(fresh)
    ground.__dict__.update(fresh.__dict__)


def flatten(b: Build, ground: Ground, area, y: Optional[int] = None, seed: int = 0, rock=None) -> Set[Cell]:
    """A level place at height y (the surface; by default the height that moves the least earth). The slope that joins
    the land around is taken inside the area: to have all of a place level, give `land.columns(place, grow=6)`."""
    area = columns(area)
    free = _free(ground, area)
    if y is None:
        heights = sorted(ground[c] for c in free)
        y = heights[len(heights) // 2]
    depth = _depth(free)
    most = .55 * max(v for v in depth.values())
    new = {}
    for c, d in depth.items():
        gap = y - ground[c]
        wide = min(most, .8 * abs(gap) + 1.5)
        bend = 1.6 * (value_noise3(c[0], 0, c[1], 5, seed + 27) - .5)
        new[c] = ground[c] + gap * _ease((d - .4 + min(1.0, d / 4) * bend) / wide)
    return _reshape(b, ground, area, free, new, seed, rock)


def _facing(ground: Ground, free: Set[Cell], facing: Optional[str], what: str) -> str:
    """The side it looks at: the one asked for, else the side the land falls to."""
    if facing is not None and facing not in FACING:
        raise ValueError(f"unknown facing {facing!r} (use {', '.join(FACING)})")
    if facing is None:
        falls = {f: sum(ground[c] - ground[(c[0] + i, c[1] + j)] for c in free) / len(free) for f, (i, j) in FACING.items()}
        facing = max(falls, key=falls.get)
        if falls[facing] < .08:
            raise ValueError(f"the land is flat here: say which side the {what} looks at, facing='south' for example")
    return facing


def _relief(ground: Ground, free: Set[Cell]) -> int:
    heights = sorted(ground[c] for c in free)
    return heights[int(.92 * len(heights))] - heights[int(.08 * len(heights))]


def waterfall(b: Build, ground: Ground, area, height: Optional[float] = None, facing: Optional[str] = None, width: Optional[int] = None,
              path: bool = False, seed: int = 0, rock=None) -> Set[Cell]:
    """A stream that drops from a curved cliff straight into a pool, with a gentle side to walk up. facing: the side it
    looks at; height: from the pool to the lip. Both are found from the slope when left out. width: columns of falling
    water. path=True: a trail up the gentle side."""
    from . import falls
    return falls.waterfall(b, ground, columns(area), height, facing, width, path, seed, rock)


def cliff(b: Build, ground: Ground, area, height: Optional[float] = None, facing: Optional[str] = None, seed: int = 0, rock=None) -> Set[Cell]:
    """A rock face across the area: low land in front of it, high land behind, ledges on the way and stones at its foot.
    facing: the side it looks at ("south"...); by default the side the land falls to. height: by default the relief
    of the area, or 8. The high land joins what is behind and on the sides."""
    area = columns(area)
    free = _free(ground, area)
    facing = _facing(ground, free, facing, "cliff")
    heights = sorted(ground[c] for c in free)
    if height is None:
        relief = _relief(ground, free)
        height = relief if relief >= 4 else 8
    if height < 3:
        raise ValueError("a cliff needs a height of 3 or more")
    i, j = FACING[facing]
    along = lambda c: c[0] * i + c[1] * j            # grows towards the front
    across = lambda c: c[0] * abs(j) + c[1] * abs(i)
    front: Dict[int, int] = {}
    for c in free:
        front[across(c)] = max(front.get(across(c), -10 ** 6), along(c))
    line = {t: sum(front.get(t + k, front[t]) for k in range(-4, 5)) / 9 for t in front}
    deep = max(line[across(c)] - along(c) for c in free)
    foot = min(3.5 + .2 * height, .3 * deep)
    gap = {}
    for c in free:
        x, z = c
        bays = min(foot, 5.0) * (value_noise3(x, 0, z, 9, seed + 31) - .5) * 1.8 + 1.2 * (value_noise3(x, 0, z, 4, seed + 32) - .5)
        gap[c] = line[across(c)] - along(c) - foot - bays
    base = sorted(ground[c] for c in free if gap[c] < 0) or heights
    base = base[len(base) // 2]
    steps = max(1, int(round(height / 6)))
    sides = _depth(free, lambda c: along(c) > front.get(across(c), 10 ** 6))
    new, bare = {}, set()
    for c in free:
        (x, z), g = c, gap[c]
        if g < 0:
            scree = max(0.0, 1 + g / 3.5) * (.5 + 2.2 * value_noise3(x, 6, z, 3.5, seed + 33))
            want = min(float(ground[c]), base) + scree
            if scree > .8 and hash01(x, 0, z, seed + 34) < .6:
                bare.add(c)
        else:
            up, at = 0.0, 0.0
            for k in range(steps):
                if g >= at:
                    up += 1 / steps + (.18 if steps > 1 else 0) * (-1) ** k * value_noise3(x, 9, z, 11, seed + 35)
                at += .4 + 3.2 * value_noise3(x, 11 + k, z, 5, seed + 36)
            crest = base + height * min(1.0, up) + 2.2 * (value_noise3(x, 13, z, 10, seed + 37) - .5)
            want = max(float(ground[c]), crest) if g > 2 else crest
        d = sides[c]                                 # its ends: here a steep shoulder, there a long grassy slope
        turn = 7 * (value_noise3(x, 15, z, 8, seed + 38) - .5) + 2.4 * (value_noise3(x, 16, z, 3, seed + 39) - .5)
        wide = (.45 + .9 * value_noise3(x, 17, z, 11, seed + 40)) * abs(want - ground[c]) + 1.5
        new[c] = ground[c] + (want - ground[c]) * _ease((d - .4 - min(1.0, d / 4) * (2 + turn)) / wide)
    return _reshape(b, ground, area, free, new, seed, rock, bare)
