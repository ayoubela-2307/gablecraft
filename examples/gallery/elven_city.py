"""Request (vague): "An elven city in giant trees, joined by hanging bridges." Direct mode, with the tools of `grove`.
Choices: six silver trees with golden leaves on a mossy clearing. The mother tree carries a market square 21 blocks up and the great hall 41 up;
round it, a home, two houses over the pond, a library, a workshop and a garden with a lookout. Ramps climb two of the trunks, seven bridges
close the loop, and all of it is walked without a jump. White walls and sea-green roofs under the gold."""
import math

from _common import run

from mcbuild import Build, grove, interiors, light, nature, physics, props, village
from mcbuild.noise import hash01, value_noise3

SEED, R = 11, 70
BASE = 5                                                 # feet on the ground, at the foot of the trees
AIR = "minecraft:air"
# name: x, z, height, girth, seed, start of the crown, spread, boughs
TREES = {"mother": (0, 0, 94, 6.6, 4, .74, 23, 11), "home": (-44, -14, 62, 4.0, 5, .68, 15, 8), "pond": (-27, 38, 56, 4.0, 8, .62, 15, 8),
         "library": (32, 36, 74, 4.4, 12, .74, 16, 8), "craft": (47, -12, 60, 4.0, 15, .66, 15, 8), "garden": (10, -48, 80, 4.6, 19, .74, 17, 9)}
SQUARE, HALL, HOME, POND, LIBRARY, CRAFT, GARDEN, LOOKOUT = 26, 46, 30, 22, 42, 32, 42, 57
PODS = {"kitchen": ("pond", 35, POND), "bedroom": ("pond", 150, POND), "workshop": ("craft", 15, CRAFT), "bathroom": ("craft", -75, CRAFT)}


def at(tree, angle, d):
    a = math.radians(angle)
    return round(TREES[tree][0] + d * math.cos(a)), round(TREES[tree][1] + d * math.sin(a))


def towards(a, b):
    return math.degrees(math.atan2(TREES[b][1] - TREES[a][1], TREES[b][0] - TREES[a][0]))


# ------------------------------------------------------------------------------------------------ ground
def lay_ground(b):
    def height(x, z):
        v = 4 + 3.2 * (value_noise3(x, 0, z, 26.0, SEED) - .5) + 1.6 * (value_noise3(x, 1, z, 9.0, SEED) - .5)
        near = min(math.hypot(x - t[0], z - t[1]) - 2.2 * t[3] for t in TREES.values())
        k = min(1.0, max(0.0, (near - 1) / 8))
        return round(4 + (v - 4) * k)
    ground = nature.terrain(b, -R, -R, R, R, 0, 3, heightmap=height)
    edge = lambda x, z: R - 6 + 7 * (value_noise3(x, 5, z, 11.0, SEED) - .5)  # noqa: E731
    gone = {c for c in ground if math.hypot(*c) > edge(*c)}
    for p in [p for p in b.blocks if (p[0], p[2]) in gone]:
        del b.blocks[p]
    return {c: y for c, y in ground.items() if c not in gone}


def grow_ground(b, ground, feet):
    """Water, trails, moss in the shade, a gate where the trail comes in, small trees at the edge."""
    wet = nature.river(b, ground, [(69, 12), (46, 15), (25, 18), (10, 29), (7, 48), (12, 69)], 7, 2, seed=4)
    (mx, mz), (px, pz) = feet
    for pts in ([(-66, 12), (-44, 10), (-24, 16), (-10, 15), (mx, mz + 2)], [(-34, 13), (-38, 24), (px - 1, pz)]):
        nature.trail(b, pts, ground, 3, seed=2)
    gate(b, -52, ground.get((-52, 11), 4) + 1, 11)
    for (x, z), y in ground.items():
        if b.get(x, y, z) != "minecraft:grass_block":
            continue
        d = min(math.hypot(x - t[0], z - t[1]) / (6 * t[3]) for t in TREES.values()) + .8 * (value_noise3(x, 0, z, 7.0, SEED + 5) - .5)
        v = value_noise3(x, 1, z, 5.0, SEED + 6)
        if d < .85:
            b.set(x, y, z, "moss_block" if v < .5 else "podzol" if v > .74 else "grass_block")
    for i, (x, z) in enumerate(((-12, 26), (22, 26), (-50, 22), (20, -20), (-24, -34), (52, 28), (-10, 54))):
        nature.boulders(b, x, z, ground, 1.5 + .4 * (i % 3), 3, seed=i)
    for x, z, f in ((-58, 15, "north"), (-36, 15, "north"), (-14, 18, "north"), (-39, 27, "east")):
        if (x, z) in ground and (x, z) not in wet:
            props.lamp_post(b, x, ground[(x, z)] + 1, z, facing=f, wood="dark_oak")
    middle = {c for c in ground if math.hypot(*c) < 45 or min(math.hypot(c[0] - t[0], c[1] - t[1]) for t in TREES.values()) < 17
              or abs(c[1] - 12) < 7 and c[0] < 0}
    nature.woods(b, ground, ("spruce", "birch", "oak"), .55, ("small", "small", "medium"), keep=middle, seed=SEED)
    nature.undergrowth(b, ground, .3, flowers=("lily_of_the_valley", "azure_bluet", "allium", "blue_orchid"), seed=SEED)
    for (x, z), y in ground.items():                     # fallen gold
        if b.get(x, y + 1, z) == AIR and b.get(x, y, z).split(":")[1] in ("grass_block", "moss_block", "podzol") and hash01(x, 7, z, SEED) < .1:
            b.set(x, y + 1, z, f"leaf_litter[facing={'north' if hash01(x, 8, z, SEED) < .5 else 'east'},segment_amount={1 + int(4 * hash01(x, 9, z, SEED))}]")


