"""What the game does to a build once it is pasted: blocks that drop, fall, flow, decay or melt.

    for issue in physics.troubles(build): print(issue.kind, issue.message)

The rules are those of Minecraft Java, simplified on the safe side: a block is only reported when
the game certainly breaks or moves it as soon as something changes next to it."""
import functools
from typing import Dict, List, NamedTuple, Tuple

from .blockstate import AIR, parse_state
from .connect import full_faces, is_full, needs_flat_ground

SIDES = {"up": (0, 1, 0), "down": (0, -1, 0), "north": (0, 0, -1), "south": (0, 0, 1), "east": (1, 0, 0), "west": (-1, 0, 0)}
OPPOSITE = {"up": "down", "down": "up", "north": "south", "south": "north", "east": "west", "west": "east"}
ALL = frozenset(SIDES)
SOIL = {"grass_block", "dirt", "coarse_dirt", "rooted_dirt", "podzol", "mycelium", "moss_block", "pale_moss_block", "mud",
        "muddy_mangrove_roots", "farmland"}
CROPS = {"wheat", "carrots", "potatoes", "beetroots", "melon_stem", "pumpkin_stem", "attached_melon_stem", "attached_pumpkin_stem", "torchflower_crop",
         "pitcher_crop"}
FLOWERS = {"dandelion", "poppy", "blue_orchid", "allium", "azure_bluet", "red_tulip", "orange_tulip", "white_tulip", "pink_tulip", "oxeye_daisy",
           "cornflower", "lily_of_the_valley", "torchflower", "wither_rose", "sunflower", "lilac", "rose_bush", "peony", "pitcher_plant", "short_grass",
           "tall_grass", "fern", "large_fern", "pink_petals", "wildflowers", "bush", "firefly_bush", "sweet_berry_bush", "closed_eyeblossom",
           "open_eyeblossom"}
TALL = {"sunflower", "lilac", "rose_bush", "peony", "pitcher_plant", "tall_grass", "large_fern"}
NYLIUM = {"crimson_nylium", "warped_nylium"}
FUNGI = {"crimson_roots", "warped_roots", "nether_sprouts", "crimson_fungus", "warped_fungus"}         # they grow on nylium and on soil
DRY = {"sand", "red_sand", "suspicious_sand", "terracotta"}            # dead bushes grow there too
FALLS = {"sand", "red_sand", "gravel", "suspicious_sand", "suspicious_gravel", "anvil", "chipped_anvil", "damaged_anvil", "dragon_egg"}
# Thin blocks a body walks through (doors and gates open).
THIN = ("_carpet", "_button", "_sign", "torch", "_door", "_pressure_plate", "_banner", "ladder", "vine", "rail", "_fence_gate", "_petals",
        "flower", "fern", "short_grass", "tall_grass", "_tulip", "daisy", "poppy", "snow", "leaf_litter", "lever", "bluet", "allium",
        "lantern", "chain", "_sapling", "wheat", "bush", "scaffolding", "lily_of_the_valley", "dandelion", "orchid", "lilac", "peony",
        "carrots", "potatoes", "beetroots", "wildflowers", "tripwire", "redstone_wire", "eyeblossom", "dry_grass", "crimson_roots", "warped_roots",
        "sprouts", "_fungus", "nether_wart", "weeping_vines", "twisting_vines", "vines_plant")


class Trouble(NamedTuple):
    kind: str
    message: str
    where: Tuple[int, int, int]


@functools.lru_cache(maxsize=None)
def name(state: str) -> str:
    """"minecraft:oak_stairs[...]" -> "oak_stairs"."""
    return state.partition("[")[0].rpartition(":")[2]


@functools.lru_cache(maxsize=None)
def passable(state: str) -> bool:
    """A player walks through it."""
    n = name(state)
    return state == AIR or n.endswith(THIN) and n not in ("sea_lantern", "jack_o_lantern") or "_trapdoor" in n and "open=true" in state or "potted" in n


@functools.lru_cache(maxsize=None)
def holds(state: str, side: str) -> bool:
    """Can a lantern, a torch or a candle hold on this side (its middle is enough)?"""
    n = name(state)
    if side in full_faces(state):
        return True
    if side in ("up", "down"):
        if n.endswith(("_fence", "_wall", "_pane", "iron_bars", "_bars", "_rod", "scaffolding", "hopper")) and "wall_" not in n:
            return True
        if n.endswith("chain"):
            return "axis=x" not in state and "axis=z" not in state
        if n.endswith("anvil") or n in ("bell", "grindstone"):
            return side == "up" or n != "bell"
    return False


