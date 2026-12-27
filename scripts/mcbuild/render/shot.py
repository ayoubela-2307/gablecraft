"""A build as a photo would show it, from any place: with perspective, and with the block behind every pixel."""
import math
from typing import Dict, List, Optional, Tuple

from ..blockstate import AIR
from ..connect import finalize
from .quads import _NORMAL, FACES, quads_for
from .raster import SHADE
from .textures import TextureChain

NEAR = 0.05
_SHADES = tuple(SHADE[f] for f in FACES)


def _clip(points):
    """The part of a polygon in front of the camera. Points are (x, y, z, u, v)."""
    out = []
    for p, q in zip(points, points[1:] + points[:1]):
        if p[2] >= NEAR:
            out.append(p)
        if (p[2] >= NEAR) != (q[2] >= NEAR):
            k = (NEAR - p[2]) / (q[2] - p[2])
            out.append(tuple(a + k * (b - a) for a, b in zip(p, q)))
    return out


def shot(build, camera, width: int = 640, chain: Optional[TextureChain] = None, sky=(200, 215, 230), light=None, glass: str = "clear",
         box=(0.0, 0.0, 1.0, 1.0)) -> Tuple[int, int, bytearray, List[Optional[tuple]]]:
    """(width, height, rgba, owner): owner[y * width + x] is (block, side) or None for the sky; side is a number in FACES.
    glass: "clear" one looks through it; "dark" as windows look by day; "solid" the same, for what hides what.
    light: brightness of the six sides, in the order of FACES (as in the game when None).
    box: the part of the picture to draw (left, top, right, bottom, as shares of it); width is then the width of that part."""
    chain, light = chain or TextureChain(), light or _SHADES
    whole = width / (box[2] - box[0])                # the width of the whole picture
    height = max(1, round(whole * camera.tall * (box[3] - box[1])))
    blocks = {p: s for p, s in finalize(build).blocks.items() if s != AIR}
    looks: Dict[str, dict] = {s: quads_for(s, chain) for s in set(blocks.values())}
    rgba = bytearray(bytes((*sky, 255)) * (width * height))
    depth = [0.0] * (width * height)                 # 1 / distance
    owner: List[Optional[tuple]] = [None] * (width * height)
    (cx, cy, cz), right, up, ahead, zoom = camera.at, camera.right, camera.up, camera.ahead, camera.zoom * whole
    midx, midy = whole * (0.5 - box[0]), whole * camera.tall * (0.5 - box[1])
    for (bx, by, bz), state in blocks.items():
        dx, dy, dz = bx + 0.5 - cx, by + 0.5 - cy, bz + 0.5 - cz
        if dx * ahead[0] + dy * ahead[1] + dz * ahead[2] < -1:
            continue
        look = looks[state]
        for q in look["quads"]:
            side, cull = q["face"], q["cull"]
            if cull >= 0:
                n = _NORMAL[cull]
                other = blocks.get((bx + n[0], by + n[1], bz + n[2]))
                if other is not None and (looks[other]["solid"] >> (cull ^ 1) & 1 or other == state and look["solid"] == 0 and "glass" in state):
                    continue
                pos = q["pos"]
                if (bx + pos[0] - cx) * n[0] + (by + pos[1] - cy) * n[1] + (bz + pos[2] - cz) * n[2] >= 0:
                    continue                         # seen from behind
            pos, uv, corners = q["pos"], q["uv"], []
            for i in range(4):
                x, y, z = bx + pos[3 * i] - cx, by + pos[3 * i + 1] - cy, bz + pos[3 * i + 2] - cz
                corners.append((x * right[0] + y * right[1] + z * right[2], x * up[0] + y * up[1] + z * up[2],
                                x * ahead[0] + y * ahead[1] + z * ahead[2], uv[2 * i], uv[2 * i + 1]))
            if any(c[2] < NEAR for c in corners):
                corners = _clip(corners)
                if len(corners) < 3:
                    continue
            flat = [(midx + zoom * x / z, midy - zoom * y / z, 1 / z, u / z, v / z) for x, y, z, u, v in corners]
            if max(p[0] for p in flat) < 0 or min(p[0] for p in flat) > width or max(p[1] for p in flat) < 0 or min(p[1] for p in flat) > height:
                continue
            tex, tint, k = chain.get(q["tex"]) if q["tex"] else None, q["tint"], light[side]
            mean = tex.average() if tex is not None else (255, 255, 255, 255)
            area = abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(flat, flat[1:] + flat[:1]))) / 2
            far = tex is None or area < 40 and mean[3] >= 250        # too small to read its texture
            pane = glass != "clear" and "glass" in q["tex"]
            if pane:
                far, mean, tint = True, (62, 74, 88, 255), (255, 255, 255)
            plain = bytes(min(255, int(c * t / 255 * k)) for c, t in zip(mean, tint)) + b"\xff"
            what = ((bx, by, bz), side)
            for i in range(1, len(flat) - 1):
                a, b, c = flat[0], flat[i], flat[i + 1]
                det = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
                if abs(det) < 1e-9:
                    continue
                g = [((b[j] - a[j]) * (c[1] - a[1]) - (c[j] - a[j]) * (b[1] - a[1])) / det for j in (2, 3, 4)]       # change to the right
                h = [((c[j] - a[j]) * (b[0] - a[0]) - (b[j] - a[j]) * (c[0] - a[0])) / det for j in (2, 3, 4)]       # change downwards
                edges = ((a, b), (b, c), (c, a))
                for y in range(max(0, math.ceil(min(a[1], b[1], c[1]) - 0.5)), min(height, math.floor(max(a[1], b[1], c[1]) + 0.5))):
                    yy, xs = y + 0.5, []
                    for p, r in edges:
                        if (p[1] <= yy) != (r[1] <= yy):
                            xs.append(p[0] + (yy - p[1]) * (r[0] - p[0]) / (r[1] - p[1]))
                    if len(xs) < 2:
                        continue
                    x0, x1 = max(0, math.ceil(min(xs) - 0.5)), min(width, math.ceil(max(xs) - 0.5))
                    if x0 >= x1:
                        continue
                    ex, ey = x0 + 0.5 - a[0], yy - a[1]
                    w, s, t = (a[j + 2] + ex * g[j] + ey * h[j] for j in range(3))
                    at = y * width + x0
                    for at in range(at, at + x1 - x0):
                        if w > depth[at]:
                            if far:
                                depth[at], owner[at] = w, what
                                rgba[4 * at:4 * at + 4] = plain
                            else:
                                m = tex.sample(s / w, t / w)
                                if m[3] >= 100:
                                    depth[at], owner[at] = w, what
                                    rgba[4 * at:4 * at + 4] = bytes((min(255, int(m[0] * tint[0] / 255 * k)), min(255, int(m[1] * tint[1] / 255 * k)),
                                                                     min(255, int(m[2] * tint[2] / 255 * k)), 255))
                        w += g[0]
                        s += g[1]
                        t += g[2]
    return width, height, rgba, owner
