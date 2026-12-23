"""Request (vague): "A manor below a waterfall, at the foot of a snowy mountain."

Choices: the land first, with the terraforming tools. A valley drawn as a heightmap, then `land.mountain` for a snowy chain,
`land.dig` for the lake, `land.waterfall` for the cliff with its fall and its trail, and `nature.river` from the pool to the lake.
The manor stands on a terrace cut into the slope: a stone ground floor, white timbered storeys that jut out, red roofs of two
heights, a stair tower in the angle of its two wings, a winter garden and a balcony over the lake. A water mill, a hump of
stone over the river, a kitchen garden, a jetty and two boats are linked by worn paths. Every room is furnished, and all of it
was walked through in the real game.
"""
import math

from _common import run

from mcbuild import Build, Material, elements, interiors, land, light, nature, paint, physics, plans, props, roofs, shapes
from mcbuild.noise import value_noise3

SIZE, BASE, SEED = 150, 14, 7


def blob(cx, cz, rx, rz, rough=.35, seed=0):
    """An irregular patch of columns."""
    out = set()
    for x in range(int(cx - 1.6 * rx), int(cx + 1.6 * rx) + 1):
        for z in range(int(cz - 1.6 * rz), int(cz + 1.6 * rz) + 1):
            d = math.hypot((x - cx) / rx, (z - cz) / rz) + rough * (value_noise3(x, 0, z, 9, seed) - .5) * 2
            if d < 1 and 0 <= x < SIZE and 0 <= z < SIZE:
                out.add((x, z))
    return out


VALLEY = [(74, 66), (76, 84), (86, 98), (92, 108), (98, 120)]            # the river, from the pool to the lake
LAKE = blob(100, 121, 33, 19, seed=SEED)


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def to_line(x, z, pts):
    best = 1e9
    for (a, c), (e, g) in zip(pts, pts[1:]):
        t = max(0, min(1, ((x - a) * (e - a) + (z - c) * (g - c)) / ((e - a) ** 2 + (g - c) ** 2)))
        best = min(best, math.hypot(x - a - t * (e - a), z - c - t * (g - c)))
    return best


def valley(x, z):
    """Flat along the water, rising to the sides, less towards the south so that the lake stays in sight."""
    d = min(to_line(x, z, VALLEY) - 7, 19 * (math.hypot((x - 100) / 33, (z - 121) / 19) - 1) - 3)
    side = ease((d - 2) / 34)
    south = 1 - .75 * ease((z - 118) / 22)
    return side * south * (6 + 5 * value_noise3(x, 3, z, 22, SEED + 9)) + 1.5 * side * value_noise3(x, 4, z, 9, SEED)


def landscape():
    b = Build("waterfall manor")
    nature.terrain(b, 0, 0, SIZE - 1, SIZE - 1, BASE, 0, seed=SEED, heightmap=valley, depth=3)
    g = land.read(b)
    land.mountain(b, g, ((2, 2), (147, 78)), 50, seed=SEED + 4, snow=True)
    land.dig(b, g, LAKE, depth=5, water=True, seed=SEED)
    land.waterfall(b, g, ((44, 42), (108, 102)), 17, facing="south", path=True, seed=SEED + 2)
    pool = min(g.water.values())
    fall = [c for c, v in g.water.items() if v == pool and c[1] < 100]
    out = max(fall, key=lambda c: c[1] - .3 * abs(c[0] - 80))
    nature.river(b, g, [out, (out[0] + 1, out[1] + 9), (88, 101), (92, 109), (97, 116)], width=6, depth=2, seed=SEED)
    return b, g


STONE = Material([("stone_bricks", 6), ("andesite", 2), ("cobblestone", 1), ("cracked_stone_bricks", 1)], scale=2.5, seed=SEED,
                 gradient=(-2, 3, [("mossy_stone_bricks", 1), ("mossy_cobblestone", 1), ("cobblestone", 2)]))
WOOD, WALL = "dark_oak", "calcite"
RED = Material([("red_nether_bricks", 6), ("nether_bricks", 1)], scale=2, seed=SEED)
PALE = ["calcite", "white_concrete", "smooth_stone", "andesite", "stone"]
MAIN, WING = (0, 0, 28, 10), (0, 0, 10, 25)          # the hall along x, the wing towards the south: a court open to the lake
TOWER = (14, 14)