@functools.lru_cache(maxsize=None)
def _fussy(state: str) -> bool:
    """Does this block need something around it? Most do not."""
    n = name(state)
    return n in TALL or n in FLOWERS or n in CROPS or n in FALLS or n in ("ladder", "lever", "redstone_wire", "repeater", "comparator", "cake", "dead_bush",
                                                                           "leaf_litter", "sugar_cane", "lily_pad", "vine", "azalea", "flowering_azalea", "nether_wart",
                                                                           "nether_portal") \
        or n in FUNGI or n.startswith(("weeping_vines", "twisting_vines")) or n.endswith(("lantern", "torch", "_button", "tripwire_hook", "candle", "_sign", "_banner", "_carpet", "_pressure_plate", "rail", "_door",
                       "_sapling", "_concrete_powder"))


def _rest(blocks, p, side):
    dx, dy, dz = SIDES[side]
    return blocks.get((p[0] + dx, p[1] + dy, p[2] + dz), AIR)


def _portal_sides(props):
    return ("up", "down") + (("north", "south") if props.get("axis") == "z" else ("east", "west"))


def _unheld(blocks, p, s, n) -> str:
    """Why the game drops this block, or ""."""
    props = parse_state(s)[1]
    below = _rest(blocks, p, "down")
    under = name(below)
    if n.endswith("lantern") and n not in ("sea_lantern", "jack_o_lantern"):
        side = "up" if props.get("hanging") == "true" else "down"
        if not holds(_rest(blocks, p, side), OPPOSITE[side]):
            return "hangs from nothing solid" if side == "up" else "stands on nothing solid"
    elif n.endswith("wall_torch") or n == "ladder" or n.endswith(("_button", "lever", "tripwire_hook")) and props.get("face", "wall") == "wall":
        behind = OPPOSITE[props.get("facing", "north")]
        if OPPOSITE[behind] not in full_faces(_rest(blocks, p, behind)):
            return "has no solid wall behind it"
    elif n.endswith(("_button", "lever")):
        side = "down" if props.get("face") == "floor" else "up"
        if OPPOSITE[side] not in full_faces(_rest(blocks, p, side)):          # the middle is not enough: not on a path or a fence
            return "is fixed to nothing solid"
    elif n.endswith("torch") or n.endswith("candle") and not n.endswith("cake"):
        if not holds(below, "up"):
            return "stands on nothing solid"
    elif n.endswith(("_wall_sign", "_wall_banner")):
        if passable(_rest(blocks, p, OPPOSITE[props.get("facing", "north")])):
            return "has nothing behind it"
    elif n.endswith(("_sign", "_banner")) and not n.endswith("hanging_sign"):
        if passable(below):
            return "stands on nothing solid"
    elif n.endswith("_carpet") or n.endswith("_pressure_plate") or n.endswith("rail") or n in ("redstone_wire", "repeater", "comparator", "cake"):
        if below == AIR or n not in ("moss_carpet", "pale_moss_carpet") and not n.endswith("_carpet") and not holds(below, "up"):
            return "lies on nothing"
    elif n.endswith("_door") or n in TALL:
        if props.get("half") in ("upper", "top"):
            if under != n:
                return "has lost its lower half"
        else:
            if name(_rest(blocks, p, "up")) != n:
                return "has lost its upper half"
            if n.endswith("_door") and "up" not in full_faces(below):
                return "stands on nothing solid"
            if n in TALL and under not in SOIL:
                return f"does not grow on {under}"
    elif n in CROPS:
        if under != "farmland":
            return f"does not grow on {under}"
    elif n in FLOWERS or n.endswith("_sapling"):
        if under not in SOIL:
            return f"does not grow on {under}"
    elif n in ("azalea", "flowering_azalea"):
        if under not in SOIL | {"clay"}:
            return f"does not grow on {under}"
    elif n in FUNGI:
        if under not in SOIL | NYLIUM | {"soul_soil"}:
            return f"does not grow on {under}"
    elif n == "nether_wart":
        if under != "soul_sand":
            return f"does not grow on {under}"
    elif n.startswith(("weeping_vines", "twisting_vines")):
        side = "up" if n.startswith("weeping") else "down"
        rest = _rest(blocks, p, side)
        if not name(rest).startswith(n[:8]) and OPPOSITE[side] not in full_faces(rest):
            return "hangs from nothing" if side == "up" else "stands on nothing solid"
    elif n == "nether_portal":
        if any(name(_rest(blocks, p, side)) not in ("nether_portal", "obsidian") for side in _portal_sides(props)):
            return "goes out: its frame must be whole and of obsidian (not crying obsidian)"
    elif n == "dead_bush":
        if under not in SOIL | DRY and not under.endswith("terracotta"):
            return f"does not grow on {under}"
    elif n == "leaf_litter":
        if "up" not in full_faces(below):
            return "lies on nothing solid"
    elif n == "sugar_cane":
        if under != "sugar_cane" and (under not in SOIL | DRY | {"gravel"} or not any(
                "water" in name(blocks.get((p[0] + d[0], p[1] - 1, p[2] + d[2]), AIR)) or "waterlogged=true" in blocks.get((p[0] + d[0], p[1] - 1, p[2] + d[2]), "")
                or name(blocks.get((p[0] + d[0], p[1] - 1, p[2] + d[2]), AIR)) == "frosted_ice" for d in (SIDES["north"], SIDES["south"], SIDES["east"], SIDES["west"]))):
            return "needs soil beside water"
    elif n == "lily_pad":
        if under != "water" and not under.endswith("ice") and "waterlogged=true" not in below:
            return "floats on nothing"
    elif n == "vine":
        held = [side for side in ("north", "south", "east", "west", "up") if props.get(side) == "true"]
        above = _rest(blocks, p, "up")
        if held and not any(OPPOSITE[side] in full_faces(_rest(blocks, p, side)) or side != "up" and name(above) == "vine" and f"{side}=true" in above
                            for side in held):
            return "clings to nothing"
    return ""