def gate(b, x, y, z):
    """Two white horns that lean towards each other over the trail."""
    for s in (-1, 1):
        for k in range(8):
            off = round(3.6 - 3.1 * (k / 7) ** 2.2)
            for i in ((-1, 0) if k < 1 else (0,)):
                b.fill(x + i, y + k - (2 if k == 0 else 0), z + s * off, x + i, y + k, z + s * off, "pale_oak_planks")
            nxt = round(3.6 - 3.1 * ((k + 1) / 7) ** 2.2)
            for o in range(nxt, off):
                b.set(x, y + k, z + s * o, "pale_oak_planks")
    b.set(x, y + 7, z, "pale_oak_planks")
    b.set(x, y + 8, z, "waxed_oxidized_cut_copper_slab[type=bottom]")
    b.set(x, y + 6, z, "iron_chain[axis=y]")
    b.set(x, y + 5, z, "lantern[hanging=true]")


# ------------------------------------------------------------------------------------------------ the ways
def lay_ways(trees):
    w = grove.Walks(trees.values())
    x, z = TREES["mother"][:2]
    feet = [w.ramp(x, z, 8, BASE, SQUARE, end=60, width=3)]
    w.deck(x, z, 16.5, SQUARE)
    w.ramp(x, z, 7.4, SQUARE, HALL, end=250, width=2.6)
    w.deck(x, z, 18.5, HALL)
    w.deck(*TREES["home"][:2], 12.5, HOME)
    w.deck(*TREES["library"][:2], 13, LIBRARY)
    w.deck(*TREES["garden"][:2], 13.5, GARDEN)
    w.ramp(*TREES["garden"][:2], 5.6, GARDEN, LOOKOUT, end=200, width=2)
    w.deck(*TREES["garden"][:2], 10.4, LOOKOUT)
    feet.append(w.ramp(*TREES["pond"][:2], 5.6, BASE, POND, end=250, width=2.4))
    w.deck(*TREES["pond"][:2], 9.5, POND)
    w.deck(*TREES["craft"][:2], 9.5, CRAFT)
    for tree, angle, y in PODS.values():
        w.deck(*at(tree, angle, 13), 7.5, y)
    mid = lambda t, y: (*TREES[t][:2], y)  # noqa: E731
    for p, q, sag in ((mid("mother", SQUARE), mid("pond", POND), 1.2), (mid("mother", SQUARE), mid("craft", CRAFT), .8),
                      (mid("mother", HALL), mid("library", LIBRARY), .8), (mid("mother", HALL), mid("garden", GARDEN), .8),
                      (mid("garden", GARDEN), mid("home", HOME), 1.4), (mid("home", HOME), mid("pond", POND), 1.6),
                      (mid("library", LIBRARY), mid("craft", CRAFT), .4)):
        w.bridge(p, q, width=3, sag=sag)
    return w, feet


# ------------------------------------------------------------------------------------------------ life
def arc(cx, cz, r, a0, a1):
    """The cells of a circle between two angles, one after the other."""
    out = []
    for k in range(int(r * math.radians(a1 - a0) * 3) + 1):
        a = math.radians(a0 + math.degrees(k / 3 / r))
        c = round(cx + r * math.cos(a)), round(cz + r * math.sin(a))
        if c not in out:
            out.append(c)
    return out


def side(cx, cz, x, z):
    """The side that looks towards the middle."""
    dx, dz = cx - x, cz - z
    return ("east" if dx > 0 else "west") if abs(dx) >= abs(dz) else ("south" if dz > 0 else "north")