def manor(roof="red_nether_brick", trim="dark_oak", spire=RED):
    """y = 0 is the terrace. Hall with two floors above it, a lower wing, a stair tower in the angle, a glass house in the east."""
    b = Build("manoir")
    low = plans.Plan(MAIN, WING)
    high = low.grown(north=1, south=1, east=1, west=1)
    top = plans.Plan(high.rects[0])
    plans.base(b, low, -4, 1, STONE)
    ground_bays = plans.storey(b, low, 2, 6, None, STONE)
    plans.floor(b, low, 1, "spruce_planks")
    court = [y for y in ground_bays if y.facing == "south" and y.z >= MAIN[3] - 1 and y.z <= MAIN[3] and y.width >= 3 and y.x > TOWER[0] + 4]
    entry = court[0]
    gate = plans.door(b, entry, wood=WOOD)
    for bay in ground_bays:
        if bay != entry and bay.width >= 2 and abs(bay.x - TOWER[0]) + abs(bay.z - TOWER[1]) > 6:
            plans.window(b, bay, 3, width=2, wood=WOOD)

    for s, plan in ((1, high), (2, top)):
        y = 2 + 5 * s
        bays = plans.storey(b, plan, y, y + 4, WOOD, WALL, step=6)
        for x, z in plan.ring | plan.inner:
            b.set(x, y, z, f"{WOOD}_planks")
        plans.floor(b, plan, y, "spruce_planks")
        for i, bay in enumerate(bays):
            if bay.facing == "south" and (s == 2 and bay.x < WING[2] + 1 or 0 < bay.z < 14 and abs(bay.middle[0] - TOWER[0]) < 4):
                continue
            plans.window(b, bay._replace(y0=y + 1), y + 2, width=2 if bay.width > 3 else 1, wood="spruce", shutters=True, flowers=bay.facing in ("south", "east") and (i + s) % 2 == 0)
    plans.brackets(b, low, high, 6, WOOD)
    ax0, az0, ax1, az1 = high.rects[0]
    bx0, bz0, bx1, bz1 = high.rects[1]
    ridge = plans.roof(b, [(ax0, az0, ax1, az1, "x")], 17, roof, trim=trim, pitch="swept", gable_fill=WALL, gable_frame=WOOD)
    plans.roof(b, [(bx0, az1 + 1, bx1, bz1, "z")], 12, roof, trim=trim, pitch="swept", gable_fill=WALL, gable_frame=WOOD)
    for x in (6, 21):
        roofs.dormer(b, x, 18, az1 - 1, "south", roof, WALL, trim=trim)
    for x in (4, 13, 22):
        roofs.dormer(b, x, 18, az0 + 1, "north", roof, WALL, trim=trim)
    roofs.dormer(b, bx1 - 1, 13, 20, "east", roof, WALL, trim=trim)
    for x, z in ((8, 3), (24, 7), (3, 18)):
        elements.chimney(b, x, z, None, None, Material([("bricks", 4), ("mud_bricks", 1)], seed=5), smoke=True)
    stair_tower(b, ridge, spire)
    porch(b, gate, roof, trim)
    glass_house(b)
    lake_balcony(b)
    paint.weather(b, "white_wool", PALE, seed=SEED)
    rooms(b)
    return b, gate


