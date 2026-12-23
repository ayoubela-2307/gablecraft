"""Helpers shared by the format modules."""
from typing import Callable, Dict, List, Tuple

from ..blockstate import AIR, format_state, parse_state
from ..build import Build
from ..connect import finalize as run_finalize
from ..nbt import Int


def prepare(build: Build, finalize: bool) -> Build:
    """Copy of `build` ready to write (connection states fixed when asked)."""
    return run_finalize(build) if finalize else build


def block_data(build: Build) -> Dict[Tuple[int, int, int], Tuple[str, dict]]:
    """What the game keeps beside the state of a block, in local coordinates: {(x, y, z): (id, data)}. A lit comparator must
    say how much it gives, or it gives nothing once pasted."""
    (x0, y0, z0), _ = build.bounds()
    out = {}
    for (x, y, z), s in build.blocks.items():
        if s.startswith("minecraft:comparator[") and "powered=true" in s:
            dx, dz = {"north": (0, 1), "south": (0, -1), "west": (1, 0), "east": (-1, 0)}[parse_state(s)[1].get("facing", "north")]
            wire = parse_state(build.blocks.get((x + dx, y, z + dz), AIR))
            power = int(wire[1].get("power", 0)) if wire[0] == "minecraft:redstone_wire" else 0
            out[(x - x0, y - y0, z - z0)] = ("minecraft:comparator", {"OutputSignal": Int(power or 15)})
    return out


def grid(build: Build) -> Tuple[Tuple[int, int, int], List[str], Callable[[int, int, int], int]]:
    """(size, palette with air at 0, index_at(x, y, z) in local coordinates)."""
    lo, size = build.bounds()
    palette = build.palette()
    index = {s: i for i, s in enumerate(palette)}
    blocks = build.blocks

    def at(x: int, y: int, z: int) -> int:
        return index[blocks.get((x + lo[0], y + lo[1], z + lo[2]), AIR)]
    return size, palette, at


def palette_entry(state: str, modern: bool = False) -> dict:
    """modern: the lower-case keys of structure files since 26.3 (Litematica keeps the old ones)."""
    name, props = parse_state(state)
    entry = {"id" if modern else "Name": name}
    if props:
        entry["properties" if modern else "Properties"] = dict(props)
    return entry


def entry_state(entry: dict) -> str:
    props = entry.get("properties", entry.get("Properties", {}))
    name = entry["id"] if "id" in entry else entry["Name"]
    return format_state(str(name), {str(k): str(v) for k, v in props.items()})
