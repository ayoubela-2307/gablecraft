"""Request (vague): "A steampunk workshop with an airship moored to it."

Choices: works that look as if they run. Steam is made in a boiler house with a saw-tooth roof and two tall stacks, and used
in a brick hall under a vault of green copper; a great cog frames the round window over its door. The clock tower carries a
mooring deck: a gangway leads to an airship that can be visited, cabin and hold included. Around it, a quay with a crane and a
paddle steamer, a railway with its engine, and a wood kept away from the front, so that nothing hides the works. Two metals
only, bright copper for what turns and green copper for the roofs, on brick and dark stone. Minecraft 1.21.9 or later.
"""
import math

from _common import run

from mcbuild import Build, Material, elements, light, nature, paint, physics, props, roofs, shapes, steam
from mcbuild.noise import fbm2, hash01, value_noise3

WIDTH, LENGTH = 116, 100
G, F, TOP = 12, 13, 26                                   # the ground, the floor of the works, where the vault springs
CAN0, CAN1, WATER = 88, 100, 10                          # the canal
AIR = "minecraft:air"
SIDES = {"north": (0, -1), "south": (0, 1), "west": (-1, 0), "east": (1, 0)}
BACK = {"north": "south", "south": "north", "west": "east", "east": "west"}

BRICK = "white_wool"                                     # painted at the end, from granite down to bricks
STONE = Material([("stone_bricks", 5), ("tuff_bricks", 2), ("polished_andesite", 1), ("cracked_stone_bricks", 1)], scale=2.5, seed=3)
DARK = Material([("deepslate_bricks", 4), ("deepslate_tiles", 2), ("cracked_deepslate_bricks", 1)], scale=2.5, seed=4)
FLOOR = Material([("polished_andesite", 3), ("stone_bricks", 2), ("smooth_stone", 1)], scale=2, seed=6)
PAVING = Material([("stone_bricks", 4), ("andesite", 3), ("polished_andesite", 2), ("cobblestone", 2), ("gravel", 1)], scale=2.4, seed=9, grain=.3)
BLACK, TRIM = "polished_blackstone_bricks", "polished_blackstone_brick_stairs"
LAMP, HANGING, CHAIN = "waxed_copper_lantern[hanging=false]", "waxed_copper_lantern[hanging=true]", "waxed_copper_chain[axis=y]"
GREEN, EAVES = "waxed_weathered_cut_copper", "waxed_exposed_cut_copper"


def patina(x, y, z):
    return "waxed_oxidized_cut_copper" if value_noise3(x, y, z, 4.5, 8) > .6 else GREEN


def ring(r):
    """(u, v, distance) of the cells of a disc."""
    n = int(r) + 1
    return [(u, v, math.hypot(u, v)) for u in range(-n, n + 1) for v in range(-n, n + 1) if math.hypot(u, v) <= r]


def stairs(name, facing, half="bottom"):
    return f"{name}_stairs[facing={facing},half={half}]"


def walls(b, x0, z0, x1, z1, y0, y1, spec):
    for a, c, d, e in ((x0, z0, x1, z0), (x0, z1, x1, z1), (x0, z0, x0, z1), (x1, z0, x1, z1)):
        b.fill(a, y0, c, d, y1, e, spec)


def pilaster(b, x, z, facing, y1):
    x, z = x + SIDES[facing][0], z + SIDES[facing][1]
    b.fill(x, F + 1, z, x, F + 2, z, STONE)
    b.fill(x, F + 3, z, x, y1 - 1, z, BRICK)
    b.set(x, y1, z, stairs("stone_brick", BACK[facing]))


def cornice(b, x0, z0, x1, z1, y, skip=lambda x, z: False):
    """A dark line of corbels under the eaves, one block out."""
    line = [(x, z, f) for x in range(x0 - 1, x1 + 2) for z, f in ((z0 - 1, "south"), (z1 + 1, "north"))]
    line += [(x, z, f) for z in range(z0, z1 + 1) for x, f in ((x0 - 1, "east"), (x1 + 1, "west"))]
    for x, z, f in line:
        if not skip(x, z) and b.get(x, y, z) == AIR:
            b.set(x, y, z, stairs("polished_blackstone_brick", f, "top"))


def arched_window(b, facing, wall, start, y, width, height, sill=True):
    """Panes under a round arch of dark bricks. wall: x or z of the wall; start: the lowest coordinate along it; y: the lowest pane."""
    dx, dz = SIDES[facing]
    at = (lambda u, v, n=0: (start + u, y + v, wall + n * dz)) if dz else (lambda u, v, n=0: (wall + n * dx, y + v, start + u))
    for u in range(-1, width + 1):
        for v in range(height + 1):
            d = math.hypot(u - (width - 1) / 2, max(0, v - height + width / 2 + .5))
            if 0 <= u < width and d <= width / 2 + .05:
                b.set(*at(u, v), "glass_pane")
            elif d <= width / 2 + 1.1:
                b.set(*at(u, v), BLACK)
        if sill:
            b.set(*at(u, -1), "stone_bricks")
            b.set(*at(u, -1, 1), stairs("stone_brick", BACK[facing], "top"))


# ---------------------------------------------------------------- the machine hall: x 28..58, z 38..56, its porch x 37..49, z 56..60

def over_hall(z):
    return TOP + 9 * max(0, 1 - ((z - 47) / 10.6) ** 2) ** .5


def over_porch(x):
    return TOP + 7 * max(0, 1 - ((x - 43) / 7.6) ** 2) ** .5


