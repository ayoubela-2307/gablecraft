"""Which block is it? The face of a block on a screenshot against every texture of the game. Used by photos.Shoot.blocks."""
import math
from operator import mul
from typing import Dict, List, Optional, Sequence, Tuple

from .render.quads import FACES, quads_for
from .render.textures import TextureChain

N = 16
_WOODS = "oak spruce birch jungle acacia dark_oak mangrove cherry pale_oak poplar".split()
_EXTRA = """grass_block dirt coarse_dirt podzol dirt_path mycelium gravel sand red_sand snow_block packed_ice blue_ice obsidian crying_obsidian netherrack soul_sand soul_soil
    glowstone sea_lantern shroomlight ochre_froglight verdant_froglight pearlescent_froglight bookshelf barrel crafting_table furnace[facing=side] smoker[facing=side]
    blast_furnace[facing=side] chiseled_stone_bricks cracked_stone_bricks chiseled_deepslate cracked_deepslate_bricks cracked_deepslate_tiles chiseled_tuff chiseled_tuff_bricks
    chiseled_polished_blackstone cracked_polished_blackstone_bricks gilded_blackstone cracked_nether_bricks chiseled_nether_bricks nether_wart_block warped_wart_block chiseled_sandstone chiseled_red_sandstone chiseled_quartz_block
    quartz_pillar[axis=y] purpur_pillar[axis=y] bone_block[axis=y] hay_block[axis=y] polished_basalt[axis=y] polished_basalt[axis=x] polished_basalt[axis=z] mushroom_stem brown_mushroom_block
    red_mushroom_block pumpkin melon lapis_block diamond_block emerald_block redstone_block coal_block netherite_block raw_iron_block raw_copper_block raw_gold_block amethyst_block
    glass tinted_glass tnt bamboo_mosaic bamboo_block[axis=y] stripped_bamboo_block[axis=y] iron_ore coal_ore copper_ore mossy_stone_bricks lodestone target loom
    chiseled_copper exposed_chiseled_copper weathered_chiseled_copper oxidized_chiseled_copper copper_grate copper_bulb pale_moss_block chiseled_resin_bricks resin_block""".split()
_MIRRORED = ("stone", "dirt", "sand", "red_sand", "netherrack", "grass_block", "deepslate", "coarse_dirt", "podzol", "mycelium", "gravel")
_KNOWN: Dict[tuple, list] = {}


_SAME = ("infested_", "waxed_", "command_block", "test_", "moving_piston", "frosted_ice", "powder_snow", "_hyphae")      # look like another, or never built with


def names(chain: Optional[TextureChain] = None) -> List[str]:
    """What is compared: the building blocks, and every full block the textures of the player know."""
    from .photos import _BUILDING, _DYES
    from .stock import _shape
    every = sorted({n[:-5] for s in (chain.sources if chain else ()) for n in s.list("blockstates") if n.endswith(".json")})
    every = [n for n in every if _shape(n) == "full" and not any(w in n for w in _SAME)]
    out = [n for n in _BUILDING if not n.endswith("_log") and n != "deepslate" and n != "basalt"] + ["poplar_planks", "deepslate[axis=y]", "basalt[axis=y]"]
    for w in _WOODS:
        for k in (f"{w}_log", f"stripped_{w}_log"):
            out += [f"{k}[axis={a}]" for a in "xyz"]
        out += [f"{w}_leaves"]
        out += [f"{w}_door[facing=side,half={h}]" for h in ("lower", "upper")] + [f"{w}_trapdoor[facing=side,half=bottom,open=true]"]
    for w in ("crimson", "warped"):
        out += [f"{w}_stem[axis={a}]" for a in "xyz"]
    out += _EXTRA + [f"{d}_stained_glass" for d in _DYES] + [f"{d}_glazed_terracotta" for d in _DYES]
    known = {n.split("[")[0] for n in out}
    return list(dict.fromkeys(out + [n for n in every if n not in known]))


def _frame(side: str):
    """(top left corner, to the right, downwards) of the face of a block, as one sees it from outside."""
    return {"south": ((0, 1, 1), (1, 0, 0), (0, -1, 0)), "north": ((1, 1, 0), (-1, 0, 0), (0, -1, 0)), "east": ((1, 1, 1), (0, 0, -1), (0, -1, 0)),
            "west": ((0, 1, 0), (0, 0, 1), (0, -1, 0)), "up": ((0, 1, 0), (1, 0, 0), (0, 0, 1))}[side]


