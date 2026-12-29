"""The magnifier: which block is this wall made of? A few blocks of one material on a picture, laid over each other so that the noise goes and the pattern stays,
against every texture of the game made as soft as the picture. Used by photos.lens and photos.Shoot.lens."""
import math
from operator import mul
from typing import Dict, List, Optional, Sequence, Tuple

from . import texels

N, WIDE = texels.N, texels.N + texels.N // 2         # a block, and the block with a quarter more all round
_SOFT = (0.0, 0.6, 1.0, 1.5, 2.2)                    # how much a picture blurs, in sixteenths of a block
_VEILS = (0, 4, 8, 12, 16)                           # a video lifts the dark tones: the same grey over everything
_TINTS = (0.0, -0.1, -0.05, 0.05, 0.1, 0.15, 0.2, 0.3)  # torches are red and not blue, nights are blue and not red; no light is green or pink
_NO_WALL = ("glass", "_door", "_trapdoor", "_leaves", "grass_block", "dirt_path", "crafting_table", "furnace", "smoker", "loom", "target", "tnt", "lodestone", "glazed")
_RARE = ("_ore", "coral", "sponge", "ancient_debris", "raw_", "bulb", "netherite", "beacon", "sculk", "froglight", "barrel", "bookshelf", "hay_block", "mushroom", "glowstone")
PATTERN = 0.2                                        # what a pattern that has nothing in common weighs, against the colour
_READY: Dict[tuple, list] = {}


