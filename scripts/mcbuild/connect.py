"""finalize(): fix connection states the way the game does when you place blocks.

- panes, iron bars, fences, walls connect to their neighbours;
- stairs get their corner shape (always recomputed, like in-game placement);
- doors, tall plants and beds get their missing half.
Connection properties already present in a state are kept (explicit wins).
"""
import functools
from typing import Dict, Optional, Tuple

from .blockstate import AIR, block_id, format_state, parse_state
from .build import Build

Pos = Tuple[int, int, int]
DIRS = {"north": (0, 0, -1), "east": (1, 0, 0), "south": (0, 0, 1), "west": (-1, 0, 0)}
CCW = {"north": "west", "west": "south", "south": "east", "east": "north"}
OPPOSITE = {"north": "south", "south": "north", "east": "west", "west": "east"}

ALL_SIDES = frozenset(("up", "down", "north", "south", "east", "west"))
# Ids containing one of these markers are not full solid cubes.
NOT_FULL_MARKERS = (
    "_slab", "_stairs", "_pane", "_fence", "_wall", "door", "trapdoor", "leaves",
    "torch", "carpet", "button", "sign", "bars", "pressure_plate",
    "rail", "ladder", "vine", "banner", "_bed", "chest", "candle", "_head", "_skull",
    "flower", "sapling", "pot", "lever", "fern", "bush", "_grass", "seagrass",
    "scaffolding", "cake", "anvil", "bell", "campfire", "lectern", "hopper",
    "_rod", "_plate", "dripleaf", "cobweb", "string", "repeater",
    "comparator", "redstone_wire", "farmland", "dirt_path", "_shelf", "cauldron", "_glass_pane", "_chain",
)
NOT_FULL_IDS = {"minecraft:air", "minecraft:cave_air", "minecraft:void_air",
                "minecraft:water", "minecraft:lava", "minecraft:short_grass",
                "minecraft:tall_grass", "minecraft:grass", "minecraft:dandelion",
                "minecraft:poppy", "minecraft:glass_pane", "minecraft:iron_bars",
                "minecraft:snow", "minecraft:lantern", "minecraft:soul_lantern",
                "minecraft:iron_chain", "minecraft:chain", "minecraft:copper_chain",
                "minecraft:wheat", "minecraft:carrots", "minecraft:potatoes", "minecraft:beetroots",
                "minecraft:sweet_berry_bush", "minecraft:melon_stem", "minecraft:pumpkin_stem", "minecraft:attached_melon_stem",
                "minecraft:attached_pumpkin_stem", "minecraft:kelp", "minecraft:kelp_plant",
                "minecraft:red_mushroom", "minecraft:brown_mushroom"}
# The rest of what the game's own models draw smaller than a cube (checked against the 26.3 client).
NOT_FULL_IDS |= {"minecraft:" + n for n in (
    "allium azalea azure_bluet bamboo blue_orchid brewing_stand bubble_column calibrated_sculk_sensor chorus_plant closed_eyeblossom "
    "cocoa conduit crimson_fungus crimson_roots daylight_detector dragon_egg dried_ghast enchanting_table end_gateway end_portal "
    "end_portal_frame fire frogspawn glow_item_frame glow_lichen golden_dandelion grindstone hanging_roots heavy_core item_frame "
    "leaf_litter light lilac lily_of_the_valley lily_pad mangrove_propagule nether_portal nether_sprouts nether_wart open_eyeblossom "
    "oxeye_daisy pale_hanging_moss peony pink_petals wildflowers pitcher_crop pitcher_plant pointed_dripstone red_shrub resin_clump "
    "sculk_sensor sculk_shrieker sculk_vein sea_pickle shelf_mushroom sniffer_egg soul_fire spore_blossom stonecutter structure_void "
    "sugar_cane sulfur_spike tripwire tripwire_hook turtle_egg warped_fungus warped_roots wither_rose cornflower torchflower "
    "firefly_bush cactus_flower").split()}
NOT_FULL_ENDS = ("_coral", "_coral_fan", "_coral_wall_fan", "_tulip", "_lantern", "amethyst_bud", "amethyst_cluster", "golem_statue")
FULL_SUFFIXES = ("_block", "mushroom_stem", "sea_lantern")
TALL_PLANTS = {"tall_grass", "large_fern", "sunflower", "lilac", "rose_bush", "peony",
               "pitcher_plant", "tall_seagrass", "small_dripleaf"}