def face(state: str, side: str, chain: TextureChain) -> Optional[list]:
    """The face of a block as N x N colours, None where one sees through."""
    start, right, down = _frame(side)
    axis = next(i for i in range(3) if not right[i] and not down[i])
    sign = 1 if start[axis] else -1
    out: List[Optional[tuple]] = [None] * (N * N)
    deep = [-9.0] * (N * N)
    for q in quads_for("minecraft:" + state, chain)["quads"]:
        if FACES[q["face"]] != side or not q["tex"]:
            continue
        pos, uv, tex = q["pos"], q["uv"], chain.get(q["tex"])
        c = [pos[3 * i:3 * i + 3] for i in range(4)]
        if tex is None or abs(c[0][axis] - c[2][axis]) > 1e-6:
            continue
        a, b = [c[1][i] - c[0][i] for i in range(3)], [c[3][i] - c[0][i] for i in range(3)]
        aa, bb = sum(v * v for v in a), sum(v * v for v in b)
        if aa < 1e-9 or bb < 1e-9:
            continue
        o = [start[i] - c[0][i] for i in range(3)]
        s0, sx, sy = (sum(v[i] * a[i] for i in range(3)) / aa for v in (o, right, down))
        t0, tx, ty = (sum(v[i] * b[i] for i in range(3)) / bb for v in (o, right, down))
        height = sign * c[0][axis]
        for k in range(N * N):
            x, y = (k % N + 0.5) / N, (k // N + 0.5) / N
            s, t = s0 + sx * x + sy * y, t0 + tx * x + ty * y
            if 0 <= s <= 1 and 0 <= t <= 1 and height > deep[k]:
                m = tex.sample(uv[0] + s * (uv[2] - uv[0]) + t * (uv[6] - uv[0]), uv[1] + s * (uv[3] - uv[1]) + t * (uv[7] - uv[1]))
                if m[3] >= 128:
                    deep[k], out[k] = height, tuple(m[i] * q["tint"][i] / 255 for i in range(3))
    return out if sum(v is not None for v in out) >= 24 else None


def _light(c) -> float:
    return 0.3 * c[0] + 0.59 * c[1] + 0.11 * c[2]


def _shrink(pic: Sequence[Optional[tuple]], size: int, n: int) -> list:
    k, out = size // n, []
    for j in range(n):
        for i in range(n):
            part = [pic[(j * k + b) * size + i * k + a] for b in range(k) for a in range(k)]
            part = [v for v in part if v is not None]
            out.append(tuple(sum(v[t] for v in part) / len(part) for t in range(3)) if 2 * len(part) >= k * k else None)
    return out


class _Face:
    """A texture ready to be compared: its mean colour, and its light as a share of the mean, coarse and fine."""

    def __init__(self, name, pic):
        self.name, self.pic = name, pic
        self.mean = tuple(sum(v[i] for v in pic if v) / sum(1 for v in pic if v) for i in range(3))
        self.whole = all(pic)
        m = max(2.0, _light(self.mean))
        self.fine = [None if v is None else _light(v) / m for v in pic]
        self.coarse = [None if v is None else _light(v) / m for v in _shrink(pic, N, N // 2)]
        self.tone = _tone(self.mean)
        self.flat = {N: _flat(self.fine), N // 2: _flat(self.coarse)}


def _flat(values) -> Optional[tuple]:
    """The drawing without its light, nor the slope of the light across the block (a torch on one side): (differences from the mean, their variance),
    None when there are holes."""
    if None in values:
        return None
    n = round(math.sqrt(len(values)))
    m, half = sum(values) / len(values), (n - 1) / 2
    if m <= 0:
        return None
    v, ramp = [p / m - 1 for p in values], [i - half for i in range(n)]
    across, down = ramp * n, [t for t in ramp for _ in range(n)]
    square = sum(map(mul, across, across))
    a, b = sum(map(mul, v, across)) / square, sum(map(mul, v, down)) / square
    v = [p - a * x - b * y for p, x, y in zip(v, across, down)]
    return v, sum(map(mul, v, v)) / len(v)


def _tone(c) -> Tuple[float, float, float]:
    """(light, red against green, blue against green), as logarithms: the light of a place only shifts them."""
    r, g, b = (math.log(max(2.0, v)) for v in c)
    return 0.3 * r + 0.59 * g + 0.11 * b, r - g, b - g


def faces(side: str, chain: TextureChain, key, only: Sequence[str] = ()) -> List[_Face]:
    """Every block that `chain` can draw, seen from one side."""
    if (key, side) not in _KNOWN:
        found = []
        for n in names(chain):
            state = n.replace("facing=side", f"facing={'south' if side == 'up' else side}")
            base = state.split("[")[0]
            pic = face(state, side, chain)
            if pic is None:
                continue
            found.append(_Face(state, pic))
            if "axis=" in state and "axis=y" not in state:       # bark lies the other way round on the opposite wall, and the sides were named by eye
                found.append(_Face(state, pic[::-1]))
            if base in _MIRRORED:
                found.append(_Face(state, [pic[k // N * N + N - 1 - k % N] for k in range(N * N)]))
        _KNOWN[(key, side)] = found
    return [f for f in _KNOWN[(key, side)] if not only or any(w in f.name for w in only)]


def _apart(vp: float, vt: float, both: float, pale: float) -> float:
    fade = max(pale, min(1.1, both / vt)) if vt > 1e-6 else 1.0      # from afar the drawing is paler, from near it is not: gravel is no smooth wood
    return math.sqrt(max(0.0, vp - 2 * fade * both + fade * fade * vt))


def _grain(look: "Look", f: _Face, n: int, dx: int, dy: int) -> Optional[float]:
    """How different the drawing is, the cell moved by (dx, dy)."""
    part, flat, want = look.window(n, dx, dy), f.flat[n], f.fine if n == N else f.coarse
    if part[1] is not None and flat is not None:
        return _apart(part[1][1], flat[1], sum(map(mul, part[1][0], flat[0])) / (n * n), look.pale)
    pairs = [(p, t) for p, t in zip(part[0], want) if p is not None and t is not None]
    if len(pairs) < n * n // 8:
        return None
    k = len(pairs)
    mp, mt = sum(p for p, _ in pairs) / k, sum(t for _, t in pairs) / k
    if mp <= 0 or mt <= 0:
        return None
    return _apart(sum((p / mp - 1) ** 2 for p, _ in pairs) / k, sum((t / mt - 1) ** 2 for _, t in pairs) / k, sum((p / mp - 1) * (t / mt - 1) for p, t in pairs) / k, look.pale)


class Look:
    """What a screenshot shows of one face: colours on a square grid with a margin of a quarter of a block round it."""

    def __init__(self, pic: Sequence[Optional[tuple]], wide: float):
        """wide: pixels per block on the screenshot."""
        size = N + N // 2                            # 16 texels and 4 more on each side
        middle = [pic[(j + N // 4) * size + i + N // 4] for j in range(N) for i in range(N)]
        known = [v for v in middle if v is not None]
        self.known = len(known) >= N * N // 2
        if not self.known:
            return
        self.sharp, self.size = wide >= 14, size
        self.pale = max(0.45, min(0.8, 0.45 + (wide - 14) / 26 * 0.35))
        self._parts: Dict[tuple, tuple] = {}
        self.mean = tuple(sum(v[i] for v in known) / len(known) for i in range(3))
        self.tone, m = _tone(self.mean), max(1.0, _light(self.mean))
        self.fine = [None if v is None else _light(v) / m for v in pic]
        self.coarse = [None if v is None else _light(v) / m for v in _shrink(pic, size, size // 2)]


    def window(self, n: int, dx: int, dy: int) -> tuple:
        """The n x n values of the cell moved by (dx, dy), and the same without their light."""
        key = (n, dx, dy)
        if key not in self._parts:
            cell, size = (self.fine, self.size) if n == N else (self.coarse, self.size // 2)
            pad = (size - n) // 2
            v = [t for j in range(n) for t in cell[(j + pad + dy) * size + pad + dx:(j + pad + dy) * size + pad + dx + n]]
            self._parts[key] = v, _flat(v)
        return self._parts[key]


def _alike(looks: Dict[tuple, Look]) -> List[List[tuple]]:
    """Cells that show the same block, together: the likeliest name is looked for once for all of them."""
    groups: List[List[tuple]] = []
    for c, v in looks.items():
        for g in groups:
            w = looks[g[0]]
            if sum(abs(p - q) for p, q in zip(v.tone[1:], w.tone[1:])) < 0.05 and abs(v.tone[0] - w.tone[0]) < 0.1:
                pairs = [(p, q) for p, q in zip(v.coarse, w.coarse) if p is not None and q is not None]
                if pairs and math.sqrt(sum((p - q) ** 2 for p, q in pairs) / len(pairs)) < 0.05:
                    g.append(c)
                    break
        else:
            groups.append([c])
    return groups


_STEPS = ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1))
# Places are lit in white, in the yellow of torches, and in the blue of the night: (red against green, blue against green), as logarithms.
_LIGHTS = [(0.05 * i, -0.06 * j) for i in range(-2, 8) for j in range(-3, 10) if -3 <= i - j + 1 <= 4]


def _base(row) -> str:
    return row[1].name.split("[")[0]


def _wood(base: str) -> Optional[str]:
    return max((w for w in _WOODS + ["crimson", "warped"] if base.replace("stripped_", "").startswith(w + "_")), key=len, default=None)


def name_all(looks: Dict[tuple, Look], known: List[_Face], hint: Optional[tuple] = None, out_light: Optional[list] = None) -> Dict[tuple, List[Tuple[float, str]]]:
    """The likeliest blocks of every cell, best first, as (doubt, block). The light of the place (torches, night, shade) is found from all the cells together.
    hint: the light (red against green, blue against green) found on another wall of the same picture; the one found here goes into out_light."""
    looks = {c: v for c, v in looks.items() if v.known}
    groups, grains = _alike(looks), []
    groups.sort(key=len, reverse=True)

    def doubt(row, light, bright):
        t, _, shift = row
        return t + 0.8 * (abs(shift[1] - light[0]) + abs(shift[2] - light[1])) + (0 if bright is None else 0.35 * max(0.0, abs(shift[0] - bright) - 0.1))

    def lit(groups, grains):
        """The light that explains most cells: (its colour, its strength)."""
        def total(light):
            return sum(min(0.5, min((doubt(r, light, None) for r in rows), default=0.5)) * math.sqrt(len(g)) for g, rows in zip(groups, grains)) + (0.06 * (abs(light[0]) + abs(light[1])) if hint is None else 0.4 * (abs(light[0] - hint[0]) + abs(light[1] - hint[1]))) * sum(math.sqrt(len(g)) for g in groups)
        light, bright = min(_LIGHTS + ([hint] if hint else []), key=total), None
        for _ in range(3):
            best = [min(rows, key=lambda r: doubt(r, light, bright)) for rows in grains if rows]
            best = sorted(best, key=lambda r: doubt(r, light, bright))[:max(2, len(best) * 2 // 3)]
            if not best:
                break
            near = [sorted(r[2][i] for r in best)[len(best) // 2] for i in range(3)]
            light, bright = light if hint else (near[1], near[2]), near[0]
        return light, bright

    about = hint
    for k, g in enumerate(groups):                   # every block, coarsely: a plain one must not push out the right one before its colour is looked at
        if k == 30 and about is None:                # from here on the light is known well enough to leave out what has another colour
            about, _ = lit(groups[:30], [sorted(((r[0][0], r[1], r[2]) for r in rows), key=lambda r: r[0])[:160] for rows in grains])
        v, rows, (red, blue), room = looks[g[0]], [], about or (0, 0), 0.5 if about else 1.2
        for f in known:
            if abs(v.tone[1] - f.tone[1] - red) + abs(v.tone[2] - f.tone[2] - blue) <= room:
                near = [(t, dx, dy) for dx, dy in _STEPS for t in [_grain(v, f, N // 2, dx, dy)] if t is not None]
                if near:
                    rows.append((min(near), f, [p - q for p, q in zip(v.tone, f.tone)]))
        grains.append(rows)

    coarse = [[(r[0][0], r[1], r[2]) for r in rows] for rows in grains]
    light, _ = lit(groups[:40], [sorted(rows, key=lambda r: r[0])[:160] for rows in coarse[:40]])
    fine = []
    for g, rows in zip(groups, grains):
        v, out = looks[g[0]], []
        by_light = sorted(rows, key=lambda r: doubt((r[0][0], r[1], r[2]), light, None))[:32]
        by_shape = sorted(rows, key=lambda r: r[0][0] + 0.2 * (abs(r[2][1] - light[0]) + abs(r[2][2] - light[1])))[:40]    # a torch at one end of the wall
        rows = list({id(r): r for r in by_light + by_shape}.values())
        for (t, dx, dy), f, shift in rows:
            if v.sharp:
                near = [_grain(v, f, N, 2 * dx + i, 2 * dy + j) for i in (-1, 0, 1) for j in (-1, 0, 1) if abs(2 * dx + i) <= 4 and abs(2 * dy + j) <= 4]
                t = 0.4 * t + 0.6 * min(q for q in near + [9.0] if q is not None)
            out.append((t, f, shift))
        fine.append(out)
    grains = fine
    light, bright = lit(groups, grains)
    if out_light is not None:
        out_light.append(light)
    # A wall is made of few materials, and its light goes slowly from the blue of the night to the yellow of a torch: go by the neighbours one is sure of.
    first = {c: min(rows, key=lambda r: doubt(r, light, bright)) for g, rows in zip(groups, grains) if rows for c in g}
    unsure = {c: doubt(r, light, bright) for c, r in first.items()}
    for _ in range(5):                               # from the cells one is sure of to the next
        count: Dict[str, int] = {}
        for r in first.values():
            count[_base(r)] = count.get(_base(r), 0) + 1
        sure = [(c, r) for c, r in first.items() if r[0] < 0.1 and unsure[c] < 0.16 and count[_base(r)] > 1]
        woods: Dict[str, int] = {}
        for _, r in sure:
            woods[_wood(_base(r))] = woods.get(_wood(_base(r)), 0) + 1

        def usual(r) -> float:                       # what the wall already uses, and the other forms of its wood
            wood, much = _wood(_base(r)), max(3.0, 0.08 * len(first))
            return 0.05 * min(1.0, max(0, count.get(_base(r), 0) - 1) / much) + (0.03 * min(1.0, woods.get(wood, 0) / much) if wood else 0)
        final: Dict[tuple, list] = {}
        for g, rows in zip(groups, grains):
            for c in g:
                here, there = light, bright
                near = sorted(((c[0] - d[0]) ** 2 + (c[1] - d[1]) ** 2, r[2]) for d, r in sure if d != c)[:6]
                if len(near) >= 4:
                    w = [1 / (0.5 + d) for d, _ in near]
                    here, there = tuple(sum(k * t[i] for k, (_, t) in zip(w, near)) / sum(w) for i in (1, 2)), sum(k * t[0] for k, (_, t) in zip(w, near)) / sum(w)
                final[c] = sorted(((doubt(r, here, there) - usual(r), r) for r in rows), key=lambda t: t[0])
        first, unsure = {c: rows[0][1] for c, rows in final.items() if rows}, {c: rows[0][0] for c, rows in final.items() if rows}
    out = {}
    for c, rows in final.items():
        kept: Dict[str, float] = {}
        for d, r in rows:
            kept.setdefault(r[1].name, max(0.0, d))
        out[c] = [(d, n) for n, d in kept.items()]
    settle(out)
    return out


def settle(found: Dict[tuple, List[Tuple[float, str]]]) -> None:
    """On a soft image, the planks and the stripped log of a wood are the same brown. When both would do, a surface (two by two or more) is planks and a
    line is a log, as people build; the guesses are put in that order."""
    near = {}
    for c, rows in found.items():
        name = _base_name(rows[0][1]) if rows else ""
        if name.startswith("stripped_") and name.rsplit("_", 1)[-1] in ("log", "wood", "stem", "hyphae"):
            wood = name[9:].rsplit("_", 1)[0]
            d = next((d for d, n in rows if n == wood + "_planks"), None)
            if d is not None and d - rows[0][0] <= 0.055:
                near[c] = wood
    for (x, y), wood in near.items():
        if any(all(near.get((x + i, y + j)) == wood for i in (0, a) for j in (0, b)) for a in (-1, 1) for b in (-1, 1)):
            rows = found[(x, y)]
            found[(x, y)] = [(rows[0][0], wood + "_planks")] + [r for r in rows if r[1] != wood + "_planks"]


def _base_name(state: str) -> str:
    return state.split("[")[0]