def _level(v: Sequence[Optional[float]], n: int, edge: int = 0) -> Optional[list]:
    """The pattern alone: without the mean, nor the slope of the light across the block. edge: a margin that is levelled too, but not measured, as
    something else may begin there."""
    known = [i for i, t in enumerate(v) if t is not None and edge <= i % n < n - edge and edge <= i // n < n - edge]
    if len(known) < (n - 2 * edge) ** 2 // 3:
        return None
    m, half = sum(v[i] for i in known) / len(known), (n - 1) / 2
    if m <= 0:
        return None
    w, slopes = {i: v[i] / m - 1 for i in known}, []
    for at in (lambda i: i % n - half, lambda i: i // n - half):
        slopes.append(sum(w[i] * at(i) for i in known) / sum(at(i) ** 2 for i in known))
    return [None if t is None else t / m - 1 - slopes[0] * (i % n - half) - slopes[1] * (i // n - half) for i, t in enumerate(v)]


def _alike(p, q) -> float:
    both = [(a, b) for a, b in zip(p, q) if a is not None and b is not None]
    if len(both) < N * N // 3:
        return -1.0
    ma, mb = sum(a for a, _ in both) / len(both), sum(b for _, b in both) / len(both)
    return sum((a - ma) * (b - mb) for a, b in both) / math.sqrt(sum((a - ma) ** 2 for a, _ in both) * sum((b - mb) ** 2 for _, b in both) + 1e-9)


def _part(v, dx: int, dy: int) -> list:
    pad = (WIDE - N) // 2
    return [t for j in range(N) for t in v[(j + pad + dy) * WIDE + pad + dx:(j + pad + dy) * WIDE + pad + dx + N]]


def _median(v) -> float:
    v = sorted(v)
    return 0.0 if not v else (v[(len(v) - 1) // 2] + v[len(v) // 2]) / 2


class Pile:
    """Several blocks of one material, laid over each other: `light`, the pattern with its margin, and `mean`, the colour."""

    def __init__(self, looks: Sequence[texels.Look]):
        cells = [(f, v) for v in looks if v.known for f in [_level(v.fine, WIDE, (WIDE - N) // 2)] if f]
        if not cells:
            raise ValueError("nothing to read there")
        spots = [(0, 0)] * len(cells)
        middle = [_median([t for t in col if t is not None]) for col in zip(*(_part(f, 0, 0) for f, _ in cells))]
        near = [1.0] * len(cells)
        for _ in range(3 if len(cells) > 1 else 0):  # a corner is never read to the pixel: each block moves a little until they agree
            found = [max(((_alike(_part(f, dx, dy), middle) - 0.02 * (abs(dx) + abs(dy)), dx, dy) for dx in range(-3, 4) for dy in range(-3, 4)), key=lambda t: t[0]) for f, _ in cells]
            near, spots = [t[0] for t in found], [t[1:] for t in found]
            middle = [_median([t for t in col if t is not None]) for col in zip(*(_part(f, *s) for (f, _), s in zip(cells, spots)))]
        good = sorted(range(len(cells)), key=lambda i: -near[i])[:max(1, math.ceil(0.75 * len(cells)))]      # one with a lamp or a shadow on it does not count
        self.count = len(good)
        self.light = []
        for j in range(WIDE):
            for i in range(WIDE):
                at = [(j + spots[k][1], i + spots[k][0], cells[k][0]) for k in good]
                self.light.append(_median([f[y * WIDE + x] for y, x, f in at if 0 <= x < WIDE and 0 <= y < WIDE and f[y * WIDE + x] is not None]))
        self.mean = tuple(_median([cells[k][1].mean[i] for k in good]) for i in range(3))


def _blurred(v: Sequence[float], s: float) -> list:
    """A texture that goes on with itself, out of focus."""
    if not s:
        return list(v)
    r = math.ceil(2 * s)
    w = [math.exp(-k * k / (2 * s * s)) for k in range(-r, r + 1)]
    w = [t / sum(w) for t in w]
    rows = [sum(w[k + r] * v[j * N + (i + k) % N] for k in range(-r, r + 1)) for j in range(N) for i in range(N)]
    return [sum(w[k + r] * rows[(j + k) % N * N + i] for k in range(-r, r + 1)) for j in range(N) for i in range(N)]


def _ready(side: str, chain, key) -> list:
    if (key, side) not in _READY:
        out = []
        for f in texels.faces(side, chain, key):
            if None in f.fine or any(w in f.name for w in _NO_WALL):
                continue
            soft = [_level([1 + t for t in _blurred([t - 1 for t in f.fine], s)], N) for s in _SOFT]
            out.append((f, [(v, sum(map(mul, v, v)) / (N * N)) for v in soft]))
            for _ in range(3 if side == "up" else 0):                         # nobody knows where north lies on a picture: a top may be turned
                soft = [[v[(N - 1 - i % N) * N + i // N] for i in range(N * N)] for v in soft]
                out.append((f, [(v, sum(map(mul, v, v)) / (N * N)) for v in soft]))
        _READY[(key, side)] = out
    return _READY[(key, side)]


def _shift(mean, veil, face) -> list:
    seen = texels._tone([max(1.0, v - veil) for v in mean])
    return [p - q for p, q in zip(seen, face.tone)]


def _colour(pile: Pile, face, sure: Sequence[Tuple[Pile, object]]) -> float:
    """How far the colour is, once a likely light and the grey veil of a video are taken away. sure: blocks one knows in the same light."""
    best = 9.0
    for veil in _VEILS:
        if veil > 0.6 * min(pile.mean):
            break
        bright, red, blue = _shift(pile.mean, veil, face)
        if sure:
            there = [_shift(p.mean, veil, f) for p, f in sure]
            b0, r0, u0 = (sum(t[i] for t in there) / len(there) for i in range(3))
            d = abs(red - r0) + abs(blue - u0) + 0.3 * max(0.0, abs(bright - b0) - 0.1)
        else:
            d = min(abs(red - k) + abs(blue + 1.5 * k) + abs(k) for k in _TINTS) + 0.3 * max(0.0, bright - 0.1, -bright - 1.2)
        best = min(best, d + 0.002 * veil)
    return best


def _pattern(pile: Pile, soft, floor: float = 4e-4) -> Tuple[float, float, float]:
    """(difference of the pattern, 0 to 2; blur that fits best; how pale it is on the picture)."""
    best = (9.0, 0.0, 1.0)
    for s, (v, much) in zip(_SOFT, soft):
        for seen, all_ in pile.parts:
            both = sum(map(mul, seen, v)) / (N * N)
            d = 1 - (both + floor) / math.sqrt((all_ + floor) * (much + floor))
            if d < best[0]:
                best = d, s, both / much if much > 1e-7 else 1.0
    return best


def rank(pile: Pile, side: str, chain, key, only: Sequence[str] = (), sure: Sequence[Tuple[Pile, str]] = ()) -> List[tuple]:
    """[(doubt, block, blur, paleness, face, difference of the pattern)], the likeliest first, one line per block."""
    known = _ready(side, chain, key)
    pile.parts = []
    for dx in range(-2, 3):
        for dy in range(-2, 3):
            v = _level([1 + t for t in _part(pile.light, dx, dy)], N)
            pile.parts.append((v, sum(map(mul, v, v)) / (N * N)))
    lit = []
    for p, name in sure:
        f = next((f for f, _ in known if f.name.split("[")[0] == name.split("[")[0]), None)
        if f is None:
            raise ValueError(f"sure: {name} is not a full block")
        lit.append((p, f))
    out: Dict[str, tuple] = {}
    for f, soft in known:
        if only and not any(w in f.name for w in only):
            continue
        d, blur, pale = _pattern(pile, soft)
        rare = 0.03 if any(w in f.name for w in _RARE) else 0.0                # hardly anyone builds a wall of them
        row = (PATTERN * d + _colour(pile, f, lit) + rare, f.name, blur, max(0.3, min(1.2, pale)), f, d)
        base = f.name.split("[")[0]
        if base not in out or row[0] < out[base][0]:
            out[base] = row
    return sorted(out.values(), key=lambda r: r[:2])


def flat(corners: Sequence[Tuple[float, float]]):
    """From the unit square to four corners of a picture (top left, top right, bottom right, bottom left), in perspective: a function (a, b) -> (u, v)."""
    (x0, y0), (x1, y1), (x2, y2), (x3, y3) = corners
    dx1, dx2, dx3, dy1, dy2, dy3 = x1 - x2, x3 - x2, x0 - x1 + x2 - x3, y1 - y2, y3 - y2, y0 - y1 + y2 - y3
    det = dx1 * dy2 - dx2 * dy1
    if abs(det) < 1e-12:
        raise ValueError("the four corners are on one line")
    g, h = (dx3 * dy2 - dx2 * dy3) / det, (dx1 * dy3 - dx3 * dy1) / det
    a, b, d, e = x1 - x0 + g * x1, x3 - x0 + h * x3, y1 - y0 + g * y1, y3 - y0 + h * y3

    def at(s: float, t: float) -> Tuple[float, float]:
        k = g * s + h * t + 1
        return (a * s + b * t + x0) / k, (d * s + e * t + y0) / k
    return at


def looks(sheet, corners, across: int, down: int) -> List[texels.Look]:
    """The blocks of a flat part of a picture, one by one."""
    if len(corners) == 4 and not hasattr(corners[0], "__len__"):
        x0, y0, x1, y1 = corners
        corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    if len(corners) != 4 or across < 1 or down < 1:
        raise ValueError("corners: (left, top, right, bottom), or the four corners from the top left one, clockwise; then how many blocks across and down")
    at, out = flat(corners), []
    for j in range(down):
        for i in range(across):
            ends = [at((i + a) / across, (j + b) / down) for a, b in ((0, 0), (1, 0), (0, 1), (1, 1))]
            wide = min(math.hypot((ends[p][0] - ends[q][0]) * sheet.w, (ends[p][1] - ends[q][1]) * sheet.h) for p, q in ((0, 1), (2, 3), (0, 2), (1, 3)))
            if wide < 7:
                raise ValueError(f"{wide:.0f} pixels for a block: nothing can be read. Take a closer image, or count the blocks again")
            m, pic = 2 if wide > 24 else 1, []
            for k in range(WIDE * WIDE):
                got = []
                for e in range(m * m):
                    u, v = at((i + (k % WIDE - N // 4 + (e % m + 0.5) / m) / N) / across, (j + (k // WIDE - N // 4 + (e // m + 0.5) / m) / N) / down)
                    if 0 <= u < 1 and 0 <= v < 1:
                        o = (int(v * sheet.h) * sheet.w + int(u * sheet.w)) * 4
                        got.append(sheet.px[o:o + 3])
                pic.append(tuple(sum(c[t] for c in got) / len(got) for t in range(3)) if got else None)
            out.append(texels.Look(pic, wide))
    return out


class Lens:
    """What a material may be, the likeliest first. `best`, `names(3)`; `sure` is False when the user should be asked: `question()`."""

    def __init__(self, rows: List[tuple], pile: Pile, note: str = ""):
        if not rows:
            raise ValueError("only: no full block has these words in its name")
        self.found = [(round(r[0], 3), r[1]) for r in rows]
        self.rows, self.pile, self.pattern, self.note = rows, pile, rows[0][5], note

    @property
    def best(self) -> str:
        return self.found[0][1]

    def names(self, n: int = 5) -> List[str]:
        return [b.split("[")[0] for _, b in self.found[:n]]

    @property
    def _close(self) -> List[str]:
        return [b.split("[")[0] for d, b in self.found[:4] if d < self.found[0][0] + 0.025]

    @property
    def sure(self) -> bool:
        """The pattern fits, no other block is near, and there was enough to read: on walls of real videos, no wrong name passed these three."""
        return not self.note and self.found[0][0] < 0.15 and self.pattern < 0.25 and self.pile.count >= 3 and len(self._close) == 1

    def question(self) -> str:
        """What to ask the user when two blocks are too close."""
        return "Is it " + " or ".join(self._close if len(self._close) > 1 else self.names(3)) + "?"

    def __str__(self) -> str:
        said = "sure" if self.sure else "not sure, look at the sheet or ask: " + self.question()
        return "\n".join(([self.note] if self.note else []) + [f"{self.pile.count} blocks read, {said}"] + [f"{i + 1:2d}. {d:.3f} {b}" for i, (d, b) in enumerate(self.found[:10])])

    def sheet(self, out: str, n: int = 10, size: int = 144) -> str:
        """The picture of the material, then the n likeliest blocks: above as this picture would show them, below as the game draws them."""
        from .photos import _Sheet
        across, gap = 6, 26
        shown = self.rows[:n]
        page = _Sheet(across * (size + 8), (1 + len(shown) + across - 1) // across * (2 * size + gap + 8))
        gain = max(1.0, min(4.0, 130 / max(20.0, texels._light(self.pile.mean))))
        mean = [t * gain for t in self.pile.mean]

        def tile(values, colours, x0, y0):
            """Three by three blocks."""
            step = size // 48
            for y in range(48 * step):
                for x in range(48 * step):
                    k = y // step % N * N + x // step % N
                    c = colours[k] if colours else [t * values[k] for t in mean]
                    page.px[((y0 + y) * page.w + x0 + x) * 4:((y0 + y) * page.w + x0 + x) * 4 + 3] = bytes(int(max(0, min(255, t))) for t in c)
        seen = [1 + t for t in self.pile.parts[len(self.pile.parts) // 2][0]]
        page.text(3, 5, "the picture", (255, 230, 0), size=2)
        tile(seen, None, 0, gap)
        for i, (d, name, blur, pale, face, _) in enumerate(shown):
            x, y = (i + 1) % across * (size + 8), (i + 1) // across * (2 * size + gap + 8)
            words = name.replace("_", " ").replace("[axis=", " ").replace("]", "")
            page.text(x + 1, y + 2, f"{i + 1} {words[:33]}", size=1)
            page.text(x + 1, y + 12, f"{d:.2f}", size=1)
            tile([1 + pale * (t - 1) for t in _blurred(face.fine, blur)], None, x, y + gap)
            tile(None, face.pic, x, y + gap + size + 2)
        return page.save(out)
