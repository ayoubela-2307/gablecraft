"""Pistons, observers, droppers, repeaters, comparators and redstone dust, turned the way they face."""
from typing import Dict, List, Optional

WAYS = {"up": (0, 1, 0), "down": (0, -1, 0), "north": (0, 0, -1), "south": (0, 0, 1), "west": (-1, 0, 0), "east": (1, 0, 0)}
BACK = {"up": "down", "down": "up", "north": "south", "south": "north", "west": "east", "east": "west"}
_CUBE = ((0, 0, 0), (16, 16, 16))


def _name(chain, *names) -> Optional[str]:
    return next((n for n in names if chain.get("block/" + n) is not None), None)


def _face(frm, to, face: str, top: str, tex: str, area=(0, 0, 16, 16), tint=None):
    """One side of a box, with the top of its texture towards `top` (another side)."""
    from .models import Box
    n, up = WAYS[face], WAYS[top]
    down = tuple(-c for c in up)
    right = (n[1] * down[2] - n[2] * down[1], n[2] * down[0] - n[0] * down[2], n[0] * down[1] - n[1] * down[0])   # seen from outside
    size = [to[i] - frm[i] for i in range(3)]
    corner = []
    for i in range(3):
        towards = n[i] or up[i] or -right[i]
        corner.append(to[i] if towards > 0 else frm[i])
    a, b = (tuple(v[i] * size[i] for i in range(3)) for v in (right, down))
    return Box(frm, to, {face: "block/" + tex}, {face: tint} if tint else None, geo=(tuple(corner), a, b, area))


def _turned(frm, to, facing: str, front: str, back: str, side: Dict[str, str], area=(0, 0, 16, 16)) -> List:
    """A box whose sides have the top of their texture at the front. side: {face: texture}."""
    up = "north" if facing in ("up", "down") else "up"
    out = [_face(frm, to, facing, up, front), _face(frm, to, BACK[facing], up, back)]
    return out + [_face(frm, to, f, facing, side[f], area) for f in WAYS if f not in (facing, BACK[facing])]


def _slab(facing: str, y0: float, y1: float, lo: float = 0, hi: float = 16):
    """The part between y0 and y1 of a block that stands on its back and looks towards `facing`."""
    frm, to = [lo] * 3, [hi] * 3
    axis = next(i for i, c in enumerate(WAYS[facing]) if c)
    frm[axis], to[axis] = (y0, y1) if WAYS[facing][axis] > 0 else (16 - y1, 16 - y0)
    return tuple(frm), tuple(to)


def _piston(short, props, chain):
    facing = props.get("facing", "north")
    plate = "piston_top_sticky" if short == "sticky_piston" or props.get("type") == "sticky" else "piston_top"
    side = dict.fromkeys(WAYS, "piston_side")
    if short == "piston_head":
        shaft = _slab(facing, -4, 12, 6, 10)
        return _turned(*_slab(facing, 12, 16), facing, plate, "piston_top", side, (0, 0, 16, 4)) \
            + [_face(*shaft, f, facing, "piston_side", (0, 0, 4, 4)) for f in WAYS if f not in (facing, BACK[facing])]
    if props.get("extended") == "true":
        return _turned(*_slab(facing, 0, 12), facing, "piston_inner", "piston_bottom", side, (0, 4, 16, 16))
    return _turned(*_CUBE, facing, plate, "piston_bottom", side)


def _observer(props, chain):
    facing = props.get("facing", "south")
    across = ("north", "south") if facing in ("up", "down") else ("up", "down")
    side = {f: "observer_top" if f in across else "observer_side" for f in WAYS}
    return _turned(*_CUBE, facing, "observer_front", "observer_back_on" if props.get("powered") == "true" else "observer_back", side)


def _mouth(short, props):
    from .models import Box
    facing = props.get("facing", "north")
    if facing in ("up", "down"):
        faces = {**dict.fromkeys(WAYS, "furnace_top"), facing: short + "_front_vertical"}
    else:
        faces = {**dict.fromkeys(WAYS, "furnace_side"), "up": "furnace_top", "down": "furnace_top", facing: short + "_front"}
    return [Box(*_CUBE, {f: "block/" + t for f, t in faces.items()})]


