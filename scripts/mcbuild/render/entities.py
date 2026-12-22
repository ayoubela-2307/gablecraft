"""Block entities: shulker boxes, banners, heads, pots, bells... The game has no block model for them: it
draws them on its own, out of cubes whose six sides lie side by side on one sheet (textures/entity/).

Here such a cube is (u, v, x, y, z, w, h, d[, grow]): its place on the sheet, its corner and its size in
sixteenths of a block; a part is (poses, cubes), each pose a move (and a turn, in radians) inside the one
before. Most of these figures stand upside down, as in the game: `place` puts them right side up.
Each side becomes tiles of 16 x 16 pixels named "entity:<sheet>@<its size>:<u,v,w,h>><x,y>[+...]", cut out
of the pack by texture(). Chests have their own module.
"""
import math
from typing import Dict, List, Optional

PREFIX = "entity:"
PORTAL = PREFIX + "end"
YAW = {"south": 0, "west": 90, "north": 180, "east": 270}
SIDES = {"up": (0, 1, 0), "down": (0, -1, 0), "north": (0, 0, -1), "south": (0, 0, 1), "east": (1, 0, 0), "west": (-1, 0, 0)}
DYES = {"white": (249, 255, 254), "orange": (249, 128, 29), "magenta": (199, 78, 189), "light_blue": (58, 179, 218),
        "yellow": (254, 216, 61), "lime": (128, 199, 31), "pink": (243, 139, 170), "gray": (71, 79, 82),
        "light_gray": (157, 157, 151), "cyan": (22, 156, 156), "purple": (137, 50, 184), "blue": (60, 68, 170),
        "brown": (131, 84, 50), "green": (94, 124, 22), "red": (176, 46, 38), "black": (29, 29, 33)}
OLD_NAMES = {"banner/banner_base": "banner_base", "enchantment/enchanting_table_book": "enchanting_table_book",
             "end_portal/end_portal": "end_portal", "player/wide/steve": "steve",
             **{f"copper_golem/copper_golem_{age}": f"copper_golem/{age}_copper_golem" for age in ("exposed", "weathered", "oxidized")}}


# --- turning and moving -------------------------------------------------------------------------
def _mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(3)) + (a[i][3] if j == 3 else 0) for j in range(4)] for i in range(3)]


def _chain(*steps):
    out = steps[0]
    for step in steps[1:]:
        out = _mul(out, step)
    return out


def _move(x, y, z):
    return [[1, 0, 0, x], [0, 1, 0, y], [0, 0, 1, z]]


def _scale(x, y, z):
    return [[x, 0, 0, 0], [0, y, 0, 0], [0, 0, z, 0]]


def _turn(axis: str, angle: float):
    c, s = math.cos(angle), math.sin(angle)
    return {"x": [[1, 0, 0, 0], [0, c, -s, 0], [0, s, c, 0]], "y": [[c, 0, s, 0], [0, 1, 0, 0], [-s, 0, c, 0]],
            "z": [[c, -s, 0, 0], [s, c, 0, 0], [0, 0, 1, 0]]}[axis]


def _yaw(degrees: float):
    return _turn("y", -math.radians(degrees))


def _pose(x, y, z, rx=0, ry=0, rz=0, size=1):
    return _chain(_move(x, y, z), _turn("z", rz), _turn("y", ry), _turn("x", rx), _scale(size, size, size))


def _apply(m, p, w=1):
    return [m[i][0] * p[0] + m[i][1] * p[1] + m[i][2] * p[2] + m[i][3] * w for i in range(3)]


def _cross(a, b):
    return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