def hall(b):
    b.fill(28, G - 1, 38, 58, F, 56, STONE)
    b.fill(37, G - 1, 56, 49, F, 60, STONE)
    b.fill(29, F, 39, 57, F, 55, FLOOR)
    b.fill(38, F, 56, 48, F, 59, FLOOR)
    walls(b, 28, 38, 58, 56, F + 1, TOP - 1, BRICK)
    walls(b, 37, 56, 49, 60, F + 1, TOP - 1, BRICK)
    walls(b, 28, 38, 58, 56, F + 1, F + 2, STONE)
    walls(b, 37, 56, 49, 60, F + 1, F + 2, STONE)
    walls(b, 28, 38, 58, 56, TOP - 1, TOP - 1, STONE)
    b.fill(38, F + 1, 55, 48, TOP + 4, 59, AIR)
    # the porch first, then the long roof, each cut where the other passes
    roofs.barrel(b, 28, 38, 58, 56, TOP, patina, "x", rise=9, rib=EAVES, glass="glass", gable_fill=BRICK,
                 cut=lambda x, y, z: z > 47 and 37 <= x <= 49 and y < over_porch(x) - 1.4)
    roofs.barrel(b, 37, 47, 49, 60, TOP, patina, "z", rise=7, rib=EAVES, rib_every=99, cut=lambda x, y, z: z < 48 or y < over_hall(z) - 1.6)
    for x in range(37, 50):
        for y in range(TOP, int(over_porch(x)) + 1):
            if "copper" in b.get(x, y, 61):
                break
            b.set(x, y, 60, BRICK)
    # a round window in a great cog
    for u, v, d in ring(6.2):
        b.set(43 + u, 25 + v, 60, "glass_pane" if d <= 3.3 else BLACK)
    steam.gear(b, 43, 25, 61, "z", 4, spokes=4, teeth=12, tooth="waxed_copper_block")
    # the door below it, its two leaves slid aside on their rail
    for u in range(-3, 4):
        for v in range(6):
            d = math.hypot(u, max(0, v - 2.6))
            if d <= 3.7:
                b.set(43 + u, F + 1 + v, 60, AIR if d <= 2.6 else BLACK)
    for x in (38, 39, 47, 48):
        for v in range(5):
            b.set(x, F + 1 + v, 61, "spruce_planks" if v % 2 else "stripped_spruce_wood[axis=y]")
    b.fill(38, F + 6, 61, 48, F + 6, 61, EAVES + "_slab[type=bottom]")
    b.fill(40, F, 61, 46, F, 61, stairs("stone_brick", "north"))
    for x, z, f in [(x, 56, "south") for x in (28, 36, 50, 58)] + [(x, 38, "north") for x in (28, 34, 40, 46, 52, 58)] + [(37, 60, "south"), (49, 60, "south"), (28, 38, "west")]:
        pilaster(b, x, z, f, TOP - 2)
    cornice(b, 28, 38, 58, 56, TOP - 1, skip=lambda x, z: 37 <= x <= 49 and z > 50 or x > 58)
    for z in range(58, 61):
        b.set(36, TOP - 1, z, stairs("polished_blackstone_brick", "east", "top"))
        b.set(50, TOP - 1, z, stairs("polished_blackstone_brick", "west", "top"))
    for x in (30, 52):
        arched_window(b, "south", 56, x, F + 4, 5, 8)
    for x in (30, 36, 42, 48, 54):
        arched_window(b, "north", 38, x, F + 4, 3, 7)
    for u, v, d in ring(6.3):                                # a fan of glass in the west gable
        if v >= 0:
            b.set(28, TOP + 1 + v, 47 + u, "glass_pane" if d <= 5.3 else BLACK)
    b.fill(28, TOP, 41, 28, TOP, 53, BLACK)


# ---------------------------------------------------------------- where the steam is made: x 12..28, z 42..56

def boiler_house(b):
    top = 22
    b.fill(12, G - 1, 42, 27, F, 56, STONE)
    b.fill(13, F, 43, 27, F, 55, DARK)
    walls(b, 12, 42, 28, 56, F + 1, top, BRICK)
    walls(b, 12, 42, 28, 56, F + 1, F + 2, STONE)
    for z in (42, 56):
        b.fill(12, top, z, 27, top, z, STONE)
    for x0, w in ((12, 6), (18, 5), (23, 5)):                # saw teeth: glass to the west, copper down to the east
        for z in range(41, 58):
            gable = z in (42, 56)
            for i in range(w):
                y = top + 1 + min(4, w - 1 - i)
                green = patina(x0 + i, y, z)
                b.set(x0 + i, y, z, f"{green}_stairs[facing=west]" if i else green)
                if gable:
                    b.fill(x0 + i, top + 1, z, x0 + i, y - 1, z, BRICK)
            if 41 < z < 57:
                for y in range(top + 1, top + 5):
                    b.set(x0, y, z, BLACK if gable or z % 7 == 0 or y == top + 1 else "glass_pane")
            b.set(x0, top + 5, z, EAVES)
            b.set(x0 - 1, top + 5, z, EAVES + "_slab[type=top]")
    cornice(b, 12, 42, 27, 56, top, skip=lambda x, z: x > 27)
    for x in (12, 17, 22, 27):
        pilaster(b, x, 56, "south", top - 1)
    for z in (42, 49, 56):
        pilaster(b, 12, z, "west", top - 1)
    for z in (44, 51):
        arched_window(b, "west", 12, z, F + 3, 3, 5)
    for x in (13, 18, 23):
        arched_window(b, "south", 56, x, F + 3, 3, 5, sill=False)
    b.fill(28, F + 1, 46, 28, F + 5, 51, AIR)                # the way into the hall
    shapes.arch(b, 28, 45, 28, 52, F + 1, 7, 1, BLACK)
    steam.smokestack(b, 16, 35, G - 1, 55, 3.3, 2, BRICK)
    steam.smokestack(b, 25, 33, G - 1, 46, 2.9, 1.8, BRICK)
    for x, z in ((16, 38), (25, 36)):                        # their flues
        b.fill(x - 1, G - 1, z, x + 1, F, 41, STONE)
        b.fill(x - 1, F + 1, z, x + 1, F + 4, 41, BRICK)
        b.fill(x - 1, F + 5, z, x + 1, F + 5, 41, "waxed_cut_copper_slab[type=bottom]")


def great_boiler(b):
    """A boiler lying outside on two cradles, its pipes going into the works."""
    cy, cz = 17, 64
    b.fill(9, G, 59, 29, G, 69, Material([("stone_bricks", 2), ("andesite", 1), ("gravel", 1)], seed=2))
    for x in range(11, 29):
        end, band = x in (11, 28), x in (12, 17, 22, 27)
        for u, v, _ in ring(2.3 if end else 4.15 if x in (12, 27) else 3.35):
            b.set(x, cy + v, cz + u, "waxed_cut_copper" if end else BLACK if band else "waxed_copper_block")
    for x in (14, 15, 24, 25):
        for y in range(G + 1, cy):
            for z in range(cz - 3, cz + 4):
                if math.hypot(y - cy, z - cz) > 3.35:
                    b.set(x, y, z, STONE)
    for x in (15, 24):
        b.set(x, cy + 4, cz, "waxed_cut_copper")
        b.set(x, cy + 5, cz, "waxed_copper_bulb[lit=true]")
    for x in (19, 20):
        b.set(x, cy + 4, cz, "waxed_exposed_copper")
        b.set(x, cy + 5, cz, "waxed_lightning_rod[facing=up]")
    for x in (17, 22):
        steam.pipe(b, [(x, cy, cz - 4), (x, cy, 58)])
    steam.pipe(b, [(29, cy, cz), (31, cy, cz), (31, G, cz)])
    b.set(10, cy, cz, "ochre_froglight")                     # the gauge
    for v, u in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        b.set(10, cy + v, cz + u, "waxed_exposed_copper")
    for x in (14, 19, 25):
        b.set(x, cy, cz + 4, "dark_oak_trapdoor[facing=south,open=true]")


# ---------------------------------------------------------------- the clock tower: x 59..69, z 41..51; the deck on it at y 43

CLOCKS, DECK = 32, 43


