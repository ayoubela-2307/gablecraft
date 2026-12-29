"""Build after photos of the same building, taken from several sides.

    s = photos.Shoot({"sw": (0, 0, "d"), "se": ("w", 0, "d"), ...}, sizes={"w": 15, "d": 10, "h": 6}, fixed="w")
    s.add("front", "front.jpg", {"sw": (.12, .81), "se": (.77, .84), ...})      # marks read on photos.ruler(...)
    s.solve(); print(s.report())                     # from where each photo was taken, the sizes, the marks to read again
    s.wall("south", 10, (0, 15), (0, 6), "south.png")                            # that wall put straight, one square per block
    known = s.only_seen(house)                       # the blocks the photos show, nothing invented
    print(s.gaps(house))                             # what they do not show

Places are corners of blocks: a house 15 wide goes from x = 0 to x = 15, its last block is x = 14; the outer face of its south
wall is z = d. Marks are shares of the picture from its top left corner, (0, 0) to (1, 1)."""
import hashlib
import json
import math
import os
import re
from operator import itemgetter
from typing import Dict, List, Optional, Sequence, Tuple

from .blockstate import AIR, block_id
from .build import Build
from .camera import HAND_HELD, VIDEO, Camera, _solve, first_guess, in_game, off, refine

SIDES = ("up", "down", "north", "south", "east", "west")      # numbered as in render.quads.FACES
_AWAY = {"north": (0, 0, -1), "south": (0, 0, 1), "east": (1, 0, 0), "west": (-1, 0, 0), "up": (0, 1, 0), "down": (0, -1, 0)}
_WINDS = ("north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west")
_TERM = re.compile(r"([+-]?)\s*(?:(\d+(?:\.\d+)?)\s*\*\s*)?([A-Za-z_]\w*|\d+(?:\.\d+)?)(?:\s*/\s*(\d+(?:\.\d+)?))?\s*")


def _value(expr, sizes: Dict[str, float]) -> float:
    """A number, a size, or a sum of them: 3, "w", "d/2", "eaves + 4", "2*h - 1"."""
    if isinstance(expr, (int, float)):
        return float(expr)
    text, at, total = expr.strip(), 0, 0.0
    while at < len(text):
        m = _TERM.match(text, at)
        if m is None or at and not m.group(1):
            raise ValueError(f"cannot read {expr!r}: write sums of numbers and sizes, like 'd/2' or 'eaves + 4'")
        word = m.group(3)
        if word[0].isdigit():
            v = float(word)
        elif word in sizes:
            v = sizes[word]
        else:
            raise ValueError(f"{word!r} in {expr!r} is not among the sizes ({', '.join(sizes)})")
        total += (-1 if m.group(1) == "-" else 1) * v * float(m.group(2) or 1) / float(m.group(4) or 1)
        at = m.end()
    if not text:
        raise ValueError("an empty place")
    return total


def game_zoom(fov: float, tall: float) -> float:
    """The lens of Minecraft for a field of view in degrees (70 normal, 110 "Quake Pro") and a picture this tall (height / width)."""
    return tall / 2 / math.tan(math.radians(fov) / 2)


# What the interface hides on a screenshot: the bar with the hearts above it, the hand.
_HUD = [[(0.32, 1.01), (0.32, 0.9), (0.68, 0.9), (0.68, 1.01)], [(0.66, 1.01), (0.68, 0.84), (0.75, 0.7), (0.85, 0.72), (0.97, 1.01)]]


def _wind(degrees: float) -> str:
    return _WINDS[int((degrees % 360) / 45 + 0.5) % 8]


# --- pictures -------------------------------------------------------------------------------------
_ROWS = {"0": (7, 5, 5, 5, 7), "1": (2, 6, 2, 2, 7), "2": (7, 1, 7, 4, 7), "3": (7, 1, 7, 1, 7), "4": (5, 5, 7, 1, 1), "5": (7, 4, 7, 1, 7), "6": (7, 4, 7, 5, 7),
         "7": (7, 1, 1, 2, 2), "8": (7, 5, 7, 5, 7), "9": (7, 5, 7, 1, 7), ".": (0, 0, 0, 0, 2), "-": (0, 0, 7, 0, 0), "a": (2, 5, 7, 5, 5), "b": (6, 5, 6, 5, 6),
         "c": (7, 4, 4, 4, 7), "d": (6, 5, 5, 5, 6), "e": (7, 4, 6, 4, 7), "f": (7, 4, 6, 4, 4), "g": (7, 4, 5, 5, 7), "h": (5, 5, 7, 5, 5), "i": (7, 2, 2, 2, 7),
         "j": (1, 1, 1, 5, 7), "k": (5, 5, 6, 5, 5), "l": (4, 4, 4, 4, 7), "m": (5, 7, 7, 5, 5), "n": (6, 5, 5, 5, 5), "o": (7, 5, 5, 5, 7), "p": (7, 5, 7, 4, 4),
         "q": (7, 5, 5, 7, 1), "r": (7, 5, 6, 5, 5), "s": (7, 4, 7, 1, 7), "t": (7, 2, 2, 2, 2), "u": (5, 5, 5, 5, 7), "v": (5, 5, 5, 5, 2), "w": (5, 5, 7, 7, 5),
         "x": (5, 5, 2, 5, 5), "y": (5, 5, 2, 2, 2), "z": (7, 1, 2, 4, 7)}