# --- from cubes to tiles ------------------------------------------------------------------------
def _sides(cube, mirror=False):
    """{side: (its corners where the sheet has its top left, top right and bottom left; u, v, w, h)}"""
    u, v, x0, y0, z0, w, h, d = cube[:8]
    grow = cube[8] if len(cube) > 8 else 0
    x1, y1, z1 = x0 + w + grow, y0 + h + grow, z0 + d + grow
    x0, y0, z0 = x0 - grow, y0 - grow, z0 - grow
    if mirror:
        x0, x1 = x1, x0
    w, h, d = round(w), round(h), round(d)
    return {
        "down": (((x0, y0, z1), (x1, y0, z1), (x0, y0, z0)), u + d, v, w, d),
        "up": (((x0, y1, z1), (x1, y1, z1), (x0, y1, z0)), u + d + w, v, w, d),
        "west": (((x0, y0, z1), (x0, y0, z0), (x0, y1, z1)), u, v + d, d, h),
        "north": (((x0, y0, z0), (x1, y0, z0), (x0, y1, z0)), u + d, v + d, w, h),
        "east": (((x1, y0, z0), (x1, y0, z1), (x1, y1, z0)), u + d + w, v + d, d, h),
        "south": (((x1, y0, z1), (x0, y0, z1), (x1, y1, z1)), u + 2 * d + w, v + d, w, h),
    }


def _plates(chain, m, normal, spots, w, h, tile, tint=None) -> List:
    """One side of a cube as flat boxes of 16 x 16 pixels at most. spots: its three corners; tile(x, y, w, h):
    the name of the texture of that piece."""
    from .models import Box
    p, a, b = (_apply(m, s) for s in spots)
    a, b = [i - j for i, j in zip(a, p)], [i - j for i, j in zip(b, p)]
    out = _apply(m, normal, 0)
    face = max(SIDES, key=lambda f: round(sum(i * j for i, j in zip(SIDES[f], out)), 4))
    flipped = sum(i * j for i, j in zip(_cross(b, a), out)) < 0
    boxes = []
    for y in range(0, h, 16):
        for x in range(0, w, 16):
            pw, ph = min(16, w - x), min(16, h - y)
            name = tile(x, y, pw, ph)
            tex = chain.get(name)
            if tex is None or not any(tex.rgba[3::4]):
                continue                             # nothing is painted there
            at = [p[i] + a[i] * x / w + b[i] * y / h for i in range(3)]
            along, down = [i * pw / w for i in a], [i * ph / h for i in b]
            u0, u1 = 0, pw
            if flipped:
                at, along, u0, u1 = [i + j for i, j in zip(at, along)], [-i for i in along], pw, 0
            ends = [[at[i] + s * along[i] + t * down[i] for i in range(3)] for s in (0, 1) for t in (0, 1)]
            boxes.append(Box([min(e[i] for e in ends) for i in range(3)], [max(e[i] for e in ends) for i in range(3)],
                             {face: name}, {face: tint} if tint else None, geo=(at, along, down, (u0, 0, u1, ph))))
    return boxes


def _figure(chain, sheet: str, size, place, parts, tint=None, mirror=False, without=(), only=SIDES) -> Optional[List]:
    """A whole figure cut out of one sheet; None when no pack has it."""
    if _sheet(chain, sheet, size) is None:
        return None
    out = []
    for poses, cubes in parts:
        m = _chain(place, *(p if isinstance(p[0], list) else _pose(*p) for p in poses))
        for cube in cubes:
            for side, (spots, u, v, w, h) in _sides(cube, mirror).items():
                if w and h and side not in without and side in only:
                    out += _plates(chain, m, SIDES[side], spots, w, h, lambda x, y, pw, ph: _tile(
                        sheet, size, (u + x, v + y, pw, ph, 0, 0)), tint)
    return out


def _tile(sheet, size, *pieces) -> str:
    return f"{PREFIX}{sheet}@{size[0]}x{size[1]}:" + "+".join("{},{},{},{}>{},{}".format(*p) for p in pieces)


def _sheet(chain, name: str, size):
    """(pixels per texel, width, pixels) of the first pack that has this sheet, laid out as the game's."""
    from .png import read_png
    if name not in chain.sheets:
        chain.sheets[name] = None
        for src in chain.sources:
            data = src.read("entity/" + name) or src.read("entity/" + OLD_NAMES.get(name, name))
            try:
                w, h, px = read_png(data) if data else (0, 0, b"")
            except Exception:                        # a picture we cannot read: the next pack
                continue
            if w and w % size[0] == 0 and w * size[1] == h * size[0]:
                chain.sheets[name] = w // size[0], w, px
                break
    return chain.sheets[name]