def tower(b):
    x0, x1, z0, z1, cx, cz = 59, 69, 41, 51, 64, 46
    b.fill(x0, G - 1, z0, x1, F, z1, STONE)
    b.fill(x0 + 1, F + 1, z0 + 1, x1 - 1, DECK, z1 - 1, AIR)
    walls(b, x0, z0, x1, z1, F + 1, CLOCKS, BRICK)
    walls(b, x0, z0, x1, z1, F + 1, F + 3, STONE)
    for x in (x0, x1):
        for z in (z0, z1):
            for y in range(F + 1, CLOCKS + 1):
                b.set(x, y, z, BLACK if y % 4 < 2 else BRICK)
    cornice(b, x0, z0, x1, z1, CLOCKS)                       # the clocks stand one block out
    b.fill(x0, CLOCKS + 1, z0, x1, DECK - 1, z1, AIR)
    walls(b, x0 - 1, z0 - 1, x1 + 1, z1 + 1, CLOCKS + 1, DECK - 1, "dark_oak_planks")
    walls(b, x0 - 1, z0 - 1, x1 + 1, z1 + 1, CLOCKS + 1, CLOCKS + 1, STONE)
    for x in (x0 - 1, x1 + 1):
        for z in (z0 - 1, z1 + 1):
            b.fill(x, CLOCKS + 1, z, x, DECK - 1, z, "stripped_dark_oak_log[axis=y]")
    for f, x, z in (("south", cx, z1 + 1), ("north", cx, z0 - 1), ("west", x0 - 1, cz), ("east", x1 + 1, cz)):
        steam.clock(b, x, CLOCKS + 5, z, f, 4)
    b.fill(x0 - 2, DECK, z0 - 2, x1 + 2, DECK, z1 + 2, Material([("spruce_planks", 3), ("dark_oak_planks", 1)], seed=5))
    walls(b, x0 - 2, z0 - 2, x1 + 2, z1 + 2, DECK, DECK, EAVES)
    walls(b, x0 - 2, z0 - 2, x1 + 2, z1 + 2, DECK + 1, DECK + 1, "waxed_copper_bars")
    cornice(b, x0 - 1, z0 - 1, x1 + 1, z1 + 1, DECK - 1)
    for x in (x0 - 2, x1 + 2):
        for z in (z0 - 2, z1 + 2):
            b.fill(x, DECK + 1, z, x, DECK + 2, z, "polished_blackstone_brick_wall")
            b.set(x, DECK + 3, z, LAMP)
    for u, v, d in ring(3.5):                                # the lantern room under its dome
        if d > 2.6:
            post = {abs(u), abs(v)} in ({2}, {1, 3})
            b.fill(cx + u, DECK + 1, cz + v, cx + u, DECK + 5, cz + v, "stripped_dark_oak_log[axis=y]" if post else "glass_pane")
            b.set(cx + u, DECK + 6, cz + v, EAVES)
    b.fill(cx + 3, DECK + 1, cz, cx + 3, DECK + 2, cz, AIR)
    for k, r in enumerate((4.6, 4.3, 3.8, 3.0, 2.0, 1.0)):
        for u, v, d in ring(r):
            if d > r - 1.4 or k > 3:
                b.set(cx + u, DECK + 7 + k, cz + v, patina(cx + u, DECK + 7 + k, cz + v))
    for k, s in enumerate(("waxed_cut_copper", "waxed_copper_block", "waxed_lightning_rod[facing=up]")):
        b.set(cx, DECK + 13 + k, cz, s)
    for y in (F + 7, F + 13):
        arched_window(b, "north", z0, cx - 1, y, 3, 4)
        arched_window(b, "east", x1, cz - 1, y, 3, 4)
    # a train of wheels on a dark panel, as if they drove the clock above
    b.fill(cx - 4, F + 4, z1, cx + 4, CLOCKS - 1, z1, BLACK)
    b.fill(cx - 4, F + 3, z1 + 1, cx + 4, F + 3, z1 + 1, stairs("stone_brick", "north", "top"))
    steam.gear(b, cx - 1, F + 8, z1 + 1, "z", 2.7, tooth="waxed_copper_block", teeth=9)
    steam.gear(b, cx + 2, F + 14, z1 + 1, "z", 1.8, "gold_block", teeth=8, spokes=0, hub="waxed_copper_block", rim=1, turn=.3)
    steam.gear(b, cx - 3, F + 15, z1 + 1, "z", 1, "waxed_copper_block", teeth=6, spokes=0, rim=.6)


# ---------------------------------------------------------------- inside

def chandelier(b, x, y, z, bulb=True):
    """A lamp on a chain from whatever is above it."""
    top = next((k for k in range(y + 1, y + 30) if b.get(x, k, z) != AIR), None)
    if top is None:
        return
    b.fill(x, y + 1, z, x, top - 1, z, CHAIN)
    b.set(x, y, z, "waxed_copper_bulb[lit=true]" if bulb else HANGING)
    if bulb:
        for dx, dz in SIDES.values():
            b.set(x + dx, y, z + dz, "waxed_cut_copper_slab[type=bottom]")
            b.set(x + dx, y - 1, z + dz, HANGING)


def engine(b, x=31, z=44):
    """A steam engine: a cylinder, its rod and a flywheel that turns half in its pit."""
    y = F + 1
    b.fill(x - 1, y, z - 2, x + 13, y, z + 1, BLACK)
    for u in range(5):
        end = u in (0, 4)
        b.fill(x + u, y + 1, z - 1, x + u, y + 3, z + 1, "waxed_cut_copper" if end else "waxed_copper_block")
        if not end:
            b.set(x + u, y + 3, z - 1, stairs("waxed_cut_copper", "south"))
            b.set(x + u, y + 3, z + 1, stairs("waxed_cut_copper", "north"))
    for u in (1, 3):
        b.set(x + u, y + 4, z, "waxed_lightning_rod[facing=up]")
    steam.pipe(b, [(x + 5, y + 2, z), (x + 6, y + 2, z)], thin=True)
    b.fill(x + 6, y + 1, z, x + 8, y + 1, z, BLACK)
    b.set(x + 7, y + 2, z, "gold_block")
    b.set(x + 7, y + 3, z, "polished_blackstone")
    b.fill(x + 8, y + 2, z, x + 9, y + 2, z, "waxed_cut_copper")
    b.set(x + 9, y + 3, z, "waxed_cut_copper_slab[type=bottom]")
    cx, cy = x + 11, y + 4
    for u, v, d in ring(5.3):
        if cy + v >= y and (d > 4.3 or u == 0 or v == 0 or abs(u) == abs(v)):
            b.set(cx + u, cy + v, z + 2, "gold_block" if d < 1 else "waxed_oxidized_copper" if d > 4.3 else "waxed_oxidized_cut_copper")
    b.fill(cx, y + 1, z, cx, cy - 1, z, BLACK)
    b.fill(cx, cy, z, cx, cy, z + 1, "waxed_copper_block")
    b.set(cx - 1, y + 3, z, "waxed_cut_copper")
    b.set(x - 1, y + 1, z, "lever[face=floor,facing=east]")
    b.set(x + 13, y + 1, z, LAMP)
    steam.pipe(b, [(x + 2, y + 4, z), (x + 2, y + 7, z), (x - 2, y + 7, z)])


