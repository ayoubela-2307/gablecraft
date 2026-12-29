"""The shapes of a build are right, its materials are not yet: line the photos up with it, then read every block it shows, stairs and slabs too.
Used by photos.Shoot.line_up and photos.Shoot.materials."""
import math
import random
from operator import mul
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from . import lens, texels
from .blockstate import parse_state
from .camera import Camera, _solve
from .families import all_families
from .render.models import model_for
from .render.quads import FACES

N = texels.N
_AXIS = {"up": (1, 1), "down": (1, 0), "north": (2, 0), "south": (2, 1), "east": (0, 1), "west": (0, 0)}      # (axis, on its far side)
_KEEP = (5.0, 5.0, 2.0, 0.05, 3.0, 3.0, 3.0)         # how far a camera may move from the marks: degrees, share of the zoom, blocks
_STEP = (0.01, 0.01, 0.01, 1e-4, 0.01, 0.01, 0.01)


# --- lining up -----------------------------------------------------------------------------------
def _boxes(state: str, chain) -> list:
    return [([v / 16 for v in b.frm], [v / 16 for v in b.to]) for b in model_for(state, chain) or [] if not b.geo]


def _grain(px, w: int, h: int, r: int = 4) -> List[List[float]]:
    """The picture in grey without its slow changes of light, at half its size."""
    grey = [[0.0] * (w // 2) for _ in range(h // 2)]
    for y in range(h // 2):
        a, b, row = 8 * y * w, 8 * y * w + 4 * w, grey[y]
        for x in range(w // 2):
            i, j = a + 8 * x, b + 8 * x
            row[x] = 0.075 * (px[i] + px[i + 4] + px[j] + px[j + 4]) + 0.1475 * (px[i + 1] + px[i + 5] + px[j + 1] + px[j + 5]) + 0.0275 * (px[i + 2] + px[i + 6] + px[j + 2] + px[j + 6])
    w, h = w // 2, h // 2
    table = _sums(grey)
    out = []
    for y in range(h):
        y0, y1, row = max(0, y - r), min(h, y + r + 1), []
        for x in range(w):
            x0, x1 = max(0, x - r), min(w, x + r + 1)
            row.append(grey[y][x] - (table[y1][x1] - table[y0][x1] - table[y1][x0] + table[y0][x0]) / ((y1 - y0) * (x1 - x0)))
        out.append(row)
    return out


def _sums(rows) -> List[List[float]]:
    out = [[0.0] * (len(rows[0]) + 1)]
    for row in rows:
        t, line = 0.0, [0.0]
        for v, above in zip(row, out[-1][1:]):
            t += v
            line.append(t + above)
        out.append(line)
    return out


def _where(patch, area, plain, square) -> Optional[Tuple[float, float, float]]:
    """(right, down, likeness) of the patch in the picture, None when it is nowhere, or at two places. area: (picture, x0, y0, x1, y1) where its corner may be."""
    pic, x0, y0, x1, y1 = area
    ph, pw = len(patch), len(patch[0])
    n = ph * pw
    mean = sum(map(sum, patch)) / n
    patch = [[v - mean for v in row] for row in patch]
    much, found = sum(v * v for row in patch for v in row), {}
    for y in range(y0, y1 + 1):
        lines = list(zip(patch, pic[y:y + ph]))
        up, down, up2, down2 = plain[y], plain[y + ph], square[y], square[y + ph]
        for x in range(x0, x1 + 1):
            t, end = 0.0, x + pw
            for p, q in lines:
                t += sum(map(mul, p, q[x:end]))
            s = down[end] - up[end] - down[x] + up[x]
            var = down2[end] - up2[end] - down2[x] + up2[x] - s * s / n
            found[(x, y)] = t / math.sqrt(max(var, 0.01 * n) * much + 1e-9)
    (x, y), top = max(found.items(), key=lambda t: t[1])
    if top < 0.3 or top - max((v for (a, b), v in found.items() if abs(a - x) > 2 or abs(b - y) > 2), default=0) < 0.03:
        return None

    def between(a, b):                               # the top lies between two steps
        a, b = found.get(a), found.get(b)
        if a is None or b is None or a + b >= 2 * top - 1e-9:
            return 0.0
        return max(-0.5, min(0.5, 0.5 * (b - a) / (2 * top - a - b)))
    return x + between((x - 1, y), (x + 1, y)), y + between((x, y - 1), (x, y + 1)), top


def _hit(camera: Camera, ray, cell, boxes) -> Optional[tuple]:
    """Where a line of sight meets a block."""
    best = None
    for frm, to in boxes:
        near, far = 0.0, 1e9
        for i in range(3):
            lo, hi = cell[i] + frm[i] - camera.at[i], cell[i] + to[i] - camera.at[i]
            if abs(ray[i]) < 1e-9:
                if lo > 0 or hi < 0:
                    near = 1e9
                continue
            a, b = sorted((lo / ray[i], hi / ray[i]))
            near, far = max(near, a), min(far, b)
        if near < far and (best is None or near < best):
            best = near
    return None if best is None else tuple(p + best * r for p, r in zip(camera.at, ray))


def _camera(x, tall: float) -> Camera:
    return Camera(x[0], x[1], x[2], math.exp(x[3]), tuple(x[4:7]), tall)


def _miss(cam: Camera, place, spot, w: int) -> Tuple[float, float]:
    s = cam.see(place)
    return (99.0, 99.0) if s is None else ((spot[0] - s[0]) * w, (spot[1] - s[1]) * w * cam.tall)


def _fit(x0, pairs, tall: float, w: int, keep, rounds: int):
    """The camera nearest to x0 that sees the places where the picture shows them."""
    x = list(x0)
    for _ in range(rounds):
        base = [v for q, s in pairs for v in _miss(_camera(x, tall), q, s, w)]
        cols = []
        for j in range(7):
            y = x[:]
            y[j] += _STEP[j]
            cam = _camera(y, tall)
            cols.append([(a - b) / _STEP[j] for a, b in zip(base, (v for q, s in pairs for v in _miss(cam, q, s, w)))])
        m = [[sum(map(mul, a, b)) for b in cols] for a in cols]
        v = [sum(map(mul, a, base)) for a in cols]
        for j in range(7):
            m[j][j] += 0.2 / keep[j] ** 2
            v[j] -= 0.2 / keep[j] ** 2 * (x[j] - x0[j])
        step = _solve(m, v)
        if step is None:
            return None
        x = [a + b for a, b in zip(x, step)]
        if not (abs(x[3]) < 4 and abs(x[1]) < 95):
            return None
    return x


def _part(cam: Camera, build, w: int) -> Tuple[tuple, float]:
    """(the part of the picture where the build shows, how wide its blocks are there, on a picture w wide)."""
    spots, sizes = [], []
    for c in list(build.blocks)[::max(1, len(build.blocks) // 600)]:
        s, z = cam.see(c), cam.deep(c)[2]
        if s and -0.1 < s[0] < 1.1 and -0.1 < s[1] < 1.1:
            spots.append(s)
            sizes.append(cam.zoom / z * w)
    if len(spots) < 5:
        return (0.0, 0.0, 1.0, 1.0), 0.0
    (u0, u1), (v0, v1) = ((max(0.0, min(s[i] for s in spots) - 0.03), min(1.0, max(s[i] for s in spots) + 0.03)) for i in (0, 1))
    return (u0, v0, u1, v1), _middle(sizes)


def _pairs(photo, cam: Camera, build, chain, w: int, box, size: int, far: int, solid: dict) -> list:
    """[(a place of the build, where the photo shows it)]: pieces of a drawing of the build, looked for on the photo."""
    from .photos import _resized
    from .render.shot import shot
    wide = int(w * (box[2] - box[0])) // 2 * 2
    _, h, px, owner = shot(build, cam, wide, chain, box=box)
    seen = _resized(photo.sheet, box, wide)
    pic, mine, places, out = _grain(seen.px, wide, seen.h), _grain(px, wide, h), [], []
    plain, square = _sums(pic), _sums([[v * v for v in row] for row in pic])
    high, half = min(len(mine), len(pic)), wide // 2

    def spot(x, y):
        return box[0] + (2 * x + 0.5) / wide * (box[2] - box[0]), box[1] + (2 * y + 0.5) / h * (box[3] - box[1])
    for y in range(size // 2, high - size // 2, size // 2):
        for x in range(size // 2, half - size // 2, size // 2):
            hit = owner[2 * y * wide + 2 * x]
            if hit is None or photo.hidden(*spot(x, y)):
                continue
            patch = [row[x - size // 2:x + size // 2] for row in mine[y - size // 2:y + size // 2]]
            if sum(v * v for row in patch for v in row) > 6 * size ** 2:             # not a bare surface: there is something to recognise
                places.append((x, y, hit[0], patch))
    for x, y, cell, patch in places[::max(1, math.ceil(len(places) / 110))]:
        a, b = x - size // 2, y - size // 2
        got = _where(patch, (pic, max(0, a - far), max(0, b - far), min(half - size, a + far), min(high - size, b + far)), plain, square)
        if got is None:
            continue
        state = build.blocks[cell]
        if state not in solid:
            solid[state] = _boxes(state, chain)
        q = _hit(cam, cam.ray(*spot(x, y)), cell, solid[state])
        if q is not None:
            out.append((q, spot(x + got[0] - a, y + got[1] - b)))
    return out


def line_up(photo, build, chain, width: int = 1280, known_zoom: bool = False) -> Optional[Camera]:
    """The camera corrected by what the build looks like. None: they do not agree."""
    cam, w, solid = photo.camera, min(width, photo.sheet.w), {}
    keep, r = _KEEP[:3] + (0.003 if known_zoom else 0.05,) + _KEEP[4:], random.Random(1)
    for size, far, near in ((36, 24, 4.0), (24, 8, 1.6)):
        box, block = _part(cam, build, w)
        if size == 24 and block:                     # closer the second time: a block 18 pixels wide, if the photo is that sharp
            w = int(max(w, min(photo.sheet.w, w * 18 / block)))
        pairs = _pairs(photo, cam, build, chain, w, box, size, far, solid)
        if len(pairs) < 10:
            return None
        x0, best = [cam.yaw, cam.pitch, cam.roll, math.log(cam.zoom), *cam.at], []
        for _ in range(250):
            x1 = _fit(x0, r.sample(pairs, 5), cam.tall, w, keep, 3)
            if x1 is None:
                continue
            c = _camera(x1, cam.tall)
            agree = [p for p in pairs if math.hypot(*_miss(c, *p, w)) < near]
            if len(agree) > len(best):
                best = agree
                if len(best) > 0.9 * len(pairs):
                    break
        for _ in range(3):
            if len(best) < max(10, 0.6 * len(pairs)):
                return None                          # pieces that go each their own way: the build is not what the photo shows
            x1 = _fit(x0, best, cam.tall, w, keep, 6)
            if x1 is None:
                return None
            c = _camera(x1, cam.tall)
            best = [p for p in pairs if math.hypot(*_miss(c, *p, w)) < near]
        cam = c
    return cam


# --- reading -------------------------------------------------------------------------------------
class _Seen:
    """One face of one block on one photo: its colours on the texture's own grid, None where something hides it."""

    def __init__(self, photo: str, cell, side: str, wide: float, pic):
        self.photo, self.cell, self.side, self.wide, self.pic = photo, cell, side, wide, pic
        known = [i for i, c in enumerate(pic) if c is not None]
        self.n = len(known)
        self.mean = tuple(sum(pic[i][j] for i in known) / self.n for j in range(3))
        self.logs = tuple(math.log(v + 8) for v in self.mean)
        self.weight = self.n / (N * N) * min(wide, 40.0) / 40
        half = (N - 1) / 2
        grey = {i: texels._light(pic[i]) for i in known}
        basis = []
        for f in (lambda i: 1.0, lambda i: i % N - half, lambda i: i // N - half):   # without the mean, nor the slope of the light
            v = {i: f(i) for i in known}
            for b in basis:
                k = sum(v[i] * b[i] for i in known)
                v = {i: v[i] - k * b[i] for i in known}
            size = math.sqrt(sum(t * t for t in v.values()))
            if size > 1e-6:
                basis.append({i: t / size for i, t in v.items()})
        for b in basis:
            k = sum(grey[i] * b[i] for i in known)
            grey = {i: grey[i] - k * b[i] for i in known}
        self.grey = [grey.get(i, 0.0) for i in range(N * N)]
        self.much = sum(v * v for v in self.grey) + 0.8 ** 2 * self.n
        self.mask = None if self.n == N * N else [1.0 if c is not None else 0.0 for c in pic]

    def alike(self, t: "_Tile") -> float:
        """1: the same pattern; 0: nothing in common."""
        both = sum(map(mul, self.grey, t.v))
        if self.mask is None:
            much = t.much
        else:
            s = sum(map(mul, self.mask, t.v))
            much = sum(map(mul, self.mask, t.square)) - s * s / self.n
        return both / math.sqrt((max(0.0, much) + self.n * (0.02 * t.light) ** 2) * self.much)


class _Tile:
    """A texture as a picture shows it: blurred, moved a little, without its mean."""

    def __init__(self, v: Sequence[float]):
        self.light = sum(v) / len(v)
        self.v = [t - self.light for t in v]
        self.square = [t * t for t in self.v]
        self.much = sum(self.square)


class _Skin:
    """One texture that a face may have."""

    def __init__(self, name: str, pic):
        self.name, self.pic, self.grey = name, pic, [texels._light(c) for c in pic]
        self.mean = tuple(sum(c[j] for c in pic) / len(pic) for j in range(3))
        self.tone = texels._tone(self.mean)
        self.rare = 0.03 if any(w in name for w in lens._RARE) else 0.0
        self._tiles: Dict[tuple, _Tile] = {}
        self.under: Dict[tuple, tuple] = {}

    def tile(self, blur: float, dx: int = 0, dy: int = 0) -> _Tile:
        if (blur, dx, dy) not in self._tiles:
            v = self.tile(blur) if dx or dy else None
            soft = [t + v.light for t in v.v] if v else lens._blurred(self.grey, blur)
            self._tiles[(blur, dx, dy)] = _Tile([soft[(j + dy) % N * N + (i + dx) % N] for j in range(N) for i in range(N)] if v else soft)
        return self._tiles[(blur, dx, dy)]


_SKINS: Dict[tuple, List[_Skin]] = {}
_BLURS = (0.6, 1.0, 1.5, 2.2)


def _turned(pic, turn: int) -> list:
    for _ in range(turn):
        pic = [pic[(N - 1 - i % N) * N + i // N] for i in range(N * N)]
    return pic


def _skins(shape: str, side: str, chain, key) -> List[_Skin]:
    """Every material that exists in this shape, seen from this side."""
    if (key, shape, side) not in _SKINS:
        out = []
        if shape == "full":
            out = [_Skin(f.name, f.pic) for f, _ in lens._ready(side, chain, key)]
        else:
            names = {n[:-5] for s in chain.sources for n in s.list("blockstates") if n.endswith(shape + ".json")}
            for f in all_families():                 # the free textures come without a list of blocks
                name = getattr(f, shape[1:])
                names |= {name[10:]} if name else set()
            for n in sorted(names):
                if n.startswith(("waxed_", "petrified_")):
                    continue
                whole = "[type=double]" if shape == "_slab" else f"[facing={'north' if side == 'up' else side},half=top,shape=straight]"      # its flat back
                pic = texels.face(n + whole, side, chain)
                if pic and None not in pic:
                    out.append(_Skin(n, pic))
        _SKINS[(key, shape, side)] = out
    return _SKINS[(key, shape, side)]


def shape_of(state: str) -> Optional[str]:
    """What the block can be exchanged with."""
    from .stock import _shape
    name = parse_state(state)[0].partition(":")[2]
    if name.endswith(("_stairs", "_slab")):
        return "_stairs" if name.endswith("_stairs") else "_slab"
    return "full" if _shape(name) in ("full", "_log") and not any(w in name for w in lens._NO_WALL) else None


def _depths(state: str, side: str, chain) -> List[Optional[float]]:
    """How far behind the side of its cell the surface of the block lies, for each point of the texture."""
    start, right, down = texels._frame(side)
    axis, far = _AXIS[side]
    boxes, out = _boxes(state, chain), []
    for k in range(N * N):
        a, b = (k % N + 0.5) / N, (k // N + 0.5) / N
        p, best = [start[i] + right[i] * a + down[i] * b for i in range(3)], None
        for frm, to in boxes:
            if all(frm[i] <= p[i] <= to[i] for i in range(3) if i != axis):
                d = 1 - to[axis] if far else frm[axis]
                best = d if best is None else min(best, d)
        out.append(best)
    return out


def _read(photo, build, wanted, chain, least: float = 7) -> List[_Seen]:
    """Every face of the wanted blocks that the photo shows large enough."""
    from .render.shot import shot
    cam, sheet = photo.camera, photo.sheet
    w, h, _, owner = shot(build, cam, min(1280, max(640, sheet.w)), glass="solid")
    count: Dict[tuple, int] = {}
    for hit in owner:
        if hit is not None and hit[0] in wanted:
            count[hit] = count.get(hit, 0) + 1
    deep, out = {}, []
    for hit, n in count.items():
        cell, side = hit[0], FACES[hit[1]]
        if side == "down" or n < 25:
            continue
        state = build.blocks[cell]
        if (state, side) not in deep:
            deep[(state, side)] = _depths(state, side, chain)
        start, right, down = texels._frame(side)
        axis, far = _AXIS[side]
        ends = [cam.see(tuple(cell[i] + start[i] + right[i] * a + down[i] * b for i in range(3))) for a, b in ((0, 0), (1, 0), (0, 1), (1, 1))]
        if any(e is None for e in ends):
            continue
        wide = min(math.hypot((ends[p][0] - ends[q][0]) * sheet.w, (ends[p][1] - ends[q][1]) * sheet.h) for p, q in ((0, 1), (2, 3), (0, 2), (1, 3)))
        if wide < least:
            continue
        o = cam.deep(tuple(cell[i] + start[i] for i in range(3)))
        r, d, back = (tuple(sum(map(mul, v, k)) for k in (cam.right, cam.up, cam.ahead)) for v in (right, down, tuple((-1 if far else 1) * (i == axis) for i in range(3))))
        fine, pic, known = 1 if wide < 16 else 2, [], 0
        (ox, oy, oz), (rx, ry, rz), (dx, dy, dz), (bx, by, bz) = o, r, d, back
        for k in range(N * N):
            depth, got = deep[(state, side)][k], []
            for e in range(fine * fine if depth is not None else 0):
                a, b = (k % N + (e % fine + 0.5) / fine) / N, (k // N + (e // fine + 0.5) / fine) / N
                x, y, z = ox + a * rx + b * dx + depth * bx, oy + a * ry + b * dy + depth * by, oz + a * rz + b * dz + depth * bz
                u, v = 0.5 + cam.zoom * x / z, 0.5 - cam.zoom * y / z / cam.tall
                if not (0 <= u < 1 and 0 <= v < 1) or owner[int(v * h) * w + int(u * w)] != hit or photo.hide and photo.hidden(u, v):
                    continue
                if wide < 16:                        # few pixels for a block: between them
                    x, y = max(0.0, u * sheet.w - 0.5), max(0.0, v * sheet.h - 0.5)
                    i, j = min(int(x), sheet.w - 2), min(int(y), sheet.h - 2)
                    x, y, t = x - i, y - j, 4 * (j * sheet.w + i)
                    q, px = t + 4 * sheet.w, sheet.px
                    got.append([(px[t + c] * (1 - x) + px[t + 4 + c] * x) * (1 - y) + (px[q + c] * (1 - x) + px[q + 4 + c] * x) * y for c in range(3)])
                else:
                    t = 4 * (int(v * sheet.h) * sheet.w + int(u * sheet.w))
                    got.append(sheet.px[t:t + 3])
            known += bool(got)
            pic.append(tuple(sum(c[j] for c in got) / len(got) for j in range(3)) if got else None)
        if known >= 60:
            out.append(_Seen(photo.name, cell, side, wide, pic))
    return out


def _middle(v) -> float:
    return sorted(v)[len(v) // 2]


def _light(pairs) -> Optional[tuple]:
    """(veil, how much of each colour comes through) from [(seen, texture)]."""
    if len(pairs) < 5:
        return None
    best = None
    for veil in range(0, 25, 3):
        if veil > 0.7 * min(min(p) for p, _ in pairs):
            break
        gain = [_middle([(p[j] - veil) / max(4.0, t[j]) for p, t in pairs]) for j in range(3)]
        if min(gain) <= 0.02:
            continue
        miss = _middle([sum(abs(math.log((p[j] + 8) / (t[j] * gain[j] + veil + 8))) for j in range(3)) for p, t in pairs])
        if best is None or miss < best[0]:
            best = miss, (veil, tuple(gain))
    return best and best[1]


def _colour(face: _Seen, skin: _Skin, light) -> float:
    if light is None:
        return lens._colour(face, skin, ())
    if light not in skin.under:
        veil, gain = light
        skin.under[light] = tuple(math.log(skin.mean[j] * gain[j] + veil + 8) for j in range(3))
    d = [p - q for p, q in zip(face.logs, skin.under[light])]
    lit = 0.3 * d[0] + 0.59 * d[1] + 0.11 * d[2]
    return 0.35 * abs(lit) + abs(d[0] - d[1]) + abs(d[2] - d[1])


PATTERN, COLOUR = 0.2, 0.5
_ODD = lens._RARE + ("mycelium", "podzol", "gravel", "roots", "dirt")                # never the material of a building because a few blocks look like it


def _base(state: str) -> str:
    return state.replace("minecraft:", "").split("[")[0]


def _matter(state: str) -> str:
    """The material, whatever the shape: the same for the bricks, their stairs and their slabs."""
    name = _base(state)
    for tail in ("_stairs", "_slab", "_planks"):
        name = name[:-len(tail)] if name.endswith(tail) else name
    return name[:-1] if name.endswith(("bricks", "tiles")) else name


class Materials:
    """The blocks that the photos show, with the material each may be: print() counts them; `at(cell)`, `guesses(cell)`, `sure(cell)`, `doubts()`, `put(build)`."""

    def __init__(self, found: Dict[tuple, List[Tuple[float, str]]], much: Dict[tuple, float], before: Dict[tuple, str], note: str = "", trust: float = 0.12):
        self.found, self.much, self.before, self.note = found, much, before, note
        right: Dict[str, list] = {}                  # a name that the photos often confirm is worth more than one they always refuse
        for c, rows in found.items():
            t = right.setdefault(_base(before[c]), [0.5, 1])
            t[0] += _base(rows[0][1]) == _base(before[c])
            t[1] += 1
        self.trust = {n: trust * a / b for n, (a, b) in right.items()}
        self._sure = {c: self._clear(c) for c in found}
        clear, often = {}, {}                        # the materials of this building: a lonely odd name is something in front that the build does not have yet
        for c, rows in found.items():
            name = _matter(rows[0][1])
            if self._sure[c]:
                clear[name] = clear.get(name, 0) + 1
            if rows[0][0] < 0.25 and next((d for d, n in rows if _matter(n) != name), 9.0) - rows[0][0] > 0.015 and not any(w in name for w in _ODD):
                often[name] = often.get(name, 0) + 1
        self.palette = {n for n, k in clear.items() if k >= 3} | {n for n, k in often.items() if k >= max(5, 0.02 * len(found))} | {_matter(s) for s in before.values()}
        self._now = {}
        for c, rows in found.items():
            if not self._sure[c]:
                rows = [r for r in rows if _matter(r[1]) in self.palette]
            self._now[c] = self._choice(c, rows) if rows else before[c]

    def _choice(self, cell, rows) -> str:
        """The first of the rows, or the block of the build when it is nearly as likely."""
        there = self.before[cell]
        old = next((d for d, s in rows if _base(s) == _base(there)), 9.0)        # not even among them: refused
        return there if old < rows[0][0] + self.trust[_base(there)] else rows[0][1]

    def _clear(self, cell) -> bool:
        v = self.found[cell]
        base = _base(v[0][1])
        if _base(self._choice(cell, v)) != base or any(w in base for w in lens._RARE):
            return False
        much = self.much[cell]                       # small on the photo: another one must be farther away
        return much > 0.15 and v[0][0] < 0.16 and next((d for d, s in v if _base(s) != base), 9.0) - v[0][0] > 0.03 + 0.03 * max(0.0, 1 - much / 0.6)

    def at(self, cell) -> Optional[str]:
        """The block, turned as the one that is there: the likeliest among the materials of this building. None where no photo shows it."""
        return self._now.get(tuple(cell))

    def guesses(self, cell, n: int = 4) -> List[str]:
        """The likeliest materials, best first."""
        return list(dict.fromkeys(_base(s) for _, s in self.found.get(tuple(cell), [])))[:n]

    def sure(self, cell) -> bool:
        """The pattern fits, and no other material comes near."""
        return not self.note and self._sure.get(tuple(cell), False)

    def doubts(self) -> Dict[tuple, List[str]]:
        """The blocks where another material is almost as likely: look at them on the photo."""
        return {c: self.guesses(c) for c in sorted(self.found) if not self.sure(c)}

    def put(self, build, doubtful: bool = True) -> int:
        """Give the blocks of the build these materials; shapes and directions stay. Returns how many changed. doubtful=False: only where it is sure."""
        n = 0
        for c in self.found:
            if (doubtful or self.sure(c)) and c in build.blocks and build.blocks[c] != self.at(c) and shape_of(build.blocks[c]) == shape_of(self.at(c)):
                build.set(*c, self.at(c))
                n += 1
        return n

    def __str__(self) -> str:
        rows: Dict[str, list] = {}
        for c in self.found:
            now = _base(self.at(c))
            t = rows.setdefault(now, [0, 0, {}])
            t[0] += 1
            t[1] += self.sure(c)
            old = _base(self.before[c])
            if old != now:
                t[2][old] = t[2].get(old, 0) + 1
        out = ([self.note] if self.note else []) + [f"{len(self.found)} blocks read, {sum(map(self.sure, self.found))} of them sure"]
        for name, (n, sure, old) in sorted(rows.items(), key=lambda t: -t[1][0]):
            was = ", ".join(f"{k} {o}" for o, k in sorted(old.items(), key=lambda t: -t[1])[:3])
            out.append(f"{n:4d} {name} ({sure} sure)" + (f", in the build now: {was}" if was else ""))
        return "\n".join(out)


def materials(photos, build, chain, key, cells: Optional[Iterable[tuple]] = None, only: Sequence[str] = (), note: str = "", trust: float = 0.12) -> Materials:
    """The material of each block that the photos show, from its pattern first, all photos and sides together, then from its colour in the light there."""
    wanted = {c for c in (build.blocks if cells is None else map(tuple, cells)) if c in build.blocks and shape_of(build.blocks[c])}
    faces = [f for p in photos for f in _read(p, build, wanted, chain)]
    if not faces:
        raise ValueError("no photo shows these blocks closely enough")
    shapes = {c: shape_of(build.blocks[c]) for c in wanted}
    tops, best = sorted((f for f in faces if f.side == "up"), key=lambda f: -f.weight)[:40], (0.0, 0)
    for turn in range(4) if tops else ():            # where north lies is not known from a picture
        some = [_Seen(f.photo, f.cell, "up", f.wide, _turned(f.pic, turn)) for f in tops]
        fits = sum(f.weight * max((f.alike(s.tile(1.0)) for s in _skins(shapes[f.cell], "up", chain, key)), default=0) for f in some)
        if fits > 1.05 * best[0]:
            best = fits, turn
    if best[1]:
        faces = [_Seen(f.photo, f.cell, f.side, f.wide, _turned(f.pic, best[1])) if f.side == "up" else f for f in faces]

    def known(f):
        return [s for s in _skins(shapes[f.cell], f.side, chain, key) if not only or any(w in s.name for w in only)]
    if not any(known(f) for f in faces):
        raise ValueError("only: no block of this shape has these words in its name")

    def size(f):
        return f.photo, 0 if f.wide < 14 else 1 if f.wide < 25 else 2
    blur, likes = {}, {}
    for k in {size(f) for f in faces}:               # how soft this photo is
        some = sorted((f for f in faces if size(f) == k), key=lambda f: -f.n)[:40]
        best = [(f, max(((f.alike(s.tile(1.0)), i, s) for i, s in enumerate(known(f))), default=(0, 0, None))[2]) for f in some]
        blur[k] = max(_BLURS, key=lambda b: sum(f.alike(s.tile(b)) for f, s in best if s))
    for f in faces:
        b = blur[size(f)]
        rows = sorted(((f.alike(s.tile(b)), i, s) for i, s in enumerate(known(f))), key=lambda t: -t[0])
        near = [(max([a] + [f.alike(s.tile(b, dx, dy)) - 0.03 for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy]), s) for a, _, s in rows[:8]]
        likes[id(f)] = near + [(a, s) for a, _, s in rows[8:] if a > rows[0][0] - 0.5]
    by_cell: Dict[tuple, List[_Seen]] = {}
    for f in faces:
        by_cell.setdefault(f.cell, []).append(f)

    def judge(light, usual):
        out = {}
        for c, some in by_cell.items():
            total, sums = sum(f.weight for f in some), {}
            for f in some:
                here: Dict[str, float] = {}
                for a, s in likes[id(f)]:
                    d = PATTERN * (1 - a) + COLOUR * _colour(f, s, light.get((f.photo, f.side))) + s.rare
                    here[s.name] = min(d, here.get(s.name, 9.0))
                for n, d in here.items():
                    t = sums.setdefault(n, [0.0, 0.0])
                    t[0] += f.weight * d
                    t[1] += f.weight
            rows = [((t[0] + 0.3 * (total - t[1])) / total + (0.0 if usual is None or n.split("[")[0] in usual[shapes[c]] else 0.02), n) for n, t in sums.items()]
            if rows:
                out[c] = sorted(rows)
        return out

    light, usual, found = {}, None, {}
    for lap in range(3):
        found = judge(light, usual)
        clear, votes = {}, {}
        for c, rows in found.items():
            base = rows[0][1].split("[")[0]
            gap = next((d for d, n in rows if n.split("[")[0] != base), 9.0) - rows[0][0]
            t = votes.setdefault(shapes[c], {})
            t[base] = t.get(base, 0) + (1.0 if gap > 0.03 else 0.25)
            if gap > 0.02:
                clear[c] = rows[0][1]
        usual = {k: {n for n, v in t.items() if v >= max(2.0, 0.015 * sum(t.values()))} for k, t in votes.items()}      # a builder uses few materials, many times
        pairs: Dict[tuple, list] = {}
        for f in faces:
            s = next((s for a, s in likes[id(f)] if s.name == clear.get(f.cell) and a > 0.4), None)
            if s is not None:
                pairs.setdefault((f.photo, f.side), []).append((f.mean, s.mean))
        light = {k: _light(v) for k, v in pairs.items()}
    out = {}
    for c, rows in found.items():
        state = build.blocks[c]
        props = "[" + state.partition("[")[2] if "[" in state and shapes[c] != "full" else ""
        out[c] = [(round(d, 3), "minecraft:" + n + props) for d, n in rows]
    return Materials(out, {c: sum(f.weight for f in v) for c, v in by_cell.items()}, {c: build.blocks[c] for c in out}, note, trust)