def texture(name: str, chain):
    """The tile of that name. Beyond its edge it repeats its last pixels: nothing else shows from afar."""
    from .textures import Texture
    if name == PORTAL:
        return _sky(chain)
    sheet, _, rest = name[len(PREFIX):].partition("@")
    size, _, pieces = rest.partition(":")
    found = _sheet(chain, sheet, [int(n) for n in size.split("x")])
    if found is None:
        return None
    k, width, px = found
    pieces = [[int(n) * k for n in p.replace(">", ",").split(",")] for p in pieces.split("+")]
    w, h, n = max(p[4] + p[2] for p in pieces), max(p[5] + p[3] for p in pieces), 16 * k
    out = bytearray(n * n * 4)
    for y in range(n):
        for x in range(n):
            a, b = min(x, w - 1), min(y, h - 1)
            for u, v, pw, ph, dx, dy in pieces:      # the first piece lies on top of the next ones
                if dx <= a < dx + pw and dy <= b < dy + ph:
                    i = ((v + b - dy) * width + u + a - dx) * 4
                    if px[i + 3] > 25:               # drawn in full or not at all, as in the game
                        out[(y * n + x) * 4:(y * n + x) * 4 + 4] = px[i:i + 3] + b"\xff"
                        break
    return Texture(n, out)


def _sky(chain):
    """The End seen through a portal: stars of several colours, one layer behind the other."""
    from .textures import Texture
    found = _sheet(chain, "end_portal/end_portal", (256, 256))
    if found is None:
        return None
    k, width, px = found
    n, out = 32, bytearray()
    layers = [((29 * i) % 220, (67 * i) % 220, c) for i, c in enumerate(
        ((90, 200, 170), (60, 120, 160), (110, 190, 120), (120, 90, 170), (70, 160, 190), (40, 110, 110)), 1)]
    for y in range(n):
        for x in range(n):
            rgb = [5, 14, 20]
            for du, dv, colour in layers:
                i = ((y + dv) * k * width + (x + du) * k) * 4
                light = max(px[i:i + 3]) / 255
                rgb = [min(255, int(c + light * t)) for c, t in zip(rgb, colour)]
            out += bytes(rgb) + b"\xff"
    return Texture(n, out)


# --- the figures --------------------------------------------------------------------------------
HEAD = (0, 0, -4, -8, -4, 8, 8, 8)
HAT = (32, 0, -4, -8, -4, 8, 8, 8, .25)
HEADS = {
    "skeleton": ("skeleton/skeleton", (64, 32), [((), [HEAD])]),
    "wither_skeleton": ("skeleton/wither_skeleton", (64, 32), [((), [HEAD])]),
    "creeper": ("creeper/creeper", (64, 32), [((), [HEAD])]),
    "zombie": ("zombie/zombie", (64, 64), [((), [HEAD, HAT])]),
    "player": ("player/wide/steve", (64, 64), [((), [HEAD, HAT])]),
    "piglin": ("piglin/piglin", (64, 64), [
        ((), [(0, 0, -5, -8, -4, 10, 8, 8), (31, 1, -2, -4, -5, 4, 4, 1), (2, 4, 2, -2, -5, 1, 2, 1), (2, 0, -3, -2, -5, 1, 2, 1)]),
        (((4.5, -6, 0, 0, 0, -.7),), [(51, 6, 0, 0, -2, 1, 5, 4)]),
        (((-4.5, -6, 0, 0, 0, .7),), [(39, 6, -1, 0, -2, 1, 5, 4)])]),
}
_SKULL = (0, -7.986666, 0, 0, 0, 0, .75)
DRAGON = [((_SKULL,), [(176, 44, -6, -1, -24, 12, 5, 16), (112, 30, -8, -8, -10, 16, 16, 16),
                       (0, 0, 3, -12, -4, 2, 4, 6), (112, 0, 3, -3, -22, 2, 2, 4)]),
          ((_SKULL, (0, 4, -8, .2)), [(176, 65, -6, 0, -16, 12, 4, 16)])]