def stair_tower(b, ridge, spire):
    tx, tz = TOWER
    head = ridge + 2
    shapes.cylinder(b, tx, tz, -4, 1, 3.3, STONE)
    shapes.cylinder(b, tx, tz, 2, head - 1, 3.3, "white_wool", hollow=True)
    for y in (6, 11, 16):                            # a string course at each floor
        shapes.cylinder(b, tx, tz, y, y, 3.3, "stone_bricks", hollow=True)
    for x in range(tx - 2, tx + 3):
        for z in range(tz - 2, tz + 3):
            if (x - tx) ** 2 + (z - tz) ** 2 < 8:
                b.fill(x, 2, z, x, head + 4, z, "air")
    elements.spiral_stairs(b, tx, tz, 2, head, 2, "spruce", core=f"{WOOD}_log[axis=y]", arrive="north", landings=[7, 12])
    for x in range(tx - 4, tx + 5):                  # the watch room, in timber, one block out
        for z in range(tz - 4, tz + 5):
            d = (x - tx) ** 2 + (z - tz) ** 2
            if 11 <= d <= 20:
                for y in range(head, head + 5):
                    edge = y in (head, head + 4)
                    post = abs(abs(x - tx) - abs(z - tz)) <= 0
                    b.set(x, y, z, f"{WOOD}_planks" if edge else f"{WOOD}_log[axis=y]" if post else "glass_pane" if 0 in (x - tx, z - tz) and y < head + 4 else WALL)
            if d < 11 and (d >= 8 or not any(b.get(x, head - k, z) != "minecraft:air" for k in (1, 2, 3))):
                b.set(x, head, z, "spruce_planks")
    b.set(tx, head + 1, tz, "spruce_fence")
    b.set(tx, head + 2, tz, "lantern")
    for x, z, f in shapes.around(tx, tz, 3.3, 12):   # corbels under it
        i, j = {"north": (0, -1), "south": (0, 1), "east": (1, 0), "west": (-1, 0)}[f]
        if b.get(x + i, head - 1, z + j) == "minecraft:air":
            back = {"north": "south", "south": "north", "east": "west", "west": "east"}[f]
            b.set(x + i, head - 1, z + j, f"stone_brick_stairs[facing={back},half=top]")
    roofs.spire(b, tx, tz, head + 5, 4.3, spire, height=15, tip="lightning_rod")
    for s in range(3):                               # a way through both walls on each floor
        y = 2 if s == 0 else 3 + 5 * s
        b.fill(tx, y, MAIN[3] - 1, tx, y + 1, tz - 3, "air")
        b.fill(tx, y - 1, MAIN[3] - 1, tx, y - 1, tz - 2, "spruce_planks")
        b.fill(tx, y + 2, MAIN[3], tx, y + 2, tz - 3, f"{WOOD}_planks")
    for k, y in enumerate((3, 8, 13, 18)):           # narrow windows that climb with the stairs
        for x, z, f in ((tx + 3, tz, "east"), (tx, tz + 3, "south")):
            if y + 1 < head - 1:
                b.fill(x, y + (f == "south"), z, x, y + 1 + (f == "south"), z, "glass_pane")


def glass_house(b):
    """The winter garden, at the end of the hall."""
    x0, z0, x1, z1 = MAIN[2] + 1, 1, MAIN[2] + 8, 9
    b.fill(x0, -4, z0, x1, 1, z1, STONE)
    b.fill(x0, 1, z0 + 1, x1 - 1, 1, z1 - 1, "polished_andesite")
    b.fill(x0, 2, z0, x1, 8, z1, "air")
    for x in range(x0, x1 + 1):
        for z in range(z0, z1 + 1):
            if x == x1 or z in (z0, z1):
                post = (x == x1 and z in (z0, 5, z1)) or (z in (z0, z1) and (x - x0) % 4 == 3)
                for y in range(2, 6):
                    b.set(x, y, z, "stripped_dark_oak_log[axis=y]" if post else "stone_bricks" if y == 2 else "glass_pane")
                b.set(x, 6, z, f"stripped_dark_oak_log[axis={'z' if x == x1 and z not in (z0, z1) else 'x'}]")
    for k in range(5):                               # a glass roof on ribs
        for x in range(x0, x1 + 1):
            rib = (x - x0) % 4 == 3
            for z in {z0 + k, z1 - k}:
                b.set(x, 7 + k, z, "dark_oak_planks" if rib or k == 4 else "glass")
                if k and x == x1:
                    b.fill(x, 7, z, x, 6 + k, z, "glass")
    elements.door(b, x1, 2, 5, "east", wood=WOOD, step="stone_brick")
    b.fill(x1, 4, 5, x1, 5, 5, "glass")
    b.fill(MAIN[2] - 1, 2, 5, MAIN[2], 3, 5, "air")
    elements.door(b, MAIN[2], 2, 5, "east", wood=WOOD)
    for x, z, plant in ((x0 + 1, z0 + 1, "azalea"), (x0 + 2, z0 + 1, "fern"), (x0 + 4, z0 + 1, "flowering_azalea"), (x0 + 5, z0 + 1, "fern"),
                        (x0 + 1, z1 - 1, "flowering_azalea"), (x0 + 3, z1 - 1, "fern"), (x0 + 4, z1 - 1, "azalea")):
        b.set(x, 1, z, "grass_block")
        b.set(x, 2, z, plant)
    b.set(x0 + 3, 9, 5, "lantern[hanging=true]")
    b.set(x0 + 3, 10, 5, "iron_chain[axis=y]")