LONERS = ("pumpkin", "melon", "jack_o_lantern", "shulker_box", "barrier")      # full blocks that no fence, pane or wall joins
WALL_EXCLUDE = ("wall_torch", "_wall_sign", "_wall_banner", "_wall_head", "wall_skull",
                "wall_hanging_sign", "wall_fan")


def namespace_of(bid: str) -> str:
    return bid.split(":", 1)[0]


def _short(bid: str) -> str:
    return bid.split(":", 1)[1]


def is_full(state: str) -> bool:
    bid = block_id(state)
    if bid in NOT_FULL_IDS:
        return False
    short = _short(bid)
    if short.endswith(NOT_FULL_ENDS) and short not in ("sea_lantern", "jack_o_lantern"):
        return False
    if short.endswith(FULL_SUFFIXES) and not short.endswith(("_fence_gate",)):
        return True
    return not any(m in short for m in NOT_FULL_MARKERS)


@functools.lru_cache(maxsize=None)
def full_faces(state: str) -> frozenset:
    """The sides that are closed squares: they hold things, and stop light."""
    bid, props = parse_state(state)
    n = _short(bid)
    if n.endswith("_slab"):
        return {"top": frozenset(("up",)), "double": ALL_SIDES}.get(props.get("type", "bottom"), frozenset(("down",)))
    if n.endswith("_stairs"):
        flat, back, shape = "up" if props.get("half") == "top" else "down", props.get("facing", "north"), props.get("shape", "straight")
        if shape.startswith("outer"):
            return frozenset((flat,))
        turn = ("north", "east", "south", "west")
        more = {"inner_left": -1, "inner_right": 1}.get(shape)
        return frozenset((flat, back) if more is None else (flat, back, turn[(turn.index(back) + more) % 4]))
    if n.endswith("_trapdoor"):
        if props.get("open") == "true":
            return frozenset((OPPOSITE[props.get("facing", "north")],))
        return frozenset(("up" if props.get("half") == "top" else "down",))
    if n in ("farmland", "dirt_path"):
        return frozenset(("down",))
    return ALL_SIDES if is_full(state) else frozenset()


# Thin blocks that cover their whole cell below, and those that stand on its middle only.
_FLAT_BELOW = ("carpet", "_leaves", "snow", "campfire", "lectern", "stonecutter", "enchanting_table", "daylight_detector", "repeater", "comparator")
_ON_THE_MIDDLE = ("_fence", "_fence_gate", "_wall", "_pane", "bars", "torch", "lantern", "candle", "chain", "_rod", "flower_pot", "_skull", "_head", "hopper", "chest", "_sign",
                  "_banner", "_pressure_plate", "cake", "anvil", "brewing_stand", "cactus")


@functools.lru_cache(maxsize=None)
def _covers(above: str) -> str:
    """What a block hides of the top of the wall it stands on: "all", "middle", "x" or "z" (that arm and the middle), or nothing."""
    bid, props = parse_state(above)
    n = _short(bid)
    if "down" in full_faces(above) or n.endswith(_FLAT_BELOW):
        return "all"
    if n.endswith("_fence_gate"):
        return "" if props.get("open") == "true" else "x" if props.get("facing", "north") in ("north", "south") else "z"
    if props.get("hanging") == "true" or props.get("axis", "y") != "y" or n.endswith("_rod") and props.get("facing", "up") not in ("up", "down"):
        return ""
    if n.startswith("potted_") or n.endswith(_ON_THE_MIDDLE) and not n.endswith(("wall_torch", "wall_skull", "wall_head", "piston_head")):
        return "middle"
    return ""


def _kind(state: str) -> Optional[str]:
    bid = block_id(state)
    if not bid.startswith("minecraft:"):
        return None                 # modded blocks may not define vanilla properties
    short = _short(bid)
    if short.endswith("_fence_gate"):
        return "gate"
    if short.endswith("_fence"):
        return "fence"
    if short.endswith(("_pane", "iron_bars", "copper_bars")):
        return "pane"
    if short.endswith("_wall") and not any(e in short for e in WALL_EXCLUDE):
        return "wall"
    if short.endswith("_stairs"):
        return "stairs"
    return None