def glider(b, cx=48, y=25, cz=47):
    """A flying machine hung under the vault."""
    b.fill(cx - 4, y, cz, cx + 5, y, cz, "stripped_spruce_log[axis=x]")
    for w in range(-6, 7):
        rib, back = abs(w) % 3 == 0, abs(w) > 4
        b.fill(cx - 2 + back, y + 1, cz + w, cx + back, y + 1, cz + w, "stripped_spruce_log[axis=x]" if rib else "white_wool")
    b.fill(cx + 5, y, cz - 2, cx + 5, y, cz + 2, "white_wool")
    b.fill(cx + 5, y + 1, cz, cx + 5, y + 2, cz, "red_wool")
    b.fill(cx - 5, y, cz - 2, cx - 5, y, cz + 2, "dark_oak_slab[type=bottom]")
    b.set(cx - 5, y, cz, "waxed_copper_block")
    for z in (cz - 3, cz + 3):
        top = next(k for k in range(y + 2, y + 20) if b.get(cx, k, z) != AIR)
        b.fill(cx, y + 2, z, cx, top - 1, z, CHAIN)


def gallery(b):
    """The drawing office on its posts at the end of the hall, a forge and stores below."""
    y, g = F + 1, F + 5
    b.fill(50, g, 40, 57, g, 54, "spruce_planks")
    b.fill(50, g, 40, 50, g, 54, "dark_oak_planks")
    for z in (40, 45, 49, 54):
        b.fill(50, y, z, 50, g - 1, z, "stripped_dark_oak_log[axis=y]")
    b.fill(50, g + 1, 42, 50, g + 1, 54, "waxed_copper_bars")
    for z in (40, 54):
        b.fill(51, g + 1, z, 57, g + 1, z, "waxed_copper_bars")
    for k in range(5):
        b.fill(45 + k, y, 40, 45 + k, y + k, 42, "spruce_planks")
        b.fill(45 + k, y + k, 40, 45 + k, y + k, 41, stairs("spruce", "east"))
        if k:
            b.set(45 + k, y + k + 1, 42, "dark_oak_fence")
    for z, lamp in ((44, "candle[candles=3,lit=true]"), (47, LAMP), (50, "candle[candles=2,lit=true]")):
        b.set(52, g + 1, z, stairs("dark_oak", "west", "top"))
        b.set(52, g + 1, z + 1, "dark_oak_slab[type=top]")
        b.set(52, g + 2, z + 1, lamp)
        b.set(53, g + 1, z, stairs("spruce", "east"))
    for z in range(46, 54):
        b.fill(57, g + 1, z, 57, g + 3, z, "bookshelf" if z % 4 else "stripped_dark_oak_log[axis=y]")
    b.set(55, g + 1, 49, "lectern[facing=west]")
    b.set(55, g + 1, 52, "cartography_table")
    b.fill(55, g + 1, 41, 56, g + 1, 41, "barrel[facing=up]")
    b.fill(55, y, 51, 57, y + 1, 54, "bricks")               # the forge
    b.fill(55, y, 52, 55, y, 53, "blast_furnace[facing=west,lit=false]")
    b.fill(55, y + 1, 51, 55, y + 1, 54, "brick_slab[type=bottom]")
    b.fill(56, y + 2, 52, 57, g - 1, 53, "bricks")
    b.set(52, y, 52, "anvil[facing=north]")
    b.set(52, y, 54, "water_cauldron[level=3]")
    b.set(53, y, 54, "grindstone[face=floor,facing=north]")
    for z in (47, 48, 49):
        b.fill(57, y, z, 57, y + 1 + z % 2, z, "barrel[facing=west]")
    for x, s in ((52, "coal_block"), (54, "waxed_copper_block"), (56, "raw_copper_block")):
        b.set(x, y, 40, "chest[facing=south]")
        b.set(x, y + 1, 40, s)
    for x in (53, 55):
        b.set(x, y, 40, "barrel[facing=south]")


def hall_inside(b):
    y = F + 1
    engine(b)
    for u, v, d in ring(5.2):                                # a cog laid in the floor
        cog = 2.2 < d <= 3.6 or d <= 4.7 and d > 3.6 and (math.atan2(v, u) / (2 * math.pi) * 12 + .25) % 1 < .5
        b.set(43 + u, F, 52 + v, "waxed_copper_block" if d <= 1.1 else "waxed_cut_copper" if cog else BLACK)
    glider(b)
    gallery(b)
    tools = ("crafting_table", "smithing_table", "barrel[facing=up]", "stonecutter[facing=south]", "anvil[facing=east]")
    for x0 in (31, 37):
        for k, s in enumerate(tools if x0 == 31 else reversed(tools)):
            b.set(x0 + k, y, 39, s)
    for x, r in ((31, 1.4), (35, 1)):                        # spare wheels against the wall
        spare = Build("wheel")
        steam.gear(spare, x, y + 1, 55, "z", r, "waxed_copper_block", teeth=8, spokes=0, hub="waxed_exposed_copper", rim=.8)
        for p, s in spare.blocks.items():
            if y <= p[1] <= y + 2 and p[0] > 28:
                b.set(*p, s)
    for x in (47, 48, 49):
        b.set(x, y, 46, "spruce_planks" if x == 48 else "dark_oak_fence")
        b.set(x, y + 1, 46, "waxed_copper_block" if x == 48 else "waxed_cut_copper")
    chandelier(b, 34, y + 9, 51)
    chandelier(b, 43, y + 9, 45)
    chandelier(b, 54, y + 10, 47)
    for x in (52, 56):
        chandelier(b, x, y + 2, 46, bulb=False)


def furnaces(b):
    y = F + 1
    for x in (14, 20):
        b.fill(x, y, 43, x + 4, y + 2, 48, "bricks")
        b.fill(x, y + 3, 43, x + 4, y + 3, 48, BLACK)
        for z in range(43, 49):
            hoop = z in (44, 47)
            b.fill(x + 1, y + 4, z, x + 3, y + 5, z, EAVES if hoop else "waxed_copper_block")
            for u, f in ((1, "east"), (3, "west")):
                b.set(x + u, y + 5, z, stairs(EAVES if hoop else "waxed_cut_copper", f))
        for u in (1, 3):
            b.set(x + u, y, 48, "blast_furnace[facing=south,lit=false]")
        b.set(x + 2, y + 1, 48, "polished_blackstone")
        b.set(x + 2, y + 4, 48, "waxed_copper_bulb[lit=true]")
        steam.pipe(b, [(x + 2, y + 6, 45), (x + 2, y + 7, 45)])
    steam.pipe(b, [(16, y + 7, 45), (28, y + 7, 45), (28, y + 7, 44)])
    for x0, x1, yy, z, s in ((13, 17, y, 55, "coal_block"), (13, 15, y, 54, "coal_block"), (13, 14, y + 1, 55, "coal_block"), (18, 18, y, 55, "dark_oak_planks"),
                             (16, 16, y, 54, "black_concrete"), (15, 15, y + 1, 55, "black_concrete"), (18, 18, y, 54, "dark_oak_fence"),
                             (24, 24, y, 55, "chest[facing=north]"), (25, 25, y, 55, "barrel[facing=north]"), (26, 26, y, 54, "water_cauldron[level=3]")):
        b.fill(x0, yy, z, x1, yy, z, s)
    for x in (16, 22):
        chandelier(b, x, y + 5, 51, bulb=False)


