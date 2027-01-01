"""A build written as a world of its own: open the game and walk in it, without Litematica.

The land is a Build like any other, at the heights it has in the game (the sea is at y=62). `save` adds what is under it, what lies around,
the biomes, the settings and the start point; `travel` places the signs that take the player from one place to the next."""
import io
import json
import os
import re
import shutil
import struct
import time
import zlib
from typing import Dict, List, NamedTuple, Optional, Tuple

from . import settings
from .blockstate import AIR, normalize, parse_state
from .build import Build, Words
from .connect import finalize
from .formats._common import block_data
from .land import EARTH, Cell, _kind, columns
from .nbt import Byte, Float, Int, IntArray, Long, LongArray, to_bytes, write_nbt
from .nbt import List as Tags
from .physics import passable
from .versions import data_version, newer

FORMAT = "26.4"                                      # the oldest game that reads these files: before, folders and biomes were written another way
AROUND = ("sea", "grass", "void")
DIMENSIONS = {"overworld": (-64, 319), "nether": (0, 255)}
MARK = "gablecraft.json"                             # in the worlds written here
BIOMES = frozenset("""badlands bamboo_jungle basalt_deltas beach birch_forest cherry_grove cold_ocean crimson_forest dappled_forest dark_forest
deep_cold_ocean deep_dark deep_frozen_ocean deep_lukewarm_ocean deep_ocean desert dripstone_caves end_barrens end_highlands end_midlands
eroded_badlands flower_forest forest frozen_ocean frozen_peaks frozen_river grove ice_caves ice_spikes jagged_peaks jungle lukewarm_ocean
lush_caves mangrove_swamp meadow mushroom_fields nether_wastes ocean old_growth_birch_forest old_growth_pine_taiga old_growth_spruce_taiga
pale_garden plains river savanna savanna_plateau small_end_islands snowy_beach snowy_plains snowy_slopes snowy_taiga soul_sand_valley
sparse_jungle stony_peaks stony_shore sulfur_caves sunflower_plains swamp taiga the_end the_void warm_ocean warped_forest windswept_forest
windswept_gravelly_hills windswept_hills windswept_savanna wooded_badlands""".split())

# Blocks that keep something beside their state, and the name the game gives it (asked to 26.4.1)
_SAME = frozenset("""barrel beacon beehive bell blast_furnace brewing_stand calibrated_sculk_sensor campfire chiseled_bookshelf comparator conduit
crafter creaking_heart daylight_detector decorated_pot dispenser dropper enchanting_table end_gateway end_portal ender_chest furnace hopper
jigsaw jukebox lectern potent_sulfur sculk_catalyst sculk_sensor sculk_shrieker smoker structure_block test_block test_instance_block
trapped_chest trial_spawner vault""".split())
_OTHER = {"bee_nest": "beehive", "soul_campfire": "campfire", "suspicious_sand": "brushable_block", "suspicious_gravel": "brushable_block",
          "spawner": "mob_spawner", "moving_piston": "piston", "piston_head": None}
_ENDS = (("_hanging_sign", "hanging_sign"), ("_sign", "sign"), ("_banner", "banner"), ("shulker_box", "shulker_box"), ("command_block", "command_block"),
         ("copper_golem_statue", "copper_golem_statue"), ("_shelf", "shelf"), ("chest", "chest"), ("_skull", "skull"), ("_head", "skull"))


def _keeps(state: str) -> Optional[str]:
    """The id of what the game keeps beside this block, or None."""
    n = state.partition("[")[0].rpartition(":")[2]
    if n in _OTHER:
        return _OTHER[n]
    return n if n in _SAME else next((kind for end, kind in _ENDS if n.endswith(end)), None)


# --- signs that travel ---------------------------------------------------------------------------
def travel(b: Build, x: int, y: int, z: int, facing: str, lines, to, yaw: float = 0, dim: Optional[str] = None, wood: str = "oak",
           colour: str = "black") -> None:
    """A sign that takes who clicks it to the block `to` (x, y, z: where the feet are), looking at `yaw` (0 south, 90 west, 180 north,
    -90 east). dim: "nether" or "overworld" when it leads to the other one. Only in a world written by `save`: a schematic keeps
    the words alone. `to` is a place of the world: put these signs last, once nothing moves any more."""
    from .props import sign
    px, py, pz = to
    if any(isinstance(v, bool) or not isinstance(v, int) for v in (px, py, pz)):
        raise TypeError("a sign leads to a block: three whole numbers (x, y, z)")
    if dim not in (None, *DIMENSIONS):
        raise ValueError(f"unknown dimension {dim!r} (use {', '.join(DIMENSIONS)})")
    sign(b, x, y, z, facing, lines, wood=wood, colour=colour)
    b.texts[x, y, z] = b.texts[x, y, z]._replace(go=(px, py, pz, float(yaw), dim))