def _gate_allows(gate_state: str, direction: str) -> bool:
    """A gate facing north/south accepts connections coming from east/west."""
    facing = parse_state(gate_state)[1].get("facing", "north")
    return (facing in ("north", "south")) == (direction in ("east", "west"))


def _connects(kind: str, state: str, neighbour: str, direction: str) -> bool:
    nkind = _kind(neighbour)
    closed = OPPOSITE[direction] in full_faces(neighbour) and not _short(block_id(neighbour)).endswith(LONERS)
    if nkind == "gate":
        return kind in ("fence", "wall") and _gate_allows(neighbour, direction)
    if kind == "fence":
        if nkind == "fence":
            nether = "nether_brick" in state
            return nether == ("nether_brick" in neighbour)
        return closed
    if kind == "pane":
        return nkind in ("pane", "wall") or closed
    if kind == "wall":
        return nkind in ("wall", "pane") or closed
    return False


def _stairs_shape(blocks: Dict[Pos, str], pos: Pos, props: dict) -> str:
    facing, half = props.get("facing", "north"), props.get("half", "bottom")

    def stair_at(direction: str) -> Optional[dict]:
        dx, dy, dz = DIRS[direction]
        s = blocks.get((pos[0] + dx, pos[1] + dy, pos[2] + dz), AIR)
        if _kind(s) != "stairs":
            return None
        p = parse_state(s)[1]
        return p if p.get("half", "bottom") == half else None

    def can_take_shape(direction: str) -> bool:
        p = stair_at(direction)
        return p is None or p.get("facing", "north") != facing

    def axis(d: str) -> str:
        return "z" if d in ("north", "south") else "x"

    front = stair_at(facing)
    if front:
        ff = front.get("facing", "north")
        if axis(ff) != axis(facing) and can_take_shape(OPPOSITE[ff]):
            return "outer_left" if ff == CCW[facing] else "outer_right"
    back = stair_at(OPPOSITE[facing])
    if back:
        bf = back.get("facing", "north")
        if axis(bf) != axis(facing) and can_take_shape(bf):
            return "inner_left" if bf == CCW[facing] else "inner_right"
    return "straight"


def _add_missing_halves(out: Dict[Pos, str], src: Dict[Pos, str]) -> None:
    for (x, y, z), state in src.items():
        name, props = parse_state(state)
        short = _short(name)
        target = None
        if namespace_of(name) != "minecraft":
            continue
        if props.get("half") == "lower" and (short.endswith("_door") or short in TALL_PLANTS):
            target = ((x, y + 1, z), dict(props, half="upper"))
        elif short.endswith("_bed") and props.get("part") in ("head", "foot"):
            dx, _, dz = DIRS[props.get("facing", "north")]
            if props["part"] == "head":
                target = ((x - dx, y, z - dz), dict(props, part="foot"))
            else:
                target = ((x + dx, y, z + dz), dict(props, part="head"))
        if target is None:
            continue
        pos, new_props = target
        other = out.get(pos, AIR)
        if other == AIR:
            out[pos] = format_state(name, new_props)
        elif block_id(other) != name:
            raise ValueError(f"cannot complete {state} at {(x, y, z)}: {pos} holds {other}")