def climb(b, x, z, y0, y1, r, arrive, rails, **how):
    """A spiral stair with the headroom cut through the floors it crosses, and a rail round each hole. rails: {floor: where one steps out}."""
    t = Build("stair")
    elements.spiral_stairs(t, x, z, y0, y1, r, "dark_oak", core="stripped_dark_oak_log[axis=y]", arrive=arrive, **how)
    tread = {p for p in t.blocks if (p[0], p[2]) != (x, z)}
    head = {(p[0], p[1] + k, p[2]) for p in tread for k in (1, 2, 3)} - set(t.blocks)
    holes = {p for p in head if b.get(*p) != AIR}
    for p in head:
        b.set(*p, AIR)
    b.blocks.update(t.blocks)
    for hx, y, hz in holes:
        for dx, dz in SIDES.values():
            p = (hx + dx, y, hz + dz)
            if y in rails and p not in holes and p not in tread and p[::2] != rails[y] and b.get(*p) != AIR and b.get(p[0], y + 1, p[2]) == AIR:
                b.set(p[0], y + 1, p[2], "dark_oak_fence")


def tower_inside(b):
    y, office, bedroom, works = F + 1, F + 6, F + 12, CLOCKS + 1
    for level in (y, office):                                # from the hall, and from the gallery
        b.fill(58, level, 43, 59, level + 2, 44, AIR)
        for x in (58, 59):
            b.set(x, level + 2, 43, stairs("stone_brick", "north", "top"))
            b.set(x, level + 2, 44, stairs("stone_brick", "south", "top"))
    b.fill(69, y, 44, 69, y + 2, 47, BLACK)                  # the door to the quay
    b.fill(69, y + 2, 45, 69, y + 2, 46, "dark_oak_planks")
    for z, hinge in ((45, "right"), (46, "left")):
        for k, half in enumerate(("lower", "upper")):
            b.set(69, y + k, z, f"dark_oak_door[facing=west,half={half},hinge={hinge}]")
        b.set(70, F, z, stairs("stone_brick", "west"))
    b.fill(70, y + 3, 44, 70, y + 3, 47, EAVES + "_slab[type=bottom]")
    b.fill(60, F, 42, 68, F, 50, FLOOR)
    for floor in (office - 1, bedroom - 1):
        b.fill(60, floor, 42, 68, floor, 50, "spruce_planks")
    b.fill(59, CLOCKS, 41, 69, CLOCKS, 51, "dark_oak_planks")
    climb(b, 62, 48, y, CLOCKS, 2, "north", {f: (62, 45) for f in (office - 1, bedroom - 1, CLOCKS)}, landings=(office - 1, bedroom - 1))
    climb(b, 65, 46, works, DECK, 1, "east", {}, clockwise=False)
    for x, yy, z, s in (
            (68, y, 42, "barrel[facing=up]"), (67, y, 42, "barrel[facing=south]"), (68, y + 1, 42, "barrel[facing=west]"), (68, y, 50, "spruce_planks"),
            (67, y, 50, "barrel[facing=up]"), (68, y, 49, "barrel[facing=west]"), (64, y + 1, 42, LAMP), (64, y, 43, stairs("spruce", "south")),
            (66, office + 1, 44, "candle[candles=3,lit=true]"), (66, office + 1, 45, "potted_fern"), (67, office, 44, stairs("dark_oak", "east")),
            (60, office, 42, "cartography_table"), (61, office, 42, "lectern[facing=south]"),
            (67, bedroom, 49, "red_bed[facing=south,part=foot]"), (68, bedroom, 49, "red_bed[facing=south,part=foot]"),
            (67, bedroom, 50, "red_bed[facing=south,part=head]"), (68, bedroom, 50, "red_bed[facing=south,part=head]"),
            (66, bedroom, 50, "dark_oak_planks"), (66, bedroom + 1, 50, LAMP), (68, bedroom, 43, "chest[facing=west]"),
            (66, bedroom, 43, stairs("spruce", "south")), (67, bedroom + 1, 42, "brewing_stand[has_bottle_0=false,has_bottle_1=false,has_bottle_2=false]"),
            (69, works, 41, "barrel[facing=up]"), (69, works, 42, "smithing_table"), (59, works, 41, "crafting_table"),
            (66, office - 2, 44, HANGING), (66, bedroom - 2, 46, HANGING), (66, CLOCKS - 1, 44, HANGING)):
        b.set(x, yy, z, s)
    b.fill(63, y, 42, 65, y, 42, "dark_oak_slab[type=top]")
    b.fill(66, office, 43, 66, office, 45, "dark_oak_slab[type=top]")
    b.fill(66, bedroom, 42, 67, bedroom, 42, "dark_oak_slab[type=top]")
    b.fill(65, office, 50, 68, office + 1, 50, "bookshelf")
    b.fill(68, office, 48, 68, office + 2, 49, "bookshelf")
    b.set(66, office + 2, 50, LAMP)
    b.fill(60, bedroom, 42, 61, bedroom + 2, 42, "bookshelf")
    b.fill(65, bedroom, 45, 68, bedroom, 48, "red_carpet")
    for x, z, axis in ((64, 41, "z"), (64, 51, "z"), (59, 46, "x"), (69, 46, "x")):          # a wheel behind each dial
        steam.gear(b, x, CLOCKS + 5, z, axis, 2.4, "waxed_exposed_copper", teeth=10, rim=1)
    for x, z in ((60, 42), (68, 42), (68, 50)):
        chandelier(b, x, DECK - 4, z, bulb=False)


# ---------------------------------------------------------------- the land, the canal, the railway

NORTH, SOUTH = 11, 89                                        # the canal ends in a pond, and in a basin behind its lock


def ease(t):
    t = max(0, min(1, t))
    return t * t * (3 - 2 * t)


def bank(z):
    return CAN1 + 1.5 * math.sin(z / 13) + 2 * (fbm2(z, 3, 14, 2, 5) - .5)


def wet(x, z):
    if NORTH <= z <= SOUTH:
        return CAN0 <= x <= bank(z)
    a, c, rx, rz = (94.5, NORTH, 8.6, 8.2) if z < NORTH else (94.5, SOUTH, 7.8, 7.2)
    return math.hypot((x - a) / rx, (z - c) / rz) <= 1 + .25 * (value_noise3(x, 2, z, 4, 7) - .5)


def height(x, z):
    if wet(x, z):
        return WATER - 3
    if not NORTH <= z <= SOUTH:                              # the banks of the two ponds
        d = min((math.hypot(i, j) for i in range(-7, 8) for j in range(-7, 8) if wet(x + i, z + j)), default=9)
        if d < 9:
            return round(min(G + (3 if z < NORTH else 1), WATER + .4 + d * .62 + 1.2 * (fbm2(x, z, 12, 2, 9) - .5)))
    if x > bank(z):
        return round(min(G + 3, WATER + 1 + (x - bank(z)) * .55 + 1.6 * (fbm2(x, z, 12, 2, 9) - .5)))
    rise = ease((24 - z) / 20) * 7 + ease((8 - x) / 12) * 2 - ease((z - 82) / 18) * 1.5
    out = ease(max(6 - x, 24 - z, z - 84, 0) / 9)            # flat under the works, wavy beyond
    return round(G + rise * (.7 + .6 * fbm2(x, z, 24, 2, 4)) + out * 2.2 * (fbm2(x, z, 17, 2, 2) - .45))