class _Sheet:
    """A picture one can draw on."""

    def __init__(self, w: int, h: int, px=None, back=(30, 30, 34)):
        self.w, self.h = w, h
        self.px = bytearray(px) if px is not None else bytearray(bytes((*back, 255)) * (w * h))

    def dot(self, x, y, c, k: float = 1.0):
        x, y = int(x), int(y)
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 4
            for j in range(3):
                self.px[i + j] = int(self.px[i + j] * (1 - k) + c[j] * k)

    def line(self, a, b, c, k: float = 1.0, thick: int = 1):
        n = int(max(abs(b[0] - a[0]), abs(b[1] - a[1]))) + 1
        if n > 20000:
            return
        for i in range(n + 1):
            x, y = a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n
            for t in range(thick):
                self.dot(x + (t if abs(b[1] - a[1]) > abs(b[0] - a[0]) else 0), y + (0 if abs(b[1] - a[1]) > abs(b[0] - a[0]) else t), c, k)

    def text(self, x, y, words, c=(255, 255, 255), size: int = 2, back=(0, 0, 0)):
        words = str(words).lower()
        x, y = int(max(1, min(x, self.w - 4 * size * len(words) - 1))), int(max(1, min(y, self.h - 6 * size)))
        for yy in range(y - 1, y + 5 * size + 1):
            for xx in range(x - 1, x + 4 * size * len(words)):
                self.dot(xx, yy, back, 0.75)
        for ch in words:
            for r, bits in enumerate(_ROWS.get(ch, (0,) * 5)):
                for k in range(3):
                    if bits >> (2 - k) & 1:
                        for i in range(size * size):
                            self.dot(x + k * size + i % size, y + r * size + i // size, c)
            x += 4 * size

    def paste(self, other: "_Sheet", x0: int, y0: int):
        for y in range(other.h):
            i, j = ((y0 + y) * self.w + x0) * 4, y * other.w * 4
            self.px[i:i + other.w * 4] = other.px[j:j + other.w * 4]

    def save(self, path: str) -> str:
        from .render.png import write_png
        write_png(path, self.w, self.h, self.px)
        return path


def _textures(pack=None) -> Tuple[Optional[str], bool]:
    """(textures, are they the ones to expect on a screenshot): pack, else the user's, else the game's own if it is on this computer, else the free pack."""
    from .env import variable
    from .render.textures import BUNDLED, default_pack
    from .settings import official_textures
    if pack == BUNDLED or not pack and variable("PACK") == BUNDLED:
        return BUNDLED, True
    pack = pack or default_pack() or official_textures()
    return pack or BUNDLED, bool(pack)


_FREE = ("read with the free textures of the skill, for Minecraft is not on this computer: the names are worth little. Ask the user for the client .jar of "
         "their launcher (or their resource pack) and give it as pack=")


def _load(path: str) -> _Sheet:
    from .likeness import load_picture
    w, h, px = load_picture(path, 4096)              # a video or a phone: every pixel counts for the names
    return _Sheet(w, h, px)


def _resized(sheet: _Sheet, box, width: int) -> _Sheet:
    """A part of a picture (shares) at another size; smaller sizes are averaged."""
    x0, y0, x1, y1 = box[0] * sheet.w, box[1] * sheet.h, box[2] * sheet.w, box[3] * sheet.h
    height = max(1, round(width * (y1 - y0) / (x1 - x0)))
    step = (x1 - x0) / width
    n = max(1, min(4, round(step)))
    out, w = _Sheet(width, height), sheet.w
    xs = [min(w - 1, max(0, int(x0 + (x + (i + 0.5) / n) * step))) for i in range(n) for x in range(width)]
    take = itemgetter(*xs, 0)                        # the 0: a tuple even for one pixel; whole rows at once, a photo has too many pixels to go one by one
    for y in range(height):
        rows = [min(sheet.h - 1, max(0, int(y0 + (y + (i + 0.5) / n) * step))) * w * 4 for i in range(n)]
        for j in range(3):
            got = [take(sheet.px[r + j:r + 4 * w:4]) for r in rows]
            if n == 1:
                line = bytes(got[0][:-1])
            else:
                parts = [g[i * width:(i + 1) * width] for g in got for i in range(n)]
                line = bytes([t // (n * n) for t in map(sum, zip(*parts))])
            out.px[y * width * 4 + j:(y + 1) * width * 4:4] = line
    return out


def frame(path: str, out: str, box=None) -> str:
    """The image of a video cut out of the screenshot of a player: the black bars go, or all that is outside box=(left, top, right, bottom), in shares. The whole
    image must stay: its middle is the middle of the lens."""
    sheet = _load(path)
    w, h, px = sheet.w, sheet.h, sheet.px

    def dark(cells) -> bool:
        cells = list(cells)
        return sum(max(px[4 * i:4 * i + 3]) > 24 for i in cells) <= len(cells) // 50
    if box:
        if not (0 <= box[0] < box[2] <= 1 and 0 <= box[1] < box[3] <= 1):
            raise ValueError("box is (left, top, right, bottom), shares between 0 and 1")
        x0, y0, x1, y1 = round(box[0] * w), round(box[1] * h), round(box[2] * w), round(box[3] * h)
    else:
        x0, y0, x1, y1 = 0, 0, w, h
        while y0 < y1 and dark(range(y0 * w, y0 * w + w)):
            y0 += 1
        while y1 > y0 and dark(range((y1 - 1) * w, y1 * w)):
            y1 -= 1
        while x0 < x1 and dark(range(y0 * w + x0, y1 * w, w)):
            x0 += 1
        while x1 > x0 and dark(range(y0 * w + x1 - 1, y1 * w, w)):
            x1 -= 1
    if x1 - x0 < 16 or y1 - y0 < 16:
        raise ValueError("nothing but black: give box=")
    return _Sheet(x1 - x0, y1 - y0, b"".join(bytes(px[4 * (y * w + x0):4 * (y * w + x1)]) for y in range(y0, y1))).save(out)


def ruler(path: str, out: str, box=None, width: int = 1000) -> str:
    """The photo, or a part of it (box=(left, top, right, bottom) in shares), enlarged under a ruled grid whose numbers are the shares
    of the whole photo: read marks on this picture, never by guess on the bare photo. Zoom on each corner for a mark that counts."""
    sheet, box = _load(path), box or (0, 0, 1, 1)
    if not (0 <= box[0] < box[2] <= 1 and 0 <= box[1] < box[3] <= 1):
        raise ValueError("box is (left, top, right, bottom), shares between 0 and 1")
    pic = _resized(sheet, box, width)
    for axis in (0, 1):
        lo, hi, long = box[axis], box[axis + 2], (pic.w, pic.h)[axis]
        step = next(s for s in (0.001, 0.002, 0.005, 0.01, 0.02, 0.05, 0.1) if s >= 38 / long * (hi - lo) or s == 0.1)
        i = math.ceil(lo / step - 1e-9)
        while i * step <= hi + 1e-9:
            at, bold = (i * step - lo) / (hi - lo) * long, i % 5 == 0
            a, b = ((at, 0), (at, pic.h)) if axis == 0 else ((0, at), (pic.w, at))
            pic.line(a, b, (255, 230, 0) if bold else (255, 255, 255), 0.75 if bold else 0.3)
            if bold or step * long / (hi - lo) > 60:
                words = f"{i * step:.3f}".rstrip("0").rstrip(".") if step < 0.01 else f"{i * step:.2f}"
                for far in (0, 1):
                    pic.text(*((at + 2, far * (pic.h - 14) + 2) if axis == 0 else (far * (pic.w - 36) + 2, at + 2)), words.lstrip("0") or "0", (255, 230, 0) if bold else (255, 255, 255))
            i += 1
    return pic.save(out)


def lens(path: str, corners, across: int, down: int, out: Optional[str] = None, only: Sequence[str] = (), sure: Optional[Dict[str, tuple]] = None, side: str = "south",
         pack=None) -> "Lens":
    """The magnifier: what is this wall made of? Frame a few bare blocks of ONE material, away from lamps, signs and corners: their (left, top, right, bottom) or,
    seen at an angle, their four corners from the top left one, clockwise, as shares read on `ruler`; across, down: how many blocks that makes (4 to 20 in all is best).
    The blocks are laid over each other, and every texture is made as soft and as grey as the picture before it is compared: the pattern decides, not the colour alone.
    `print()` the answer; `.best`, `.names(3)`, `.sure`, and `.question()` for the user when two are too close. out: a sheet to judge with your own eyes.
    sure: {block: (corners, across, down)}, a block you know in the same light (torches, night, shaders). only: words the names must contain. side="up" for a floor.
    pack: the textures of the video, when they are not the game's."""
    from . import lens as _lens
    from .render.textures import TextureChain
    pack, real = _textures(pack)
    sheet = _load(path)
    pile = _lens.Pile(_lens.looks(sheet, corners, across, down))
    known = [(_lens.Pile(_lens.looks(sheet, *where)), block) for block, where in (sure or {}).items()]
    r = _lens.Lens(_lens.rank(pile, side, TextureChain(pack), pack, only, known), pile, "" if real else _FREE)
    if out:
        r.sheet(out)
    return r


def picture(build: Build, camera: Camera, out: str, width: int = 640, pack=None, sky=(200, 215, 230)) -> str:
    """The build as a camera sees it, in perspective."""
    from .render.shot import shot
    from .render.textures import TextureChain
    w, h, px, _ = shot(build, camera, width, TextureChain(pack), sky)
    return _Sheet(w, h, px).save(out)


# --- colours --------------------------------------------------------------------------------------
def _lab(rgb) -> Tuple[float, float, float]:
    c = [(v / 255 / 12.92 if v <= 10.3 else ((v / 255 + 0.055) / 1.055) ** 2.4) for v in rgb]
    x = (0.4124 * c[0] + 0.3576 * c[1] + 0.1805 * c[2]) / 0.9505
    y = 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
    z = (0.0193 * c[0] + 0.1192 * c[1] + 0.9505 * c[2]) / 1.089
    f = [t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116 for t in (x, y, z)]
    return 116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2])


def _apart(p, q, light: float = 1.0) -> float:
    return math.sqrt((light * (p[0] - q[0])) ** 2 + (p[1] - q[1]) ** 2 + (p[2] - q[2]) ** 2)


def _hue_apart(p, q) -> float:
    """The same for a drawing: a red may turn lighter or duller, never orange."""
    dull = math.hypot(p[1], p[2]) - math.hypot(q[1], q[2])
    return math.sqrt((0.6 * (p[0] - q[0])) ** 2 + max(0.0, (p[1] - q[1]) ** 2 + (p[2] - q[2]) ** 2 - 0.65 * dull ** 2))


_DYES = "white light_gray gray black brown red orange yellow lime green cyan light_blue blue purple magenta pink".split()
_TREES = "oak spruce birch jungle acacia dark_oak mangrove cherry pale_oak".split()
_MASONRY = """stone smooth_stone cobblestone mossy_cobblestone stone_bricks mossy_stone_bricks andesite polished_andesite diorite polished_diorite granite
    polished_granite tuff polished_tuff tuff_bricks deepslate cobbled_deepslate polished_deepslate deepslate_bricks deepslate_tiles blackstone polished_blackstone
    polished_blackstone_bricks basalt smooth_basalt bricks mud_bricks packed_mud sandstone smooth_sandstone cut_sandstone red_sandstone smooth_red_sandstone
    quartz_block smooth_quartz quartz_bricks calcite dripstone_block end_stone end_stone_bricks nether_bricks red_nether_bricks prismarine prismarine_bricks
    dark_prismarine purpur_block terracotta copper_block cut_copper exposed_copper exposed_cut_copper weathered_copper weathered_cut_copper oxidized_copper
    oxidized_cut_copper iron_block gold_block moss_block clay resin_bricks""".split()
_BUILDING = ([f"{t}_planks" for t in _TREES + ["bamboo", "crimson", "warped"]] + [f"{t}_log" for t in _TREES] + [f"stripped_{t}_log" for t in _TREES] +
             [f"{d}_{k}" for k in ("concrete", "terracotta", "wool") for d in _DYES] + _MASONRY)
_WALLS: Dict[object, Dict[str, tuple]] = {}


def _wall_blocks(pack=None) -> Dict[str, tuple]:
    """The full blocks one builds walls and roofs with, and their colours."""
    from .paint import _rgb
    key = pack = _textures(pack)[0]
    if key not in _WALLS:
        found = {}
        for n in _BUILDING:
            try:
                found[n] = _lab(_rgb(n + ("[axis=y]" if n.endswith("_log") else ""), pack))
            except ValueError:
                pass
        _WALLS[key] = found
    return _WALLS[key]


def match(rgb, n: int = 5, kinds: Sequence[str] = (), pack=None) -> List[str]:
    """The full blocks nearest to a colour, best first. kinds: only blocks whose name contains one of these words ("planks", "log", "brick",
    "stone", "terracotta", "concrete", "copper"): a photo tells the colour, you tell what it is made of."""
    want = _lab(rgb)
    found = [(_apart(want, c, 0.5), b) for b, c in _wall_blocks(pack).items() if not kinds or any(k in b for k in kinds)]
    if not found:
        raise ValueError(f"no block named after {', '.join(kinds)}")
    return [b for _, b in sorted(found)[:n]]


def _middle(colours) -> Tuple[float, float, float]:
    """The median colour: a few stray pixels do not count."""
    return tuple(sorted(c[i] for c in colours)[len(colours) // 2] for i in range(3))


def _mean(colours) -> Tuple[float, float, float]:
    """The mean colour without its darkest and lightest fifth: the grain of the material evens out, an edge does not count."""
    rows = sorted(colours, key=sum)
    cut = len(rows) // 5
    rows = rows[cut:len(rows) - cut]
    return tuple(sum(c[i] for c in rows) / len(rows) for i in range(3))


def trims(wood: str, other: str, side: str = "south") -> Dict[str, Dict[tuple, str]]:
    """What builders put in a band of a wall, for `Shoot.trial`: the woods or stones `wood` and `other`, plain or in relief, on a wall that looks at `side`."""
    n = {"south": (0, 0, 1), "north": (0, 0, -1), "east": (1, 0, 0), "west": (-1, 0, 0)}[side]
    back, here = {"south": "north", "north": "south", "east": "west", "west": "east"}[side], (0, 0, 0)
    out = {}
    for a, b in ((wood, other), (other, wood)):
        out[f"{a} planks"] = {here: f"{a}_planks"}
        out[f"stripped {a}"] = {here: f"stripped_{a}_log[axis=y]"}
        out[f"{a} stairs"] = {here: f"{a}_stairs[facing={back},half=bottom]"}
        out[f"{a} stairs upside down"] = {here: f"{a}_stairs[facing={back},half=top]"}
        out[f"{a} slab low"] = {here: f"{a}_slab[type=bottom]"}
        out[f"{a} slab high"] = {here: f"{a}_slab[type=top]"}
        for c in (a, b):
            on = f" on {c} planks"
            out[f"{a} sign{on}"] = {here: f"{c}_planks", n: f"{a}_wall_sign[facing={side}]"}
            out[f"{a} trapdoor{on}"] = {here: f"{c}_planks", n: f"{a}_trapdoor[facing={side},half=bottom,open=true]"}
        out[f"{a} trapdoor low on {b} planks"] = {here: f"{b}_planks", n: f"{a}_trapdoor[facing={side},half=bottom,open=false]"}
        out[f"{a} gate on {b} planks"] = {here: f"{b}_planks", n: f"{a}_fence_gate[facing={side},open=false]"}
    return out


def mural(path: str, width: int, kinds: Sequence[str] = ("concrete", "wool", "terracotta"), flat: bool = False, pack=None) -> Build:
    """A drawing or a logo in blocks, `width` blocks wide, one block per square: on a wall that looks south (from (0, 0, 0), to the east and up), or
    flat on the ground, its top to the north. What is transparent stays open. For flat colours and simple shapes: below 32 blocks wide a face or a landscape is not recognised."""
    sheet = _load(path)
    height, out = max(1, round(width * sheet.h / sheet.w)), Build("mural")
    walls = [(b, c) for b, c in _wall_blocks(pack).items() if any(k in b for k in kinds)]
    if not walls:
        raise ValueError(f"no block named after {', '.join(kinds)}")
    known: Dict[tuple, str] = {}
    for j in range(height):
        for i in range(width):
            spots = []
            for k in range(64):
                x, y = int((i + (k % 8 + 0.5) / 8) / width * sheet.w), int((j + (k // 8 + 0.5) / 8) / height * sheet.h)
                o = (y * sheet.w + x) * 4
                if sheet.px[o + 3] >= 128:
                    spots.append(tuple(sheet.px[o:o + 3]))
            if len(spots) < 32:
                continue
            c = tuple(round(v) for v in _middle(spots))
            if c not in known:
                want = _lab(c)
                known[c] = min(walls, key=lambda w: _hue_apart(want, w[1]))[0]
            out.set(*((i, 0, j) if flat else (i, height - 1 - j, 0)), known[c])
    return out


class Cells:
    """A wall read block by block: cells of the same colour share a letter, A the most common. print() shows it like a plan."""

    def __init__(self, colours: Dict[Tuple[int, int], tuple], columns: Sequence[int], rows: Sequence[int], apart: float):
        self.columns, self.rows, self.colours = list(columns), list(rows), colours
        labs = {c: _lab(v) for c, v in colours.items()}
        groups: List[list] = []                      # merge the two nearest groups until all are far enough
        for c, v in labs.items():
            near = min(groups, key=lambda g: _apart(v, g[0], 0.6), default=None)
            if near is not None and _apart(v, near[0], 0.6) < apart * 0.6:
                k = len(near[1])
                near[0] = tuple((a * k + b) / (k + 1) for a, b in zip(near[0], v))
                near[1].append(c)
            else:
                groups.append([v, [c]])
        while len(groups) > 1:
            d, i, j = min((_apart(groups[i][0], groups[j][0], 0.6), i, j) for i in range(len(groups)) for j in range(i))
            if d >= apart and len(groups) <= 12:
                break
            a, b = groups[i], groups[j]
            n, m = len(a[1]), len(b[1])
            groups[j] = [tuple((p * n + q * m) / (n + m) for p, q in zip(a[0], b[0])), a[1] + b[1]]
            groups.pop(i)
        groups.sort(key=lambda g: -len(g[1]))
        self._letter = {c: chr(65 + i) for i, g in enumerate(groups) for c in g[1]}
        self.groups = {chr(65 + i): _middle([colours[c] for c in g[1]]) for i, g in enumerate(groups)}

    def at(self, across: int, y: int) -> Optional[str]:
        """The letter of a block; None where no photo shows it."""
        return self._letter.get((across, y))

    def blocks(self, letter: str, n: int = 5, kinds: Sequence[str] = (), pack=None) -> List[str]:
        """The blocks nearest to the colour of this letter."""
        return match(self.groups[letter], n, kinds, pack)

    def __str__(self) -> str:
        rows = ["    " + "".join(str(abs(c) % 10) for c in self.columns)]
        for y in reversed(self.rows):
            rows.append(f"{y:3d} " + "".join(self.at(c, y) or "." for c in self.columns))
        for k, rgb in self.groups.items():
            n = sum(v == k for v in self._letter.values())
            rows.append(f"{k}: {n} cells, rgb {tuple(round(v) for v in rgb)}: {', '.join(self.blocks(k))}")
        return "\n".join(rows)


class Named:
    """A wall whose blocks are named: print() shows it like a plan, with one letter per block, and the doubtful cells in small letters."""

    def __init__(self, found: Dict[Tuple[int, int], List[Tuple[float, str]]], columns: Sequence[int], rows: Sequence[int], side: str = "south", at: float = 1, note: str = ""):
        self.note = note
        self.side, self.plane = side, round(at)
        self.found, self.columns, self.rows = {c: v for c, v in found.items() if v}, list(columns), list(rows)

    def at(self, across: int, y: int) -> Optional[str]:
        """The block, None where no photo shows it."""
        v = self.found.get((across, y))
        return v[0][1] if v else None

    def guesses(self, across: int, y: int, n: int = 4) -> List[str]:
        """The likeliest blocks, best first."""
        return [b for _, b in self.found.get((across, y), [])[:n]]

    def _doubtful(self, c) -> bool:
        v = self.found[c]
        base = v[0][1].split("[")[0]
        other = next((d for d, b in v if b.split("[")[0] != base), 9.0)      # which way a log lies is no doubt about the log
        return v[0][0] > 0.22 or other - v[0][0] < 0.012

    def doubts(self) -> Dict[Tuple[int, int], List[str]]:
        """The cells where another block is almost as likely, or where none fits: look at them on `wall`."""
        return {c: self.guesses(*c) for c in sorted(self.found) if self._doubtful(c)}

    def put(self, build: Build, doubtful: bool = False) -> Dict[Tuple[int, int], List[str]]:
        """Place the named blocks in the build, on this plane, where it is still empty. Left out, and returned as {(across, y): guesses}: the doubtful cells (unless doubtful=True),
        and the doors, trapdoors and panes, which need elements.door and a side to turn to."""
        left = {}
        for (a, y) in sorted(self.found):
            name, back = self.at(a, y), self.plane - 1 if self.side in ("south", "east", "up") else self.plane
            place = {"south": (a, y, back), "north": (a, y, back), "west": (back, y, a), "east": (back, y, a), "up": (a, back, y)}[self.side]
            if "door" in name or not doubtful and self._doubtful((a, y)):
                left[(a, y)] = self.guesses(a, y)
            elif build.get(*place) == "minecraft:air":
                build.set(*place, name)
        return left

    def __str__(self) -> str:
        count: Dict[str, int] = {}
        for v in self.found.values():
            count[v[0][1]] = count.get(v[0][1], 0) + 1
        letters = {b: "ABCDEFGHIJKLMNOPQRSTUVWXYZ"[min(i, 25)] for i, b in enumerate(sorted(count, key=lambda b: -count[b]))}
        out = ([self.note] if self.note else []) + ["    " + "".join(str(abs(c) % 10) for c in self.columns)]
        for y in reversed(self.rows):
            out.append(f"{y:3d} " + "".join("." if (c, y) not in self.found else letters[self.at(c, y)].lower() if self._doubtful((c, y)) else letters[self.at(c, y)] for c in self.columns))
        return "\n".join(out + [f"{k}: {b}, {count[b]}" for b, k in letters.items()])


# --- the photos together --------------------------------------------------------------------------
class Photo:
    def __init__(self, name, path, marks, tall, hide):
        self.name, self.path, self.marks, self.tall, self.hide = name, path, dict(marks), tall, [list(p) for p in hide]
        self.camera: Optional[Camera] = None
        self.stood = False                           # known from F3, never moved
        self.error = 0.0                             # usual distance of a mark, as a share of the width
        self.gain = (1.0, 1.0, 1.0)
        self._sheet: Optional[_Sheet] = None

    @property
    def sheet(self) -> _Sheet:
        if self._sheet is None:
            if self.path is None:
                raise ValueError(f"the photo {self.name!r} was given without its file")
            self._sheet = _load(self.path)
        return self._sheet

    def hidden(self, u: float, v: float) -> bool:
        """Under something that stands in front of the building."""
        for poly in self.hide:
            inside = False
            for (ax, ay), (bx, by) in zip(poly, poly[1:] + poly[:1]):
                if (ay > v) != (by > v) and u < ax + (v - ay) * (bx - ax) / (by - ay):
                    inside = not inside
            if inside:
                return True
        return False

    def look(self, u: float, v: float) -> Optional[tuple]:
        """The colour of a spot, or None outside the photo."""
        if not (0 <= u < 1 and 0 <= v < 1):
            return None
        s = self.sheet
        i = (int(v * s.h) * s.w + int(u * s.w)) * 4
        return tuple(min(255.0, s.px[i + j] * self.gain[j]) for j in range(3))


class Shoot:
    """Several photos of one building. corners: {name: (x, y, z)}, the points one recognises (corners of the walls, ends of the ridge, top of the
    door), written with numbers and sizes: ("w", "eaves", "d/2"). sizes: a first guess in blocks for each; fixed: the size (or a list of them)
    that sets the scale: the longest wall, not the height of a step. The others are found.
    game: the photos are screenshots of Minecraft with this field of view in degrees (True: find it, the same for all; "video": each has its own, as when the
    player runs, flies or films). Count the blocks of `fixed` then:
    every size is whole. With `stand` (the numbers of F3) neither corners nor sizes are needed."""

    def __init__(self, corners: Optional[Dict[str, tuple]] = None, sizes: Optional[Dict[str, float]] = None, fixed=(), game=None):
        self.corners, self.sizes = dict(corners or {}), dict(sizes or {})
        self.fixed = [fixed] if isinstance(fixed, str) else list(fixed)
        self.photos: Dict[str, Photo] = {}
        if isinstance(game, str) and game != "video":
            raise ValueError('game is a field of view in degrees, True (find it) or "video" (another one in each image)')
        self._lights: Dict[Tuple[str, str], tuple] = {}
        self.zoom: Optional[float] = None            # the lens that the images of a video share
        self.game, self.fov = game, None if game in (None, "video") or game is True else float(game)
        if self.corners and not self.fixed or any(f not in self.sizes for f in self.fixed):
            raise ValueError("fixed: the name of a size you choose, it sets the scale")
        for c in self.corners:
            self.place(c)

    def place(self, corner, sizes: Optional[Dict[str, float]] = None) -> Tuple[float, float, float]:
        """Where a corner is, in blocks."""
        spot = self.corners[corner] if isinstance(corner, str) else corner
        if len(spot) != 3:
            raise ValueError(f"{corner!r}: a place is (x, y, z)")
        return tuple(_value(v, sizes or self.sizes) for v in spot)

    def add(self, name: str, path: Optional[str], marks: Dict[str, Tuple[float, float]], hide: Sequence[Sequence[Tuple[float, float]]] = (), tall: Optional[float] = None,
            hud: bool = False) -> "Shoot":
        """One photo and where its corners are on it: at least 6 marks, some near and some far, not all on one wall. hide: outlines of what stands
        in front (a tree, a car). A corner behind something is left out, never guessed. hud: the hand and the bar of the game are on the screenshot."""
        for c, spot in marks.items():
            if c not in self.corners:
                raise ValueError(f"{name}: no corner called {c!r} (known: {', '.join(self.corners)})")
            if not all(-0.5 <= v <= 1.5 for v in spot):
                raise ValueError(f"{name}, {c}: marks are shares of the picture, between 0 and 1")
        photo = Photo(name, path, marks, tall, list(hide) + (_HUD if hud else []))
        if tall is None:
            photo.tall = photo.sheet.h / photo.sheet.w
        self.photos[name] = photo
        return self

    def stand(self, name: str, path: Optional[str], xyz: Sequence[float], yaw: float, pitch: float, hide: Sequence[Sequence[Tuple[float, float]]] = (),
              tall: Optional[float] = None, hud: bool = False, eye: float = 1.62) -> "Shoot":
        """A screenshot whose F3 numbers are known: XYZ, and Facing (yaw / pitch) as the game writes them. No mark is needed, and places are then the
        coordinates of the world. eye: height of the eyes above the feet (1.27 when sneaking)."""
        if self.fov is None:
            raise ValueError("Shoot(game=70): give the field of view of the options with the numbers of F3")
        self.add(name, path, {}, hide, tall, hud)
        p = self.photos[name]
        p.camera, p.stood = Camera(yaw + 180, -pitch, 0, game_zoom(self.fov, p.tall), (xyz[0], xyz[1] + eye, xyz[2]), p.tall), True
        return self

    def _lens(self) -> tuple:
        if self.game == "video":
            return VIDEO if self.zoom is None else in_game(self.zoom)
        return HAND_HELD if self.fov is None else in_game(game_zoom(self.fov, next(iter(self.photos.values())).tall))

    def solve(self, keep: bool = False) -> Dict[str, float]:
        """Find where every photo was taken from, and the sizes (all but `fixed`; none with keep=True). Returns the sizes."""
        if not self.photos:
            raise ValueError("no photo yet: add() them first")
        shots = [p for p in self.photos.values() if not p.stood]
        if not shots:
            return dict(self.sizes)
        for p in shots:
            if len(p.marks) < 5:
                raise ValueError(f"{p.name}: {len(p.marks)} marks are too few, give 6 or more")
        if self.game is True and self.fov is None:   # the same lens for all: the one that fits them best
            guess, tries = dict(self.sizes), []
            for fov in (70, 80, 90, 100, 110):
                self.fov, self.sizes = fov, dict(guess)
                tries.append((self._settle(shots, keep, 1), fov, self.sizes))
            _, self.fov, self.sizes = min(tries, key=lambda t: t[0])
            for step in (4, 2, 1):
                for fov in (self.fov - step, self.fov + step):
                    best, old, sizes = min(tries)[0], self.fov, self.sizes
                    self.fov = fov
                    tries.append((self._settle(shots, keep, 0), fov, self.sizes))
                    if tries[-1][0] >= best:
                        self.fov, self.sizes = old, sizes
        self.zoom = None
        left = self._settle(shots, keep, 2)
        if self.game == "video" and len(shots) > 1:
            self._one_lens(shots, keep, left)
        for p in shots:
            errors = sorted(off(p.camera, self.place(c), m) for c, m in p.marks.items())
            p.error = errors[len(errors) // 2]
        return dict(self.sizes)

    def _one_lens(self, shots: List[Photo], keep: bool, left: float) -> None:
        """Images of a video: most have the same field of view, and marks on one wall alone fit a wrong one just as well, from a wrong place. So the same
        view for all is kept unless the marks clearly refuse it."""
        apart, sizes = [p.camera for p in shots], self.sizes
        zooms = sorted(c.zoom for c in apart)
        count, tries = sum(len(p.marks) for p in shots), []

        def attempt(zoom):
            self.zoom, self.sizes = zoom, dict(tries and min(tries, key=lambda t: t[0])[2] or sizes)
            for p, cam in zip(shots, min(tries, key=lambda t: t[0])[3] if tries else apart):
                p.camera = Camera(cam.yaw, cam.pitch, cam.roll, zoom, cam.at, cam.tall)
            tries.append((self._settle(shots, keep, 0), zoom, self.sizes, [p.camera for p in shots]))
        for zoom in sorted({round(z, 3) for z in zooms + [zooms[len(zooms) // 2]]}):
            attempt(zoom)
        for step in (0.05, 0.025, 0.012, 0.006):
            middle = min(tries, key=lambda t: t[0])[1]
            for way in (1 - step, 1 + step):
                attempt(middle * way)
        best, zoom, together, cams = min(tries, key=lambda t: t[0])
        if math.sqrt(best / count) > max(0.0015, 1.5 * math.sqrt(left / count)):
            self.zoom, self.sizes, cams = None, sizes, apart
        else:
            self.zoom, self.sizes = zoom, together
        for p, cam in zip(shots, cams):
            p.camera = cam

    def _settle(self, shots: List[Photo], keep: bool, care: int) -> float:
        """The best cameras and sizes with the present lens; returns what is left. care: 0 from where they are, 1 from nothing, 2 trying other directions too."""
        lens = self._lens()
        used = {w for p in shots for c in p.marks for v in self.corners[c] if isinstance(v, str) for w in re.findall(r"[A-Za-z_]\w*", v)}
        free = [] if keep else [k for k in self.sizes if k in used and k not in self.fixed]
        marks, guess = [list(p.marks.values()) for p in shots], dict(self.sizes)

        def where(sizes):
            return [[self.place(c, sizes) for c in p.marks] for p in shots]

        def cost(cams, sizes):
            return sum(min(off(cam, a, b), 0.1) ** 2 for cam, spots, m in zip(cams, where(sizes), marks) for a, b in zip(spots, m))
        cams = [p.camera if care == 0 and p.camera else first_guess(spots, m, p.tall, lens)[0] for spots, m, p in zip(where(self.sizes), marks, shots)]
        cams, sizes = refine(cams, where(self.sizes), marks, self.sizes, free, where, guess=guess, lens=lens)
        for i, p in enumerate(shots if care == 2 else ()):       # with better sizes, another direction may fit better
            here = where(sizes)
            for cam in first_guess(here[i], marks[i], p.tall, lens)[:2]:
                if abs((cam.yaw - cams[i].yaw + 180) % 360 - 180) < 8 and abs(cam.pitch - cams[i].pitch) < 8:
                    continue
                other, new = refine(cams[:i] + [cam] + cams[i + 1:], here, marks, sizes, free, where, guess=guess, lens=lens)
                if cost(other, new) < 0.8 * cost(cams, sizes):
                    cams, sizes = other, new
        self.sizes = sizes
        for p, cam in zip(shots, cams):
            p.camera = cam
        return cost(cams, sizes)

    def _asked(self) -> str:
        """What the cameras depend on, to know whether those of a file still hold."""
        return hashlib.md5(repr((sorted((k, tuple(v)) for k, v in self.corners.items()), sorted(self.fixed), self.game,
                                 [(n, sorted(p.marks.items()), p.stood) for n, p in sorted(self.photos.items())])).encode()).hexdigest()

    def save(self, path: str) -> str:
        """Keep the cameras and the sizes for the next script: `if not s.load("cams.json"): s.solve(); s.snap(); s.save("cams.json")`."""
        known = {"asked": self._asked(), "sizes": self.sizes, "fov": self.fov, "zoom": self.zoom,
                 "photos": {p.name: [p.error, p.camera.yaw, p.camera.pitch, p.camera.roll, p.camera.zoom, list(p.camera.at), p.camera.tall] for p in self._ready()}}
        with open(path, "w", encoding="utf-8") as f:
            json.dump(known, f)
        return path

    def load(self, path: str) -> bool:
        """The cameras of `save`; False, and nothing changes, when the file is not there or when corners, marks or photos have changed since."""
        try:
            with open(path, encoding="utf-8") as f:
                known = json.load(f)
        except (OSError, ValueError):
            return False
        if not isinstance(known, dict) or known.get("asked") != self._asked():
            return False
        self.sizes, self.fov, self.zoom = known["sizes"], known["fov"], known["zoom"]
        for n, (error, yaw, pitch, roll, zoom, at, tall) in known["photos"].items():
            self.photos[n].error, self.photos[n].camera = error, Camera(yaw, pitch, roll, zoom, tuple(at), tall)
        return True

    def snap(self, **sizes: float) -> Dict[str, float]:
        """Whole blocks: the sizes rounded, or those you give, and the cameras set again to match. A height may end on a half block, as a ridge
        of slabs does, when the marks clearly say so."""
        for k in sizes:
            if k not in self.sizes:
                raise ValueError(f"no size called {k!r}")
        found = dict(self.sizes)
        flat = {w for c in self.corners.values() for v in (c[0], c[2]) if isinstance(v, str) for w in re.findall(r"[A-Za-z_]\w*", v)}
        self.sizes = {k: sizes.get(k, max(1, round(v))) for k, v in found.items()}
        doubt = [k for k, v in found.items() if k not in sizes and k not in flat and abs(v - round(v)) > 0.2]

        def cost():
            shots = [p for p in self.photos.values() if not p.stood]
            marks = [list(p.marks.values()) for p in shots]
            cams, _ = refine([p.camera for p in shots], [[self.place(c) for c in p.marks] for p in shots], marks, rounds=12, lens=self._lens())
            for p, cam in zip(shots, cams):
                p.camera = cam
            return sum(min(e, 0.05) ** 2 for _, _, e in self.misses())
        if any(p.camera is None for p in self.photos.values()):
            self.solve(keep=True)
        best = cost()
        for k in doubt:
            here = self.sizes[k]
            for v in sorted({math.floor(found[k]), math.floor(found[k]) + 0.5, math.ceil(found[k])} - {here, 0}):
                self.sizes[k] = v
                c = cost()
                if c < best * (0.7 if v % 1 else 1.0):
                    best, here = c, v
            self.sizes[k] = here
        self.solve(keep=True)
        return dict(self.sizes)

    def _ready(self, name=None) -> List[Photo]:
        shots = [self.photos[name]] if name else list(self.photos.values())
        if any(p.camera is None for p in shots) or not shots:
            raise ValueError("call solve() first")
        return shots

    def misses(self) -> List[Tuple[str, str, float]]:
        """(photo, corner, distance as a share of the width), the worst first."""
        return sorted(((p.name, c, off(p.camera, self.place(c), m)) for p in self._ready() for c, m in p.marks.items()), key=lambda t: -t[2])

    def worst(self) -> Tuple[str, str, float]:
        """The first of `misses`."""
        return self.misses()[0]

    def report(self) -> str:
        """In words: the sizes, from where each photo was taken, which sides it shows, and the marks to read again."""
        spots = [self.place(c) for c in self.corners]
        mid = [(min(s[i] for s in spots) + max(s[i] for s in spots)) / 2 for i in range(3)] if spots else None
        out = [] if self.fov is None else [f"field of view: {self.fov:.0f} degrees"]
        if not spots:
            return "\n".join(out + [f"{p.name}: from ({', '.join(f'{v:.1f}' for v in p.camera.at)}), looking {_wind(p.camera.yaw)} (F3)" for p in self._ready()])
        out += ["sizes: " + ", ".join(f"{k} {v:.1f}" + (" (chosen)" if k in self.fixed else "") for k, v in self.sizes.items())]
        if self.game == "video":
            out.append("field of view: " + ", ".join(f"{p.name} {math.degrees(2 * math.atan(p.camera.tall / 2 / p.camera.zoom)):.0f}" for p in self._ready() if not p.stood) +
                       (" (the same for all)" if self.zoom else ""))
        for p in self._ready():
            c = p.camera
            dx, dz = c.at[0] - mid[0], c.at[2] - mid[2]
            sides = [n for n in ("north", "east", "south", "west", "up") if any(
                (c.at[0] - s[0]) * _AWAY[n][0] + (c.at[1] - s[1]) * _AWAY[n][1] + (c.at[2] - s[2]) * _AWAY[n][2] > 0
                for s in [max(spots, key=lambda t: sum(a * b for a, b in zip(t, _AWAY[n])))])]
            out.append(f"{p.name}: taken from the {_wind(math.degrees(math.atan2(dx, -dz)))}, {math.hypot(dx, dz):.0f} blocks from the middle, at height {c.at[1]:.1f}, "
                       f"looking {_wind(c.yaw)}; shows {', '.join('the top' if s == 'up' else s for s in sides) or 'nothing'}; marks {100 * p.error:.1f}% off")
        for p in self._ready():                      # one wall alone: another lens from another place shows it just the same
            here = [self.place(c) for c in p.marks]
            for k, wall in ((0, "one wall that runs north to south"), (2, "one wall that runs east to west")):
                if here and self.fov is None and max(q[k] for q in here) - min(q[k] for q in here) < 2.5:
                    out.append(f"{p.name}: all its marks are on {wall}, the place is a guess even with small errors: mark corners well behind or in front of it (the side of the building, a wing, the ridge)")
        if 3 * max(self.sizes[f] for f in self.fixed) < max(self.sizes.values()):
            out.append("the scale hangs on a small size, and its error spreads to all the others: choose the longest one as `fixed`")
        if not self.misses():
            return "\n".join(out)
        usual = sorted(m[2] for m in self.misses())[len(self.misses()) // 2]
        for photo, corner, e in self.misses():
            if e > max(0.02, 3 * usual):
                out.append(f"read again: {corner!r} in {photo}, {100 * e:.0f}% off")
        if usual > 0.03:
            out.append("the marks do not agree with one another: a side may be named after its opposite, or a corner is not where the plan says")
        return "\n".join(out)

    def spot(self, marks: Dict[str, Tuple[float, float]], **plane: float) -> Tuple[Tuple[float, float, float], float]:
        """Where something is in blocks (the top of a chimney, a corner of a dormer), from its marks on two photos or more: ((x, y, z), distance
        left as a share of the width: above 0.01 the marks are not the same thing). One photo is enough when a plane is known: z=9 for what is on
        the south wall, y=0 for what stands on the ground."""
        rays = [(self._ready(n)[0].camera, m) for n, m in marks.items()]
        if len(rays) + len(plane) < 2 or not set(plane) <= {"x", "y", "z"}:
            raise ValueError("give two photos, or one photo and a plane: spot({'front': (u, v)}, z=9)")
        m, v = [[0.0] * 3 for _ in range(3)], [0.0] * 3
        rows = [(tuple(1000.0 if "xyz"[i] == k else 0.0 for i in range(3)), 1000.0 * _value(q, self.sizes)) for k, q in plane.items()]
        for cam, (a, b) in rays:
            d = cam.ray(a, b)
            for e in (cam.right, cam.up):            # nothing sideways, nothing up or down off the ray
                k = sum(i * j for i, j in zip(e, d))
                n = tuple(i - k * f for i, f in zip(e, cam.ahead))
                rows.append((n, sum(i * j for i, j in zip(n, cam.at))))
        for n, k in rows:
            for i in range(3):
                v[i] += n[i] * k
                for j in range(3):
                    m[i][j] += n[i] * n[j]
        at = _solve(m, v)
        if at is None:
            raise ValueError("these two photos look along the same line: use another one")
        return tuple(at), max(off(cam, at, mark) for cam, mark in rays)

    # --- looking ---
    def check(self, name: str, out: str, width: int = 1000) -> str:
        """The photo with the plan drawn over it: green where you marked a corner, red where the plan puts it."""
        p = self._ready(name)[0]
        pic = _resized(p.sheet, (0, 0, 1, 1), width)

        def spot(q):
            s = p.camera.see(q)
            return None if s is None else (s[0] * pic.w, s[1] * pic.h)
        places = {c: self.place(c) for c in self.corners}
        names = list(places)
        for i, a in enumerate(names):
            for b in names[:i]:
                if sum(abs(u - v) > 1e-6 for u, v in zip(places[a], places[b])) == 1:
                    s, t = spot(places[a]), spot(places[b])
                    if s and t:
                        pic.line(s, t, (255, 60, 60), 0.8, 2)
        for c, q in places.items():
            s = spot(q)
            if c in p.marks:
                u, v = p.marks[c][0] * pic.w, p.marks[c][1] * pic.h
                pic.line((u - 9, v), (u + 9, v), (40, 255, 60), 1, 2)
                pic.line((u, v - 9), (u, v + 9), (40, 255, 60), 1, 2)
            if s:
                pic.text(s[0] + 6, s[1] + 4, c, (255, 120, 120))
        return pic.save(out)

    def _views(self, corner, u, v, n):
        """The photos that show a flat area, the best first."""
        mid = [corner[i] + u[i] / 2 + v[i] / 2 for i in range(3)]
        ranked = []
        for p in self._ready():
            to = [a - b for a, b in zip(p.camera.at, mid)]
            far = math.sqrt(sum(t * t for t in to)) or 1
            facing = sum(a * b for a, b in zip(to, n)) / far
            if facing > 0.04:
                ranked.append((facing * p.camera.zoom * p.sheet.w / far, p))
        ranked.sort(key=lambda t: -t[0])
        return [p for _, p in ranked]

    def _plane(self, side: str, at: float, across, heights):
        if side not in ("north", "south", "east", "west", "up"):
            raise ValueError("side is north, south, east, west or up")
        a0, a1, h0, h1 = min(across), max(across), min(heights), max(heights)
        if a1 - a0 < 0.5 or h1 - h0 < 0.5:
            raise ValueError("across and heights are (first, last), in corners of blocks: (0, 15) for blocks 0 to 14")
        if side == "up":                             # seen from above, north at the top
            return (a0, at, h0), (a1 - a0, 0, 0), (0, 0, h1 - h0), a1 - a0, h1 - h0
        w, h = a1 - a0, h1 - h0
        start, step = {"south": ((a0, h1, at), (w, 0, 0)), "north": ((a1, h1, at), (-w, 0, 0)), "east": ((at, h1, a1), (0, 0, -w)), "west": ((at, h1, a0), (0, 0, w))}[side]
        return start, step, (0, -h, 0), w, h

    def wall(self, side: str, at: float, across, heights, out: str, scale: int = 24, ruler: bool = True, build: Optional[Build] = None) -> str:
        """One wall put straight, as an architect draws it, one square per block, with the numbers of the blocks: count windows and doors on it.
        side: the way the wall looks; at: its plane (z for north and south, x for east and west); across=(first, last) along the wall and
        heights=(low, high), in corners of blocks. side="up": the ground or a flat roof at height `at`, heights are then z.
        build: leaves out what this build hides. Black where no photo shows the wall."""
        start, u, v, w, h = self._plane(side, at, across, heights)
        return self._straight(start, u, v, _AWAY[side], w, h, out, scale, ruler, build,
                              lambda k: (min(across) + k if side in ("south", "west", "up") else max(across) - k - 1), lambda k: (min(heights) + k if side == "up" else max(heights) - k - 1))

    def slope(self, start, along, up, out: str, scale: int = 24) -> str:
        """The same for a slope of the roof: `start`, a corner seen on the photo as the top left one; `along` and `up` (downwards on the picture), the two edges from there,
        as (dx, dy, dz), numbers or sizes."""
        start, u, v = (self.place(tuple(t)) for t in (start, along, up))
        n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
        k = math.sqrt(sum(t * t for t in n)) or 1
        return self._straight(start, u, v, tuple(-t / k for t in n), math.dist((0, 0, 0), u), math.dist((0, 0, 0), v), out, scale, True, None, lambda i: i, lambda i: i)

    def _straight(self, start, u, v, n, w, h, out, scale, rule, build, column, row):
        shots = self._views(start, u, v, n)
        if not shots:
            raise ValueError("no photo shows this side")
        hits = {p.name: self._hits(p, build) for p in shots} if build is not None else {}
        W, H = round(w * scale), round(h * scale)
        pic = _Sheet(W, H, back=(0, 0, 0))
        views = []                                   # along a row, what the camera computes for a spot grows by equal steps: ten times fewer operations
        for p in shots:
            c, sheet = p.camera, p.sheet
            parts = []
            for axis in (c.right, c.up, c.ahead):
                parts += [sum((start[i] - c.at[i]) * axis[i] for i in range(3)), sum(u[i] * axis[i] for i in range(3)) / W, sum(v[i] * axis[i] for i in range(3)) / H]
            views.append((p, sheet.px, sheet.w, sheet.h, c.zoom * sheet.w, c.zoom / c.tall * sheet.h, None if p.gain == (1.0, 1.0, 1.0) else p.gain, parts))
        for y in range(H):
            left = range(W)
            for p, px, wide, high, zw, zh, gain, (r0, ra, rb, t0, ta, tb, f0, fa, fb) in views:
                r, t, f = r0 + rb * (y + 0.5) + ra * 0.5, t0 + tb * (y + 0.5) + ta * 0.5, f0 + fb * (y + 0.5) + fa * 0.5
                still = []
                for x in left:
                    deep = f + fa * x
                    if deep >= 1e-3:
                        a, b = 0.5 * wide + zw * (r + ra * x) / deep, 0.5 * high - zh * (t + ta * x) / deep
                        if 0 <= a < wide and 0 <= b < high:
                            clear = True
                            if p.hide or build is not None:
                                spot = (a / wide, b / high)
                                q = tuple(start[i] + u[i] * (x + 0.5) / W + v[i] * (y + 0.5) / H for i in range(3))
                                clear = not p.hidden(*spot) and (build is None or self._clear(p, hits[p.name], q, spot, n))
                            if clear:
                                i, k = (y * W + x) * 4, (int(b) * wide + int(a)) * 4
                                pic.px[i:i + 3] = px[k:k + 3] if gain is None else bytes(int(min(255.0, px[k + j] * gain[j])) for j in range(3))
                                continue
                    still.append(x)
                left = still
                if not left:
                    break
        if not rule:
            return pic.save(out)
        edge = 26
        page = _Sheet(W + 2 * edge, H + 2 * edge)
        page.paste(pic, edge, edge)
        for k in range(int(w) + 1):
            page.line((edge + k * scale, edge), (edge + k * scale, edge + H), (255, 255, 255), 0.35)
            if k < int(w) and (scale >= 20 or k % 2 == 0):
                for y in (8, edge + H + 6):
                    page.text(edge + k * scale + max(1, scale // 2 - 4 * len(str(round(column(k))))), y, round(column(k)), (255, 230, 0))
        for k in range(int(h) + 1):
            page.line((edge, edge + k * scale), (edge + W, edge + k * scale), (255, 255, 255), 0.35)
            if k < int(h):
                for x in (3, edge + W + 3):
                    page.text(x, edge + k * scale + scale // 2 - 5, round(row(k)), (255, 230, 0))
        return page.save(out)

    def _hits(self, p: Photo, build: Build, width: int = 640):
        from .render.shot import shot
        w, h, _, owner = shot(build, p.camera, width, glass="solid")
        return w, h, owner

    @staticmethod
    def _clear(p, hits, q, s, n) -> bool:
        """Nothing of the build stands between the photo and this place."""
        w, h, owner = hits
        if not (0 <= s[0] < 1 and 0 <= s[1] < 1):
            return False
        hit = owner[int(s[1] * h) * w + int(s[0] * w)]
        if hit is None:
            return True
        c = hit[0]
        front = p.camera.deep((c[0] + 0.5, c[1] + 0.5, c[2] + 0.5))[2]
        return front > p.camera.deep(q)[2] - 1.6

    def cells(self, side: str, at: float, across, heights, build: Optional[Build] = None, apart: float = 9) -> Cells:
        """The same wall read block by block: `print(s.cells("south", 9, (0, 15), (0, 6)))` draws it with one letter per colour, and names blocks for each.
        apart: how different two colours must be to get two letters."""
        start, u, v, w, h = self._plane(side, at, across, heights)
        shots, n = self._views(start, u, v, _AWAY[side]), 7
        if not shots:
            raise ValueError("no photo shows this side")
        hits = {p.name: self._hits(p, build) for p in shots} if build is not None else {}
        found = {}
        for i in range(int(w)):
            for j in range(int(h)):
                column = round(min(across)) + i if side in ("south", "west", "up") else round(max(across)) - i - 1
                row = round(min(heights)) + j if side == "up" else round(max(heights)) - j - 1
                for p in shots:
                    spots = []
                    for k in range(n * n):
                        a, b = (i + (k % n + 0.5) / n) / w, (j + (k // n + 0.5) / n) / h
                        q = tuple(start[t] + u[t] * a + v[t] * b for t in range(3))
                        s = p.camera.see(q)
                        if s is not None and not p.hidden(*s) and (build is None or self._clear(p, hits[p.name], q, s, _AWAY[side])):
                            c = p.look(*s)
                            if c is not None:
                                spots.append(c)
                    if len(spots) > n * n // 2:
                        found[(column, row)] = _mean(spots)
                        break
        if not found:
            raise ValueError("no photo shows this side")
        columns = [round(min(across)) + i for i in range(int(w))]
        rows = [round(min(heights)) + j for j in range(int(h))]
        if side in ("north", "east"):                # as one sees it from outside
            columns.reverse()
        if side == "up":
            rows.reverse()
        return Cells(found, columns, rows, apart)

    def _looks(self, side, start, u, v, w, h, across, heights, build, only_cells=None) -> Dict[str, dict]:
        """{photo: {(across, y): what it shows of that block}}, each block on the photo that shows it best."""
        from . import texels
        n, size = _AWAY[side], texels.N + texels.N // 2
        shots = self._views(start, u, v, n)
        if not shots:
            raise ValueError("no photo shows this side")
        hits, looks = {p.name: self._hits(p, build) for p in shots} if build is not None else {}, {}
        for i in range(int(w)):
            for j in range(int(h)):
                column = round(min(across)) + i if side in ("south", "west", "up") else round(max(across)) - i - 1
                row = round(min(heights)) + j if side == "up" else round(max(heights)) - j - 1
                if only_cells is not None and (column, row) not in only_cells:
                    continue
                for p in shots:
                    pic = []
                    ends = [p.camera.see(tuple(start[t] + u[t] * (i + a) / w + v[t] * (j + b) / h for t in range(3))) for a, b in ((0, 0), (1, 0), (0, 1), (1, 1))]
                    if any(e is None for e in ends):
                        continue
                    wide = min(math.hypot((ends[a][0] - ends[b][0]) * p.sheet.w, (ends[a][1] - ends[b][1]) * p.sheet.h) for a, b in ((0, 1), (2, 3), (0, 2), (1, 3)))
                    if wide < 5:                     # too far, or seen too much from the side
                        continue
                    m = 2 if wide > 24 else 1
                    for k in range(size * size):
                        got = []
                        for e in range(m * m):
                            a = (i + (k % size - texels.N // 4 + (e % m + 0.5) / m) / texels.N) / w
                            b = (j + (k // size - texels.N // 4 + (e // m + 0.5) / m) / texels.N) / h
                            q = tuple(start[t] + u[t] * a + v[t] * b for t in range(3))
                            s = p.camera.see(q)
                            c = None if s is None or p.hidden(*s) or build is not None and not self._clear(p, hits[p.name], q, s, n) else p.look(*s)
                            if c is not None:
                                got.append(c)
                        pic.append(tuple(sum(c[t] for c in got) / len(got) for t in range(3)) if got else None)
                    look = texels.Look(pic, wide)
                    if look.known:
                        looks.setdefault(p.name, {})[(column, row)] = look
                        break
        return looks

    def lens(self, side: str, at: float, cells: Sequence[Tuple[int, int]], out: Optional[str] = None, build: Optional[Build] = None, only: Sequence[str] = (),
             sure: Optional[Dict[str, Sequence[Tuple[int, int]]]] = None, pack=None) -> "Lens":
        """One material of a wall under the magnifier (see `photos.lens`): cells [(across, y), ...] that your eyes say are the same block, 4 to 20 of them,
        bare, away from lamps and corners. sure: {block: cells} you know on the same wall, for the colour of the light."""
        from . import lens as _lens
        from .render.textures import TextureChain

        def pile(some):
            some = {tuple(c) for c in some}
            if not some:
                raise ValueError("cells: [(across, y), ...]")
            across, heights = (min(c[0] for c in some), max(c[0] for c in some) + 1), (min(c[1] for c in some), max(c[1] for c in some) + 1)
            found = self._looks(side, *self._plane(side, at, across, heights), across, heights, build, some)
            if not found:
                raise ValueError("no photo shows these blocks closely enough")
            return _lens.Pile(list(max(found.values(), key=len).values()))       # one photo: each has its own light
        got, (pack, real) = pile(cells), _textures(pack)
        r = _lens.Lens(_lens.rank(got, side, TextureChain(pack), pack, only, [(pile(c), b) for b, c in (sure or {}).items()]), got, "" if real else _FREE)
        if out:
            r.sheet(out)
        return r

    def blocks(self, side: str, at: float, across, heights, build: Optional[Build] = None, only: Sequence[str] = (), pack=None) -> "Named":
        """Screenshots only: the wall read block by block, each named by its texture, whatever the light. `print()` it; `.at(across, y)` is the block, `.doubts()` the cells to
        look at yourself. only: words the names must contain. Full blocks, doors, open trapdoors and glass are known; a stair or a fence is not: it gets the block it looks like.
        A pack of textures of the player: pack=."""
        from . import texels
        from .render.textures import TextureChain
        pack, real = _textures(pack)
        chain, (start, u, v, w, h) = TextureChain(pack), self._plane(side, at, across, heights)
        looks = self._looks(side, start, u, v, w, h, across, heights, build)
        if not looks:
            raise ValueError("no photo shows this side closely enough")
        known, found = texels.faces(side, chain, pack, only), {}
        for name, group in looks.items():            # each photo has its own light, the same on all the walls that look the same way
            size, hint = self._lights.get((name, side), (0, None))
            light: List[tuple] = []
            found.update(texels.name_all(group, known, hint, light))
            if len(group) > size and light:
                self._lights[(name, side)] = (len(group), light[0])
        columns = [round(min(across)) + i for i in range(int(w))]
        rows = [round(min(heights)) + j for j in range(int(h))]
        if side in ("north", "east"):
            columns.reverse()
        if side == "up":
            rows.reverse()
        return Named(found, columns, rows, side, at, "" if real else _FREE)

    def colour(self, name: str, spot: Tuple[float, float], around: float = 0.006) -> Tuple[float, float, float]:
        """The colour at a mark of a photo, for `match`."""
        p = self.photos[name]
        found = [p.look(spot[0] + i * around / 3, spot[1] + j * around / 3 / p.tall) for i in range(-3, 4) for j in range(-3, 4)]
        found = [c for c in found if c is not None]
        if not found:
            raise ValueError(f"{spot} is outside the photo")
        return _middle(found)

    def white(self, name: str, spot: Tuple[float, float], white: float = 225) -> None:
        """Tell the tool that this spot is white (or a neutral grey: white=128): it takes the light of the evening, of the shade or of the lamp out of the colours of this photo."""
        p = self.photos[name]
        p.gain = (1.0, 1.0, 1.0)
        c = self.colour(name, spot)
        if white / max(4.0, c[1]) > 2.6:
            raise ValueError(f"{name}: {spot} is dark, rgb {tuple(round(v) for v in c)}: that is not something white, look at it on a ruler() first")
        p.gain = tuple(min(6.0, white / max(4.0, v)) for v in c)

    # --- the build corrects the photos, the photos name the blocks ---
    def line_up(self, build: Build, width: int = 1280, pack=None) -> Dict[str, Optional[float]]:
        """Correct the cameras with the build so far: marks read by eye are some pixels off, a third of a block, too much to read a texture on a roof. Needs shapes
        in the right place and about half of the names right. Returns {photo: pixels it moved, at `width`}; None where the photo and the build do not
        agree: that camera stays as it was. Then `materials`; and `save` keeps the cameras."""
        from . import skins
        from .render.textures import TextureChain
        chain, out = TextureChain(_textures(pack)[0]), {}
        for p in self._ready():
            old = p.camera
            new = None if p.stood else skins.line_up(p, build, chain, width, self.fov is not None)
            out[p.name] = 0.0 if p.stood else None
            if new is not None:
                p.camera = new
                far = sorted(math.hypot((a[0] - b[0]) * width, (a[1] - b[1]) * width * new.tall) for c in list(build.blocks)[::max(1, len(build.blocks) // 300)]
                             for a, b in [(old.see(c), new.see(c))] if a and b and 0 <= b[0] < 1 and 0 <= b[1] < 1)
                out[p.name] = round(far[len(far) // 2], 1) if far else 0.0
        return out

    def materials(self, build: Build, cells=None, only: Sequence[str] = (), trust: float = 0.12, pack=None) -> "skins.Materials":
        """The material of every block of the build that the photos show large enough, stairs and slabs too: their shape is taken from the build, their name from the
        photos. For roofs, and to correct all the names of a first version at once: `s.line_up(b); m = s.materials(b); print(m); m.put(b)`.
        cells: only these [(x, y, z), ...]; only: words that the names must have; trust: how far a name of the build is
        kept when another is a little likelier, the more so as the photos confirm it elsewhere (0: never)."""
        from . import skins
        from .render.textures import TextureChain
        pack, real = _textures(pack)
        return skins.materials(self._ready(), build, TextureChain(pack), pack, cells, only, "" if real else _FREE, trust)

    # --- what is known, what is not ---
    def _faces(self, build: Build, width: int = 800) -> Dict[tuple, int]:
        """{(block, side): pixels} for all that the photos show of the build."""
        out: Dict[tuple, int] = {}
        for p in self._ready():
            w, h, owner = self._hits(p, build, width)
            for i, hit in enumerate(owner):
                if hit is not None and not (p.hide and p.hidden((i % w + 0.5) / w, (i // w + 0.5) / h)):
                    out[hit] = out.get(hit, 0) + 1
        return out

    def seen(self, build: Build, least: int = 3) -> Dict[tuple, int]:
        """The blocks of the build that at least one photo shows, and on how many pixels."""
        out: Dict[tuple, int] = {}
        for (p, _), n in self._faces(build).items():
            out[p] = out.get(p, 0) + n
        return {p: n for p, n in out.items() if n >= least}

    def only_seen(self, build: Build, held: bool = True) -> Build:
        """The build with nothing invented: only the blocks that a photo shows, with holes where none looks. held: and the blocks of your build that these hang on or
        stand on (the wall behind a sign or a ladder, the floor under a door), without which the game would drop them."""
        known = set(self.seen(build))
        for x, y, z in list(known):                  # both halves of a door, of a bed, of a tall plant
            n = block_id(build.blocks[(x, y, z)])
            for q in ((x, y + 1, z), (x, y - 1, z)):
                if n.endswith("_door") and block_id(build.blocks.get(q, AIR)) == n:
                    known.add(q)
        if held:
            from .physics import _drops, _lowest
            solid = {p: s for p, s in build.blocks.items() if s != AIR}
            low = _lowest(solid)
            own = {p for cells in _drops(solid, known & set(solid), low).values() for p in cells}         # what falls in the whole build too
            for _ in range(4):                       # a support may need one itself
                now, more = {p: solid[p] for p in known if p in solid}, set()
                hung = [p for p, s in now.items() if not block_id(s).endswith("leaves")]
                for x, y, z in {p for cells in _drops(now, hung, low).values() for p in cells} - own:
                    for d in ((0, -1, 0), (0, 0, -1), (0, 0, 1), (-1, 0, 0), (1, 0, 0), (0, 1, 0)):
                        q = (x + d[0], y + d[1], z + d[2])
                        if q not in solid or q in now:
                            continue
                        now[q] = solid[q]
                        still = _drops(now, [(x, y, z)], low)
                        del now[q]
                        if not still:
                            more.add(q)
                            break
                if not more:
                    break
                known |= more
        part = Build(f"{build.name} (seen)")
        part.blocks = {p: s for p, s in build.blocks.items() if p in known}
        part.texts = {p: t for p, t in getattr(build, "texts", {}).items() if p in known}
        return part

    def gaps(self, build: Build, area=None) -> Dict[str, int]:
        """What the photos show of each side of the build, in %: {"north": 0, "south": 97, "up": 60, ...}. What is near 0 is to be invented.
        area=(x0, z0, x1, z1): the building without its grounds."""
        from .study import _GROUND, _plant, _short
        faces = {f for f, n in self._faces(build).items() if n >= 3}
        any_side = {p for p, _ in faces}
        cells = [p for p, s in build.blocks.items() if s != AIR and _short(s) not in _GROUND and not _plant(_short(s)) and
                 (area is None or min(area[0], area[2]) <= p[0] <= max(area[0], area[2]) and min(area[1], area[3]) <= p[2] <= max(area[1], area[3]))]
        out = {}
        for k, side in enumerate(SIDES):
            if side == "down":
                continue
            n = _AWAY[side]
            axis = next(i for i in range(3) if n[i])
            first: Dict[tuple, tuple] = {}
            for p in cells:
                row = tuple(p[i] for i in range(3) if i != axis)
                if row not in first or p[axis] * n[axis] > first[row][axis] * n[axis]:
                    first[row] = p
            got = sum(1 for p in first.values() if (p in any_side if side == "up" else (p, k) in faces))
            out[side] = round(100 * got / len(first)) if first else 0
        return out

    # --- photo against build ---
    def trial(self, name: str, cells: Sequence[Tuple[int, int, int]], options: Dict[str, object], build: Optional[Build] = None, out: Optional[str] = None,
              width: int = 260, pack=None) -> List[Tuple[float, str]]:
        """Several blocks tried in the same place of one photo: [(difference, option), ...], the likeliest first. For what `blocks` does not know: stairs,
        slabs, signs, trapdoors. options: {name: block} or {name: {(dx, dy, dz): block}}, dx dy dz from each of the cells (`trims` makes the usual ones for
        a wall). Cells: a few alike, a whole band rather than one block. build: what stands around, already right: it gives the light. out: a picture of the
        photo followed by each option, to judge with your own eyes: when the first two are close, they decide."""
        from .render.shot import shot
        from .render.textures import TextureChain
        p, chain, cells = self._ready(name)[0], TextureChain(_textures(pack)[0]), [tuple(c) for c in cells]
        spots = [s for x, y, z in cells for i in (0, 1) for j in (0, 1) for k in (0, 1) for s in [p.camera.see((x + i, y + j, z + k))] if s]
        if not spots:
            raise ValueError("these cells are not on the photo")
        (u0, u1), (v0, v1) = ((min(s[i] for s in spots), max(s[i] for s in spots)) for i in (0, 1))
        du, dv = 0.12 * (u1 - u0) + 0.004, 0.12 * (v1 - v0) + 0.004
        box = (max(0.0, u0 - du), max(0.0, v0 - dv), min(1.0, u1 + du), min(1.0, v1 + dv))
        if box[2] - box[0] < 0.005 or box[3] - box[1] < 0.005:
            raise ValueError("these cells are not on the photo")
        width = max(60, min(width, int((box[2] - box[0]) * p.sheet.w * 1.2)))
        lo, hi = [min(c[i] for c in cells) - 4 for i in range(3)], [max(c[i] for c in cells) + 4 for i in range(3)]
        near = {c: s for c, s in (build.blocks if build else {}).items() if all(lo[i] <= c[i] <= hi[i] for i in range(3))}
        drawn, mine = {}, set(cells)
        for label, option in options.items():
            option = option if isinstance(option, dict) else {(0, 0, 0): option}
            b = Build("trial")
            b.blocks.update(near)
            for x, y, z in cells:
                b.blocks.pop((x, y, z), None)
                for (dx, dy, dz), state in option.items():
                    b.set(x + dx, y + dy, z + dz, state)
                    mine.add((x + dx, y + dy, z + dz))
            drawn[label] = shot(b, p.camera, width, chain, sky=(45, 42, 40), glass="dark", box=box)        # what shows through a gap is dark, as a room is
        w, h = next(iter(drawn.values()))[:2]
        px = bytearray(b"\xff" * (w * h * 4))
        for i in range(w * h):
            c = p.look(box[0] + (i % w + 0.5) / w * (box[2] - box[0]), box[1] + (i // w + 0.5) / h * (box[3] - box[1]))
            px[4 * i:4 * i + 3] = bytes(int(v) for v in (c or (0, 0, 0)))
        spot = [i for i in range(w * h) if any(d[3][i] and d[3][i][0] in mine for d in drawn.values()) and not p.hidden(box[0] + (i % w + 0.5) / w * (box[2] - box[0]), box[1] + (i // w + 0.5) / h * (box[3] - box[1]))]
        if len(spot) < 60:
            raise ValueError("these cells are too small, or hidden, on this photo")
        around = [i for i in range(w * h) if all(d[3][i] and d[3][i][0] not in mine for d in drawn.values())]
        few, found = spot[::max(1, len(spot) // 1500)], []

        def soft(v):
            """Blurred a little, as the photo is."""
            v = [(v[i - 1] + v[i] + v[i + 1]) / 3 if 0 < i % w < w - 1 else v[i] for i in range(w * h)]
            return [(v[i - w] + v[i] + v[i + w]) / 3 if w <= i < w * (h - 1) else v[i] for i in range(w * h)]

        seen = soft([sum(px[4 * i:4 * i + 3]) / 3 for i in range(w * h)])
        for label, (_, _, mx, _) in drawn.items():
            base = around if len(around) > 200 else spot
            gain = [sorted((px[4 * i + k] + 4) / (mx[4 * i + k] + 4) for i in base)[len(base) // 2] for k in range(3)]
            grey = soft([sum(min(255.0, mx[4 * i + k] * gain[k]) for k in range(3)) / 3 for i in range(w * h)])
            tone = [sum(px[4 * i + k] - min(255.0, mx[4 * i + k] * gain[k]) for i in spot) / len(spot) for k in range(3)]
            best = 1e9
            for dx in range(-3, 4):                  # a mark is never exact to the pixel
                for dy in range(-3, 4):
                    pairs = [(seen[i], grey[i + dy * w + dx]) for i in few if 0 <= i % w + dx < w and 0 <= i // w + dy < h]
                    if len(pairs) < 30:
                        continue
                    ma, mb = sum(q[0] for q in pairs) / len(pairs), sum(q[1] for q in pairs) / len(pairs)
                    va, vb = sum((q[0] - ma) ** 2 for q in pairs) / len(pairs), sum((q[1] - mb) ** 2 for q in pairs) / len(pairs)
                    both = sum((q[0] - ma) * (q[1] - mb) for q in pairs) / len(pairs)
                    best = min(best, 1 - (both + 2) / math.sqrt((va + 2) * (vb + 2)) + 0.006 * (abs(dx) + abs(dy)))
            best = 100 * best + 0.5 * sum(abs(t) for t in tone) / 3        # the pattern first (a video has little contrast), then the colour
            found.append((round(best, 1), label))
        found.sort()
        if out:
            shown = [("photo", px)] + [(f"{d} {label}", drawn[label][2]) for d, label in found]
            across = max(1, min(len(shown), 1000 // (w + 6)))
            page = _Sheet(across * (w + 6), (len(shown) + across - 1) // across * (h + 22))
            for i, (label, pic) in enumerate(shown):
                x, y = i % across * (w + 6), i // across * (h + 22)
                page.paste(_Sheet(w, h, pic), x, y + 18)
                page.text(x + 2, y + 2, label[:w // 8], size=1)
            page.save(out)
        return found

    def compare(self, build: Build, out: Optional[str] = None, width: int = 480, pack=None, apart: float = 24) -> dict:
        """Each photo beside the build seen from the same place. Returns {"score": share of the visible blocks whose colour agrees, 0 to 100,
        "notes": where they do not, by side and block, the largest first, "image"}. The light of each photo is taken into account: it is the
        differences from one block to the next that count. The picture shows photo, build, and the build's differences in red."""
        from .render.shot import shot
        from .render.textures import TextureChain
        chain, rows, wrong, good, total, empty = TextureChain(_textures(pack)[0]), [], {}, 0, 0, set()
        for p in self._ready():
            w, h, px, owner = shot(build, p.camera, width, chain, glass="dark")
            photo = _resized(p.sheet, (0, 0, 1, 1), width)
            if photo.h != h:                         # a rounding of the height
                photo.px = photo.px[:w * h * 4].ljust(w * h * 4, b"\xff")
                photo.h = h
            top = [tuple(photo.px[4 * i:4 * i + 3]) for i in range(0, w * max(1, h // 40), 3)]
            sky = _lab(_middle(top))                 # what is above the building, when it is even
            if sorted(_apart(sky, _lab(c)) for c in top[::7])[len(top[::7]) * 3 // 4] > 14:
                sky = None
            sums: Dict[tuple, list] = {}
            for i, hit in enumerate(owner):
                if hit is None or p.hide and p.hidden((i % w + 0.5) / w, (i // w + 0.5) / h):
                    continue
                t = sums.setdefault(hit, [0] * 7)
                j = 4 * i
                t[0] += 1
                for k in range(3):
                    t[1 + k] += photo.px[j + k]
                    t[4 + k] += px[j + k]
            cells = {hit: ([v / t[0] for v in t[1:4]], [v / t[0] for v in t[4:7]], t[0]) for hit, t in sums.items() if t[0] >= max(6, w * w // 40000)}
            light = {}
            for side in {hit[1] for hit in cells}:   # sun on one wall, shade on the other
                pairs = [c for hit, c in cells.items() if hit[1] == side]
                light[side] = [sorted((a[k] + 4) / (b[k] + 4) for a, b, _ in pairs)[len(pairs) // 2] for k in range(3)]
            bad = {}
            for hit, (a, b, n) in cells.items():
                g = light[hit[1]]
                if sky is not None and _apart(_lab(a), sky) < 9 and _apart(_lab(b), sky) > 15:
                    empty.add(hit)
                    d = 99.0
                else:
                    d = _apart(_lab([min(255, v / max(0.05, t)) for v, t in zip(a, g)]), _lab(b), 0.8)
                total += n
                if d < apart:
                    good += n
                else:
                    bad[hit] = d
                    wrong.setdefault(hit, []).append([min(255, v / max(0.05, t)) for v, t in zip(a, g)])
            diff = _Sheet(w, h, px)
            for i, hit in enumerate(owner):
                if hit in bad:
                    diff.dot(i % w, i // w, (255, 30, 30), 0.6)
            rows.append((photo, _Sheet(w, h, px), diff, p.name))
        notes = []
        for side in range(6):
            left = {hit[0] for hit in wrong if hit[1] == side}
            while left:
                group, todo = [], [left.pop()]
                while todo:
                    c = todo.pop()
                    group.append(c)
                    near = [q for q in left if max(abs(a - b) for a, b in zip(c, q)) <= 1]
                    left.difference_update(near)
                    todo += near
                if len(group) < 2:
                    continue
                colour = _middle([c for q in group for c in wrong[(q, side)]])
                lo, hi = tuple(min(q[i] for q in group) for i in range(3)), tuple(max(q[i] for q in group) for i in range(3))
                has = max((block_id(build.blocks[q])[10:] for q in group), key=[block_id(build.blocks[q])[10:] for q in group].count)
                shows = "the sky: the build is too big here" if 2 * sum((q, side) in empty for q in group) > len(group) else \
                    "something like " + ", ".join(match(colour, 3, pack=pack))
                notes.append((len(group), f"{SIDES[side]} side, {lo} to {hi}: the build has {has}, the photo {shows}"))
        notes = [t for _, t in sorted(notes, key=lambda t: -t[0])]
        if out:
            page = _Sheet(3 * width + 20, sum(r[0].h + 10 for r in rows))
            y = 0
            for photo, drawn, diff, name in rows:
                for k, s in enumerate((photo, drawn, diff)):
                    page.paste(s, k * (width + 10), y)
                page.text(6, y + 6, name)
                y += photo.h + 10
            page.save(out)
        return {"score": round(100 * good / total) if total else 0, "notes": notes, "image": out}