DRAGON_LEFT = [((_SKULL,), [(0, 0, -5, -12, -4, 2, 4, 6), (112, 0, -5, -3, -22, 2, 2, 4)])]      # mirrored

_BODY, _LEGS, _EDGE = (0, -5, 0), (0, -5, 0), -.015
GOLEM = {
    "standing": [
        ((_BODY,), [(0, 15, -4, -6, -3, 8, 6, 6)]),
        ((_BODY, (0, -6, 0)), [(0, 0, -4, -5, -5, 8, 5, 10, .015), (56, 0, -1, -2, -6, 2, 3, 2),
                               (37, 8, -1, -9, -1, 2, 4, 2, _EDGE), (37, 0, -2, -13, -2, 4, 4, 4, _EDGE)]),
        ((_BODY, (-4, -6, 0)), [(36, 16, -3, -1, -2, 3, 10, 4)]), ((_BODY, (4, -6, 0)), [(50, 16, 0, -1, -2, 3, 10, 4)]),
        ((_LEGS,), [(0, 27, -4, 0, -2, 4, 5, 4), (16, 27, 0, 0, -2, 4, 5, 4)])],
    "running": [
        (((-1.064, -5, 0), (1.1, .1, .7, .1204, -.0064, -.0779)), [(0, 15, -4.02, -6.116, -3.5, 8, 6, 6)]),
        (((-1.064, -5, 0), (.7, -5.6, -1.8)), [(0, 0, -4, -5.1, -5, 8, 5, 10), (56, 0, -1.02, -2.1, -6, 2, 3, 2),
                                             (37, 8, -1.02, -9.1, -1, 2, 4, 2, _EDGE), (37, 0, -2, -13.1, -2, 4, 4, 4, _EDGE)]),
        (((-1.064, -5, 0), (-4, -6, 0), (.7, -.248, -1.62, 1.0036)), [(36, 16, -3.052, -1.11, -2.036, 3, 10, 4)]),
        (((-1.064, -5, 0), (4, -6, 0), (.732, 0, 0, -.8715, -.0535, -.0449)), [(50, 16, .032, -1.1, -2, 3, 10, 4)]),
        (((-3.064, -5, 0), (1.048, 0, -.9, -.8727)), [(0, 27, -1.856, -.1, -1.09, 4, 5, 4)]),
        (((.936, -5, 0), (1, 0, 0, .7854)), [(16, 27, -2.088, -.1, -2, 4, 5, 4)])],
    "sitting": [
        (((0, -3, 2.325),), [(3, 19, -3, -4, -4.525, 6, 1, 6), (0, 15, -4, -3, -3.525, 8, 6, 6)]),
        (((0, -3, 2.325), (0, -1, -4.325, 0, 0, -3.1416)), [(3, 18, -4, -3, -2.2, 8, 6, 3)]),
        (((0, -3, 2.325), (0, -6, -.2)), [(37, 8, -1, -7, -3.3, 2, 4, 2, _EDGE), (37, 0, -2, -11, -4.3, 4, 4, 4, _EDGE),
                                          (0, 0, -4, -3, -7.325, 8, 5, 10), (56, 0, -1, 0, -8.325, 2, 3, 2)]),
        (((0, -3, 2.325), (-4, -5.6, -1.8, .4363), (0, .0893, .1198, -1.0472)), [(36, 16, -3.075, -.9733, -1.9966, 3, 10, 4)]),
        (((0, -3, 2.325), (4, -5.6, -1.7, .4363), (0, -.0015, -.0808, -1.0472)), [(50, 16, .075, -1.0443, -1.8997, 3, 10, 4)]),
        (((-2.1, -2.1, -2.075), (.05, -1.9, 1.075, -1.5708)), [(0, 27, -2, .975, 0, 4, 5, 4)]),
        (((2, -2, -2.075), (.05, -2, 1.075, -1.5708)), [(16, 27, -2, .975, 0, 4, 5, 4)])],
    "star": [
        ((_BODY,), [(0, 15, -4, -6, -3, 8, 6, 6)]),
        ((_BODY, (0, -6, 0)), [(0, 0, -4, -5, -5, 8, 5, 10), (56, 0, -1, -2, -6, 2, 3, 2),
                               (37, 8, -1, -9, -1, 2, 4, 2, _EDGE), (37, 0, -2, -13, -2, 4, 4, 4, _EDGE)]),
        ((_BODY, (-4, -6, 0), (1, 1, 0, 0, 0, 1.9199)), [(36, 16, -1.5, -5, -2, 3, 10, 4)]),
        ((_BODY, (4, -6, 0), (-1, 1, 0, 0, 0, -1.9199)), [(50, 16, -1.5, -5, -2, 3, 10, 4)]),
        (((-3, -5, 0), (.35, 2, .01, 0, 0, .2618)), [(0, 27, -2, -2.5, -2, 4, 5, 4)]),
        (((1, -5, 0), (1.65, 2, 0, 0, 0, -.2618)), [(16, 27, -2, -2.5, -2, 4, 5, 4)])],
}
POT_SIDE = (1, 0, 0, 0, 0, 14, 16, 0)
_HALF, _FULL = math.pi / 2, math.pi
POT_SIDES = [(((15, 16, 1, 0, 0, _FULL),), [POT_SIDE]), (((1, 16, 1, 0, -_HALF, _FULL),), [POT_SIDE]),
             (((15, 16, 15, 0, _HALF, _FULL),), [POT_SIDE]), (((1, 16, 15, _FULL),), [POT_SIDE])]