def landscape():
    b = Build("airship_works")
    g = nature.terrain(b, 0, 0, WIDTH - 1, LENGTH - 1, G, 8, heightmap=height, seed=3)
    for (x, z), y in g.items():
        if y < WATER and wet(x, z):
            b.fill(x, y + 1, z, x, WATER, z, "water")
            b.set(x, y, z, "gravel" if value_noise3(x, 0, z, 4, 2) > .45 else "clay" if value_noise3(x, 1, z, 3, 2) > .7 else "sand")
    return b, g


def road(z):
    return 43 + 2.2 * math.sin((z - 80) / 7)


def railway(b, g, kept, z=74, end=84):
    for x in range(end + 1):
        for w in range(-2, 3):
            c = (x, z + w)
            b.fill(x, G + 1, z + w, x, max(G, g[c]) + 2, z + w, AIR)
            b.fill(x, min(g[c], G) - 1, z + w, x, G - 1, z + w, "dirt")
            b.set(x, G, z + w, "stripped_spruce_wood[axis=z]" if x % 3 == 0 else "gravel" if hash01(x, 1, z + w, 4) < .7 else "andesite")
            g[c] = G
            kept.add(c)
        for w in (-1, 1):
            b.set(x, G + 1, z + w, "iron_chain[axis=x]")
    b.fill(40, G, z - 2, 46, G, z + 2, "spruce_planks")      # the crossing before the door
    for w in (-1, 1):
        b.set(end + 1, G + 1, z + w, "dark_oak_log[axis=y]")
    b.fill(end + 1, G + 2, z - 1, end + 1, G + 2, z + 1, "red_terracotta")
    b.set(end + 1, G + 3, z, LAMP)


def paving(b, g, kept):
    """The quay, the yard and the road, their edges eaten by the grass."""
    for x in range(CAN0):
        for z in range(20, LENGTH):
            if g[(x, z)] != G or b.get(x, G + 1, z) != AIR:
                continue
            quay = max(0, 71 - x, 34 - z, z - 79) if x > 40 else 99
            yard = max(0, 32 - x, 61 - z, z - 79)
            boilers = max(0, 8 - x, x - 34, 60 - z, z - 71)
            way = max(0, abs(x - road(z)) - 2.6) if z >= 78 else 99
            if min(quay, yard, boilers, way) <= 1.6 * value_noise3(x, 4, z, 3, 6) + .2:
                b.set(x, G, z, PAVING)
                kept.add((x, z))
    for z in range(NORTH, SOUTH - 3):
        if 26 <= z <= 84:
            b.fill(CAN0 - 1, WATER - 4, z, CAN0 - 1, G - 1, z, "stone_bricks")
            b.set(CAN0 - 1, G, z, "smooth_stone")
            g[(CAN0 - 1, z)] = G
            if z % 7 == 3:
                b.set(CAN0 - 1, G + 1, z, "polished_blackstone_wall")
        else:
            for x in range(CAN0 - 4, CAN0):
                h = min(g[(x, z)], round(G - (x - CAN0 + 5) * .6 + .4))
                b.fill(x, h + 1, z, x, max(h + 1, g[(x, z)]), z, AIR)
                b.set(x, h, z, "grass_block" if h > WATER else "gravel")
                g[(x, z)] = h


def lock(b, g, z=88):
    """Two piers, a gate of oak between them and a way across on top."""
    x0, x1 = CAN0 - 1, round(bank(z)) + 1
    for x in (x0 - 1, x0, x0 + 1, x1 - 1, x1, x1 + 1):
        for w in range(-2, 3):
            b.fill(x, WATER - 4, z + w, x, G, z + w, "stone_bricks" if abs(w) < 2 else "tuff_bricks")
            g[(x, z + w)] = G
    for x in range(x0 + 2, x1 - 1):
        b.fill(x, WATER - 3, z, x, G, z, "dark_oak_planks" if (x - x0) % 4 else "stripped_dark_oak_log[axis=y]")
        for w in (-1, 1):
            b.set(x, G, z + w, "dark_oak_slab[type=top]")
            b.set(x, G + 1, z + w, "dark_oak_fence")
    for x in (x0 + 1, x1 - 1):
        for w in (-2, 2):
            b.set(x, G + 1, z + w, "stone_brick_wall")
            b.set(x, G + 2, z + w, LAMP)
    b.fill(x1, G + 1, z, x1 + 2, G + 1, z, AIR)


# ---------------------------------------------------------------- what stands in the yard

def funnel(b, x, y, z):
    """The mouth of a funnel: a fire behind four open trapdoors."""
    b.set(x, y, z, "campfire[facing=north,lit=true,signal_fire=false]")
    for f, (dx, dz) in SIDES.items():
        b.set(x + dx, y, z + dz, f"dark_oak_trapdoor[facing={f},open=true]")


def wheels(b, xs, z, hub="waxed_cut_copper"):
    for w in (-2, 2):
        for x in xs:
            for u, v, d in ring(1.3):
                b.set(x + u, G + 2 + v, z + w, hub if d == 0 else "polished_blackstone")


