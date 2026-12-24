"""A Gothic cathedral one can visit from the crypt to the bells: twin towers with stone spires, a nave under rib vaults 34 blocks high, a transept with two roses, a choir with its ring of
chapels, flying buttresses, a cloister and a square. Front to the south."""
import math

from _common import run
from mcbuild import Build, Material, elements, gothic, interiors, light, nature, physics, plans, props, roofs, shapes
from mcbuild.families import family

F = 4                                                   # the floor; one walks at F + 1
AT, TOP = F + 16, F + 35                                # tops of the aisle walls and of the high walls
NAVE = [-12 - 8 * i for i in range(6)]                  # the lines of pillars, from the towers to the crossing
CHOIR = [-66, -74, -82]
MID, E = -59, -82                                       # the middle of the crossing, the centre of the round end
WALL, DRESS, SLATE = "calcite", "polished_andesite", "deepslate_tile"
PLINTH = Material([("stone_bricks", 6), ("andesite", 1), ("cracked_stone_bricks", 1)], scale=2.5, seed=3)
OUT = {1: "east", -1: "west"}
RAYS = [math.radians(a) for a in (-72, -36, 0, 36, 72)]     # the chapels, from the axis
LINES = [math.radians(a) for a in (-54, -18, 18, 54)]       # the pillars of the round end


def away(x, z):
    return math.hypot(x, z - E)


def box(b, s, x0, x1, z0, z1, y0, y1, spec):
    """A box on the side s (1 east, -1 west), x counted from the axis."""
    b.fill(s * x0, y0, z0, s * x1, y1, z1, spec)


def high(x, z):
    """Is this cell under the high roof, walls included?"""
    return abs(x) <= 8 and E <= z <= -2 or abs(x) <= 26 and -67 <= z <= -51 or z < E and away(x, z) < 8.5


def walls(b):
    for s in (1, -1):
        for z0, z1 in ((-51, -12), (E, -67)):
            box(b, s, 7, 8, z0, z1, F + 1, TOP, WALL)
            box(b, s, 16, 17, z0, z1, F + 1, AT, WALL)
        for z0, z1 in ((-52, -51), (-67, -66)):
            box(b, s, 7, 26, z0, z1, F + 1, TOP, WALL)
        box(b, s, 25, 26, -67, -51, F + 1, TOP, WALL)
    for x in range(-18, 19):
        for z in range(E - 18, E):
            r = away(x, z)
            if 6.5 <= r < 8.5:
                b.fill(x, F + 1, z, x, TOP, z, WALL)
            elif 15.5 <= r < 17.5:
                b.fill(x, F + 1, z, x, AT, z, WALL)


def vaults(b):
    k = dict(web=WALL, rib=DRESS)
    for lines in (NAVE, CHOIR):
        for z1, z0 in zip(lines, lines[1:]):
            gothic.rib_vault(b, -6, z0, 6, z1, F + 22, 12, walls="x", **k)
            for s in (1, -1):
                gothic.rib_vault(b, min(s * 9, s * 15), z0, max(s * 9, s * 15), z1, F + 9, 5, walls="x", **k)
    gothic.rib_vault(b, -6, NAVE[0], 6, -2, F + 22, 12, walls="x", **k)
    gothic.rib_vault(b, -7, -66, 7, -52, F + 22, 12, walls="", boss="gold_block", **k)
    for a, c in ((7, 16), (16, 24)):
        gothic.rib_vault(b, a, -65, c, -53, F + 22, 12, walls="z", **k)
        gothic.rib_vault(b, -c, -65, -a, -53, F + 22, 12, walls="z", **k)
    gothic.apse_vault(b, 0, E, "north", 6.5, F + 22, 12, boss="gold_block", **k)
    gothic.apse_vault(b, 0, E, "north", 15.5, F + 9, 5, inner=8.5, **k)


def bays(b):
    """Pillars, arches, triforium and windows, bay by bay."""
    glass = iter(["blue", "red", "blue", "purple", "blue"] * 4)
    for lines in (NAVE, CHOIR):
        for z1, z0 in zip(lines, lines[1:]):
            z, g = (z0 + z1) // 2, next(glass)
            for s in (1, -1):
                inside = OUT[-s]
                gothic.arch(b, s * 8, F + 1, z, OUT[s], 5, 13, 5, 2, frame=DRESS)
                gothic.arch(b, s * 7, F + 1, z, inside, 5, 13, 5, 1, frame=DRESS)
                gothic.arcade(b, s * 7, F + 17, z0 + 1, inside, 2, 4, back="deepslate_tiles")
                gothic.window(b, s * 8, F + 23, z, OUT[s], 5, 11, 5, 2, DRESS, "blue", "stone_brick")
                gothic.window(b, s * 17, F + 4, z, OUT[s], 5, 10, 5, 2, DRESS, g, "stone_brick")
        for z in lines:
            for s in (1, -1):                            # thin shafts from the floor to the ribs
                for x, top in ((6, F + 22), (9, F + 9), (15, F + 9)):
                    if z not in (-52, -66) or x == 6:
                        b.fill(s * x, F + 1, z, s * x, top, z, DRESS)
                        b.set(s * x, F + 1, z, "chiseled_stone_bricks")
    for s in (1, -1):
        for z0, z1 in ((-52, -12), (E, -66)):            # string courses above and below the triforium
            for y in (F + 16, F + 21):
                box(b, s, 7, 7, z0, z1, y, y, DRESS)
        for z, f in ((-51, "south"), (-67, "north")):    # from the aisles to the transept, and its windows
            for zz, ff in ((z, f), (z - 1 if f == "south" else z + 1, "north" if f == "south" else "south")):
                gothic.arch(b, s * 12, F + 1, zz, ff, 5, 13, 5, 1, frame=DRESS)
            gothic.window(b, s * 21, F + 5, z, f, 5, 13, 5, 2, DRESS, "blue", "stone_brick")
            gothic.window(b, s * 20, F + 23, z, f, 5, 11, 5, 2, DRESS, "blue", "stone_brick")
    k = dict(frame=DRESS)
    gothic.apse_openings(b, 0, E, "north", 6.5, 8.5, F + 1, 3, 13, 3, **k)
    gothic.apse_openings(b, 0, E, "north", 6.5, 7.5, F + 17, 3, 4, 3, **k)
    gothic.apse_openings(b, 0, E, "north", 6.5, 8.5, F + 23, 3, 11, 3, glass="blue", **k)
    for t in LINES:
        for r, top in ((6, F + 22), (9, F + 9), (15, F + 9)):
            b.fill(round(r * math.sin(t)), F + 1, E - round(r * math.cos(t)), round(r * math.sin(t)), top, E - round(r * math.cos(t)), DRESS)


