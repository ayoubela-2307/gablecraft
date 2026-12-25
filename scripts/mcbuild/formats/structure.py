"""Vanilla structure .nbt (structure block, /place template)."""
import warnings

from ..build import Build
from ..nbt import Int, List, TAG_COMPOUND, TAG_INT, read_nbt, write_nbt
from ..versions import data_version
from ._common import block_data, entry_state, grid, palette_entry, prepare, read_words

STRUCTURE_BLOCK_LIMIT = 48
MODERN_KEYS = 5023                                # 26.3: palette entries use id / properties


def save_structure(build: Build, path: str, version=None, include_air: bool = True,
                   finalize: bool = True) -> None:
    """include_air=False turns air into structure void (keeps what is in the world)."""
    build = prepare(build, finalize)
    (w, h, l), palette, at = grid(build)
    blocks, extra = List(TAG_COMPOUND), block_data(build, version)
    for y in range(h):
        for z in range(l):
            for x in range(w):
                i = at(x, y, z)
                if i == 0 and not include_air:
                    continue
                entry = {"pos": List(TAG_INT, [Int(x), Int(y), Int(z)]), "state": Int(i)}
                if (x, y, z) in extra:
                    kind, data = extra[(x, y, z)]
                    entry["nbt"] = {"id": kind, **data}
                blocks.append(entry)
    if max(w, h, l) > STRUCTURE_BLOCK_LIMIT:
        warnings.warn(f"{path}: larger than {STRUCTURE_BLOCK_LIMIT} blocks; the structure "
                      "block will refuse it, use /place template instead")
    dv = data_version(version)
    root = {
        "DataVersion": Int(dv),
        "size": List(TAG_INT, [Int(w), Int(h), Int(l)]),
        "palette": List(TAG_COMPOUND, [palette_entry(s, dv >= MODERN_KEYS) for s in palette]),
        "blocks": blocks,
        "entities": List(TAG_COMPOUND),
    }
    write_nbt(path, root)


def load_structure(path: str) -> Build:
    _, root = read_nbt(path)
    palette = root.get("palette")
    if palette is None and "palettes" in root:       # multi-palette structures
        palette = root["palettes"][0]
    states = [entry_state(e) for e in palette]
    b = Build("structure")
    for blk in root["blocks"]:
        x, y, z = (int(c) for c in blk["pos"])
        s = states[int(blk["state"])]
        if s != "minecraft:air":
            b.blocks[(x, y, z)] = s
        if "nbt" in blk:
            read_words(b, (x, y, z), blk["nbt"])
    return b