def train(b, x=13, z=74):
    """An engine with its tender and a timber wagon, heading east; x: the back of the tender."""
    y, e, iron = G + 1, x + 7, "polished_blackstone"
    b.fill(3, y + 1, z - 1, 11, y + 1, z + 1, "dark_oak_planks")
    b.set(2, y + 1, z, iron)
    wheels(b, (4, 10), z)
    for v, w in ((2, 1), (3, 1), (4, 0)):
        b.fill(4, y + v, z - w, 10, y + v, z + w, "spruce_log[axis=x]")
    for u in (3, 11):
        for w in (-1, 1):
            b.set(u, y + 2, z + w, "dark_oak_fence")
    b.fill(x, y + 1, z - 1, x + 6, y + 1, z + 1, iron)
    b.fill(x, y + 2, z - 1, x + 5, y + 2, z + 1, "mangrove_planks")
    b.fill(x, y + 3, z - 1, x + 5, y + 3, z + 1, "waxed_cut_copper")
    b.fill(x + 1, y + 3, z, x + 4, y + 3, z, "coal_block")
    for u, w in ((1, 0), (2, 0), (3, 0), (2, 1), (3, -1)):
        b.set(x + u, y + 4, z + w, "coal_block")
    wheels(b, (x + 1, x + 4), z)
    b.fill(e, y + 1, z - 1, e + 13, y + 1, z + 1, iron)
    for w in (-1, 1):                                        # the cab
        b.fill(e, y + 2, z + w, e + 3, y + 3, z + w, "mangrove_planks")
        b.fill(e, y + 4, z + w, e + 3, y + 4, z + w, "glass_pane")
        for u in (0, 3):
            b.set(e + u, y + 4, z + w, "stripped_dark_oak_log[axis=y]")
    b.fill(e - 1, y + 5, z - 2, e + 4, y + 5, z + 2, GREEN + "_slab[type=bottom]")
    b.fill(e, y + 5, z - 1, e + 3, y + 5, z + 1, GREEN)
    b.set(e + 3, y + 2, z, "blast_furnace[facing=west,lit=false]")
    b.set(e + 3, y + 3, z, "waxed_cut_copper")
    for u in range(4, 13):                                   # the boiler and the smoke box
        s, t = (iron, iron) if u > 10 else ("waxed_cut_copper",) * 2 if u in (4, 7, 10) else ("waxed_oxidized_copper", "waxed_oxidized_cut_copper")
        b.fill(e + u, y + 2, z - 1, e + u, y + 4, z + 1, s)
        b.set(e + u, y + 4, z - 1, stairs(t, "south"))
        b.set(e + u, y + 4, z + 1, stairs(t, "north"))
    for v, s in ((2, iron), (3, "waxed_cut_copper"), (4, LAMP)):
        b.set(e + 13, y + v, z, s)
    b.fill(e + 11, y + 5, z, e + 11, y + 6, z, iron + "_wall")
    b.set(e + 11, y + 7, z, "waxed_cut_copper")
    funnel(b, e + 11, y + 8, z)
    b.set(e + 8, y + 5, z, "gold_block")
    b.set(e + 6, y + 5, z, "waxed_cut_copper_slab[type=bottom]")
    wheels(b, (e + 6, e + 9), z, "gold_block")
    for w in (-2, 2):
        b.set(e + 12, y, z + w // 2, iron)
        b.set(e + 12, y + 1, z + w, "waxed_cut_copper")
        b.fill(e + 10, y + 2, z + w, e + 12, y + 2, z + w, iron)
    for w in (-1, 0, 1):
        b.set(e + 14, y, z + w, stairs(iron, "west"))
        b.set(e + 14, y + 1, z + w, iron + "_slab[type=bottom]" if w else iron)


def crane(b, x=82, z=68):
    b.fill(x - 2, G + 1, z - 2, x + 2, G + 3, z + 2, "stone_bricks")
    b.fill(x - 2, G + 4, z - 2, x + 2, G + 4, z + 2, EAVES + "_slab[type=bottom]")
    b.fill(x - 1, G + 4, z - 1, x + 1, G + 4, z + 1, BLACK)
    top = G + 15
    for u in (-1, 1):
        for w in (-1, 1):
            b.fill(x + u, G + 5, z + w, x + u, top - 1, z + w, "stripped_dark_oak_log[axis=y]")
    for y in range(G + 6, top, 3):
        for dx, dz in SIDES.values():
            b.set(x + dx, y, z + dz, "waxed_cut_copper")
    b.fill(x - 1, top, z - 1, x + 1, top, z + 1, "waxed_cut_copper")
    b.fill(x - 3, top + 1, z, x + 13, top + 1, z, "dark_oak_planks")
    b.fill(x - 7, top, z - 1, x - 4, top + 1, z + 1, BLACK)  # its counterweight
    b.fill(x, top + 2, z, x, top + 6, z, "stripped_dark_oak_log[axis=y]")
    b.set(x, top + 7, z, LAMP)
    for k in range(1, 13):                                   # the stays, from the king post to both ends
        y = top + 6 - k * 5 / 12
        if y > top + 1.5:
            b.set(x + k, round(y), z, f"waxed_cut_copper_slab[type={'bottom' if k * 5 / 12 % 1 < .5 else 'top'}]")
        if k < 6:
            b.set(x - k, top + 7 - max(k, 1), z, "waxed_cut_copper_slab[type=bottom]")
    b.fill(x + 1, top + 1, z + 1, x + 4, top + 1, z + 3, "dark_oak_planks")
    for u in (1, 4):
        for w in (1, 3):
            b.fill(x + u, top + 2, z + w, x + u, top + 3, z + w, "dark_oak_fence")
    b.fill(x + 1, top + 4, z + 1, x + 4, top + 4, z + 3, GREEN + "_slab[type=bottom]")
    steam.gear(b, x, top - 3, z + 2, "z", 1.8, "waxed_copper_block", teeth=8, spokes=0, rim=1)
    b.fill(x + 12, G + 7, z, x + 12, top, z, "iron_chain[axis=y]")
    b.set(x + 12, G + 6, z, "waxed_copper_block")
    b.fill(x + 11, G + 4, z - 1, x + 13, G + 5, z + 1, "spruce_planks")
    for u in (11, 13):
        for w in (-1, 1):
            b.fill(x + u, G + 4, z + w, x + u, G + 5, z + w, "stripped_dark_oak_log[axis=y]")


def steamer(b, cx=94, z0=42):
    """A small paddle steamer with its bow to the south, and the plank that leads to it."""
    y, last = WATER, 20
    for i in range(last + 1):
        w, z = 0 if i == last else 1 if i in (0, last - 1) else 2, z0 + i
        b.fill(cx - w, y, z, cx + w, y, z, "dark_oak_planks")
        b.fill(cx - w, y + 1, z, cx + w, y + 1, z, "mangrove_planks")
        b.fill(cx - w // 2, y - 1, z, cx + w // 2, y - 1, z, "dark_oak_planks")
        if 0 < i < last - 1:
            b.fill(cx - 1, y + 1, z, cx + 1, y + 1, z, "spruce_planks")
        for x in {cx - w, cx + w}:
            b.set(x, y + 2, z, "dark_oak_planks" if 8 <= i <= 12 else "dark_oak_slab[type=bottom]")
    walls(b, cx - 1, z0 + 3, cx + 1, z0 + 7, y + 2, y + 4, "white_terracotta")
    b.fill(cx, y + 4, z0 + 4, cx, y + 4, z0 + 6, "white_terracotta")
    for z in (z0 + 4, z0 + 6):
        for x in (cx - 1, cx + 1):
            b.set(x, y + 3, z, "glass_pane")
    b.fill(cx - 2, y + 5, z0 + 2, cx + 2, y + 5, z0 + 8, GREEN + "_slab[type=bottom]")
    for k, half in enumerate(("lower", "upper")):
        b.set(cx, y + 2 + k, z0 + 7, f"spruce_door[facing=north,half={half}]")
    b.fill(cx - 1, y + 2, z0 + 10, cx + 1, y + 2, z0 + 12, "waxed_cut_copper")
    b.fill(cx, y + 3, z0 + 11, cx, y + 7, z0 + 11, "polished_blackstone")
    b.fill(cx, y + 5, z0 + 11, cx, y + 6, z0 + 11, "red_terracotta")
    funnel(b, cx, y + 8, z0 + 11)
    for x in (cx - 3, cx + 3):
        for u, v, d in ring(3.3):
            if d > 2.3 or u == 0 or v == 0:
                b.set(x, y + 2 + v, z0 + 10 + u, "red_terracotta" if d > 2.3 else "gold_block" if d == 0 else "dark_oak_planks")
    b.set(cx, y + 2, z0 + 16, "barrel[facing=up]")
    b.set(cx, y + 2, z0 + 18, LAMP)
    b.fill(CAN0, G, z0 + 5, cx - 3, G, z0 + 6, "spruce_slab[type=bottom]")


def sphere(b, x=57, z=67):
    """An armillary sphere: three rings of copper around a small sun."""
    b.fill(x - 2, G + 1, z - 2, x + 2, G + 1, z + 2, "stone_bricks")
    for u in range(-3, 4):
        for w, f, k in ((-3, "south", "east"), (3, "north", "west")):
            b.set(x + u, G + 1, z + w, stairs("stone_brick", f))
            if abs(u) < 3:
                b.set(x + w, G + 1, z + u, stairs("stone_brick", k))
    b.fill(x - 1, G + 2, z - 1, x + 1, G + 2, z + 1, "polished_andesite")
    b.fill(x, G + 3, z, x, G + 4, z, BLACK)
    y = G + 10
    for k in range(0, 360, 4):
        c, s = 5 * math.cos(math.radians(k)), 5 * math.sin(math.radians(k))
        b.set(x + round(c), y + round(s), z, "waxed_cut_copper")
        b.set(x + round(c), y + round(c * .42), z + round(s), "gold_block" if k % 60 == 0 else "waxed_copper_block")
        b.set(x, y + round(s), z + round(c), GREEN)
    b.fill(x, y - 4, z, x, y + 4, z, CHAIN)
    b.set(x, y, z, "ochre_froglight")


def water_tower(b, x=53, z=81):
    for u in (-2, 2):
        for w in (-2, 2):
            b.set(x + u, G, z + w, "stone_bricks")
            b.fill(x + u, G + 1, z + w, x + u, G + 7, z + w, "stripped_dark_oak_log[axis=y]")
        b.fill(x - 1, G + 4, z + u, x + 1, G + 4, z + u, "dark_oak_fence")
        b.fill(x + u, G + 4, z - 1, x + u, G + 4, z + 1, "dark_oak_fence")
    for y in range(G + 8, G + 13):
        for u, v, d in ring(3.4):
            s = "waxed_cut_copper" if y in (G + 9, G + 12) else "spruce_planks"
            b.set(x + u, y, z + v, "dark_oak_planks" if y == G + 8 else s if d > 2.4 else "water" if y < G + 12 else AIR)
    for k, r in enumerate((4.4, 3.3, 2.1, .9)):
        for u, v, d in ring(r):
            b.set(x + u, G + 13 + k, z + v, GREEN + "_slab[type=bottom]" if d > r - 1 and k < 3 else GREEN)
    b.set(x, G + 7, z, HANGING)
    steam.pipe(b, [(x, G + 9, z - 4), (x, G + 9, z - 6), (x, G + 8, z - 6)])      # the spout, over the track
    b.set(x, G + 7, z - 6, "iron_chain[axis=y]")


def signal(b, x=66, z=78):
    b.set(x, G + 1, z, BLACK)
    b.fill(x, G + 2, z, x, G + 10, z, "dark_oak_fence")
    b.fill(x, G + 11, z, x + 1, G + 11, z, "waxed_cut_copper")
    b.set(x + 1, G + 10, z, HANGING)
    for k in range(1, 5):
        b.set(x - k, G + 10 - (k - 1) // 2, z, "white_wool" if k == 3 else "red_wool")


def lamp_post(b, x, z):
    b.set(x, G + 1, z, BLACK)
    b.fill(x, G + 2, z, x, G + 4, z, "polished_blackstone_wall")
    b.set(x, G + 5, z, "waxed_cut_copper")
    for u in (-1, 1):
        b.set(x + u, G + 5, z, "waxed_cut_copper_slab[type=bottom]")
        b.set(x + u, G + 4, z, HANGING)


def yard(b, g):
    kept = set()
    railway(b, g, kept)
    paving(b, g, kept)
    train(b)
    crane(b)
    steamer(b)
    lock(b, g)
    sphere(b)
    water_tower(b)
    signal(b)
    for x in range(3, 11):                                   # the coal heap
        for z in range(43, 56):
            if g[(x, z)] == G:
                b.set(x, G, z, "coarse_dirt" if hash01(x, 2, z, 3) < .6 else "gravel")
                for y in range(1, round(3.4 * (1 - math.hypot((x - 6) / 3.6, (z - 49) / 5.4)) + .8 * (value_noise3(x, 1, z, 2, 3) - .4)) + 1):
                    b.set(x, G + y, z, "coal_block" if value_noise3(x, y, z, 2, 1) < .62 else "black_concrete")
    for k, (x, z, n) in enumerate(((75, 58, 6), (79, 61, 7), (74, 66, 5), (84, 48, 6), (76, 36, 6), (33, 63, 4), (66, 63, 5)), 1):
        props.crates(b, x, G + 1, z, n, k)
    for x, z in ((38, 64), (48, 64), (34, 70), (52, 71), (66, 70), (73, 54), (85, 60), (85, 40), (39, 82), (47, 90), (74, 38)):
        lamp_post(b, x, z)
    props.bench(b, 54, G + 1, 62, "south", "dark_oak", 3)
    props.bench(b, 61, G + 1, 68, "east", "dark_oak", 3)
    return kept


def wilds(b, g, kept):
    clear = {c for c, y in g.items() if c in kept or b.get(c[0], y + 1, c[1]) != AIR or 8 <= c[0] <= CAN0 and 27 <= c[1] <= 82
             or c[1] >= 78 and abs(c[0] - road(c[1])) < 5
             or c[0] < 74 and 76 <= c[1] <= 89 or c[0] < 15 and 54 <= c[1] <= 89 or c[0] < 9 and c[1] > 40}         # nothing hides the front
    nature.woods(b, g, ("oak", "birch", "spruce"), .55, keep=clear, seed=6)
    for x, z, size, n in ((4, 34, 2.2, 3), (107, 30, 2, 3), (20, 90, 2, 3), (70, 90, 1.8, 3), (60, 14, 2.6, 4)):
        nature.boulders(b, x, z, g, size, n, seed=x)
    nature.undergrowth(b, g, .34, seed=5, keep=kept)


def make_airship_works():
    b, g = landscape()
    hall(b)
    boiler_house(b)
    great_boiler(b)
    tower(b)
    paint.weather(b, BRICK, ["granite", "bricks"], reach=5, seed=3)
    hall_inside(b)
    furnaces(b)
    tower_inside(b)
    kept = yard(b, g)
    ship = steam.airship(b, 80, DECK, 46)
    x, y, z = ship.starboard                                 # the gangway, from the deck of the tower to its gate
    for k in range(72, x):
        b.fill(k, y - 1, z - 1, k, y - 1, z + 1, "spruce_planks")
        for w in (-2, 2):
            b.set(k, y - 1, z + w, "dark_oak_slab[type=top]")
            b.set(k, y, z + w, "dark_oak_fence")
    b.fill(71, y, z - 1, 71, y, z + 1, AIR)
    b.set(x, y, z, b.get(x, y, z).replace("open=false", "open=true"))
    wilds(b, g, kept)
    light.brighten(b)
    physics.mend(b)
    return b


if __name__ == "__main__":
    run(make_airship_works, "airship_works")