def chapels(b):
    for i, t in enumerate(RAYS):
        cx, cz, way = round(18.5 * math.sin(t)), E - round(18.5 * math.cos(t)), (math.sin(t), -math.cos(t))
        for x in range(cx - 5, cx + 6):
            for z in range(cz - 5, cz + 6):
                d = math.hypot(x - cx, z - cz)
                if d < 4.7 and away(x, z) >= 16.5:
                    b.fill(x, -1, z, x, F, z, PLINTH)
                    b.fill(x, F + 1, z, x, F + 13, z, WALL)
        gothic.apse_openings(b, cx, cz, way, 3.5, 4.7, F + 3, 3, 7, 3, bays=3, glass=("green", "gold", "blue", "red", "purple")[i], frame=DRESS)
        for x in range(cx - 4, cx + 5):
            for z in range(cz - 4, cz + 5):
                d = math.hypot(x - cx, z - cz)
                if d < 3.5 and away(x, z) >= 15.5:
                    b.fill(x, F + 1, z, x, F + 7 + math.ceil(gothic.rise_at(d, 7, 5) - .5), z, "air")
        roofs.cone_roof(b, cx, cz, F + 14, 4.7, f"{SLATE}s", overhang=1, tip="lightning_rod")
    gothic.apse_openings(b, 0, E, "north", 15.5, 17.5, F + 1, 5, 9, 5, frame=DRESS)


def buttresses(b):
    for s in (1, -1):
        for z in NAVE[1:-1] + CHOIR[1:]:
            box(b, s, 18, 21, z - 1, z + 1, -1, F + 9, WALL)
            box(b, s, 22, 22, z - 1, z + 1, -1, F + 3, WALL)
            for zz in (z - 1, z, z + 1):                 # it steps back as it goes up
                b.set(s * 22, F + 4, zz, f"stone_brick_stairs[facing={OUT[-s]}]")
                b.set(s * 21, F + 10, zz, f"stone_brick_stairs[facing={OUT[-s]}]")
            box(b, s, 18, 20, z - 1, z + 1, F + 10, F + 24, WALL)
            box(b, s, 18, 20, z - 1, z + 1, F + 17, F + 17, DRESS)
            box(b, s, 17, 21, z - 1, z + 1, F + 25, F + 25, DRESS)
            gothic.flying_buttress(b, s * 9, F + 30, z, OUT[s], 9, 6, WALL)
            gothic.pinnacle(b, s * 19, F + 26, z, 10, size=3)
    for t in LINES:
        i, k = math.sin(t), -math.cos(t)
        for x in range(-23, 24):
            for z in range(E - 23, E):
                ahead, side = x * i + (z - E) * k, abs(x * k - (z - E) * i)
                if 17 <= ahead < 21.5 and side <= 1.3:
                    b.fill(x, -1, z, x, F + 24 if ahead < 20.5 else F + 12, z, WALL)
        gothic.flying_buttress(b, round(9 * i), F + 30, E + round(9 * k), (i, k), 9, 6, WALL)
        gothic.pinnacle(b, round(19 * i), F + 25, E + round(19 * k), 10, size=3)


