"""Helpers shared by the format modules."""
import json
from typing import Callable, Dict, List, Tuple

from ..blockstate import AIR, format_state, parse_state
from ..build import Build, Words
from ..connect import finalize as run_finalize
from ..nbt import Byte, Int
from ..nbt import List as Tags
from ..versions import data_version

PLAIN_LINES = data_version("1.21.5")                     # before, a line on a sign is a piece of JSON; since, the text itself


def prepare(build: Build, finalize: bool) -> Build:
    """Copy of `build` ready to write (connection states fixed when asked)."""
    return run_finalize(build) if finalize else build


def _side(words: Words, plain: bool) -> dict:
    lines = [t if plain else json.dumps({"text": t}, ensure_ascii=False, separators=(",", ":")) for t in words.lines]
    return {"messages": Tags(8, lines), "color": words.colour, "has_glowing_text": Byte(words.glow)}


def block_data(build: Build, version=None) -> Dict[Tuple[int, int, int], Tuple[str, dict]]:
    """What the game keeps beside the state of a block, in local coordinates: {(x, y, z): (id, data)}. A lit comparator must
    say how much it gives, or it gives nothing once pasted; a sign has its words."""
    (x0, y0, z0), _ = build.bounds()
    out = {(x - x0, y - y0, z - z0): (kind, tags) for (x, y, z), (kind, _, tags) in getattr(build, "data", {}).items() if build.blocks.get((x, y, z), AIR) != AIR}
    for (x, y, z), s in build.blocks.items():
        if s.startswith("minecraft:comparator[") and "powered=true" in s:
            dx, dz = {"north": (0, 1), "south": (0, -1), "west": (1, 0), "east": (-1, 0)}[parse_state(s)[1].get("facing", "north")]
            wire = parse_state(build.blocks.get((x + dx, y, z + dz), AIR))
            power = int(wire[1].get("power", 0)) if wire[0] == "minecraft:redstone_wire" else 0
            out[(x - x0, y - y0, z - z0)] = ("minecraft:comparator", {"OutputSignal": Int(power or 15)})
    plain = data_version(version) >= PLAIN_LINES
    for (x, y, z), words in build.texts.items():
        name = parse_state(build.blocks.get((x, y, z), AIR))[0]
        if name.endswith("_sign"):
            kind = "minecraft:hanging_sign" if name.endswith("hanging_sign") else "minecraft:sign"
            out[(x - x0, y - y0, z - z0)] = (kind, {"front_text": _side(words, plain), "back_text": _side(Words(("",) * 4), plain),
                                                    "is_waxed": Byte(0)})
    return out


def _said(line) -> str:
    """The plain text of one line, whatever the age of the file; its bold, its links and its commands are left out."""
    if isinstance(line, str) and line[:1] in "{[\"":
        try:
            line = json.loads(line)
        except ValueError:
            return str(line)
    if isinstance(line, list):
        return "".join(map(_said, line))
    if isinstance(line, dict):
        return str(line.get("text", "")) + "".join(map(_said, line.get("extra", ())))
    return str(line)


def read_words(build: Build, pos, data: dict) -> None:
    """Keep what a sign of a file says, if it says something."""
    front = data.get("front_text")
    if not isinstance(front, dict):
        return
    lines = tuple(_said(t) for t in list(front.get("messages", ()))[:4])
    if any(lines):
        build.texts[pos] = Words((lines + ("",) * 4)[:4], str(front.get("color", "black")), bool(front.get("has_glowing_text", 0)))


def rewritten(data: dict) -> bool:
    """Whether what a file keeps beside a block comes back when the build is saved: a comparator, a sign with one side."""
    data = {**data, **data.get("Data", {})}
    kind = str(data.get("id", data.get("Id", "")))
    back = data.get("back_text")
    return kind == "minecraft:comparator" or kind in ("minecraft:sign", "minecraft:hanging_sign") \
        and not (isinstance(back, dict) and any(map(_said, back.get("messages", ()))))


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