def lake_balcony(b):
    """In front of the south gable of the wing, over the terrace."""
    z = WING[3] + 2
    x0, x1 = 2, 8
    b.fill(x0, 7, z, x1, 7, z + 2, "spruce_planks")
    for x in (x0, x1):
        b.fill(x, 1, z + 2, x, 6, z + 2, f"{WOOD}_log[axis=y]")
        b.set(x, 0, z + 2, "stone_bricks")
    for x in range(x0, x1 + 1):
        b.set(x, 8, z + 2, "spruce_fence")
        if x not in (x0, x1):
            b.set(x, 6, z + 2, "dark_oak_slab[type=top]")
    for zz in (z, z + 1):
        b.set(x0, 8, zz, "spruce_fence")
        b.set(x1, 8, zz, "spruce_fence")
    b.fill(5, 8, z - 2, 5, 9, z - 1, "air")
    elements.door(b, 5, 8, z - 1, "south", wood="spruce")


def wall(b, x0, z0, x1, z1, y, doors=(), facing="south"):
    """A partition with its doors, up to the ceiling."""
    for x in range(x0, x1 + 1):
        for z in range(z0, z1 + 1):
            b.fill(x, y, z, x, y + 3 if y == 2 else y + 2, z, "stripped_spruce_wood[axis=y]")
    for x, z in doors:
        elements.door(b, x, y, z, facing, wood="spruce")


def rooms(b):
    way = {(x, z) for x in (13, 14, 15) for z in (7, 8, 9)}                      # in front of the stair tower
    # ground floor: the entrance hall, the dining hall, the kitchen in the wing
    wall(b, 18, 2, 18, 8, 2, [(18, 5)], "east")
    wall(b, 2, 10, 8, 10, 2, [(5, 10)], "south")
    wall(b, 2, 18, 8, 18, 2, [(5, 18)], "south")
    interiors.furnish(b, 19, 2, 26, 8, 2, "living", accent="red", keep={(x, z) for x in (20, 21, 22) for z in (7, 8)}, seed=1)
    interiors.furnish(b, 2, 2, 17, 8, 2, "dining", accent="red", keep=way, seed=2)
    interiors.furnish(b, 2, 11, 8, 17, 2, "kitchen", seed=3)
    interiors.furnish(b, 2, 19, 8, 23, 2, "storage", seed=4)
    # first floor: a gallery along the court, three bedrooms, the master's room over the lake
    y = 8
    wall(b, 1, 6, 27, 6, y, [(5, 6), (14, 6), (23, 6)], "south")
    wall(b, 9, 1, 9, 5, y)
    wall(b, 19, 1, 19, 5, y)
    wall(b, 1, 13, 9, 13, y, [(5, 13)], "south")
    for x0, x1, colour in ((1, 8, "blue"), (10, 18, "green"), (20, 27, "yellow")):
        interiors.furnish(b, x0, 1, x1, 5, y, "bedroom", accent=colour, hearth=None, seed=x0)
    interiors.furnish(b, 1, 14, 9, 23, y, "bedroom", accent="red", keep={(4, 23), (5, 23), (6, 23), (5, 22)}, seed=9)
    b.fill(2, y, 9, 11, y, 9, "red_carpet")
    b.fill(17, y, 8, 26, y, 8, "red_carpet")
    # second floor: the library and the study
    y = 13
    wall(b, 18, 1, 18, 9, y, [(18, 5)], "east")
    interiors.furnish(b, 1, 1, 17, 9, y, "library", keep=way, seed=12)
    interiors.furnish(b, 19, 1, 27, 9, y, "workshop", hearth=None, seed=13)


def porch(b, gate, roof, trim):
    """Two posts, a small roof, three wide steps."""
    x, z = gate
    b.fill(x - 2, -2, z, x + 2, 1, z + 2, STONE)
    for i in (-2, 2):
        b.fill(x + i, 2, z + 2, x + i, 4, z + 2, f"{WOOD}_log[axis=y]")
    elements.beam(b, (x - 2, 5, z + 2), (x + 2, 5, z + 2), WOOD)
    b.fill(x - 2, 5, z, x - 2, 5, z + 1, f"{WOOD}_log[axis=z]")
    b.fill(x + 2, 5, z, x + 2, 5, z + 1, f"{WOOD}_log[axis=z]")
    roofs.pitched(b, x - 2, z, x + 2, z + 2, 6, roof, ridge="z", trim=trim, gable_fill=WALL)
    b.set(x, 4, z + 2, "lantern[hanging=true]")
    b.fill(x - 1, 1, z + 3, x + 1, 1, z + 3, "stone_brick_stairs[facing=north]")