# --- the land, what is under it and around it ------------------------------------------------------
class _Land:
    """What the game finds at every block: the build, the rock under it, the sea or the fields around."""

    def __init__(self, b: Build, dim: str, around: str, level: Optional[int], biome: str, biomes):
        self.b, self.dim, (self.low, self.high) = finalize(b), dim, DIMENSIONS[dim]
        self.blocks = {p: normalize(s) for p, s in self.b.blocks.items()}
        solid = [p for p, s in self.blocks.items() if s != AIR]
        if not solid:
            raise ValueError("build is empty")
        if min(p[1] for p in solid) < self.low or max(p[1] for p in solid) > self.high:
            raise ValueError(f"blocks from y={min(p[1] for p in solid)} to {max(p[1] for p in solid)}: the {dim} goes from {self.low} to {self.high}")
        self.lowest: Dict[Cell, int] = {}
        top: Dict[Cell, int] = {}
        for x, y, z in solid:
            c = (x, z)
            if y < self.lowest.get(c, 9999):
                self.lowest[c] = y
            if y > top.get(c, -9999) and _kind(self.blocks[x, y, z]) == EARTH:
                top[c] = y
        self.top, self.around = top, around
        if level is None:
            rim = sorted(y for (x, z), y in top.items() if any((x + i, z + j) not in self.lowest for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1))))
            level = 31 if dim == "nether" else 62 if around != "grass" or not rim else rim[len(rim) // 2]
        self.level = level
        self.layers = self._layers()
        self.beside: Dict[int, str] = {}
        y = self.low
        for s, h in self.layers:
            self.beside.update((y + i, s) for i in range(h) if s != AIR)
            y += h
        self.under = {}
        for (x, z), y in self.lowest.items():        # a bridge past the shore has the sea below, not a wall of rock
            self.under[x, z] = around != "void" and (y <= level + 1 or _kind(self.blocks[x, y, z]) == EARTH)
        self.biome, self.places = f"minecraft:{_biome(biome)}", {}
        for area, name in biomes:
            self.places.update(dict.fromkeys(columns(area), f"minecraft:{_biome(name)}"))

    def _layers(self) -> List[Tuple[str, int]]:
        """From the bottom up, as the generator of the game lays them."""
        n = self.level - self.low + 1
        if self.around == "void":
            return [(AIR, 1)]
        if self.dim == "nether":
            return [("minecraft:bedrock", 1), ("minecraft:netherrack", n - 12), ("minecraft:lava[level=0]", 11)]
        cover = [("minecraft:sand", 3), ("minecraft:water[level=0]", 15)] if self.around == "sea" else \
            [("minecraft:dirt", 3), ("minecraft:grass_block[snowy=false]", 1)]
        return [("minecraft:bedrock", 1), ("minecraft:deepslate[axis=y]", 63), ("minecraft:stone", n - 64 - sum(h for _, h in cover)), *cover]

    def rock(self, y: int) -> str:
        if y == self.low:
            return "minecraft:bedrock"
        return "minecraft:netherrack" if self.dim == "nether" else "minecraft:deepslate[axis=y]" if y < 0 else "minecraft:stone"

    def at(self, x: int, y: int, z: int) -> str:
        s = self.blocks.get((x, y, z))
        if s is not None:
            return s
        low = self.lowest.get((x, z))
        if low is not None and y >= low:
            return AIR
        if low is not None and self.under[x, z]:
            return self.rock(y) if y >= self.low else AIR
        return self.beside.get(y, AIR)

    def stands(self, x: int, y: int, z: int) -> Tuple[Optional[str], float]:
        """(what is wrong with arriving here, the height of the feet)."""
        here, up = self.at(x, y, z), 0.0
        if "_slab[" in here and "type=bottom" in here:
            up = .5
        elif "_stairs[" in here and "half=bottom" in here:
            up = 1.0
        elif not passable(here):
            return f"inside {here.partition('[')[0][10:]}", y
        elif passable(self.at(x, y - 1, z)) or _wet(self.at(x, y - 1, z)):
            return "in the air: no floor under the feet", y
        if _wet(here):
            return "in water or lava", y
        head = next((s for s in (self.at(x, y + k, z) for k in ((1, 2) if up else (1,))) if not passable(s)), None)
        return (f"with the head inside {head.partition('[')[0][10:]}" if head else None), y + up

    def runs_in(self) -> List[Tuple[int, int, int]]:
        """Open blocks on the border of the build that the sea around would fill."""
        wet = [y for y, s in self.beside.items() if _wet(s)]
        out = []
        for x, z in self.lowest:
            if any((x + i, z + j) not in self.lowest for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                out += [(x, y, z) for y in wet if self.at(x, y, z) == AIR]
        return out


def _wet(state: str) -> bool:
    return state.partition("[")[0] in ("minecraft:water", "minecraft:lava")


def _biome(name: str) -> str:
    n = str(name).rpartition(":")[2]
    if n not in BIOMES:
        import difflib
        near = difflib.get_close_matches(n, sorted(BIOMES), 3)
        raise ValueError(f"unknown biome {name!r}" + (f": {', '.join(near)}?" if near else ""))
    return n


# --- the files -------------------------------------------------------------------------------------
def _pack(values, bits: int) -> LongArray:
    per, out = 64 // bits, LongArray()
    for i in range(0, len(values), per):
        v = 0
        for k in reversed(values[i:i + per]):
            v = v << bits | k
        out.append(v - (1 << 64) if v >> 63 else v)
    return out


def _entry(state: str):
    name, props = parse_state(state)
    return {"id": name, "properties": dict(props)} if props else name


def _mixed(items: list) -> Tags:
    """A list whose items are not all alike: the game wraps the simple ones."""
    if all(isinstance(i, str) for i in items):
        return Tags(8, items)
    return Tags(10, [i if isinstance(i, dict) else {"": i} for i in items])


def _box(values, least: int, entry) -> dict:
    """The palette of a section and one value for each of its 4096 blocks."""
    names = list(dict.fromkeys(values))
    out = {"palette": _mixed([entry(n) for n in names])}
    if len(names) > 1:
        index = {n: i for i, n in enumerate(names)}
        out["data"] = _pack([index[v] for v in values], max(least, (len(names) - 1).bit_length()))
    return out


def _sign(words: Words, land: _Land, others: Dict[str, _Land]) -> dict:
    lines = [{"text": t} for t in words.lines]
    if words.go:
        x, y, z, yaw, dim = words.go
        there = others[dim or land.dim]
        command = f"tp @s {x + .5} {there.stands(x, y, z)[1]:g} {z + .5} {yaw:g} 0"
        if dim:
            command = f"execute in minecraft:{'the_nether' if dim == 'nether' else dim} run {command}"
        lines = [dict(t, click_event={"action": "run_command", "command": command}) for t in lines]
    out = {"front_text": {"messages": Tags(10, lines), "color": words.colour, "has_glowing_text": Byte(words.glow)},
           "back_text": {"messages": Tags(8, [""] * 4), "color": "black", "has_glowing_text": Byte(0)}, "is_waxed": Byte(1)}
    if words.go:
        out["allow_op_features"] = Byte(1)           # since 26.4 a sign runs its command only with this
    return out


def _tiles(land: _Land, others) -> Dict[Tuple[int, int], List[dict]]:
    (x0, y0, z0), _ = land.b.bounds()
    known = {(x + x0, y + y0, z + z0): tags for (x, y, z), (_, tags) in block_data(land.b, FORMAT).items()}
    out: Dict[Tuple[int, int], List[dict]] = {}
    for p, s in land.blocks.items():
        kind = _keeps(s)
        if kind:
            x, y, z = p
            tags = {k: v for k, v in known.get(p, {}).items() if k not in ("id", "Id", "x", "y", "z", "allow_op_features")}
            if p in land.b.texts and kind.endswith("sign"):
                tags = _sign(land.b.texts[p], land, others)
            out.setdefault((x >> 4, z >> 4), []).append({"id": f"minecraft:{kind}", "x": Int(x), "y": Int(y), "z": Int(z), "keepPacked": Byte(0), **tags})
    return out


def _chunks(land: _Land, others):
    """((chunk x, chunk z), its content) for each chunk the build touches."""
    boxes: Dict[Tuple[int, int, int], list] = {}
    for (x, y, z), s in land.blocks.items():
        if land.low <= y <= land.high:
            boxes.setdefault((x >> 4, y >> 4, z >> 4), []).append(((y & 15) << 8 | (z & 15) << 4 | x & 15, s))
    top: Dict[Tuple[int, int], int] = {}
    for x, y, z in boxes:
        top[x, z] = max(y, top.get((x, z), -99))
    tiles, whole, dv = _tiles(land, others), {}, data_version(FORMAT)
    floor = land.low >> 4
    for (cx, cz), high in sorted(top.items()):
        cols = [(cx * 16 + i % 16, cz * 16 + i // 16) for i in range(256)]
        lows = [land.lowest.get(c) if land.lowest.get(c) is not None else 9999 for c in cols]
        rock = [land.under.get(c, False) for c in cols]
        there = [land.places.get(c, land.biome) for c in cols]
        biome = _box(there * 16, 1, str)             # since 26.4 one biome for each block, no longer one for 4x4x4
        sections = []
        for sy in range(floor, (land.high >> 4) + 1):         # up to the sky: the biome is there too
            y0, mine = sy * 16, boxes.get((cx, sy, cz))
            if not mine and all(rock) and min(lows) >= y0 + 16:
                if sy not in whole:
                    whole[sy] = _box([land.rock(y0 + k) for k in range(16) for _ in range(256)], 4, _entry)
                box = whole[sy]
            elif not mine and sy > max(high, land.level >> 4):
                box = {"palette": _mixed([AIR])}
            else:
                values = []
                for y in range(y0, y0 + 16):
                    r, a = land.rock(y), land.beside.get(y, AIR)
                    values += [AIR if y >= low else r if solid else a for low, solid in zip(lows, rock)]
                for i, s in mine or ():
                    values[i] = s
                box = _box(values, 4, _entry)
            sections.append({"Y": Byte(sy), "block_states": box, "biomes": biome})
        yield (cx, cz), {"DataVersion": Int(dv), "xPos": Int(cx), "yPos": Int(floor), "zPos": Int(cz), "status": "minecraft:full",
                         "LastUpdate": Long(0), "InhabitedTime": Long(0), "isLightOn": Byte(0),            # the game works out the light
                         "structures": {"References": {}, "starts": {}}, "Heightmaps": {}, "sections": Tags(10, sections),
                         "block_entities": Tags(10, tiles.get((cx, cz), [])), "block_ticks": Tags(), "fluid_ticks": Tags()}


def _regions(folder: str, land: _Land, others) -> int:
    where = os.path.join(folder, "dimensions", "minecraft", "the_nether" if land.dim == "nether" else land.dim, "region")
    os.makedirs(where)
    files: Dict[Tuple[int, int], list] = {}
    n, now = 0, int(time.time())
    for (cx, cz), chunk in _chunks(land, others):
        d = zlib.compress(to_bytes(chunk), 5)
        files.setdefault((cx >> 5, cz >> 5), []).append(((cx & 31) + (cz & 31) * 32, struct.pack(">IB", len(d) + 1, 2) + d))
        n += 1
    for (rx, rz), chunks in files.items():
        head, body, at = bytearray(8192), io.BytesIO(), 2
        for i, d in chunks:
            size = -(-len(d) // 4096)
            if size > 255:
                raise ValueError(f"too much in one chunk of the region {rx}, {rz}")
            head[4 * i:4 * i + 4] = struct.pack(">I", at << 8 | size)
            head[4096 + 4 * i:4100 + 4 * i] = struct.pack(">I", now)
            body.write(d.ljust(size * 4096, b"\0"))
            at += size
        with open(os.path.join(where, f"r.{rx}.{rz}.mca"), "wb") as f:
            f.write(bytes(head) + body.getvalue())
    return n


class _Mode(NamedTuple):
    game: int
    commands: int
    difficulty: str


MODES = {"creative": _Mode(1, 1, "peaceful"), "adventure": _Mode(2, 1, "peaceful"), "survival": _Mode(0, 0, "normal")}


def _generator(land: _Land) -> dict:
    layers = Tags(10, [{"block": parse_state(s)[0], "height": Int(h)} for s, h in land.layers])
    return {"type": "minecraft:flat", "settings": {"features": Byte(0), "lakes": Byte(0), "layers": layers, "structure_overrides": Tags(),
                                                   "biome": "minecraft:ocean" if land.around == "sea" and land.dim != "nether" else
                                                   "minecraft:the_void" if land.around == "void" else land.biome}}


def _settings(folder: str, name: str, over: _Land, nether: Optional[_Land], feet: Tuple[int, int, int], yaw: float, mode: _Mode, seed: int) -> None:
    dv = data_version(FORMAT)

    def data(file, content):
        write_nbt(os.path.join(folder, "data", "minecraft", file + ".dat"), {"data": content, "DataVersion": Int(dv)})
    noise = {"type": "minecraft:noise"}
    hell = _generator(nether) if nether else {**noise, "settings": "minecraft:nether",
                                              "biome_source": {"type": "minecraft:multi_noise", "preset": "minecraft:nether"}}
    end = {**noise, "settings": "minecraft:end", "biome_source": {"type": "minecraft:the_end"}}
    data("world_gen_settings", {"bonus_chest": Byte(0), "seed": Long(seed), "generate_structures": Byte(0), "dimensions": {
        "minecraft:" + d: {"type": "minecraft:" + d, "generator": g} for d, g in (("overworld", _generator(over)), ("the_nether", hell), ("the_end", end))}})
    rules = {"minecraft:respawn_radius": Int(0)}     # at the start point, not somewhere around it
    if mode.difficulty == "peaceful":                # a place to visit: nothing eats it, burns it or rains on it
        rules.update({"minecraft:" + k: Byte(0) for k in ("spawn_monsters", "spawn_phantoms", "spawn_patrols", "spawn_wandering_traders", "spawn_wardens",
                                                          "raids", "mob_griefing", "advance_weather", "spread_vines")})
        rules.update({"minecraft:keep_inventory": Byte(1), "minecraft:fire_spread_radius_around_player": Int(0)})
    data("game_rules", rules)
    data("weather", {"rain_time": Int(0), "raining": Byte(0), "thundering": Byte(0), "thunder_time": Int(0), "clear_weather_time": Int(0)})
    data("world_clocks", {"minecraft:overworld": {"total_ticks": Long(2500)}})
    write_nbt(os.path.join(folder, "level.dat"), {"Data": {
        "LevelName": name, "DataVersion": Int(dv), "version": Int(19133), "Version": {"Id": Int(dv), "Name": FORMAT, "Series": "main", "Snapshot": Byte(0)},
        "GameType": Int(mode.game), "allowCommands": Byte(mode.commands), "initialized": Byte(1), "WasModded": Byte(0), "Time": Long(0),
        "LastPlayed": Long(int(time.time() * 1000)), "difficulty_settings": {"difficulty": mode.difficulty, "hardcore": Byte(0), "locked": Byte(0)},
        "spawn": {"dimension": "minecraft:overworld", "pos": IntArray(feet), "yaw": Float(yaw), "pitch": Float(0)},
        "ServerBrands": Tags(8, ["vanilla"]), "version_history": IntArray([dv]), "DataPacks": {"Enabled": Tags(8, ["vanilla"]), "Disabled": Tags()}}})


# --- where it goes ---------------------------------------------------------------------------------
def _saves() -> Optional[str]:
    """The worlds of the user's game: the folder "saves" beside the schematics it reads."""
    at = settings.get("game_folder")
    for _ in range(3):
        at = os.path.dirname(at) if at else None
        if at and os.path.isdir(os.path.join(at, "saves")):
            return os.path.join(at, "saves")
    return None


def _free(folder: str, name: str) -> str:
    """A folder for this world: a new one, or the one written here before if nobody opened it since."""
    n, out = 2, name
    while True:
        path = os.path.join(folder, out)
        if not os.path.lexists(path):
            return path
        opened = any(os.path.lexists(os.path.join(path, f)) for f in ("session.lock", "playerdata", "players", "level.dat_old"))
        if os.path.isfile(os.path.join(path, MARK)) and not opened:
            return path
        out, n = f"{name} ({n})", n + 1


def _middle(land: _Land) -> Tuple[int, int, int]:
    """A place to start when none is given: open ground, as near to the middle as possible."""
    (x0, _, z0), (w, _, l) = land.b.bounds()
    highest: Dict[Cell, int] = {}
    for (x, y, z), s in land.blocks.items():
        if not passable(s) and y > highest.get((x, z), -999):
            highest[x, z] = y
    for x, z in sorted(land.top, key=lambda c: (abs(c[0] - x0 - w // 2) + abs(c[1] - z0 - l // 2), c)):
        y = land.top[x, z] + 1
        if highest.get((x, z)) == y - 1 and land.stands(x, y, z)[0] is None:
            return x, y, z
    raise ValueError("no open ground to start on: give spawn=(x, y, z)")


def save(b: Build, name: str, spawn: Optional[Tuple[int, int, int]] = None, yaw: float = 180, around: str = "sea", level: Optional[int] = None,
         biome: str = "plains", biomes=(), nether: Optional[Build] = None, nether_biome: str = "nether_wastes", mode: str = "creative",
         seed: int = 0, version: Optional[str] = None, folder: Optional[str] = None) -> str:
    """Write the build as a Minecraft world and return its folder. Blocks keep their coordinates, so plan the land around y=64.
    spawn: the block of the feet at the start (default: open ground near the middle), looking at `yaw`. around: "sea" up to `level` (62), "grass" at the height of
    the border, or "void". biomes: [(area, name), ...] over `biome`. nether: a second Build, in a sea of lava at 31. mode: "creative" or
    "adventure" (peaceful, always fine weather, nothing spoils the place) or "survival". Needs Minecraft 26.4. It goes into the
    `saves` of the user's game when settings know one that can open it, else into worlds/ of the shared folder; a world that was opened is never replaced."""
    if around not in AROUND:
        raise ValueError(f"unknown around {around!r} (use {', '.join(AROUND)})")
    if mode not in MODES:
        raise ValueError(f"unknown mode {mode!r} (use {', '.join(MODES)})")
    if not re.fullmatch(r'[^\x00-\x1f<>:"/\\|?*]{1,60}', name) or name != name.strip(" .") or name.upper() in ("CON", "PRN", "AUX", "NUL"):
        raise ValueError(f"{name!r} cannot be the name of a world: letters, numbers and spaces")
    if version and newer(FORMAT, version):
        raise ValueError(f"worlds are written for Minecraft {FORMAT} or newer, not {version}: hand over the schematic instead")
    if level is not None and not 20 <= level <= 250:
        raise ValueError("level goes from 20 to 250")
    began = time.time()
    lands = {"overworld": _Land(b, "overworld", around, level, biome, biomes)}
    if nether is not None:
        lands["nether"] = _Land(nether, "nether", "sea", None, nether_biome, ())
    over = lands["overworld"]
    feet = tuple(spawn) if spawn else _middle(over)
    wrong = over.stands(*feet)[0]
    if wrong:
        raise ValueError(f"spawn {feet} is {wrong}")
    signs = 0
    for land in lands.values():
        for p, words in land.b.texts.items():
            if words.go and _keeps(land.blocks.get(p, AIR)):
                x, y, z, _, dim = words.go
                if (dim or land.dim) not in lands:
                    raise ValueError(f"the sign at {p} leads to the nether, but there is none: give nether=")
                wrong = lands[dim or land.dim].stands(x, y, z)[0]
                if wrong:
                    raise ValueError(f"the sign at {p} leads to {(x, y, z)}, {wrong}")
                signs += 1
    mine = settings.get("version")
    old = bool(mine and newer(FORMAT, mine))         # their game could not open it
    if folder is None:
        from .workflow import shared_folder
        folder = (None if old else _saves()) or os.path.join(shared_folder(), "worlds")
    folder = os.path.abspath(folder)
    os.makedirs(folder, exist_ok=True)
    out = _free(folder, name)
    draft = out + ".part"
    shutil.rmtree(draft, True)
    try:
        chunks = sum(_regions(draft, land, lands) for land in lands.values())
        _settings(draft, os.path.basename(out), over, lands.get("nether"), feet, yaw, MODES[mode], seed)
        with open(os.path.join(draft, MARK), "w", encoding="utf-8") as f:
            json.dump({"made_by": "Gablecraft"}, f)
        if os.path.lexists(out):                     # ours, and never opened: see _free
            shutil.rmtree(out)
        os.replace(draft, out)
    finally:
        shutil.rmtree(draft, True)
    print(f"world: {out}\n  Minecraft {FORMAT} or newer, {mode}; {chunks} chunks, {signs} travel signs, start at {feet} ({time.time() - began:.0f} s)")
    leaks = over.runs_in()
    if leaks:
        print(f"  consider: the sea around would run in at {len(leaks)} open blocks of the border, the first at {leaks[0]}")
    if old:
        print(f"  consider: the game remembered here is {mine}, this world needs {FORMAT}: ask which game it is for, then copy the folder into its saves")
    return out
