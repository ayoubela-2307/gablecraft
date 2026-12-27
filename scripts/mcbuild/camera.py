"""Where a photo was taken from: a pinhole camera, found from a few corners marked on the picture.

Used by photos.py. No picture is read here, only places (blocks) and marks (shares of the picture)."""
import math
from typing import Callable, Dict, List, Optional, Sequence, Tuple

Point = Tuple[float, float, float]


class Camera:
    """yaw: the direction it looks to, 0 north, 90 east, 180 south, 270 west; pitch: degrees up; roll: degrees clockwise;
    zoom: distance / width of what fills the picture (a phone is about 0.8, a long lens 2 and more); at: (x, y, z);
    tall: height of the picture / its width."""

    def __init__(self, yaw: float = 0, pitch: float = 0, roll: float = 0, zoom: float = 0.9, at: Point = (0, 0, 0), tall: float = 0.75):
        self.yaw, self.pitch, self.roll, self.zoom, self.at, self.tall = yaw, pitch, roll, zoom, tuple(at), tall
        a, p, r = math.radians(yaw), math.radians(pitch), math.radians(roll)
        self.ahead = (math.sin(a) * math.cos(p), math.sin(p), -math.cos(a) * math.cos(p))
        side, up = (math.cos(a), 0.0, math.sin(a)), (-math.sin(a) * math.sin(p), math.cos(p), math.cos(a) * math.sin(p))
        c, s = math.cos(r), math.sin(r)
        self.right = tuple(c * i - s * j for i, j in zip(side, up))
        self.up = tuple(s * i + c * j for i, j in zip(side, up))

    def deep(self, p: Point) -> Tuple[float, float, float]:
        """(to the right, up, ahead) of the camera, in blocks."""
        d = (p[0] - self.at[0], p[1] - self.at[1], p[2] - self.at[2])
        return tuple(d[0] * v[0] + d[1] * v[1] + d[2] * v[2] for v in (self.right, self.up, self.ahead))

    def see(self, p: Point) -> Optional[Tuple[float, float]]:
        """Where the place shows on the picture: shares from its top left corner. None behind the camera."""
        x, y, z = self.deep(p)
        if z < 1e-3:
            return None
        return 0.5 + self.zoom * x / z, 0.5 - self.zoom * y / z / self.tall

    def ray(self, u: float, v: float) -> Point:
        """The direction in which a spot of the picture lies."""
        a, b = (u - 0.5) / self.zoom, (0.5 - v) * self.tall / self.zoom
        return tuple(f + a * r + b * t for f, r, t in zip(self.ahead, self.right, self.up))


def _solve(m: List[List[float]], v: List[float]) -> Optional[List[float]]:
    """Linear equations, by elimination."""
    n = len(v)
    a = [row[:] + [t] for row, t in zip(m, v)]
    for i in range(n):
        k = max(range(i, n), key=lambda r: abs(a[r][i]))
        if abs(a[k][i]) < 1e-12:
            return None
        a[i], a[k] = a[k], a[i]
        for r in range(i + 1, n):
            f = a[r][i] / a[i][i]
            if f:
                for c in range(i, n + 1):
                    a[r][c] -= f * a[i][c]
    out = [0.0] * n
    for i in range(n - 1, -1, -1):
        out[i] = (a[i][n] - sum(a[i][c] * out[c] for c in range(i + 1, n))) / a[i][i]
    return out


def _stand(cam: Camera, places: Sequence[Point], marks) -> Optional[Point]:
    """The best place for a camera whose direction and zoom are known."""
    m, v = [[0.0] * 3 for _ in range(3)], [0.0] * 3
    for p, (u, w) in zip(places, marks):
        a, b = u - 0.5, (0.5 - w) * cam.tall
        for row in (tuple(a * f - cam.zoom * r for f, r in zip(cam.ahead, cam.right)), tuple(b * f - cam.zoom * t for f, t in zip(cam.ahead, cam.up))):
            k = sum(i * j for i, j in zip(row, p))
            for i in range(3):
                v[i] += row[i] * k
                for j in range(3):
                    m[i][j] += row[i] * row[j]
    s = _solve(m, v)
    return tuple(s) if s else None