TERRACE, LEVEL = (17, 86, 60, 121), 5                # the place of the manor and the height of its ground
AT = (20, 89)                                        # its north-west corner


def terrace(b, g):
    """Level ground cut into the slope in the west, held by a wall in the east and the south."""
    x0, z0, x1, z1 = TERRACE
    land.flatten(b, g, blob(38, 103, 38, 28, seed=SEED + 6), y=LEVEL, seed=SEED)
    for x in range(x0, x1 + 1):
        for z in range(z0, z1 + 1):
            y = g[(x, z)]
            for yy in range(LEVEL + 1, LEVEL + 12):
                b.set(x, yy, z, "air")
            for yy in range(min(y, LEVEL) - 1, LEVEL):
                b.set(x, yy, z, "dirt")
            b.set(x, LEVEL, z, "grass_block")
    rim = {(x1, z) for z in range(z0, z1 + 1)} | {(x, z1) for x in range(x0, x1 + 1)}
    for x, z in rim:
        out = min(g.get((x + i, z + j), LEVEL) for i in (0, 1, 2) for j in (0, 1, 2) if x + i > x1 or z + j > z1)
        if out >= LEVEL:
            continue
        b.fill(x, out - 2, z, x, LEVEL, z, "gray_wool")
        post = (x == x1 and (z - z0) % 6 == 5) or (z == z1 and (x - x0) % 6 == 1)
        b.set(x, LEVEL + 1, z, "stone_bricks" if post else "stone_brick_wall")
        if post:
            b.set(x, LEVEL + 2, z, "stone_brick_slab")
            i, j = (1, 0) if x == x1 and z != z1 else (0, 1)
            foot = g[(x + i, z + j)]                 # a buttress
            b.fill(x + i, foot - 1, z + j, x + i, LEVEL - 2, z + j, "gray_wool")
            if LEVEL - 1 > foot:
                b.set(x + i, LEVEL - 1, z + j, f"stone_brick_stairs[facing={'west' if i else 'north'}]")
    paint.weather(b, "gray_wool", ["andesite", "stone", "stone_bricks", "cobblestone", "mossy_cobblestone"], seed=SEED)