POT = [(((0, 37, 16, _FULL),), [(0, 0, 4, 17, 4, 8, 3, 8, -.1), (0, 5, 5, 20, 5, 6, 1, 6, .2)]),
       (((1, 16, 1),), [(-14, 13, 0, 0, 0, 14, 0, 14)]), (((1, 0, 1),), [(-14, 13, 0, 0, 0, 14, 0, 14)])]
BELL = [(((8, 12, 8),), [(0, 0, -3, -6, -3, 6, 7, 6)]), ((), [(0, 13, 4, 4, 4, 8, 2, 8)])]
BED = {"head": [((), [(0, 0, 0, 0, 0, 16, 16, 6)])], "foot": [((), [(0, 22, 0, 0, 0, 16, 16, 6)])]}
BED_LEGS = {
    "head": [(((0, 0, 0, _HALF, 0, _HALF),), [(50, 6, 0, 6, 0, 3, 3, 3)]), (((0, 0, 0, _HALF, 0, _FULL),), [(50, 18, -16, 6, 0, 3, 3, 3)])],
    "foot": [(((0, 0, 0, _HALF),), [(50, 0, 0, 6, -16, 3, 3, 3)]), (((0, 0, 0, _HALF, 0, 3 * _HALF),), [(50, 12, -16, 6, -16, 3, 3, 3)])]}
SIGN, STICK = (0, 0, -12, -14, -1, 24, 12, 2), (0, 14, -1, -2, -1, 2, 14, 2)
BOARD, PLANK = ((), [(0, 12, -7, 0, -1, 14, 10, 2)]), ((), [(0, 0, -8, -6, -2, 16, 2, 4)])
CHAINS = [(((x, -6, 0, 0, turn),), [(u, 6, -1.5, 0, 0, 3, 6, 0)]) for x in (-5, 5) for u, turn in ((0, -_HALF / 2), (6, _HALF / 2))]
V_CHAINS = ((), [(14, 6, -6, -6, 0, 12, 6, 0)])


def _book(opening: float, flips=(.1, .9)):
    out, x = opening, math.sin(opening)
    return [(((0, 0, -1, 0, _FULL + out),), [(0, 0, -6, -5, -.005, 6, 10, .005)]),
            (((0, 0, 1, 0, -out),), [(16, 0, 0, -5, -.005, 6, 10, .005)]),
            (((0, 0, 0, 0, _HALF),), [(12, 0, -1, -5, 0, 2, 10, .005)]),
            (((x, 0, 0, 0, out),), [(0, 10, 0, -4, -.99, 5, 8, 1)]), (((x, 0, 0, 0, -out),), [(12, 10, 0, -4, -.01, 5, 8, 1)]),
            *((((x, 0, 0, 0, out - 2 * out * f),), [(24, 10, 0, -4, 0, 5, 8, .005)]) for f in flips)]