def _decays(blocks, p) -> bool:
    """No trunk within six leaves of here."""
    seen, ring = {p}, [p]
    for _ in range(6):
        wider = []
        for c in ring:
            for d in SIDES.values():
                q = (c[0] + d[0], c[1] + d[1], c[2] + d[2])
                if q in seen:
                    continue
                seen.add(q)
                n = name(blocks.get(q, AIR))
                if n.endswith(("_log", "_wood", "_stem", "_hyphae")):
                    return False
                if n.endswith("leaves"):
                    wider.append(q)
        ring = wider
    return True


def _washed(state: str) -> bool:
    n = name(state)
    return state == AIR or n in FLOWERS or n in CROPS or n in FUNGI or n == "nether_wart" or n.endswith(("torch", "_carpet", "_button", "rail", "snow", "leaf_litter", "_sapling"))


def _lowest(blocks) -> Dict[tuple, int]:
    lowest: Dict[tuple, int] = {}
    for x, y, z in blocks:
        if y < lowest.get((x, z), 10 ** 6):
            lowest[(x, z)] = y
    return lowest


def _find(build) -> Dict[tuple, list]:
    """{(kind, block, why): [cells]}."""
    blocks = {p: s for p, s in build.blocks.items() if s != AIR}
    if not blocks:
        return {}
    lo, hi = [min(p[i] for p in blocks) for i in range(3)], [max(p[i] for p in blocks) for i in range(3)]
    lowest = _lowest(blocks)
    found, wet = _drops(blocks, blocks, lowest), []
    for p, s in blocks.items():
        n = name(s)
        if n in ("water", "lava") or "waterlogged=true" in s:
            if n in ("water", "lava") and "level=" in s and "level=0" not in s and name(_rest(blocks, p, "down")) == n:
                continue                             # a waterfall: it only goes down
            for side in ("down", "north", "south", "east", "west"):
                d = SIDES[side]
                q = (p[0] + d[0], p[1] + d[1], p[2] + d[2])
                if lowest.get((q[0], q[2]), 10 ** 6) > q[1]:
                    continue                         # the edge of the plot: the world goes on there
                if all(lo[i] <= q[i] <= hi[i] for i in range(3)) and _washed(blocks.get(q, AIR)) and side not in full_faces(s if n not in ("water", "lava") else AIR):
                    wet.append((p, "lava" if n == "lava" else "water"))
                    break
    for fluid in ("water", "lava"):
        cells = [p for p, f in wet if f == fluid]
        if cells:
            found[("would_flow", fluid, "spreads into the air beside it")] = cells
    for p, s in blocks.items():
        if _burns_empty(s):
            found.setdefault(("lit_empty", name(s), "burns with nothing in it: lit=false, a schematic brings no fuel"), []).append(p)
    cold = {p: s for p, s in blocks.items() if name(s) in ("ice", "snow", "snow_block", "frosted_ice")}
    if cold:
        from .light import levels
        lit = levels(build)
        warm = [p for p, s in cold.items() if name(s) != "snow_block" and
                max(lit.get((p[0] + d[0], p[1] + d[1], p[2] + d[2]), 0) for d in SIDES.values()) > (12 if name(s) == "ice" else 11)]
        if warm:
            found[("would_melt", "ice or snow", "melts beside a light: use packed_ice, snow_block or a soul_lantern")] = warm
    return found