def _cost(cam: Camera, places, marks) -> float:
    total = 0.0
    for p, (u, v) in zip(places, marks):
        q = cam.see(p)
        if q is None:
            total += 4.0
            continue
        e = math.hypot(q[0] - u, (q[1] - v) * cam.tall)
        total += min(e, 0.3) ** 2
    return total


def _pack(cam: Camera) -> List[float]:
    return [cam.yaw / 10, cam.pitch / 10, cam.roll / 10, math.log(cam.zoom) * 3, *(c / 3 for c in cam.at)]


def _unpack(x: Sequence[float], tall: float) -> Camera:
    return Camera(x[0] * 10, max(-89.0, min(89.0, x[1] * 10)), x[2] * 10, math.exp(max(-9.0, min(9.0, x[3])) / 3), [c * 3 for c in x[4:7]], tall)


SLOPPY = 0.008                                       # a mark read by eye is off by about this share of the width


HAND_HELD = (0.9, 0.9, 6.0)                          # a phone: zoom, how far it may be from it (in logarithms), degrees of roll
VIDEO = (0.31, 0.45, 0.02)                             # Minecraft filmed: it never leans, but running, flying and cinematic cameras change the view


def in_game(zoom: float) -> tuple:
    """The lens of a screenshot of Minecraft: known, and never leaning."""
    return zoom, 0.004, 0.02


def _errors(cam: Camera, places, marks, weights, lens=HAND_HELD) -> List[float]:
    out = []
    for p, (u, v), w in zip(places, marks, weights):
        x, y, z = cam.deep(p)
        z = max(z, 0.05)
        out += [w * (cam.zoom * x / z - (u - 0.5)) / SLOPPY, w * (cam.zoom * y / z - (0.5 - v) * cam.tall) / SLOPPY]
    # photos are held straight, with a lens that is neither a fish eye nor a telescope: it only decides when the marks do not
    out += [cam.roll / lens[2], math.log(cam.zoom / lens[0]) / lens[1]]
    return out


def first_guess(places: Sequence[Point], marks, tall: float, lens=HAND_HELD) -> List[Camera]:
    """The most likely cameras for one photo, best first: every direction is tried."""
    found, zooms = [], (lens[0],) if lens[1] < 0.1 else (0.2, 0.28, 0.4, 0.6) if lens[0] < 0.5 else (0.45, 0.65, 0.95, 1.6, 3.5)
    for yaw in range(0, 360, 15):
        for pitch in (-70, -50, -30, -15, 0, 15, 30):
            for zoom in zooms:
                cam = Camera(yaw, pitch, 0, zoom, (0, 0, 0), tall)
                at = _stand(cam, places, marks)
                if at is None:
                    continue
                cam = Camera(yaw, pitch, 0, zoom, at, tall)
                found.append((_cost(cam, places, marks), yaw, pitch, cam))
    found.sort(key=lambda f: f[0])
    kept: List[tuple] = []
    for f in found:
        if all(abs((f[1] - k[1] + 180) % 360 - 180) + abs(f[2] - k[2]) > 25 for k in kept):
            kept.append(f)
        if len(kept) == 5:
            break
    done = []
    for _, _, _, cam in kept:
        cam = refine([cam], [places], [marks], lens=lens)[0][0]
        done.append((_cost(cam, places, marks), len(done), cam))
    return [c for _, _, c in sorted(done, key=lambda d: d[:2])]