def _facing(props, usual="north") -> str:
    return props["facing"] if props.get("facing") in SIDES else usual


def _angle(props, wall: bool) -> float:
    """Degrees from south, clockwise: of the wall it hangs on, or of its `rotation`."""
    return YAW.get(_facing(props), 180) if wall else int(props.get("rotation", 0)) * 22.5


def _joined(*figures) -> Optional[List]:
    return None if any(f is None for f in figures) else [box for f in figures for box in f]


def boxes(short: str, props: Dict[str, str], chain) -> Optional[List]:
    """The block as the game draws it; None for any other block, or when no pack has its texture."""
    wall = "_wall_" in short
    name = short.replace("_wall_", "_")
    if name.endswith("shulker_box"):
        return _shulker(name[:-len("_shulker_box")], _facing(props, "up"), chain)
    if name.endswith("_banner") and name[:-7] in DYES:
        return _banner(name[:-7], _angle(props, wall), wall, chain)
    kind = name.rpartition("_")[0]
    if name.endswith(("_skull", "_head")) and (kind in HEADS or kind == "dragon"):
        turn = _angle(props, wall)
        if wall:
            step = SIDES[_facing(props)]
            place = _chain(_move(8 - 4 * step[0], 4, 8 - 4 * step[2]), _yaw(turn + 180), _scale(-1, -1, 1))
        else:
            place = _chain(_move(8, 0, 8), _yaw(turn), _scale(-1, -1, 1))
        if kind == "dragon":
            sheet = ("enderdragon/dragon", (256, 256), place)
            return _joined(_figure(chain, *sheet, DRAGON), _figure(chain, *sheet, DRAGON_LEFT, mirror=True))
        sheet, size, parts = HEADS[kind]
        return _figure(chain, sheet, size, place, parts)
    if short == "decorated_pot":
        place = _chain(_move(8, 8, 8), _yaw(YAW.get(_facing(props), 180) - 180), _move(-8, -8, -8))
        return _joined(_figure(chain, "decorated_pot/decorated_pot_base", (32, 32), place, POT),
                       _figure(chain, "decorated_pot/decorated_pot_side", (16, 16), place, POT_SIDES, only=("north",)))
    if short == "conduit":
        return _figure(chain, "conduit/base", (32, 16), _move(8, 8, 8), [((), [(0, 0, -3, -3, -3, 6, 6, 6)])])
    if short.endswith("copper_golem_statue"):
        return _golem(short, props, chain)
    if short in ("end_portal", "end_gateway") and chain.get(PORTAL) is not None:
        from .models import Box
        if short == "end_portal":
            return [Box((0, 6, 0), (16, 12, 16), {"up": PORTAL, "down": PORTAL})]
        return [Box((0, 0, 0), (16, 16, 16), {f: PORTAL for f in SIDES})]
    if name.endswith("_bed"):                        # beds and signs: until 26.1
        turn = _chain(_move(8, 8, 8), _turn("z", math.radians(180 + YAW.get(_facing(props), 180))), _move(-8, -8, -8))
        place, part = _chain(_move(0, 9, 0), _turn("x", _HALF), turn), "head" if props.get("part") == "head" else "foot"
        sheet = ("bed/" + name[:-4], (64, 64), place)
        return _joined(_figure(chain, *sheet, BED[part], without=("up",) if part == "head" else ("down",)),
                       _figure(chain, *sheet, BED_LEGS[part], without=("down",)))
    if name.endswith("_hanging_sign"):
        place = _chain(_move(8, 15, 8), _yaw(_angle(props, wall)), _move(0, -5, 0), _scale(1, -1, -1))
        held = [PLANK, *CHAINS] if wall else [V_CHAINS] if props.get("attached") == "true" else CHAINS
        return _figure(chain, "signs/hanging/" + name[:-13], (64, 32), place, [BOARD, *held])
    if name.endswith("_sign"):
        back = [_move(0, -5, -7)] if wall else []
        place = _chain(_move(8, 8, 8), _yaw(_angle(props, wall)), *back, _scale(2 / 3, -2 / 3, -2 / 3))
        return _figure(chain, "signs/" + name[:-5], (64, 32), place, [((), [SIGN] if wall else [SIGN, STICK])])
    return None