def _drops(blocks, cells, lowest) -> Dict[tuple, list]:
    """What breaks, falls or decays among these cells."""
    found: Dict[tuple, list] = {}
    floor = min(lowest.values(), default=0)
    for p in cells:
        s = blocks[p]
        n = name(s)
        if p[1] > floor and _fussy(s):               # under the lowest layer there is the player's own ground
            why = _unheld(blocks, p, s, n)
            if not why and p[1] > lowest[(p[0], p[2])] and (n in FALLS or n.endswith("_concrete_powder")):
                below = _rest(blocks, p, "down")
                if below == AIR or _washed(below) and not n.endswith("carpet") and not name(below).endswith(("torch", "_button", "rail", "_carpet")) \
                        or name(below) in ("water", "lava"):
                    why = "falls: nothing holds it up"
            if why:
                found.setdefault(("would_drop", n, why), []).append(p)
        if n.endswith("leaves") and "persistent=true" not in s and _decays(blocks, p):
            found.setdefault(("would_drop", n, "decays: no trunk near it, and persistent=true is missing"), []).append(p)
    return found


_STEADY = {"sand": "sandstone", "red_sand": "red_sandstone", "gravel": "andesite", "suspicious_sand": "sandstone", "suspicious_gravel": "andesite"}


@functools.lru_cache(maxsize=None)
def _burns_empty(state: str) -> bool:
    return name(state) in ("furnace", "blast_furnace", "smoker") and "lit=true" in state


def put_out(build) -> int:
    """Put out every furnace, blast furnace and smoker: a schematic brings neither fuel nor food, and one that burns with nothing
    in it looks wrong. Returns their number. `mend` and `light.brighten` do it."""
    lit = [p for p, s in build.blocks.items() if _burns_empty(s)]
    for p in lit:
        build.blocks[p] = build.blocks[p].replace("lit=true", "lit=false")
    return len(lit)


def mend(build) -> int:
    """Repair what `troubles` finds, when the answer is plain: a lantern turns over or goes, a plant on the
    wrong ground goes, a path under a lamp becomes dirt, sand in the air becomes sandstone, leaves are made to stay. Doors and ladders are
    left for you. Grass shut in under a block or under water becomes dirt, empty furnaces go out; the lowest sand of a lake with
    nothing below becomes stone, or the lake would drain. Returns the number of blocks changed."""
    cells = [p for p, s in build.blocks.items() if s != AIR]
    changed = len(_settle(build.blocks, cells, _lowest(cells))) + put_out(build)
    for p in cells:
        s = build.blocks.get(p, AIR)
        bare = "dirt" if s.startswith(("minecraft:grass_block", "minecraft:mycelium")) else "netherrack" if name(s) in NYLIUM else None
        if bare and _shades(build.blocks.get((p[0], p[1] + 1, p[2]), AIR)):
            build.blocks[p] = "minecraft:" + bare
            changed += 1
    for (x, z), y in _lowest(cells).items():
        bed = y
        while name(build.blocks.get((x, bed, z), AIR)) in FALLS:
            bed += 1
        if bed > y and _wet(build.blocks.get((x, bed, z), AIR)):
            build.blocks[(x, y, z)] = "minecraft:stone"
            changed += 1
    return changed


def _wet(state: str) -> bool:
    return name(state) in ("water", "seagrass", "tall_seagrass", "kelp", "kelp_plant", "sea_pickle") or "waterlogged=true" in state