def _plate(short, props, chain):
    """A repeater or a comparator. `facing` is the side of the input: the arrow points the other way."""
    from .models import _box
    out = BACK[props.get("facing", "north")]
    on = props.get("powered") == "true"
    stone = _name(chain, "smooth_stone", "stone")
    frm, to = (0, 0, 0), (16, 2, 16)
    boxes = [_face(frm, to, "up", out, short + ("_on" if on else ""))]
    boxes += [_face(frm, to, f, "up", stone, (0, 14, 16, 16)) for f in ("north", "south", "west", "east")] + [_face(frm, to, "down", "north", stone)]

    def torch(across, along, height, lit):
        """across, along: its corner on the plate, `along` counted from the output."""
        x0, z0 = {"north": (across, along), "south": (14 - across, 14 - along), "west": (along, 14 - across), "east": (14 - along, across)}[out]
        tex = "redstone_torch" if lit else _name(chain, "redstone_torch_off", "redstone_torch")
        one = _box((x0, 2, z0), (x0 + 2, 2 + height, z0 + 2), tex, chain)
        area = {"up": (7, 6, 9, 8), "down": (7, 14, 9, 16)}
        return [_face(one.frm, one.to, f, "north" if f in area else "up", tex, area.get(f, (7, 6, 9, 6 + height))) for f in WAYS]
    if short == "repeater":
        parts = torch(7, 2, 5, on)
        if props.get("locked") == "true":
            return boxes + parts
        return boxes + parts + torch(7, 6 + 2 * (int(props.get("delay", "1")) - 1), 5, on)
    return boxes + torch(4, 11, 5, on) + torch(10, 11, 5, on) + torch(7, 2, 3, props.get("mode") == "subtract")


def glow(props) -> tuple:
    """The red of a dust, brighter with its power."""
    power = int(props.get("power", "0")) / 15
    return int(255 * (power * .6 + (.4 if power else .3))), int(255 * max(0, power * power * .7 - .5)), 0


def _dust(props, chain):
    tint = glow(props)
    ends = [s for s in ("north", "south", "west", "east") if props.get(s, "none") != "none"]
    line = _name(chain, "redstone_dust_line0", "redstone_dust_line")
    if line is None:
        return None
    boxes = []
    if sorted(ends) not in (["north", "south"], ["east", "west"]):
        boxes.append(_face((0, 0, 0), (16, .25, 16), "up", "north", "redstone_dust_dot", tint=tint))
    for s in ends:
        frm, to = {"north": ((0, 0, 0), (16, .25, 8)), "south": ((0, 0, 8), (16, .25, 16)),
                   "west": ((0, 0, 0), (8, .25, 16)), "east": ((8, 0, 0), (16, .25, 16))}[s]
        boxes.append(_face(frm, to, "up", s, line, (0, 0, 16, 8), tint))
        if props[s] == "up":
            frm, to = {"north": ((0, 0, 0), (16, 16, .25)), "south": ((0, 0, 15.75), (16, 16, 16)),
                       "west": ((0, 0, 0), (.25, 16, 16)), "east": ((15.75, 0, 0), (16, 16, 16))}[s]
            boxes.append(_face(frm, to, BACK[s], "up", line, tint=tint))
    return boxes


def boxes(short: str, props: Dict[str, str], chain) -> Optional[List]:
    """The parts of a block of a circuit; None when it is something else or the pack lacks its textures."""
    from .models import Box
    if short in ("piston", "sticky_piston", "piston_head"):
        return _piston(short, props, chain) if _name(chain, "piston_side") else None
    if short == "observer":
        return _observer(props, chain) if _name(chain, "observer_front") else None
    if short in ("dropper", "dispenser"):
        return _mouth(short, props) if _name(chain, short + "_front") else None
    if short in ("repeater", "comparator"):
        return _plate(short, props, chain) if _name(chain, short) else None
    if short.endswith("copper_bulb") or short == "redstone_lamp":
        lit = {"redstone_lamp": "_on"}.get(short, "_lit") if props.get("lit") == "true" else ""
        name = short.replace("waxed_", "")
        tex = _name(chain, name + lit + ("_powered" if props.get("powered") == "true" else ""), name + lit)
        return [Box(*_CUBE, dict.fromkeys(WAYS, "block/" + tex))] if tex else None
    if short == "redstone_wire":
        return _dust(props, chain)
    return None