def extras(short: str, props: Dict[str, str], chain) -> List:
    """What the game adds to a block that has a model: the bell itself, the book on a table or a lectern."""
    found = None
    if short == "bell":
        found = _figure(chain, "bell/bell_body", (32, 32), _move(0, 0, 0), BELL)
    elif short == "enchanting_table":                # open, as when a player stands by
        found = _figure(chain, "enchantment/enchanting_table_book", (64, 32),
                        _chain(_move(8, 13.6, 8), _turn("z", math.radians(80))), _book(1.25))
    elif short == "lectern" and props.get("has_book") == "true":
        place = _chain(_move(8, 17, 8), _yaw(YAW.get(_facing(props), 180) + 90), _turn("z", math.radians(67.5)), _move(0, -2, 0))
        found = _figure(chain, "enchantment/enchanting_table_book", (64, 32), place, _book(1.5))
    return found or []


def _shulker(colour: str, facing: str, chain) -> Optional[List]:
    """Lid and base overlap: one full cube, with the lid painted over the base."""
    sheet, size = "shulker/shulker" + ("_" + colour if colour and colour != "shulker_box" else ""), (64, 64)
    if _sheet(chain, sheet, size) is None:
        return None
    quarter = {"up": [], "down": [("x", _FULL)], "south": [("x", _HALF)], "north": [("x", _HALF), ("z", _FULL)],
               "west": [("x", _HALF), ("z", _HALF)], "east": [("x", _HALF), ("z", -_HALF)]}[facing]
    place = _chain(_move(8, 8, 8), *(_turn(a, t) for a, t in quarter), _scale(1, -1, -1), _move(0, -16, 0))
    out = []
    for side, (spots, u, v, w, h) in _sides((0, 0, -8, 8, -8, 16, 16, 16)).items():
        name = {"down": _tile(sheet, size, (u, v, 16, 16, 0, 0)), "up": _tile(sheet, size, (u, v + 28, 16, 16, 0, 0))}.get(
            side, _tile(sheet, size, (u, 16, 16, 12, 0, 0), (u, 44, 16, 8, 0, 8)))
        out += _plates(chain, place, SIDES[side], spots, w, h, lambda *_: name)
    return out


def _banner(colour: str, turn: float, wall: bool, chain) -> Optional[List]:
    place = _chain(_move(8, 0, 8), _yaw(turn), _scale(2 / 3, -2 / 3, -2 / 3))
    top, back = (-20.5, 10.5) if wall else (-44, 0)
    wood = [(0, 42, -10, top, back - 1, 20, 2, 2)] + ([] if wall else [(44, 0, -1, -42, -1, 2, 42, 2)])
    cloth = [(((0, top, back, -.0125 * math.pi),), [(0, 0, -10, 0, -2, 20, 40, 1)])]
    return _joined(_figure(chain, "banner/banner_base", (64, 64), place, [((), wood)]),
                   _figure(chain, "banner/base", (64, 64), place, cloth, DYES[colour]))


def _golem(short: str, props, chain) -> Optional[List]:
    age = short.replace("waxed_", "").partition("copper")[0].strip("_")
    sheet = "copper_golem/copper_golem" + ("_" + age if age else "")
    place = _chain(_move(8, 0, 8), _yaw(YAW.get(_facing(props), 180) + 180), _turn("z", _FULL))
    parts = GOLEM.get(props.get("copper_golem_pose"), GOLEM["standing"])
    return _figure(chain, sheet, (64, 64), place, parts)
