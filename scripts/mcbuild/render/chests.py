"""Chests. The game has no block model for them: it draws them on its own, with the textures of
entity/chest, where the sides lie upside down next to each other. Here each side becomes a plain
16 x 16 texture named "chest/<kind>/<half>/<side>", placed as the block shows it.

A chest is worked out facing south, then turned; "half" is the `type` of the block state.
"""
from typing import Dict, List, Optional

PREFIX = "chest/"
TURN = ("south", "west", "north", "east")            # clockwise, seen from above
SPAN = {"single": (1, 15), "left": (0, 15), "right": (1, 16)}      # x of the box, facing south
LATCH = {"single": (7, 9), "left": (0, 1), "right": (15, 16)}
JOINED = {"left": "west", "right": "east"}           # the side against the other half
WAXED = "waxed_"


def kind_of(short: str) -> Optional[str]:
    """The name of the chest's texture; None for any other block."""
    if short.startswith(WAXED):
        short = short[len(WAXED):]
    if short in ("chest", "trapped_chest", "ender_chest"):
        return short[:-6] or "normal"
    if short.endswith("copper_chest"):
        age = short[:-len("copper_chest")].strip("_")
        return "copper" + ("_" + age if age else "")
    return None


def boxes(short: str, props: Dict[str, str], chain, plain) -> Optional[List]:
    """The chest and its latch. plain: the materials when no pack has chest textures."""
    from .models import Box, _faces_all, _first, _quarters
    kind = kind_of(short)
    if kind is None:
        return None
    half = props.get("type", "single") if kind != "ender" else "single"
    half = half if half in SPAN else "single"
    turns = TURN.index(props["facing"]) if props.get("facing") in TURN else 2
    world = {side: TURN[(i + turns) % 4] for i, side in enumerate(TURN)}
    (x0, x1), (l0, l1) = SPAN[half], LATCH[half]
    base = f"{PREFIX}{kind}/{half}/"
    if chain.get(base + "south") is not None:
        body = {world[side]: base + side for side in TURN if side != JOINED.get(half)}
        body.update(up=f"{base}up{turns}", down=f"{base}down{turns}")
        latch = {f: base + "latch" for f in (*TURN, "up", "down")}
        return [Box(*_quarters((x0, 0, 1), (x1, 14, 15), turns), body),
                Box(*_quarters((l0, 7, 15), (l1, 11, 16), turns), latch)]
    wood, seam, lock = (_first(chain, names) for names in plain)
    if not wood or not seam or not lock:
        return None
    out = []
    for frm, to, tex in (((x0, 0, 1), (x1, 14, 15), wood), ((x0 and .9, 9, .9), (min(x1 + .1, 16), 10, 15.1), seam),
                         ((l0, 7, 15), (l1, 11, 16), lock)):
        faces = _faces_all(tex)
        if half in JOINED:
            faces.pop(world[JOINED[half]])
        out.append(Box(*_quarters(frm, to, turns), faces))
    return out


def texture(name: str, sources):
    """The picture of one side, cut out of the first pack that has the texture; else None."""
    from .textures import Texture, _decode
    _, kind, half, side = name.split("/")
    path = "entity/chest/"
    for src in sources:
        if src.read(path + "normal_double") and not src.read(path + "normal_left"):
            continue                                 # made for 1.14 or older: laid out in another way
        data = src.read(path + kind + ("" if half == "single" else "_" + half))
        sheet = _decode(data) if data else None
        if sheet is None or sheet.size % 64:
            continue
        k = sheet.size // 64                         # pixels of the pack for one of the game's
        n, turns = 16 * k, 0
        if side[-1].isdigit():
            side, turns = side[:-1], int(side[-1])
        px = bytearray()
        for y in range(n):
            for x in range(n):
                a, b = x, y
                for _ in range(turns):               # back to a chest that faces south
                    a, b = (b, n - 1 - a) if side == "up" else (n - 1 - b, a)
                u, v = _place(half, side, a, b, k)
                i = (v * sheet.size + u) * 4
                px += sheet.rgba[i:i + 4]
        return Texture(n, px)
    return None


def _place(half: str, side: str, x: int, y: int, k: int):
    """Where the texture holds pixel (x, y) of a side. Outside the side: its nearest pixel."""
    x0, x1 = SPAN[half]
    wide = x1 - x0

    def within(v, lo, hi):
        return min(max(v, lo * k), hi * k - 1)
    if side == "latch":
        l0, l1 = LATCH[half]
        x, y = within(x, l0, l1), within(y, 5, 9)
        return (2 + 2 * (l1 - l0)) * k - 1 - (x - l0 * k), 5 * k - 1 - (y - 5 * k)
    if side in ("up", "down"):
        x, y = within(x, x0, x1), within(y, 1, 15)
        if side == "up":
            return (14 + wide) * k + x - x0 * k, 14 * k - 1 - (y - k)
        return 14 * k + x - x0 * k, 19 * k + y - k
    if side in ("east", "west"):
        x0, x1 = 1, 15
    elif side == "north":
        x0, x1 = 16 - x1, 16 - x0                    # seen from behind
    x, y = within(x, x0, x1), within(y, 2, 16)
    end = {"west": 14, "north": 14 + wide, "east": 28 + wide, "south": 28 + 2 * wide}[side] * k
    if y < 7 * k:                                    # the lid
        return end - 1 - (x - x0 * k), 19 * k - 1 - (y - 2 * k)
    return end - 1 - (x - x0 * k), 43 * k - 1 - (y - 6 * k)