def low_roofs(b):
    """Over the aisles and the walk round the choir: half a block up for each block in."""
    for x in range(-18, 19):
        for z in range(E - 18, -12):
            u = abs(x) if z >= E else round(away(x, z))
            if (-51 < z or E - 18 <= z < -67) and 9 <= u <= 17 and not high(x, z):
                h = 17 - u
                b.set(x, F + 17 + h // 2, z, f"{SLATE}_slab[type={'top' if h % 2 else 'bottom'}]")
    for s in (1, -1):
        for z in list(range(-50, -12)) + list(range(E, -67)):
            if b.get(s * 18, F + 16, z) == "minecraft:air":
                b.set(s * 18, F + 16, z, f"stone_brick_stairs[facing={OUT[-s]},half=top]")


def high_roofs(b):
    plans.roof(b, [(-8, E, 8, -2, "z"), (-26, -67, 26, -51, "x")], TOP + 1, SLATE, pitch="steep", overhang=0, gable_fill=WALL)
    gothic.round_roof(b, 0, E, "north", 8.5, TOP + 1)
    edge = {}
    for x in range(-28, 29):
        for z in range(E - 10, -12):
            if not high(x, z):
                near = [f for f, (i, k) in elements.DIRS.items() if high(x + i, z + k)]
                if near:
                    edge[(x, z)] = near
    for (x, z), near in edge.items():                    # a cornice and a railing in front of the gutter
        b.set(x, TOP, z, f"stone_brick_stairs[facing={near[0]},half=top]" if len(near) == 1 else "stone_bricks")
        b.set(x, TOP + 1, z, "stone_brick_wall")
    for s in (1, -1):
        for z in NAVE[1:-1] + CHOIR[1:]:
            gothic.pinnacle(b, s * 9, TOP + 1, z, 6)
        for z in (-50, -68):
            gothic.pinnacle(b, s * 27, TOP + 1, z, 9)
    for t in LINES:
        gothic.pinnacle(b, round(9 * math.sin(t)), TOP + 1, E - round(9 * math.cos(t)), 6)
    y = TOP + 17                                         # a crest of green copper along the ridge
    for x, z in [(0, z) for z in range(E, -1)] + [(x, MID) for x in range(-26, 27)]:
        b.set(x, y, z, "waxed_oxidized_cut_copper")
        b.set(x, y + 1, z, "waxed_oxidized_copper" if (x + z) % 4 == 2 else "waxed_oxidized_cut_copper_slab[type=bottom]")


def fleche(b):
    """The slender spire of wood and copper over the crossing."""
    y, green = TOP + 15, Material([("waxed_oxidized_copper", 3), ("waxed_oxidized_cut_copper", 2)], seed=4)
    shapes.cylinder(b, 0, MID, y, y + 4, 3, "dark_oak_planks")
    for x, z, _ in shapes.around(0, MID, 3, 8):
        b.fill(x, y + 5, z, x, y + 9, z, "stripped_dark_oak_log[axis=y]")
    shapes.cylinder(b, 0, MID, y + 10, y + 10, 3.4, green)
    b.fill(0, y + 5, MID, 0, y + 5, MID, "dark_oak_planks")
    roofs.spire(b, 0, MID, y + 11, 3, green, height=16, overhang=1, tip="lightning_rod")


def towers(b):
    for s in (1, -1):
        c = s * 14
        b.fill(c - 6, F + 1, -12, c + 6, F + 53, 0, WALL)
        box(b, s, 7, 7, -12, 0, F + 1, TOP, WALL)
        b.fill(c - 4, F + 1, -10, c + 4, F + 52, -2, "air")
        gothic.rib_vault(b, c - 4, -10, c + 4, -2, F + 9, 5, web=WALL, rib=DRESS)
        for y in (F + 16, F + 35):
            b.fill(c - 4, y, -10, c + 4, y, -2, "dark_oak_planks")
        for x in (c - 6, c + 6):                         # buttresses at the corners, thinner at each floor
            gothic.buttress(b, x, -1, 1, "south", [(AT, 5), (F + 35, 3), (F + 53, 2)], 3, WALL)
            b.fill(x - 1, AT if x * s < 14 else -1, -14, x + 1, F + 52, -13, WALL)
            for xx in (x - 1, x, x + 1):
                b.set(xx, F + 53, -14, "stone_brick_stairs[facing=south]")
                b.set(xx, F + 53, -13, WALL)
        for z in (-1, -11):
            gothic.buttress(b, s * 21, -1, z, OUT[s], [(F + 35, 3), (F + 53, 2)], 3, WALL)
        for y in (F + 16, F + 35, F + 36, F + 53):       # string courses
            for x in range(c - 6, c + 7):
                for z in (0, -12):
                    b.set(x, y, z, DRESS)
            for z in range(-12, 1):
                for x in (c - 6, c + 6):
                    b.set(x, y, z, DRESS)
        gothic.window(b, c, F + 20, 0, "south", 5, 14, 5, 2, DRESS, "blue", "stone_brick")
        gothic.window(b, c, F + 22, -12, "north", 5, 12, 5, 2, DRESS, "blue", "stone_brick")
        for f, at in (("south", lambda k: (c + k, 0)), ("north", lambda k: (c + k, -12)), ("east", lambda k: (c + 6, -6 + k)), ("west", lambda k: (c - 6, -6 + k))):
            for k in (-3, 3):                            # the openings of the bells, with their sound boards
                x, z = at(k)
                i, j = elements.DIRS[f]
                for px, py, pz in gothic.arch(b, x, F + 38, z, f, 3, 14, 3, 2, frame=DRESS):
                    if (px, pz) != (x, z) and (px - x) * i + (pz - z) * j == -1 and py % 2 == 0:
                        b.set(px, py, pz, f"{SLATE}_slab[type=bottom]")
                    elif (px, pz) == (x - i, z - j) and py % 2 == 0:
                        b.set(px, py, pz, f"{SLATE}_slab[type=bottom]")
        b.fill(c - 6, F + 53, -12, c + 6, F + 53, 0, "stone_bricks")
        for x in range(c - 6, c + 7):
            for z in range(-12, 1):
                if x in (c - 6, c + 6) or z in (0, -12):
                    b.set(x, F + 54, z, DRESS)
                    b.set(x, F + 55, z, "stone_brick_wall")
        for x in (c - 5, c + 5):
            for z in (-1, -11):
                gothic.pinnacle(b, x, F + 54, z, 13, size=3)
        gothic.spire(b, c, -6, F + 54, 5.4, 34, WALL, DRESS)
        turret(b, s)


def turret(b, s):
    """A round stair up the outer side of the tower, from the ground floor to the bells."""
    x, side = s * 22, OUT[-s]
    shapes.cylinder(b, x, -6, -1, F + 40, 3, WALL)
    for i in range(-2, 3):
        for k in range(-2, 3):
            if math.hypot(i, k) < 2.6:
                b.fill(x + i, F + 1, -6 + k, x + i, F + 39, -6 + k, "air")
    elements.spiral_stairs(b, x, -6, F + 1, F + 35, 2, "stone_brick", core=DRESS, arrive=side, landings=[F + 16])
    for y in (F, F + 16, F + 35):
        b.fill(s * 19, y + 1, -6, s * 19, y + 3, -6, "air")
    for y in range(F + 6, F + 36, 8):                    # arrow slits
        b.set(s * 25, y, -6, "light_blue_stained_glass")
        b.set(s * 25, y + 1, -6, "light_blue_stained_glass")
    for y in (F + 16, F + 35):
        for i in range(-3, 4):
            for k in range(-3, 4):
                if 2.6 <= math.hypot(i, k) < 3.6 and abs(x + i) > 20:
                    b.set(x + i, y, -6 + k, DRESS)
    roofs.spire(b, x, -6, F + 41, 3, f"{SLATE}s", height=11, tip="lightning_rod")


def front(b):
    b.fill(-7, F + 1, -1, 7, F + 42, 0, WALL)
    b.fill(-13, 0, 1, 13, F + 15, 3, WALL)               # the porches
    for s in (1, -1):
        box(b, s, 9, 19, 1, 3, 0, F + 15, WALL)
    for x in range(-21, 22):
        b.fill(x, F + 16, 1, x, F + 16, 3, DRESS)
        if b.get(x, F + 17, 3) == "minecraft:air":
            b.set(x, F + 17, 3, "stone_brick_wall")
    stones = (DRESS, "stone_bricks")
    gothic.portal(b, 0, F + 1, 3, "south", 5, 11, 4, 5, stones, wood="dark_oak")
    for s in (1, -1):
        gothic.portal(b, s * 14, F + 1, 3, "south", 3, 8, 3, 5, stones, wood="dark_oak")
        gothic.gable(b, s * 14, F + 11, 4, "south", 9, 8, fill=WALL)
        for x in (s * 14 - 4, s * 14 + 4):
            b.set(x, F + 1, 3, "lantern[hanging=false]")
    gothic.gable(b, 0, F + 14, 4, "south", 13, 10, fill=WALL)
    gothic.rose(b, 0, F + 18, 4, "south", 2, 1, DRESS)
    for x in (-6, 6):
        b.set(x, F + 1, 3, "lantern[hanging=false]")
    gothic.arcade(b, -6, F + 17, 1, "south", 4, 4, back="deepslate_tiles")
    for s in (1, -1):
        gothic.arcade(b, s * 14 - 3, F + 17, 1, "south", 2, 4, back="deepslate_tiles")
    b.fill(-7, F + 21, 0, 7, F + 21, 1, DRESS)
    gothic.rose(b, 0, F + 28, 0, "south", 6, 2, DRESS)
    b.fill(-7, F + 36, 0, 7, F + 36, 0, DRESS)
    b.fill(-6, F + 37, -1, 6, F + 42, 0, "air")          # an open gallery between the towers
    b.fill(-7, F + 36, -1, 7, F + 36, 0, DRESS)
    gothic.arcade(b, -6, F + 37, 0, "south", 4, 5)
    b.fill(-6, F + 42, -1, 6, F + 42, 0, DRESS)
    for x in range(-6, 7):
        b.set(x, F + 43, 0, "stone_brick_wall")


def transept_fronts(b):
    for s in (1, -1):
        f = OUT[s]
        box(b, s, 27, 28, -65, -53, 0, F + 14, WALL)
        box(b, s, 27, 28, -65, -53, F + 15, F + 15, DRESS)
        gothic.portal(b, s * 28, F + 1, MID, f, 3, 9, 3, 4, (DRESS, "stone_bricks"), wood="dark_oak")
        gothic.gable(b, s * 29, F + 12, MID, f, 9, 8, fill=WALL)
        for z in (MID - 4, MID + 4):
            b.set(s * 28, F + 1, z, "lantern[hanging=false]")
        gothic.arcade(b, s * 26, F + 17, -65, f, 4, 4, back="deepslate_tiles")
        box(b, s, 26, 26, -67, -51, F + 21, F + 21, DRESS)
        gothic.rose(b, s * 26, F + 28, MID, f, 5, 2, DRESS, "red" if s > 0 else "blue")
        gothic.rose(b, s * 26, TOP + 7, MID, f, 2, 1, DRESS, "blue")
        for z in (-51, -67):                             # corner buttresses
            gothic.buttress(b, s * 27, -1, z, f, [(AT, 4), (TOP, 2)], 3, WALL)
            gothic.pinnacle(b, s * 27, TOP + 1, z, 12, size=3)


def column_down(b, x, y, z, spec, low=F):
    """Fill the hollow under a roof or a floor, down to the vault."""
    while y > low and b.get(x, y, z) == "minecraft:air":
        b.set(x, y, z, spec)
        y -= 1


def rubble(b):
    """What fills the hollows between a vault and what it carries, as the builders did; no dark pocket is left there."""
    for x in range(-24, 25):
        for z in range(E - 9, -2):
            if abs(x) <= 6 and z >= E or abs(x) <= 24 and -65 <= z <= -53 or z < E and away(x, z) < 6.5:
                column_down(b, x, F + 35, z, "stone")
    for x in range(-15, 16):
        for z in range(E - 16, -12):
            u = abs(x) if z >= E else away(x, z)
            if 8.5 <= u < 15.6 and not -67 <= z <= -51:
                y = next((y for y in range(F + 23, F + 14, -1) if f"{SLATE}_slab" in b.get(x, y, z)), None)
                if y:
                    column_down(b, x, y - 1, z, "stone")
    for t in RAYS:
        cx, cz = round(18.5 * math.sin(t)), E - round(18.5 * math.cos(t))
        for x in range(cx - 5, cx + 6):
            for z in range(cz - 5, cz + 6):
                if math.hypot(x - cx, z - cz) < 4.5:
                    y = next((y for y in range(F + 22, F + 13, -1) if f"{SLATE}s" in b.get(x, y, z)), None)
                    if y:
                        while b.get(x, y, z) != "minecraft:air":
                            y -= 1
                        column_down(b, x, y, z, "stone", F + 13)


def attic(b):
    """The forest: the oak frame under the high roof, with a floor to walk on."""
    inside = [(x, z) for x in range(-25, 26) for z in range(E - 8, -2) if abs(x) <= 7 and z >= E or -66 <= z <= -52 or z < E and away(x, z) < 7.5]
    for x, z in inside:
        if b.get(x, F + 36, z) == "minecraft:air":
            b.set(x, F + 36, z, "spruce_planks")

    def truss(at, across):
        for y in (F + 42, F + 47):
            for way in (1, -1):
                k = 0 if way > 0 else -1
                while abs(k) < 8 and b.get(*at(k, y)) == "minecraft:air":     # as far as the roof
                    b.set(*at(k, y), f"spruce_log[axis={across}]")
                    k += way
        for y in range(F + 43, F + 53):
            if b.get(*at(0, y)) == "minecraft:air":
                b.set(*at(0, y), "spruce_log[axis=y]")
        b.set(*at(0, F + 41), "lantern[hanging=true]")

    for z in [-8] + NAVE[:-1] + CHOIR[1:]:
        truss(lambda k, y: (k, y, z), "x")
    for x in (-20, -12, 12, 20):
        truss(lambda k, y: (x, y, MID + k), "z")


def tribune(b):
    """The organ stands on a stone gallery above the entrance; one comes to it from the first floor of the towers."""
    gothic.rib_vault(b, -6, -8, 6, -2, F + 8, 7, WALL, DRESS, walls="x")
    for x in range(-6, 7):
        for z in range(-8, -1):
            column_down(b, x, F + 15, z, WALL)
            b.set(x, F + 16, z, "dark_oak_planks" if z > -8 else DRESS)
        b.set(x, F + 17, -8, "stone_brick_wall")
        h = {0: 2, 1: 3, 2: 4, 3: 5, 4: 7, 5: 9, 6: 8}[abs(x)]
        b.set(x, F + 17, -2, "dark_oak_planks")
        b.set(x, F + 17, -3, "dark_oak_planks")
        b.fill(x, F + 18, -2, x, F + 17 + h, -2, "dark_oak_planks")
        b.fill(x, F + 18, -3, x, F + 16 + h, -3, "quartz_pillar[axis=y]" if abs(x) != 3 else "dark_oak_log[axis=y]")
        b.set(x, F + 17 + h, -3, "dark_oak_slab[type=bottom]")
        b.set(x, F + 18 + h, -2, "dark_oak_slab[type=bottom]")
    for x in (-1, 0, 1):
        b.set(x, F + 17, -4, "note_block[instrument=bass]")
    b.set(0, F + 17, -6, "dark_oak_stairs[facing=north]")
    for s in (1, -1):
        for x in (7, 8, 9):                              # doors to the towers, up here and on the ground
            b.fill(s * x, F + 17, -6, s * x, F + 19, -6, "air")
        gothic.arch(b, s * 7, F + 1, -5, OUT[-s], 5, 9, None, 3, frame=DRESS)
        gothic.arch(b, s * 12, F + 1, -12, "north", 5, 11, None, 2, frame=DRESS)


def belfries(b):
    for s in (1, -1):
        c, i = s * 14, -s
        for x, z in ((c - 3, -9), (c + 3, -9), (c - 3, -3), (c + 3, -3)):
            b.fill(x, F + 36, z, x, F + 45, z, "stripped_dark_oak_log[axis=y]")
        for z in (-9, -3):
            b.fill(c - 3, F + 46, z, c + 3, F + 46, z, "stripped_dark_oak_log[axis=x]")
        b.fill(c - 4, F + 47, -6, c + 4, F + 47, -6, "stripped_dark_oak_log[axis=x]")
        for x in (c - 3, c, c + 3):
            b.fill(x, F + 46, -8, x, F + 46, -4, "stripped_dark_oak_log[axis=z]")
        for z, small in ((-8, True), (-4, True)):
            b.set(c, F + 45, z, "bell[attachment=ceiling,facing=east]")
        b.fill(c, F + 44, -6, c, F + 45, -6, "iron_chain[axis=y]")   # the great bell
        b.fill(c - 1, F + 43, -7, c + 1, F + 43, -5, "gold_block")
        b.fill(c - 1, F + 41, -7, c + 1, F + 42, -5, "waxed_cut_copper")
        for f, (dx, dz) in elements.DIRS.items():
            for k in (-1, 0, 1):
                b.set(c + 2 * dx + (k if dz else 0), F + 41, -6 + 2 * dz + (k if dx else 0), f"waxed_cut_copper_stairs[facing={elements.OPPOSITE[f]}]")
        b.fill(c, F + 41, -6, c, F + 42, -6, "air")
        b.set(c, F + 42, -6, "iron_chain[axis=y]")
        b.set(c, F + 41, -6, "gold_block")
        # to the gallery between the towers
        for x in (s * 10, s * 9):
            b.fill(x, F + 36, -1, x, F + 38, -1, "air")
        b.set(s * 8, F + 36, -1, f"stone_brick_stairs[facing={OUT[i]}]")
        b.fill(s * 8, F + 37, -1, s * 8, F + 39, -1, "air")
        b.fill(s * 7, F + 37, -1, s * 7, F + 39, -1, "air")
        # the ringers' room
        room = F + 17
        for x in (c - 4, c + 4):
            for z in (-10, -9, -3, -2):
                if (x, z) != (s * 18, -6):
                    b.set(x, room, z, "bookshelf" if z < -6 else "barrel[facing=up]")
        b.fill(c, F + 27, -6, c, F + 34, -6, "iron_chain[axis=y]")
        b.set(c, F + 26, -6, "lantern[hanging=true]")
    elements.door(b, 0, F + 37, -2, "south", wood="dark_oak")
    b.set(0, F + 36, -2, DRESS)
    b.set(0, F + 37, -3, "air")
    b.set(0, F + 38, -3, "air")


def footprint(b):
    """Every column under a roof: what a walker coming from outside cannot reach, at the height of the doors or of the windows."""
    return reach_in(b, F + 2) | reach_in(b, F + 7)


def reach_in(b, y):
    x0, x1, z0, z1 = -34, 34, -110, 10
    seen, todo = {(x0, z0)}, [(x0, z0)]
    while todo:
        x, z = todo.pop()
        for i, k in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            c = (x + i, z + k)
            if x0 <= c[0] <= x1 and z0 <= c[1] <= z1 and c not in seen and b.get(c[0], y, c[1]) == "minecraft:air":
                seen.add(c)
                todo.append(c)
    return {(x, z) for x in range(x0, x1 + 1) for z in range(z0, z1 + 1)} - seen


def pavement(x, z):
    """The floor, by its place in the church."""
    u, light, dark = abs(x), "polished_diorite", DRESS
    if z >= E and u <= 6:
        d = round(math.hypot(x, z + 32))
        if d <= 6 and -52 < z < -12:                     # a labyrinth, as at Chartres
            if d == 0:
                return "chiseled_quartz_block"
            gap = {6: x == 0 and z > -32, 4: x == 0 and z < -32, 2: z == -32 and x > 0}.get(d, False)
            return "polished_deepslate" if d % 2 == 0 and not gap else "calcite"
        if -66 < z < -52:
            d = round(math.hypot(x, z - MID))
            return "polished_deepslate" if d in (3, 6) else light if d < 3 or d in (4, 5) else dark
        if u == 6 or z in NAVE + CHOIR:
            return "polished_deepslate"
        return light if (x // 2 + z // 2) % 2 else dark
    if z < E and away(x, z) < 6.5:
        return light if round(away(x, z)) % 2 else dark
    return "stone_bricks" if (x + z) % 4 else dark


def base(b):
    """Foundations, floors, and the plinth all round."""
    inside = footprint(b)
    for x, z in inside:
        for y in range(-2, F):
            b.set(x, y, z, "stone")
        if b.get(x, F + 1, z) in ("minecraft:air", "minecraft:stone_brick_stairs") or "door" in b.get(x, F + 1, z):
            b.set(x, F, z, pavement(x, z))
        else:
            b.set(x, F, z, PLINTH)
    ring = {(x + i, z + k) for x, z in inside for i in (-1, 0, 1) for k in (-1, 0, 1)}
    for p, s in list(b.blocks.items()):
        if p[1] <= F and (s == "minecraft:calcite" or s == "minecraft:stone" and any((p[0] + i, p[2] + k) not in inside for i, k in ((1, 0), (-1, 0), (0, 1), (0, -1)))):
            b.set(*p, PLINTH)
    return inside


def crypt(b):
    """A low vaulted room under the choir, with a stair down from each aisle."""
    b.fill(-16, -7, -94, 16, -1, -66, "stone")
    b.fill(-10, -6, -93, 10, 3, -67, "stone_bricks")
    b.fill(-9, -4, -92, 9, 2, -68, "air")
    b.fill(-9, -5, -92, 9, -5, -68, lambda x, y, z: "polished_deepslate" if x in (-3, 3) or z in (-74, -80, -86) else "stone_bricks" if (x + z) % 2 else "polished_andesite")
    for x0 in (-9, -3, 3):
        for z0 in (-92, -86, -80, -74):
            gothic.rib_vault(b, x0, z0, x0 + 6, z0 + 6, -1, 3, web="stone_bricks", rib=DRESS, walls="")
    for x in (-9, -3, 3, 9):
        for z in (-92, -86, -80, -74, -68):
            b.fill(x, -4, z, x, -1, z, DRESS)
            b.set(x, -4, z, "chiseled_stone_bricks")
            b.set(x, -1, z, "chiseled_stone_bricks")
    for x in range(-9, 10):
        for z in range(-92, -67):
            column_up(b, x, z)
    for s in (1, -1):
        for i in range(9):
            for x in (12, 13, 14):
                b.set(s * x, F - i, -69 - i, "stone_brick_stairs[facing=south]")
                b.set(s * x, F - i - 1, -69 - i, "stone_bricks")
                for y in range(F + 1 - i, min(F, F + 4 - i) + 1):
                    b.set(s * x, y, -69 - i, "air")
        box(b, s, 12, 14, -80, -78, -5, -5, "polished_andesite")
        box(b, s, 12, 14, -80, -78, -4, -1, "air")
        box(b, s, 10, 11, -80 + 1, -78, -4, -2, "air")
        box(b, s, 10, 11, -80 + 1, -78, -5, -5, "polished_andesite")
        for z in range(-73, -68):                        # a railing round the opening
            b.set(s * 11, F + 1, z, "stone_brick_wall")
        for x in (12, 13, 14):
            b.set(s * x, F + 1, -73, "stone_brick_wall")
        b.set(s * 13, -2, -80, "lantern[hanging=true]")
        b.set(s * 13, -1, -80, "stone_bricks")
    for x in (-6, 0, 6):
        for z in (-89, -83, -77, -71):
            if (x, z) != (0, -77):
                b.set(x, 0, z, "lantern[hanging=true]")
    # the founder's tomb, and the little altar at the end
    b.fill(-1, -4, -84, 1, -4, -82, "polished_deepslate")
    b.fill(0, -4, -84, 0, -4, -82, "gold_block")
    for z in (-84, -83, -82):
        b.set(-1, -4, z, "polished_deepslate_stairs[facing=east]")
        b.set(1, -4, z, "polished_deepslate_stairs[facing=west]")
        b.set(0, -3, z, "polished_blackstone_slab[type=bottom]")
    for x, z in ((-2, -85), (2, -85), (-2, -81), (2, -81)):
        b.set(x, -4, z, "candle[candles=3,lit=true]")
    b.fill(-1, -4, -91, 1, -4, -91, "chiseled_stone_bricks")
    b.set(0, -3, -91, "gold_block")
    for x in (-1, 1):
        b.set(x, -3, -91, "candle[candles=2,lit=true]")
    for s in (1, -1):                                    # bishops along the walls
        for z in (-89, -83, -71):
            box(b, s, 8, 9, z - 1, z + 1, -4, -4, "polished_andesite")
            box(b, s, 8, 9, z - 1, z + 1, -3, -3, "smooth_stone_slab[type=bottom]")


def column_up(b, x, z):
    for y in range(2, -2, -1):
        if b.get(x, y, z) != "minecraft:air":
            break
        b.set(x, y, z, "stone_bricks")


def furnish(b):
    wood = "dark_oak"
    for z in (-15, -18, -21, -24, -40, -43, -46, -49):   # the pews, facing the choir
        for s in (1, -1):
            box(b, s, 2, 5, z, z, F + 1, F + 1, f"{wood}_stairs[facing=south]")
    for z in list(range(-25, -8)) + list(range(-65, -38)):
        if not -65 <= z <= -53:
            b.fill(-1, F + 1, z, 1, F + 1, z, "red_carpet")
    for z in (-16, -24, -40, -48, -70, -78):             # chandeliers on long chains
        chandelier(b, 0, F + 14, z, F + 32)
    for s in (1, -1):                                    # stalls of the canons, with their screen
        for z0, z1 in ((-73, -67), (-81, -75)):
            f, back = OUT[-s], OUT[s]
            for z in range(z0, z1 + 1):
                b.set(s * 6, F + 1, z, f"{wood}_planks")
                b.set(s * 6, F + 2, z, f"{wood}_stairs[facing={back}]")
                b.set(s * 5, F + 1, z, f"{wood}_slab[type=bottom]")
                b.set(s * 4, F + 1, z, f"{wood}_stairs[facing={back}]")
                b.fill(s * 7, F + 1, z, s * 7, F + 4, z, f"stripped_{wood}_log[axis=y]" if (z - z0) % 2 == 0 else f"{wood}_planks")
                b.set(s * 7, F + 5, z, f"{wood}_fence" if (z - z0) % 2 == 0 else f"{wood}_slab[type=bottom]")
                b.set(s * 6, F + 5, z, f"{wood}_stairs[facing={back},half=top]")
    # the high altar, on its two steps
    for x in range(-6, 7):
        for z in range(E - 6, E + 1):
            r = away(x, z)
            if r < 5.5 and z < E + 1:
                b.set(x, F + 1, z, "polished_diorite")
    for x in range(-5, 6):
        b.set(x, F + 1, E + 1, "polished_diorite_stairs[facing=north]")
    for x in range(-3, 4):
        for z in range(E - 5, E - 1):
            b.set(x, F + 2, z, "smooth_quartz")
        b.set(x, F + 2, E - 1, "smooth_quartz_stairs[facing=north]")
    b.fill(-1, F + 2, E - 1, 1, F + 2, E - 1, "smooth_quartz_stairs[facing=north]")
    for x in (-1, 0, 1):
        b.set(x, F + 3, E - 3, "chiseled_quartz_block" if x == 0 else "quartz_pillar[axis=y]")
        b.set(x, F + 4, E - 3, "white_carpet" if x == 0 else "candle[candles=3,lit=true]")
    for x, h in ((-3, 4), (-2, 5), (-1, 6), (0, 8), (1, 6), (2, 5), (3, 4)):      # its golden screen
        b.fill(x, F + 3, E - 5, x, F + 2 + h, E - 5, "gold_block" if x % 2 == 0 else "calcite")
        b.set(x, F + 3 + h, E - 5, "stone_brick_wall" if x % 2 == 0 else "smooth_quartz_slab[type=bottom]")
    for x in (-2, 0, 2):
        b.set(x, F + 4, E - 5, "blue_stained_glass")
        b.set(x, F + 5, E - 5, "red_stained_glass" if x == 0 else "light_blue_stained_glass")
        b.set(x, F + 4, E - 6, "stone_bricks")
        b.set(x, F + 5, E - 6, "stone_bricks")
        b.set(x, F + 3, E - 6, "stone_bricks")
    # the pulpit, against the first pillar of the crossing
    for i in range(3):
        b.set(5, F + 1 + i, -58 + i, f"{wood}_stairs[facing=south]")
        b.fill(5, F + 1, -58 + i, 5, F + i, -58 + i, f"{wood}_planks") if i else None
    b.fill(4, F + 3, -55, 6, F + 3, -53, f"{wood}_planks")
    b.fill(5, F + 1, -54, 5, F + 2, -54, f"stripped_{wood}_log[axis=y]")
    for x in (4, 5, 6):
        for z in (-55, -54, -53):
            if (x in (4, 6) or z == -53) and (x, z) != (5, -55):
                b.set(x, F + 4, z, f"{wood}_fence")
            b.set(x, F + 8, z, f"{wood}_slab[type=bottom]")
    b.fill(6, F + 5, -53, 6, F + 7, -53, f"{wood}_fence")
    b.set(4, F + 4, -54, f"{wood}_planks")
    b.set(4, F + 5, -54, "lectern[facing=east,has_book=false]")
    for i, t in enumerate(RAYS):                         # an altar in each chapel
        i_, k_ = math.sin(t), -math.cos(t)
        x, z = round(20.6 * i_), E + round(20.6 * k_)
        b.set(x, F + 1, z, "chiseled_stone_bricks")
        b.set(x, F + 2, z, "candle[candles=4,lit=true]")
        for turn in (1, -1):
            xx, zz = round(20 * i_ - turn * 2 * k_), E + round(20 * k_ + turn * 2 * i_)
            if b.get(xx, F + 1, zz) == "minecraft:air":
                b.set(xx, F + 1, zz, ("potted_azure_bluet", "potted_oxeye_daisy", "potted_cornflower", "potted_poppy", "potted_allium")[i])
    # the font under one tower, the candles and the book under the other
    for i in (-1, 0, 1):
        for k in (-1, 0, 1):
            b.set(14 + i, F + 1, -6 + k, "smooth_stone_slab[type=bottom]" if i or k else "chiseled_stone_bricks")
    b.set(14, F + 2, -6, "water_cauldron[level=3]")
    b.set(-14, F + 1, -9, "chiseled_stone_bricks")
    b.set(-14, F + 2, -9, "candle[candles=4,lit=true]")
    for x in (-16, -15, -13, -12):
        b.set(x, F + 1, -9, "candle[candles=3,lit=true]")
    b.set(-14, F + 1, -6, "lectern[facing=south,has_book=false]")
    for s in (1, -1):
        b.fill(s * 14, F + 7, -6, s * 14, F + 12, -6, "iron_chain[axis=y]")
        b.set(s * 14, F + 6, -6, "lantern[hanging=true]")
        for z in (-16, -24, -32, -40, -48, -78):         # lamps of the aisles
            b.fill(s * 12, F + 7, z, s * 12, F + 12, z, "iron_chain[axis=y]")
            b.set(s * 12, F + 6, z, "lantern[hanging=true]")
        chandelier(b, s * 20, F + 14, MID, F + 32)
        for z in (-54, -64):                             # tombs in the arms of the transept
            box(b, s, 21, 23, z, z, F + 1, F + 1, "polished_deepslate")
            box(b, s, 21, 23, z, z, F + 2, F + 2, "smooth_quartz_slab[type=bottom]")
            b.set(s * 24, F + 1, z, "candle[candles=3,lit=true]")
    for t in (-54, -18, 18, 54):
        t = math.radians(t)
        x, z = round(12 * math.sin(t)), E - round(12 * math.cos(t))
        b.fill(x, F + 7, z, x, F + 12, z, "iron_chain[axis=y]")
        b.set(x, F + 6, z, "lantern[hanging=true]")


def chandelier(b, x, y, z, top):
    b.fill(x, y + 1, z, x, top, z, "iron_chain[axis=y]")
    b.set(x, y, z, "gold_block")
    for i, k in elements.DIRS.values():
        b.set(x + i, y, z + k, "dark_oak_fence")
        b.set(x + 2 * i, y, z + 2 * k, "dark_oak_fence")
        b.set(x + 2 * i, y - 1, z + 2 * k, "lantern[hanging=true]")
        b.set(x + i, y + 1, z + k, "candle[candles=1,lit=true]")


# --- the grounds ----------------------------------------------------------------------------------------------------------------------------

X0, X1, Z0, Z1 = -54, 60, -120, 40
PAVE = Material([("stone_bricks", 5), ("polished_andesite", 2), ("andesite", 3), ("cracked_stone_bricks", 1)], scale=2, seed=8)


def grounds(b, inside):
    ground = {}
    for x in range(X0, X1 + 1):
        for z in range(Z0, Z1 + 1):
            if (x, z) in inside:
                continue
            for y, s in ((-2, "dirt"), (-1, "dirt"), (0, "grass_block")):
                if b.get(x, y, z) == "minecraft:air":
                    b.set(x, y, z, s)
            if b.get(x, 1, z) == "minecraft:air":
                ground[(x, z)] = 0
    taken = set()

    def terrace(x0, z0, x1, z1, steps):
        """A landing in front of a door, at the height of the floor, with steps on the open sides."""
        for d in range(0, 5):
            for x in range(x0 - d, x1 + d + 1):
                for z in range(z0 - d, z1 + d + 1):
                    if (x, z) in inside:
                        continue
                    out = [f for f, far in (("west", x0 - x), ("east", x - x1), ("north", z0 - z), ("south", z - z1)) if far == d and d]
                    if d and (not out or not any(f in steps for f in out) or any(f not in steps for f, far in (("west", x0 - x), ("east", x - x1), ("north", z0 - z), ("south", z - z1)) if far > 0)):
                        continue
                    for y in range(0, F - d + 1 if d else F + 1):
                        if b.get(x, y, z) in ("minecraft:air", "minecraft:grass_block"):
                            b.set(x, y, z, PLINTH)
                    if d and b.get(x, F - d + 1, z) == "minecraft:air":
                        if len(out) == 1:
                            b.set(x, F - d + 1, z, f"stone_brick_stairs[facing={elements.OPPOSITE[out[0]]}]")
                        else:
                            b.set(x, F - d + 1, z, "stone_brick_slab[type=bottom]")
                    elif not d:
                        b.set(x, F, z, DRESS if (x + z) % 3 == 0 else "stone_bricks") if b.get(x, F + 1, z) == "minecraft:air" else None
                    taken.add((x, z))

    terrace(-22, -1, 22, 7, ("south", "west", "east"))
    for s in (1, -1):
        x0, x1 = sorted((s * 25, s * 32))
        terrace(x0, -64, x1, -54, (OUT[s],))
    for x in range(-36, 37):                             # the square
        for z in range(5, Z1 - 3):
            if ground.get((x, z)) == 0 and (x, z) not in taken and (abs(x) < 35 or z < 34) and b.get(x, 1, z) == "minecraft:air":
                line = x % 9 == 0 or (z - 12) % 9 == 0 and z >= 12
                b.set(x, 0, z, "polished_andesite" if line else PAVE)
                taken.add((x, z))
    fountain(b, 0, 26)
    for s in (1, -1):
        for z in (14, 24, 34):
            props.lamp_post(b, s * 14, 1, z, "double", wood="dark_oak", height=5, facing="south")
        for z in (15, 26):
            nature.tree(b, s * 27, 1, z, "birch", height=11, leaves="oak", seed=z + s)
            for i in range(-2, 3):
                for k in range(-2, 3):
                    if max(abs(i), abs(k)) == 2:
                        b.set(s * 27 + i, 1, z + k, "stone_brick_slab[type=bottom]")
                    else:
                        b.set(s * 27 + i, 0, z + k, "grass_block")
            props.bench(b, s * 23, 1, z, OUT[-s], wood="dark_oak", length=3)
    taken |= cloister(b, ground)
    taken |= graveyard(b, ground)
    west = [(-36, 14), (-42, 0), (-44, -30), (-42, -52), (-37, MID)]
    east = [(36, 14), (44, 4), (57, -10), (57, -48), (46, -56), (37, MID)]
    free = {c: h for c, h in ground.items() if c not in taken}
    for way in (west, east):
        nature.trail(b, way, free, width=4, mix=("andesite", "gravel", "coarse_dirt"), stones="cobblestone", seed=7)
    ways = {(x, z) for (x, z) in free if b.get(x, 0, z) != "minecraft:grass_block"}
    near = {(x + i, z + k) for x, z in inside for i in range(-4, 5) for k in range(-4, 5)}
    front_ = {(x, z) for x, z in free if z > -52 and abs(x) < 46}
    nature.woods(b, free, kinds=("oak", "birch", "oak"), density=.45, sizes=("small", "medium", "medium"), keep=ways | near | front_, seed=11)
    nature.undergrowth(b, free, density=.22, seed=5, keep=ways)
    for x, z in ((-40, 6), (-46, -20), (-42, -48), (50, 0), (57, -34), (44, -54)):
        for i in range(4):
            if b.get(x + i, 1, z) == "minecraft:air" and (x + i, z) in free and (x + i, z) not in ways:
                props.lamp_post(b, x + i, 1, z, "lantern", wood="dark_oak", height=3)
                break


def fountain(b, x, z):
    for i in range(-6, 7):
        for k in range(-6, 7):
            r = math.hypot(i, k)
            if r < 6.5:
                b.set(x + i, 0, z + k, "stone_bricks" if r < 4.5 else DRESS)
            if 3.5 <= r < 4.5:
                b.set(x + i, 1, z + k, "polished_andesite")
                b.set(x + i, 2, z + k, "smooth_stone_slab[type=bottom]")
            elif r < 3.5:
                b.set(x + i, 1, z + k, "water")
    b.fill(x - 1, 1, z - 1, x + 1, 1, z + 1, "stone_bricks")
    gothic.pinnacle(b, x, 2, z, 11, size=3)
    for i, k in elements.DIRS.values():
        b.set(x + 2 * i, 1, z + 2 * k, "stone_brick_wall[waterlogged=true]")
        b.set(x + 2 * i, 2, z + 2 * k, "lantern[hanging=false]")


def cloister(b, ground):
    """Four covered walks round a garden, on the south side of the east arm; a door leads there from the aisle."""
    x0, x1, z0, z1 = 24, 54, -46, -16                    # outer walls; the garden is 30..48, -40..-22
    cells = {(x, z) for x in range(18, x1 + 1) for z in range(z0, z1 + 1) if x >= x0 or -27 <= z <= -21}
    for x, z in cells:
        if b.get(x, F + 1, z) != "minecraft:air":
            continue
        edge = x in (x0, x1) or z in (z0, z1)
        garden = 30 < x < 48 and -40 < z < -22
        b.fill(x, 0, z, x, F - 1, z, "dirt" if garden else PLINTH if edge or x < x0 else "stone")
        b.set(x, F, z, "grass_block" if garden else "polished_andesite" if (x + z) % 2 else "stone_bricks")
        if edge and x >= x0:
            b.fill(x, F + 1, z, x, F + 8, z, WALL)
            b.set(x, F + 9, z, DRESS)
            b.set(x, F + 1, z, PLINTH)
    for k in (-39, -31, -23):                            # windows between buttresses, all round
        for x, z, f in ((x0, k, "west"), (x1, k, "east"), (39 + k + 31, z0, "north"), (39 + k + 31, z1, "south")):
            if (x, z) not in ((x0, -23), (x1, -31)):
                gothic.window(b, x, F + 3, z, f, 3, 5, None, 1, DRESS, "pale")
    for k in (-42, -35, -27, -20):
        for x, z, f in ((x1, k, "east"), (39 + k + 31, z0, "north"), (39 + k + 31, z1, "south")):
            i, j = elements.DIRS[f]
            b.fill(x + i, 0, z + j, x + i, F, z + j, PLINTH)
            b.fill(x + i, F + 1, z + j, x + i, F + 6, z + j, WALL)
            b.set(x + i, F + 7, z + j, f"stone_brick_stairs[facing={elements.OPPOSITE[f]}]")
    for x, z, f in ((30, -40, "south"), (30, -22, "north"), (30, -40, "east"), (48, -40, "west")):
        gothic.arcade(b, x, F + 1, z, f, 6, 5)
    for x in range(x0 + 1, x1):
        for z in range(z0 + 1, z1):
            d = max(30 - x, x - 48, -40 - z, z + 22)
            if d >= 0:
                b.set(x, F + 6, z, "dark_oak_planks" if d else DRESS)
            if d >= -1:
                h = d + 1
                b.set(x, F + 7 + h // 2, z, f"{SLATE}_slab[type={'top' if h % 2 else 'bottom'}]")
                if d >= 0:
                    column_down(b, x, F + 6 + h // 2, z, "stone")
    for x, z in ((27, -43), (39, -43), (51, -43), (27, -31), (51, -31), (27, -19), (39, -19), (51, -19)):
        b.set(x, F + 5, z, "lantern[hanging=true]")
    # the doors: from the church, and to the path on the east
    b.fill(18, F + 1, -26, 23, F + 1, -22, "air")
    elements.door(b, 17, F + 1, -24, "east", wood="dark_oak")
    b.fill(16, F + 1, -24, 16, F + 2, -24, "air")
    b.set(17, F, -24, DRESS)
    gothic.arch(b, 24, F + 1, -24, "west", 3, 5, 2, 1, frame=DRESS)
    for z in (-27, -21):
        for x in range(18, 24):
            if b.get(x, F + 1, z) == "minecraft:air":
                b.set(x, F + 1, z, "stone_brick_wall")
    gothic.arch(b, 54, F + 1, -31, "east", 3, 5, 2, 1, frame=DRESS)
    for i in range(4):
        for z in (-32, -31, -30):
            b.set(55 + i, F - i, z, "stone_brick_stairs[facing=west]")
            b.fill(55 + i, 0, z, 55 + i, F - 1 - i, z, PLINTH) if i < 4 else None
    for z in range(-39, -22):                            # the garden and its well
        for x in range(31, 48):
            if x == 39 or z == -31:
                b.set(x, F, z, "gravel" if (x * 7 + z * 3) % 5 else "andesite")
    b.fill(37, F, -33, 41, F, -29, "stone_bricks")
    props.well(b, 39, F + 1, -31, wood="dark_oak", stone="stone_bricks")
    for x, z in ((33, -37), (43, -37), (33, -27), (43, -27)):
        props.flower_bed(b, x, z, x + 3, z + 3, F, edge=None, seed=x + z)
    for x, z in ((36, -35), (44, -25)):
        nature.tree(b, x, F + 1, z, "cherry", height=7, seed=x)
    for x, z, f in ((26, -36, "east"), (52, -27, "west")):
        props.bench(b, x, F + 1, z, f, wood="dark_oak", length=3)
    out = cells | {(x, z) for x in range(55, 60) for z in range(-33, -28)}
    return out


def graveyard(b, ground):
    x0, x1, z0, z1 = -50, -28, -46, -14
    cells = {(x, z) for x in range(x0, x1 + 1) for z in range(z0, z1 + 1)}
    for x, z in cells:
        if (x in (x0, x1) or z in (z0, z1)) and not (x == x1 and -31 <= z <= -29) and not (x == x0 and -31 <= z <= -29):
            post = (x - x0) % 6 == 0 and z in (z0, z1) or (z - z0) % 6 == 0 and x in (x0, x1)
            b.set(x, 1, z, "stone_brick_wall" if post else "iron_bars")
            b.set(x, 2, z, "stone_brick_wall" if post else "iron_bars")
    for x in range(x0 + 1, x1 + 1):
        for z in (-31, -30, -29):
            b.set(x, 0, z, "gravel" if (x * 5 + z) % 4 else "coarse_dirt")
    stones = ("stone_brick_wall", "mossy_stone_brick_wall", "chiseled_stone_bricks", "cobblestone_wall", "polished_andesite")
    n = 0
    for z in (-43, -37, -24, -18):
        for x in range(-47, -30, 4):
            n += 1
            if n % 7 == 3:
                continue
            s = stones[n * 5 % len(stones)]
            b.set(x, 1, z, s)
            if n % 3:
                b.set(x, 2, z, "stone_brick_slab[type=bottom]" if "wall" not in s else "stone_brick_wall")
            for k in (1, 2):
                b.set(x, 0, z + k, "podzol" if n % 2 else "coarse_dirt")
            if n % 4 == 1:
                b.set(x + 1, 1, z + 1, "poppy")
                b.set(x + 1, 0, z + 1, "grass_block")
    gothic.pinnacle(b, -39, 1, -41, 9, size=3)
    nature.tree(b, -46, 1, -34, "oak", height=9, seed=4)
    nature.tree(b, -33, 1, -20, "oak", height=8, seed=9)
    for x, z in ((-36, -33), (-44, -27)):
        props.lamp_post(b, x, 1, z, "lantern", wood="dark_oak", height=3)
    return cells


def make_gothic_cathedral():
    b = Build("gothic_cathedral")
    walls(b)
    vaults(b)
    chapels(b)
    bays(b)
    buttresses(b)
    low_roofs(b)
    high_roofs(b)
    towers(b)
    front(b)
    transept_fronts(b)
    rubble(b)
    attic(b)
    fleche(b)
    tribune(b)
    belfries(b)
    inside = base(b)
    crypt(b)
    furnish(b)
    grounds(b, inside)
    light.brighten(b)
    physics.mend(b)
    return b


if __name__ == "__main__":
    run(make_gothic_cathedral, "gothic_cathedral")