def _connected(src: Dict[Pos, str], pos: Pos, state: str, keep: bool = True) -> Optional[str]:
    """The state with its connections and stair shape worked out; None when it has none.
    keep: connection properties already present win."""
    kind = _kind(state)
    if kind is None or kind == "gate":
        return None
    name, props = parse_state(state)
    if not keep and kind != "stairs":
        props = {k: v for k, v in props.items() if k not in DIRS and k != "up"}
    new = dict(props)
    x, y, z = pos
    if kind == "stairs":
        new["shape"] = _stairs_shape(src, pos, props)
        new.setdefault("facing", "north")
        new.setdefault("half", "bottom")
        return format_state(name, new)
    linked = {}
    for d, (dx, dy, dz) in DIRS.items():
        neighbour = src.get((x + dx, y + dy, z + dz), AIR)
        if neighbour != AIR and _kind(neighbour) == "stairs":           # its corners decide which of its sides are closed
            there, own = parse_state(neighbour)
            neighbour = format_state(there, dict(own, shape=_stairs_shape(src, (x + dx, y + dy, z + dz), own)))
        linked[d] = neighbour != AIR and _connects(kind, state, neighbour, d)
    if kind == "wall":
        above = src.get((x, y + 1, z), AIR)
        hidden = _covers(above)
        for d, on in linked.items():
            if d not in props:
                dx, _, dz = DIRS[d]
                tall = hidden == "all" or hidden == ("x" if dx else "z") \
                    or _kind(above) == "wall" and _connects("wall", above, src.get((x + dx, y + 1, z + dz), AIR), d)
                new[d] = ("tall" if tall else "low") if on else "none"
        if "up" not in props:
            up = (new["north"] == "none") != (new["south"] == "none") or (new["east"] == "none") != (new["west"] == "none") \
                or all(new[d] == "none" for d in DIRS)
            if not up and _kind(above) == "wall":           # a post goes down through the walls below it
                up = "up=true" in _connected(src, (x, y + 1, z), above, keep)
            if not up and hidden and not (new["north"] == new["south"] == "tall" or new["east"] == new["west"] == "tall"):
                up = True
            new["up"] = "true" if up else "false"
    else:
        for d, on in linked.items():
            if d not in props:
                new[d] = "true" if on else "false"
    return format_state(name, new)


def refresh(blocks: Dict[Pos, str], cells) -> Dict[Pos, str]:
    """What the game would update after the blocks at `cells` changed: the connections and stair
    shapes there and next to them, as {position: new state}."""
    around = set(cells)
    for x, y, z in list(around):
        around.update(((x + 1, y, z), (x - 1, y, z), (x, y + 1, z), (x, y - 1, z), (x, y, z + 1), (x, y, z - 1)))
    out = {}
    for pos in around:
        state = blocks.get(pos)
        if state is not None:
            new = _connected(blocks, pos, state, keep=False)
            if new is not None and new != state:
                out[pos] = new
    return out


def needs_flat_ground(state: str) -> bool:
    """Does this block stand on the one below it, and drop from a path or a field (their top is too low)?"""
    n, props = parse_state(state)
    n = n.partition(":")[2] or n
    if n.endswith(("_button", "lever")):
        return props.get("face", "wall") == "floor"
    if n.endswith("lantern"):
        return n not in ("sea_lantern", "jack_o_lantern") and props.get("hanging") != "true"
    if n.endswith("torch"):
        return not n.endswith("wall_torch")
    if n.endswith("_door"):
        return props.get("half", "lower") == "lower"
    return n.endswith(("candle", "_pressure_plate", "rail")) or n in ("leaf_litter", "redstone_wire", "repeater", "comparator")


_SOLID = ("_slab", "_stairs", "_fence", "_wall", "campfire", "chest", "_trapdoor", "_bed", "cauldron", "anvil", "composter", "hopper", "lectern",
          "stonecutter", "grindstone", "enchanting_table", "brewing_stand", "bell", "conduit", "glass_pane", "_bars", "cactus")


def buries(state: str) -> bool:
    """A path or a field turns to dirt under this block."""
    return state != AIR and (is_full(state) or needs_flat_ground(state) or block_id(state).endswith(_SOLID))


def finalize(build: Build) -> Build:
    """Return a copy of `build` with connection and multi-block states fixed."""
    build.bounds()                                   # raises on an empty build
    src = build.blocks
    out: Dict[Pos, str] = dict(src)
    for pos, state in src.items():
        new = _connected(src, pos, state)
        if new is not None:
            out[pos] = new
    for pos, state in src.items():                   # a path or a field under a full block, or a lamp, is dirt
        if state.startswith(("minecraft:dirt_path", "minecraft:farmland")):
            above = out.get((pos[0], pos[1] + 1, pos[2]), AIR)
            if buries(above):
                out[pos] = "minecraft:dirt"
    _add_missing_halves(out, src)
    for machine in getattr(build, "machines", ()):   # a circuit stays as it was tested
        out.update({p: s for p, s in machine.items() if src.get(p) == s})
    result = build.copy()
    result.blocks = out
    return result