def bridge(b, g, x0, x1, z, wide=4):
    """A hump of stone over the river, from bank to bank along x."""
    n = x1 - x0
    y0 = max(g[(x0, z)], g[(x1, z)])
    rise = [min(3, i // 2, (n - i) // 2) for i in range(n + 1)]
    for i in range(n + 1):
        x, y = x0 + i, y0 + rise[i]
        up, down = i and rise[i - 1] < rise[i], i < n and rise[i + 1] < rise[i]
        for zz in range(z, z + wide):
            edge = zz in (z, z + wide - 1)
            low = min(y - 1, max(y0 - 1, y - 2)) if 3 <= i <= n - 3 else g[(x, zz)] - 1
            b.fill(x, low, zz, x, y - 1, zz, STONE)
            b.set(x, y, zz, "stone_bricks" if edge else "stone_brick_stairs[facing=east]" if up else "stone_brick_stairs[facing=west]" if down else "polished_andesite")
            if 3 <= i <= n - 3 and edge:
                b.set(x, low, zz, f"stone_brick_stairs[facing={'west' if i < n / 2 else 'east'},half=top]" if abs(i - n / 2) > 2 else "stone_bricks")
            if edge:
                b.set(x, y + 1, zz, "stone_brick_wall")
            for yy in range(y + 1 + edge, y + 5):
                b.set(x, yy, zz, "air")
    for x in (x0, x1):
        for zz in (z, z + wide - 1):
            b.set(x, y0 + 1, zz, "chiseled_stone_bricks")
            b.set(x, y0 + 2, zz, "lantern")


def mill(b, g, x0=58, z0=79):
    """A small water mill on the west bank, just below the pool, its wheel in the river."""
    x1, z1 = x0 + 8, z0 + 9
    y = sorted(g[(x, z)] for x in range(x0, x1 + 1) for z in range(z0, z1 + 1))[50]
    for x in range(x0 - 2, x1 + 1):                  # level ground around it
        for z in range(z0 - 2, z1 + 4):
            for yy in range(y + 1, y + 12):
                b.set(x, yy, z, "air")
            b.fill(x, min(y, g[(x, z)]) - 1, z, x, y - 1, z, "dirt")
            b.set(x, y, z, "grass_block")
            g[(x, z)] = y
    low = plans.Plan((x0, z0, x1, z1))
    plans.base(b, low, y - 4, y + 1, STONE)
    bays = plans.storey(b, low, y + 2, y + 6, None, STONE, step={"south": 9})
    plans.floor(b, low, y + 1, "spruce_planks")
    entry = next(k for k in bays if k.facing == "south" and k.width >= 3)
    gate = plans.door(b, entry, wood="spruce")
    for k in bays:
        if k != entry and k.facing != "east" and k.width >= 2:
            plans.window(b, k, y + 3, width=1, height=2, wood="spruce")
    high = low.grown(north=1, south=1, west=1)
    up = plans.storey(b, high, y + 7, y + 11, WOOD, WALL, step=5)
    for x, z in high.ring | high.inner:
        b.set(x, y + 7, z, f"{WOOD}_planks")
    plans.floor(b, high, y + 7, "spruce_planks")
    for k in up:
        plans.window(b, k._replace(y0=y + 8), y + 9, width=1, height=1, wood="spruce", shutters=k.facing != "east")
    (ax, az, bx, bz) = high.rects[0]
    plans.roof(b, [(ax, az, bx, bz, "z")], y + 12, "red_nether_brick", trim=WOOD, pitch="swept", gable_fill=WALL, gable_frame=WOOD)
    elements.chimney(b, x0 + 2, z0 + 3, None, None, Material([("bricks", 4), ("mud_bricks", 1)], seed=5), smoke=True)
    stairs = interiors.staircase(b, x0 + 2, y + 2, z1 - 2, "north", 6)
    interiors.furnish(b, x0 + 2, z0 + 2, x1 - 2, z1 - 2, y + 2, "workshop", keep=stairs, seed=31)
    interiors.furnish(b, x0 + 1, z0 + 1, x1 - 2, z1 - 1, y + 8, "storage", keep=stairs, seed=32)
    level = min(g.water.values())
    wx, wy, wz, r = x1 + 3, level + 3, z0 + 5, 4     # the wheel, in its race
    for z in range(wz - 6, wz + 7):
        bank = min(x for x, zz in g.water if zz == z and g.water[(x, zz)] == level)
        for x in range(x1 + 1, bank):
            b.fill(x, level + 1, z, x, level + 9, z, "air")
            b.fill(x, level - 1, z, x, level, z, "water")
            b.set(x, level - 2, z, "gravel")
            g[(x, z)] = level - 2
            g.water[(x, z)] = level
    for x in range(x1 + 1, wx + 3):                  # its ends, in stone
        for z in (wz - 7, wz + 7):
            if (x, z) not in g.water:
                b.fill(x, level - 3, z, x, level + 1, z, STONE)
    props.water_wheel(b, wx, wy, wz, r, "x", shaft=x1 - wx)
    return gate


def jetty(b, g):
    level = min(g.water.values())
    row = [x for x in range(60, 110) if g.water.get((x, 121)) == level]
    x0 = row[0] - 2
    for x in range(x0, x0 + 13):
        for z in (120, 121, 122):
            b.set(x, level + 1, z, "spruce_planks" if (x + z) % 5 else "stripped_spruce_wood[axis=x]")
            for yy in (level + 2, level + 3, level + 4):
                b.set(x, yy, z, "air")
        if (x - x0) % 4 == 2:
            for z in (119, 123):
                yy = level + 2
                b.set(x, yy, z, "spruce_fence")
                while yy > -12 and b.get(x, yy - 1, z) in ("minecraft:air", "minecraft:water"):
                    yy -= 1
                    b.set(x, yy, z, "spruce_log[axis=y]")
    b.set(x0 + 10, level + 3, 119, "lantern")
    b.set(x0 + 2, level + 3, 123, "lantern")
    props.boat(b, x0 + 5, level, 126, "east", "row")
    props.boat(b, 98, level, 128, "east", "sail", paint="mangrove")
    props.crates(b, x0 + 1, level + 2, 120, 3, seed=3)
    return (x0 - 1, 121)


def farm(b, g):
    """Kitchen garden on the east side, fenced, with its scarecrow."""
    x0, z0, x1, z1 = 108, 88, 123, 99
    place = {(x, z) for x in range(x0, x1 + 1) for z in range(z0, z1 + 1)}
    land.flatten(b, g, land.columns(place, grow=7), seed=SEED + 9)
    y = g[(x0 + 7, z0 + 5)]
    for k, x in enumerate((x0 + 1, x0 + 6, x0 + 11)):
        props.garden_bed(b, x, z0 + 1, x + 3, z1 - 2, y, seed=k)
    props.scarecrow(b, x0 + 5, y + 1, z0 + 5, "south")
    props.fence_line(b, [(x0 - 1, z0 - 1), (x1, z0 - 1), (x1, z1), (x0 - 1, z1), (x0 - 1, z0 - 1)], g, gates=((x0 + 4, z1),), seed=4)
    return {(x + i, z + j) for x, z in place for i in (-3, 0, 3) for j in (-3, 0, 3)}


def estate(b, g):
    terrace(b, g)
    house, gate = manor()
    ax, az = AT
    b.paste(house, ax, LEVEL, az)
    door = (ax + gate[0], az + gate[1] + 4)
    # the stairs down to the river, in the middle of the east wall
    x1, z1 = TERRACE[2], 107
    foot = min(g[(x1 + k, z1)] for k in (7, 8, 9))
    plan = elements.flight([(x1, z1), (x1 + 9, z1)], LEVEL, foot, width=4, side="right")
    elements.lay_flight(b, plan, "stone_brick", landing="polished_andesite", under="stone_bricks", deep=4)
    for z in (z1 - 5, z1 + 1):
        b.fill(x1, LEVEL + 1, z, x1, LEVEL + 2, z, "stone_bricks")
        b.set(x1, LEVEL + 3, z, "lantern")
    foot = (x1 + 11, z1 + 1)
    bridge(b, g, 83, 98, 105)
    gate = mill(b, g)
    pier = jetty(b, g)
    field = farm(b, g)
    court(b, door)
    ground = land.read(b)
    kept = paths(b, ground, foot, gate, pier) | field
    kept |= {(x, z) for x in range(TERRACE[0] - 3, TERRACE[2] + 3) for z in range(TERRACE[1] - 3, TERRACE[3] + 3)}
    planting(b, ground, kept)
    for (x, y, z), s in list(b.blocks.items()):      # earth under what stands on a path, as in the game
        if s == "minecraft:dirt_path" and b.get(x, y + 1, z) != "minecraft:air":
            b.set(x, y, z, "dirt")
    light.brighten(b)
    physics.mend(b)
    return b


def court(b, door):
    """Gravel, a fountain, flower beds and benches that look at the water."""
    y, (dx, dz) = LEVEL, door
    fx, fz = 47, 112
    gravel = Material([("gravel", 5), ("andesite", 1)], seed=2)
    for x in range(33, TERRACE[2]):
        for z in range(dz, TERRACE[3]):
            d = math.hypot(x - fx, z - fz)
            if d < 5.6 or abs(x - dx) <= 1 and z <= fz or abs(z - 108.5) < 2 and x > fx:
                b.set(x, y, z, gravel)
    shapes.cylinder(b, fx, fz, y - 1, y + 1, 2.5, "stone_bricks")
    shapes.cylinder(b, fx, fz, y + 1, y + 1, 1.5, "water")
    b.fill(fx, y + 1, fz, fx, y + 2, fz, "chiseled_stone_bricks")
    b.set(fx, y + 3, fz, "stone_brick_wall")
    b.set(fx, y + 4, fz, "lantern")
    props.flower_bed(b, 35, dz + 3, 38, dz + 5, y, back="west", seed=1)
    props.flower_bed(b, 52, 114, 57, 116, y, back="south", seed=2)
    props.flower_bed(b, 34, 117, 40, 119, y, back="south", seed=3)
    props.flower_bed(b, 45, dz - 1, 49, dz, y, back="north", seed=4)
    props.bench(b, 58, y + 1, 112, "west", "dark_oak", 2)
    props.bench(b, 46, y + 1, 119, "north", "dark_oak", 3)
    props.lamp_post(b, 53, y + 1, 106, "hanging", WOOD, facing="south")
    props.lamp_post(b, 40, y + 1, 114, "hanging", WOOD, facing="east")


def paths(b, g, foot, gate, pier):
    laid = {}
    def way(pts, width=3, seed=0):
        before = {c: b.get(c[0], g[c], c[1]) for c in g}
        nature.trail(b, pts, g, width, seed=seed)
        laid.update({c: 1 for c in g if b.get(c[0], g[c], c[1]) != before[c]})
    fx, fz = foot
    way([foot, (76, 108), (82, 107)], 3, 1)
    way([(99, 107), (108, 103), (124, 104), (149, 97)], 3, 2)
    way([foot, (69, 98), (64, 94), (gate[0], gate[1] + 1)], 3, 3)
    way([(gate[0] - 1, gate[1] + 2), (57, 91), (54, 89)], 3, 4)
    way([foot, (72, 115), (pier[0], pier[1])], 3, 5)
    way([(72, 115), (68, 126), (60, 136), (62, 149)], 3, 6)
    out = {(x + i, z + j) for x, z in laid for i in range(-2, 3) for j in range(-2, 3)}
    way([(112, 102), (112, 100)], 2, 7)
    x, z = gate
    props.woodpile(b, x + 3, g[(x + 3, z)] + 1, z, "south", "spruce", 3, 2, seed=2)
    props.cart(b, x - 5, g[(x - 5, z + 2)] + 1, z + 2, "south", "spruce", "hay", seed=1)
    props.campfire_ring(b, 74, g[(74, 131)] + 1, 131, seed=3)
    out |= {(x + i, z + j) for x, z in ((74, 131), (gate[0] - 5, gate[1] + 2), (gate[0] + 3, gate[1])) for i in range(-4, 5) for j in range(-4, 5)}
    for x, z, side in ((74, 105, "south"), (101, 104, "south"), (66, 97, "west"), (70, 118, "east")):
        if (x, z) in g:
            props.lamp_post(b, x, g[(x, z)] + 1, z, "hanging", "spruce", facing=side)
    return out


def planting(b, g, kept):
    snow = lambda c: b.get(c[0], g[c] + 1, c[1]).startswith("minecraft:snow") or "grass_block" not in b.get(c[0], g[c], c[1])
    view = {c for c in g if c[0] + c[1] > 200 and c[0] > 64 or 60 < c[0] < 92 and 62 < c[1] < 112}
    dry = {c: y for c, y in g.items() if c not in g.water}
    keep = kept | view | {c for c in dry if snow(c)}
    north = {c: y for c, y in dry.items() if c[1] < 92 + 10 * math.sin(c[0] / 17)}
    south = {c: y for c, y in dry.items() if c not in north}
    nature.woods(b, north, ("spruce", "spruce", "pine", "birch"), .7, ("small", "medium", "large", "large"), keep=keep, seed=SEED + 20)
    nature.woods(b, south, ("oak", "birch", "oak"), .5, ("small", "medium", "medium", "large"), keep=keep, seed=SEED + 21)
    for i, (x, z, kind, size) in enumerate(((66, 131, "birch", "medium"), (70, 134, "birch", "small"), (136, 116, "oak", "medium"), (139, 109, "birch", "medium"),
                                            (141, 128, "oak", "small"), (87, 142, "oak", "small"), (90, 145, "birch", "small"), (128, 141, "birch", "small"))):
        if (x, z) in dry and (x, z) not in kept:
            nature.tree(b, x, g[(x, z)] + 1, z, kind, size=size, seed=SEED + 40 + i)
    for x, z, r in ((84, 82, 2.4), (62, 92, 1.4), (112, 108, 2.0), (120, 132, 1.8)):
        nature.boulders(b, x, z, g, r, seed=x)
    nature.undergrowth(b, {c: y for c, y in dry.items() if "grass_block" in b.get(c[0], y, c[1])}, .16, seed=SEED + 23, keep=kept & set(g))


def make_waterfall_manor():
    return estate(*landscape())


if __name__ == "__main__":
    run(make_waterfall_manor, "waterfall_manor")
