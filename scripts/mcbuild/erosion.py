"""Rain on rising land: the shape of `land.mountain` and `land.island`.

The land rises, the rain runs down to the limits of the area and digs in proportion to the water that passes. What is
left is what mountains have: a crest, spurs that branch, valleys that join (stream-power erosion on a drainage tree)."""
import heapq
import math
from typing import Callable, Dict, Set, Tuple

from .noise import hash01

Cell = Tuple[int, int]
BESIDE = tuple((i, j, math.hypot(i, j)) for i in (-1, 0, 1) for j in (-1, 0, 1) if i or j)
SIDES = ((1, 0), (-1, 0), (0, 1), (0, -1))
NODES = 4500                    # a larger area is worked out on a coarser grid


def carve(free: Set[Cell], push: Callable[[int, int], float], seed: int = 0, turns: int = 20) -> Tuple[Dict[Cell, float], Dict[Cell, float]]:
    """({cell: height from 0 at the limits to 1 at the summit}, {cell: how much land the rain that passes there comes
    from, in blocks}). push(x, z): how fast the land rises there."""
    step = max(1, math.ceil(math.sqrt(len(free) / NODES)))
    half = step // 2
    if step == 1:
        nodes = sorted(free)
    else:
        nodes = sorted({(x // step, z // step) for x, z in free if (x // step * step + half, z // step * step + half) in free})
    index = {c: i for i, c in enumerate(nodes)}
    beside = [[(index[(x + i, z + j)], d) for i, j, d in BESIDE if (x + i, z + j) in index] for x, z in nodes]
    gate = [i for i, near in enumerate(beside) if len(near) < 8]
    rises = [max(0.0, push(x * step + half, z * step + half)) for x, z in nodes]
    h = [.3 * hash01(x, 0, z, seed + 1) for x, z in nodes]
    n, water = len(nodes), []
    for _ in range(turns):
        order, to, far = _streams(h, beside, gate)
        water = [1.0] * n
        for i in reversed(order):
            if to[i] >= 0:
                water[to[i]] += water[i]
        for i in order:
            dig = 3.0 * water[i] ** .5 / far[i]
            h[i] = (h[i] + 3.0 * rises[i] + dig * (h[to[i]] if to[i] >= 0 else 0.0)) / (1 + dig)
    h = [.55 * v + .45 * sum(h[j] for j, _ in near) / max(1, len(near)) if len(near) == 8 else v for v, near in zip(h, beside)]
    high = max(h, default=0.0) or 1.0
    if step == 1:
        return {c: h[i] / high for c, i in index.items()}, {c: water[i] for c, i in index.items()}
    height, rain = {}, {}
    for x, z in free:                                # between the nodes
        u, v = (x - half) / step, (z - half) / step
        i, j = math.floor(u), math.floor(v)
        u, v = u - i, v - j
        total = 0.0
        for a, b, w in ((i, j, (1 - u) * (1 - v)), (i + 1, j, u * (1 - v)), (i, j + 1, (1 - u) * v), (i + 1, j + 1, u * v)):
            k = index.get((a, b))
            if k is not None:
                total += w * h[k]
        height[(x, z)] = total / high
        k = index.get((x // step, z // step))
        rain[(x, z)] = step * step * water[k] if k is not None else 1.0
    return height, rain


def _streams(h, beside, gate):
    """The way of the rain: the nodes from the limits up, where each one runs to (-1: out), and how far that is.
    A closed hollow overflows by its lowest side."""
    level = [0.0] * len(h)
    rank = [-1] * len(h)
    order, to, far = [], [-1] * len(h), [1.0] * len(h)
    seen = bytearray(len(h))
    heap = []
    for i in gate:
        seen[i] = 1
        level[i] = h[i]
        heap.append((h[i], i))
    outside = bytes(seen)
    heapq.heapify(heap)
    while heap:
        v, i = heapq.heappop(heap)
        rank[i] = len(order)
        order.append(i)
        if not outside[i]:
            best = -1.0
            for j, d in beside[i]:
                if rank[j] >= 0 and (v - level[j]) / d > best:
                    best, to[i], far[i] = (v - level[j]) / d, j, d
        for j, _ in beside[i]:
            if not seen[j]:
                seen[j] = 1
                level[j] = max(h[j], v + 1e-7)
                heapq.heappush(heap, (level[j], j))
    return order, to, far


def drain(want: Dict[Cell, float], steep: Callable[[int, int], float]) -> Dict[Cell, float]:
    """The heights wanted, without closed hollows (water runs by the four sides of a block, never by its corners) and
    with slopes no steeper than `steep(x, z)` blocks per block. The land just outside is at 0."""
    heap, out, seen = [], {}, set()
    for c in want:
        if any((c[0] + i, c[1] + j) not in want for i, j in SIDES):
            seen.add(c)
            heap.append((min(max(want[c], 0.0), steep(*c)), c))
    heapq.heapify(heap)
    while heap:
        v, c = heapq.heappop(heap)
        out[c] = v
        for i, j in SIDES:
            n = (c[0] + i, c[1] + j)
            if n in want and n not in seen:
                seen.add(n)
                heapq.heappush(heap, (min(max(want[n], v), v + steep(*n)), n))
    return out