@functools.lru_cache(maxsize=None)
def _shades(state: str) -> bool:
    """Grass dies under this block: no light comes through its underside."""
    n = name(state)
    if n == "water":                                 # a source, or a fall: a shallow stream lets it live
        return int(parse_state(state)[1].get("level", "0")) % 8 == 0
    return "down" in full_faces(state) and not (passable(state) or _fussy(state) or "trapdoor" in n or see_through(state))


@functools.lru_cache(maxsize=None)
def see_through(state: str) -> bool:
    """Light goes through this block, whatever its shape."""
    n = name(state)
    return "glass" in n and n != "tinted_glass" or n.endswith(("_leaves", "water")) or n in ("ice", "frosted_ice", "slime_block", "honey_block", "barrier")


def _settle(blocks, cells, lowest) -> List[tuple]:
    """`mend` for some cells only, then for what lets go in turn. lowest: {(x, z): y of the lowest block}, for these
    columns at least. Returns the cells changed."""
    changed: List[tuple] = []
    while cells:
        done, gone = _repair(blocks, _drops(blocks, [p for p in cells if (p[0], p[2]) in lowest], lowest))
        changed += done                              # a vine that goes lets go of the one below it
        cells = sorted({q for p in gone for d in SIDES.values() for q in [(p[0] + d[0], p[1] + d[1], p[2] + d[2])] if blocks.get(q, AIR) != AIR})
    return changed


def _repair(blocks, found) -> Tuple[List[tuple], List[tuple]]:
    """(cells changed, those now empty)."""
    done, gone = [], []
    for (_, n, why), cells in found.items():
        for p in list(cells):                        # it stands on a path or a field: dirt holds it
            under = (p[0], p[1] - 1, p[2])
            if name(blocks.get(under, AIR)) in ("dirt_path", "farmland") and needs_flat_ground(blocks.get(p, AIR)):
                blocks[under] = "minecraft:dirt"
                done.append(under)
                cells.remove(p)
        if n.endswith("_door") or n in ("ladder", "anvil", "chipped_anvil", "damaged_anvil", "dragon_egg"):
            continue
        for p in cells:
            s = blocks.get(p)
            if s is None or name(s) != n:
                continue
            if n == "nether_portal":
                frame = [tuple(a + d for a, d in zip(p, SIDES[side])) for side in _portal_sides(parse_state(s)[1])]
                weeping = [q for q in frame if name(blocks.get(q, AIR)) == "crying_obsidian"]
                if weeping:
                    blocks.update(dict.fromkeys(weeping, "minecraft:obsidian"))
                    done += weeping
                    continue
            done.append(p)
            if n.endswith("leaves"):
                blocks[p] = s.replace("persistent=false", "persistent=true") if "persistent" in s else \
                    s[:-1] + ",persistent=true]" if s.endswith("]") else s + "[persistent=true]"
            elif n in _STEADY or n.endswith("_concrete_powder"):
                blocks[p] = "minecraft:" + _STEADY.get(n, n[:-7])
            elif n.endswith("lantern") and holds(_rest(blocks, p, "down" if "hanging=true" in s else "up"), "up" if "hanging=true" in s else "down"):
                blocks[p] = s.replace("hanging=true", "hanging=no").replace("hanging=false", "hanging=true").replace("hanging=no", "hanging=false") \
                    if "hanging" in s else s + "[hanging=true]"
            else:
                del blocks[p]
                gone.append(p)
                for q in ((p[0], p[1] + 1, p[2]), (p[0], p[1] - 1, p[2])):
                    if n in TALL and name(blocks.get(q, AIR)) == n:
                        del blocks[q]
                        gone.append(q)
    return done, gone


def troubles(build) -> List[Trouble]:
    """Everything the game would change, one line per kind of block: "would_drop" (breaks, falls, turns
    to something else), "would_flow" (water or lava that spreads), "would_melt", "lit_empty" (a furnace). `mend` repairs most."""
    out = []
    for (kind, n, why), cells in _find(build).items():
        cells.sort(key=lambda c: (c[1], c[0], c[2]))
        shown = ", ".join(map(str, cells[:5])) + (f" and {len(cells) - 5} more" if len(cells) > 5 else "")
        out.append(Trouble(kind, f"{n} {why}: {shown}", cells[0]))
    return sorted(out, key=lambda t: (t.kind, t.where))