BACK = {"east": "west", "west": "east", "north": "south", "south": "north"}


def free(b, x, y, z, busy, n=2):
    return (x, z) not in busy and all(b.get(x, y + k, z) == AIR for k in range(n)) and b.get(x, y - 1, z) != AIR and "slab" not in b.get(x, y - 1, z)


def hang(b, x, y, z, drop, lamp="lantern"):
    if all(b.get(x, y - k, z) == AIR for k in range(drop + 2)) and b.get(x, y + 1, z) != AIR:
        for k in range(drop):
            b.set(x, y - k, z, "iron_chain[axis=y]")
        b.set(x, y - drop, z, f"{lamp}[hanging=true]")
        return True
    return False


def great_hall(b, busy):
    """A long table that follows the wall, a throne between two trees in pots, chandeliers between the trunk and the wall."""
    cx, cz = TREES["mother"][:2]
    y = HALL
    for r, a0, a1, what in ((8.7, 298, 392, "table"), (10, 298, 392, "out"), (7.4, 300, 390, "in")):
        for i, (x, z) in enumerate(arc(cx, cz, r, a0, a1)):
            if not free(b, x, y, z, busy):
                continue
            if what == "table":
                b.set(x, y, z, "dark_oak_slab[type=top]")
                if i % 4 == 1:
                    b.set(x, y + 1, z, ("candle[candles=3,lit=true]", "potted_azure_bluet", "candle[candles=2,lit=true]", "cake")[i // 4 % 4])
            elif i % 2:
                f = side(cx, cz, x, z)
                b.set(x, y, z, f"pale_oak_stairs[facing={BACK[f] if what == 'out' else f}]")
    tx, tz = arc(cx, cz, 10.4, 112, 113)[0]
    f = side(cx, cz, tx, tz)
    for i in range(-2, 3):
        for j in range(-1, 3):
            if math.hypot(tx + i - cx, tz + j - cz) < 12 and (tx + i, tz + j) not in busy and b.get(tx + i, y, tz + j) == AIR:
                b.set(tx + i, y, tz + j, "pale_oak_slab[type=bottom]" if j < 0 or abs(i) == 2 else "pale_oak_planks")
    b.set(tx, y + 1, tz + 1, f"dark_prismarine_stairs[facing={BACK[f]}]")
    b.set(tx, y + 2, tz + 2, "gold_block") if b.get(tx, y + 2, tz + 2) == AIR else None
    for i in (-1, 1):
        b.set(tx + i, y + 1, tz + 1, "potted_flowering_azalea_bush")
    for x, z in arc(cx, cz, 8.8, 0, 359)[::7]:
        top = next((yy for yy in range(y + 3, y + 26) if b.get(x, yy, z) != AIR), None)
        if top and (x, z) not in busy:
            hang(b, x, top - 1, z, max(1, top - y - 5))
    for a in (205, 222, 70, 84, 150, 330):               # shelves and barrels against the wall
        x, z = arc(cx, cz, 11.4, a, a + 1)[0]
        if free(b, x, y, z, busy):
            f = side(cx, cz, x, z)
            b.set(x, y, z, ("chiseled_bookshelf[facing=%s]" % f, "barrel[facing=%s]" % f, "bookshelf")[a % 3])
            b.set(x, y + 1, z, ("decorated_pot[facing=%s]" % f, "bookshelf", "potted_fern")[a % 3])


def hanging_garden(b, busy):
    """The deck turned to moss: flowers, two cherry trees, a little pool, a path of planks all round."""
    cx, cz = TREES["garden"][:2]
    y, beds = GARDEN, {}
    for x in range(cx - 13, cx + 14):
        for z in range(cz - 13, cz + 14):
            d = math.hypot(x - cx, z - cz) + 1.6 * (value_noise3(x, 0, z, 5.0, SEED) - .5)
            if 8.6 < d < 12 and (x, z) not in busy and b.get(x, y - 1, z) == "minecraft:spruce_planks" and b.get(x, y, z) == AIR:
                beds[(x, z)] = y - 1
                b.set(x, y - 1, z, "moss_block" if value_noise3(x, 2, z, 4.0, SEED) < .5 else "grass_block")
    px, pz = arc(cx, cz, 10.4, 10, 11)[0]
    for i, j in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
        if (px + i, pz + j) in beds:
            del beds[(px + i, pz + j)]
            b.set(px + i, y - 2, pz + j, "moss_block")
            b.set(px + i, y - 1, pz + j, "water")
    for a, h, s in ((60, 6, 1), (180, 6, 5)):
        x, z = arc(cx, cz, 10.4, a, a + 1)[0]
        if (x, z) in beds:
            nature.tree(b, x, y, z, "cherry", h, seed=s, size="small")
    nature.undergrowth(b, beds, .55, flowers=("allium", "azure_bluet", "pink_tulip", "cornflower"), seed=3)
    for a in (35, 205):
        x, z = arc(cx, cz, 11.6, a, a + 1)[0]
        if free(b, x, y, z, busy):
            props.bench(b, x, y, z, facing=side(cx, cz, x, z), wood="pale_oak")


def furnish_all(b, busy):
    great_hall(b, busy[HALL])
    hanging_garden(b, busy[GARDEN])
    lx, lz = TREES["library"][:2]
    interiors.furnish_round(b, lx, lz, 9, LIBRARY, "library", "dark_oak", "cyan", None, busy[LIBRARY], 2)
    hx, hz = TREES["home"][:2]
    interiors.furnish_round(b, hx, hz, 8, HOME, "living", "pale_oak", "cyan", None, busy[HOME], 3)
    for room, (tree, angle, y) in PODS.items():
        px, pz = at(tree, angle, 13)
        door = {at(tree, angle, 13 - k) for k in range(2, 7)}
        interiors.furnish_round(b, px, pz, 5, y, room, "pale_oak", "cyan", None, busy[y] | door, 4)
    # the market, 21 blocks above the ground
    for x, z, f, goods, colour in ((-13, 0, "east", "fruit", "cyan"), (0, -13, "south", "cloth", "yellow"), (0, 13, "north", "bread", "yellow"), (13, 3, "west", "flowers", "cyan")):
        village.stall(b, x, SQUARE, z, f, goods, colour, "pale_oak")
    # benches, pots and barrels on the open decks, against the houses or the trunks
    spots = [("mother", HALL, 16.4, a) for a in (20, 75, 110, 150, 215, 245, 310, 340)] + [("home", HOME, 10.6, a) for a in (100, 160, 215, 270, 0)] \
        + [("library", LIBRARY, 11.2, a) for a in (0, 60, 160, 270, 310)] + [("pond", POND, 7.6, a) for a in (90, 200, 330)] + [("craft", CRAFT, 7.6, a) for a in (60, 230, 330)]
    for i, (tree, y, r, a) in enumerate(spots):
        x, z = at(tree, a, r)
        if free(b, x, y, z, busy[y]):
            b.set(x, y, z, ("potted_flowering_azalea_bush", "barrel[facing=up]", "potted_azalea_bush", "decorated_pot[facing=north]", "potted_cherry_sapling")[i % 5])
            if i % 5 == 1:
                b.set(x, y + 1, z, "potted_blue_orchid")


def hang_all(b, trees, keep):
    """Lanterns and glowing vines under the rims of the decks and under the boughs."""
    rims = [(p, s) for p, s in b.blocks.items() if s == "minecraft:dark_oak_planks" and b.get(p[0], p[1] - 1, p[2]) == AIR]
    done = []
    for (x, y, z), _ in sorted(rims, key=lambda e: hash01(*e[0], SEED)):
        if y < SQUARE - 6 or any(math.dist((x, y, z), q) < 6 for q in done) or any((x, y - k, z) in keep for k in range(1, 9)):
            continue
        v = hash01(x, y + 1, z, SEED)
        if v < .45:
            if hang(b, x, y - 1, z, 2 + int(10 * v)):
                done.append((x, y, z))
        else:
            n = 2 + int(8 * (v - .45) / .55)
            if all(b.get(x, y - k, z) == AIR for k in range(1, n + 1)):
                for k in range(1, n + 1):
                    b.set(x, y - k, z, "cave_vines[age=25,berries=true]" if k == n else f"cave_vines_plant[berries={'true' if k % 2 else 'false'}]")
                done.append((x, y, z))
    for t in trees.values():
        for i, pts in enumerate(t.limbs):
            for f in (.45, .8):
                x, y, z = (round(c) for c in pts[int(f * (len(pts) - 1))])
                y = next((yy for yy in range(y, y - 8, -1) if b.get(x, yy, z) == AIR), None)
                if y and not any((x, y - k, z) in keep for k in range(8)):
                    hang(b, x, y, z, 2 + int(5 * t.rnd(i, 30)))


def glow(b, ground, ways):
    """No dark corner where a monster could appear, not even in the woods: lights under the moss, lichen on the roots, boughs and eaves, lanterns on the decks
    beside the trunks."""
    spots = [(x, y + 1, z) for (x, z), y in ground.items() if b.get(x, y, z).split(":")[1].split("[")[0] in ("grass_block", "moss_block", "podzol", "coarse_dirt", "dirt")
             and all((x + i, z + j) in ground for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1)))]           # never seen in the cut at the edge
    decks = [(x, h // 2, z) for (x, z), hs in ways.items() for h, k in hs.items() if k == "deck"]
    roots = {(x, y + 1, z) for (x, y, z), s in b.blocks.items() if ("_wood" in s or s.endswith("_cut_copper")) and b.get(x, y + 1, z) == b.get(x, y + 2, z) == AIR}
    for apart in (9, 6, 3):
        lit, done = light.levels(b), []
        for x, y, z in sorted((p for p in spots + decks + sorted(roots) if not lit.get(p)), key=lambda p: hash01(*p, SEED + 9)):
            if not physics.passable(b.get(x, y, z)) or any(abs(x - i) + abs(y - j) + abs(z - k) < apart for i, j, k in done):
                continue
            if (x, y, z) in roots:
                b.set(x, y, z, "glow_lichen[down=true]")
            elif y < SQUARE - 6:
                if b.get(x, y + 1, z) != AIR:
                    continue
                b.set(x, y - 1, z, "shroomlight")
                b.set(x, y, z, "moss_carpet")
            elif b.get(x, y, z) == AIR and any("_wood" in b.get(x + i, y, z + j) for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                b.set(x, y, z, "lantern[hanging=false]")
            else:
                continue
            done.append((x, y, z))


def make_elven_city():
    b = Build("elven_city")
    ground = lay_ground(b)
    trees = {n: grove.trunk(b, x, BASE, z, h, g, seed=s) for n, (x, z, h, g, s, *_) in TREES.items()}
    w, feet = lay_ways(trees)
    w.build(b)
    keep = w.clear()

    # houses
    M, L, H, G = (TREES[n][:2] for n in ("mother", "library", "home", "garden"))
    keep |= grove.bower(b, *(M[0], HALL, M[1]), 13, doors=(towards("mother", "garden"), towards("mother", "library"), 180), height=6, bays=16, eaves=3,
                        trunk=trees["mother"], floor="stripped_spruce_wood")
    keep |= grove.bower(b, L[0], LIBRARY, L[1], 9, doors=(towards("library", "mother"), towards("library", "craft")), height=5, trunk=trees["library"])
    keep |= grove.bower(b, H[0], HOME, H[1], 8.5, doors=(towards("home", "garden"), towards("home", "pond")), trunk=trees["home"])
    keep |= grove.bower(b, G[0], LOOKOUT, G[1], 8.6, doors=(20, 110, 200, 290), glass=None, trunk=trees["garden"], eaves=2)
    for tree, angle, y in PODS.values():
        px, pz = at(tree, angle, 13)
        keep |= grove.bower(b, px, y, pz, 5, doors=(angle + 180,))

    ways = w.cells()
    busy = {y: {c for c, hs in ways.items() if any(k != "deck" and 2 * y - 7 < h < 2 * y + 6 for h, k in hs.items())}
            for y in (SQUARE, HALL, HOME, POND, LIBRARY, CRAFT, GARDEN)}
    furnish_all(b, busy)
    for (x, z), hs in ways.items():                      # nothing grows over the ramps
        for y in {h // 2 + k for h, kind in hs.items() if kind == "ramp" for k in range(1, 4)}:
            if "cherry_" in b.get(x, y, z):
                b.set(x, y, z, AIR)

    # crowns grow round what is built
    for n, t in trees.items():
        t.crown(*TREES[n][5:], ground)
        for y, r in {"mother": ((SQUARE, 16), (HALL, 18)), "home": ((HOME, 12),), "library": ((LIBRARY, 12.5),), "garden": ((GARDEN, 13), (LOOKOUT, 10)),
                     "pond": ((POND, 9),), "craft": ((CRAFT, 9),)}[n]:
            t.brackets(y, r, 9 if n == "mother" else 7)
        for tree, angle, y in PODS.values():
            if tree == n:
                (x, z), (ex, ez) = t.centre(y - 14 - BASE), at(tree, angle, 14)
                t.limb([(x, y - 13, z), ((x + ex) / 2, y - 10, (z + ez) / 2), (ex, y - 2, ez)], 1.4, .8, collar=.6)
        t.plant(b, keep)
    grow_ground(b, ground, feet)
    hang_all(b, trees, keep)
    physics.mend(b)
    glow(b, ground, ways)
    light.brighten(b)
    return b


if __name__ == "__main__":
    run(make_elven_city, "elven_city")