def refine(cams: Sequence[Camera], places, marks, sizes: Optional[Dict[str, float]] = None, free: Sequence[str] = (),
           where: Optional[Callable] = None, rounds: int = 40, guess: Optional[Dict[str, float]] = None, lens=HAND_HELD) -> Tuple[List[Camera], Dict[str, float]]:
    """All the cameras together, and the sizes of the building that nobody knows yet: the least error on all marks (Levenberg-Marquardt).
    where(sizes) gives the places of each photo when they depend on the sizes. A mark far from all the others counts less and less."""
    sizes, free = dict(sizes or {}), list(free)
    talls, n = [c.tall for c in cams], 7 * len(cams)
    x = [v for c in cams for v in _pack(c)] + [math.log(max(sizes[k], 0.1)) * 3 for k in free]
    start = {k: math.log(max((guess or sizes)[k], 0.1)) for k in free}
    weights = [[1.0] * len(m) for m in marks]

    def places_of(tail):
        if where is None:
            return places
        return where({**sizes, **{k: math.exp(max(-6.0, min(18.0, t)) / 3) for k, t in zip(free, tail)}})

    def errors(i, part, spots):
        return _errors(_unpack(part, talls[i]), spots[i], marks[i], weights[i], lens)

    def known(tail):                                 # a size no photo shows stays near its guess
        return [(t / 3 - start[k]) / 1.5 for k, t in zip(free, tail)]

    def total(x):
        spots = places_of(x[n:])
        return sum(e * e for i in range(len(cams)) for e in errors(i, x[7 * i:7 * i + 7], spots)) + sum(e * e for e in known(x[n:]))

    for lap in range(3):
        damp, best = 1e-2, total(x)
        for _ in range(rounds):
            size = len(x)
            m, v = [[0.0] * size for _ in range(size)], [0.0] * size
            spots = places_of(x[n:])
            moved = []
            for k in range(len(free)):
                tail = x[n:]
                tail[k] += 1e-4
                moved.append(places_of(tail))
            for i in range(len(cams)):
                part = x[7 * i:7 * i + 7]
                base = errors(i, part, spots)
                cols = []
                for j in range(7):
                    p2 = part[:]
                    p2[j] += 1e-5
                    cols.append((7 * i + j, [(a - b) / 1e-5 for a, b in zip(errors(i, p2, spots), base)]))
                for k in range(len(free)):
                    cols.append((n + k, [(a - b) / 1e-4 for a, b in zip(errors(i, part, moved[k]), base)]))
                for a, (ia, ca) in enumerate(cols):
                    v[ia] -= sum(p * q for p, q in zip(ca, base))
                    for ib, cb in cols[a:]:
                        t = sum(p * q for p, q in zip(ca, cb))
                        m[ia][ib] += t
                        if ia != ib:
                            m[ib][ia] += t
            for k, e in enumerate(known(x[n:])):
                m[n + k][n + k] += (1 / 4.5) ** 2
                v[n + k] -= e / 4.5
            better = False
            for _ in range(8):
                step = _solve([[c + (damp * (c + 1e-6) if i == j else 0) for j, c in enumerate(row)] for i, row in enumerate(m)], v)
                if step is not None:
                    trial = [a + b for a, b in zip(x, step)]
                    t = total(trial)
                    if t < best:
                        gain, x, best, damp, better = best - t, trial, t, max(damp / 5, 1e-9), True
                        break
                damp *= 6
            if not better or gain < 1e-7 * max(best, 1e-3):
                break
        spots = places_of(x[n:])                     # what is far off the rest was read wrong
        offs = []
        for i in range(len(cams)):
            cam = _unpack(x[7 * i:7 * i + 7], talls[i])
            offs.append([off(cam, p, q) for p, q in zip(spots[i], marks[i])])
        every = sorted(e for o in offs for e in o)
        usual = max(SLOPPY, 1.5 * every[len(every) // 2]) if every else SLOPPY
        weights = [[1 / (1 + (e / (2 * usual)) ** 2) for e in o] for o in offs]
    return [_unpack(x[7 * i:7 * i + 7], talls[i]) for i in range(len(cams))], {**sizes, **{k: math.exp(t / 3) for k, t in zip(free, x[n:])}}


def off(cam: Camera, place: Point, mark) -> float:
    """Distance between a mark and where the camera sees that place, as a share of the width of the picture."""
    q = cam.see(place)
    return 1.0 if q is None else math.hypot(q[0] - mark[0], (q[1] - mark[1]) * cam.tall)
