"""Request (vague): "A fortress in the Nether, above a sea of lava."

Choices: the land first. A crag of black rock stands alone in a lake of lava, between cliffs where lava runs down, basalt
pillars, a crimson forest and a warped one; the mountain behind is grey, so that the red roofs stand out. The gate is the
mouth of a skull, and the lava fountain of the court glows through it. A keep with a throne hall, a library and a lantern
tower rises above the wards; the walls go from grey deepslate to blackstone at the foot, crossed by red lines. One bridge
still stands, the other is broken. The roofs are of cinnabar bricks: Minecraft 26.2 or later.
"""
import math

from _common import run

from mcbuild import Build, Material, elements, interiors, land, light, nature, paint, physics, props, roofs, shapes
from mcbuild.noise import fbm2, hash01, value_noise3

SIZE, SEED = 144, 11
CX, CZ = 72, 70                      # the middle of the crag
LAVA, TOP, SHORE = 8, 28, 25
AIR = "minecraft:air"


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def ledges(t, x, z, steps):
    """0..1 again, in `steps` steps with sheer fronts and an uneven rim."""
    u = max(0.0, min(1.0, t + .10 * (value_noise3(x, 9, z, 5, SEED) - .5))) * steps
    k = math.floor(u)
    return min(1.0, (k + ease((u - k - .55) / .45)) / steps)


def crag(x, z):
    """How far outside the flat top of the island: 0 on its rim, in blocks."""
    dx, dz = x - CX, z - CZ
    return max(abs(dx) - 25, abs(dz) - 21, (abs(dx) + abs(dz)) * .74 - 25.5) + 5 * (value_noise3(x, 1, z, 7, SEED) - .5)


def heights(x, z):
    out = crag(x, z)
    if out <= 0:
        return TOP
    bed = 3 + 3 * value_noise3(x, 2, z, 6, SEED)
    island = bed + (TOP - 1 - bed) * ledges(1 - out / 9, x, z, 4)
    r = math.hypot((x - CX) / 1.06, (z - CZ) / (1.0 if z < CZ else .94)) + 9 * (fbm2(x, z, 22, 3, SEED + 1) - .5)
    north = ease((52 - z) / 44) * (.55 + .8 * value_noise3(x, 3, z, 19, SEED))
    land_ = SHORE + 5 * (fbm2(x, z, 26, 3, SEED + 2) - .4) + 27 * north
    shore = bed + (land_ - bed) * ledges((r - 45) / 12, x, z, 3)
    if abs(x - CX) < 9 and z > CZ + 44:              # where the bridge lands
        k = ease((9 - abs(x - CX)) / 5) * ease((z - CZ - 44) / 4)
        shore += (TOP - shore) * k * (1 - .8 * ease((z - 128) / 14))
    return round(max(bed, island, shore))


STRATA = ("netherrack", "netherrack", "blackstone", "netherrack", "basalt[axis=y]", "netherrack", "smooth_basalt", "netherrack", "blackstone")


def rock(x, y, z):
    lift = 6 * value_noise3(x, 0, z, 18, SEED + 3) + 1.3 * value_noise3(x, y, z, 3, SEED + 4)
    dark = crag(x, z) < 10                           # the crag is blacker than the shores
    s = STRATA[int((y + lift) // 2) % len(STRATA)]
    if s == "netherrack" and y + 9 * value_noise3(x, 4, z, 12, SEED) > SHORE + 7:
        s = "basalt[axis=y]" if value_noise3(x, y, z, 6, SEED + 6) > .5 else "smooth_basalt"
    return "minecraft:" + ("blackstone" if dark and s == "netherrack" and value_noise3(x, y, z, 5, SEED + 5) > .32 else s)


def skin(x, y, z):
    if y < LAVA:
        return "minecraft:magma_block" if value_noise3(x, 0, z, 4, SEED) > .6 else "minecraft:blackstone"
    if crag(x, z) < 12:
        return rock(x, y, z)
    edge = 7 * (value_noise3(x, 6, z, 9, SEED) - .5)
    if z < 50 + edge:                                # the mountain: grey and black, so that the red roofs stand out
        v = (y - SHORE) / 26 + .7 * (value_noise3(x, 7, z, 9, SEED) - .5) + .25 * (hash01(x, y, z, SEED) - .5)
        return "minecraft:" + ("netherrack" if v < .04 else "blackstone" if v < .3 else "basalt[axis=y]" if v < .62 else "smooth_basalt")
    return "minecraft:" + ("crimson_nylium" if x < CX + edge else "warped_nylium")


def landscape():
    b = Build("nether fortress")
    nature.terrain(b, 0, 0, SIZE - 1, SIZE - 1, 2, 0, seed=SEED, heightmap=heights, surface=skin, under="netherrack", fill="netherrack")
    nature.rock_slopes(b, {(x, z): b_top(b, x, z) for x in range(SIZE) for z in range(SIZE)}, rock, steep=3, seed=SEED)
    for x in range(SIZE):
        for z in range(SIZE):
            y = LAVA
            while b.get(x, y, z) == AIR:
                b.set(x, y, z, "lava")
                y -= 1
    g = land.read(b)
    for i, (x, z, foot) in enumerate(((44, 8, 36), (110, 7, 38), (18, 40, 50))):
        nature.cascade(b, g, [(x, z), (x + 3, z + 9), (x + (2 if x < 90 else -5), foot)] if i < 2 else [(6, 47), (16, 52), (30, 56)], width=3 + (i == 0), gully=3, seed=SEED + i)
    return b, g


def b_top(b, x, z):
    y = 70
    while b.get(x, y, z) == AIR:
        y -= 1
    return y


# --- the fortress, around (0, 0) with its court at y = 0 -------------------------------------------------
WALL = "white_wool"                                  # painted at the end
DARK = ["deepslate_bricks", "smooth_basalt", "polished_blackstone", "polished_blackstone_bricks", "blackstone"]
BRICK, RED, ROOF, PILLAR = "polished_blackstone_brick", "red_nether_brick", "cinnabar_brick", "polished_basalt[axis=y]"
FLAGS = Material([("polished_blackstone_bricks", 4), ("polished_blackstone", 3), ("blackstone", 2), ("gilded_blackstone", .25)], scale=2, seed=SEED)
PIERS = Material([("polished_blackstone_bricks", 4), ("blackstone", 3), ("cracked_polished_blackstone_bricks", 2)], scale=3, seed=SEED)
SPIRE = Material([("cinnabar_bricks", 5), ("polished_cinnabar", 2)], scale=2, seed=SEED)
SIDES = {"north": (0, -1), "south": (0, 1), "east": (1, 0), "west": (-1, 0)}
BACK = {"north": "south", "south": "north", "east": "west", "west": "east"}
WALK = 10                                            # the wall walk
GATES, FRONT, NORTH = ((-9, 19), (9, 19)), ((-22, 8), (22, 8)), ((-22, -8), (-11, -19), (11, -19), (22, -8))
KEEP = (-8, -13, 8, 1)


def disc(cx, cz, r):
    return [(x, z) for x in range(math.floor(cx - r), math.ceil(cx + r) + 1) for z in range(math.floor(cz - r), math.ceil(cz + r) + 1)
            if (x - cx) ** 2 + (z - cz) ** 2 <= (r + .5) ** 2]


def towards(dx, dz):
    return ("west" if dx > 0 else "east") if abs(dx) >= abs(dz) else ("north" if dz > 0 else "south")


def curtain(b, p0, p1):
    """A wall 3 thick between two towers, on any slant: red courses, buttresses, a walk behind a corbelled parapet."""
    length = math.dist(p0, p1)
    ux, uz = (p1[0] - p0[0]) / length, (p1[1] - p0[1]) / length
    nx, nz = -uz, ux
    if p0[0] * nx + p0[1] * nz < 0:
        nx, nz = -nx, -nz
    inward = towards(nx, nz)
    for x in range(min(p0[0], p1[0]) - 4, max(p0[0], p1[0]) + 5):
        for z in range(min(p0[1], p1[1]) - 4, max(p0[1], p1[1]) + 5):
            along, off = (x - p0[0]) * ux + (z - p0[1]) * uz, (x - p0[0]) * nx + (z - p0[1]) * nz
            if not -.5 <= along <= length + .5:
                continue
            k = x if abs(ux) >= abs(uz) else z
            if -1.5 < off <= 1.5:
                b.fill(x, 0, z, x, WALK - 1, z, WALL)
                b.set(x, WALK, z, FLAGS)
                if off > .5:
                    b.set(x, 7, z, "red_nether_bricks")
            elif 1.5 < off <= 2.5:
                b.fill(x, 0, z, x, 1, z, WALL)
                b.set(x, 2, z, f"{BRICK}_stairs[facing={inward},half=bottom]")
                if k % 6 == 0:
                    b.fill(x, 2, z, x, WALK - 3, z, PILLAR)
                    b.set(x, WALK - 2, z, f"{BRICK}_stairs[facing={inward},half=bottom]")
                if k % 2 == 0:
                    b.set(x, WALK, z, f"{BRICK}_stairs[facing={inward},half=top]")
                b.set(x, WALK + 1, z, "polished_blackstone_bricks")
                if k % 3:
                    b.set(x, WALK + 2, z, "polished_blackstone_bricks")


def tower(b, at, r, top, spire=None, solid=None, bands=()):
    """A round tower with a slender red spire, or with an open deck and its fire. solid: full of rubble up to that layer."""
    cx, cz = at
    for x, z in disc(cx, cz, r + 1):
        b.fill(x, 0, z, x, 1, z, WALL)
        if (x - cx) ** 2 + (z - cz) ** 2 > (r + .5) ** 2 and b.get(x, 2, z) == AIR:        # never into a wall that stands
            b.set(x, 2, z, f"{BRICK}_stairs[facing={towards(x - cx, z - cz)},half=bottom]")
    shapes.cylinder(b, cx, cz, 1, top, r, WALL, hollow=True)
    shapes.cylinder(b, cx, cz, 1, top + 3, r - 1, "air")
    shapes.cylinder(b, cx, cz, 0, 0, r - 1, FLAGS)
    if solid:
        shapes.cylinder(b, cx, cz, 1, solid, r - 1, "blackstone")
    for y in bands:
        shapes.cylinder(b, cx, cz, y, y, r, "red_nether_bricks", hollow=True)
    elements.machicolation_ring(b, cx, cz, r, top + 1, "polished_blackstone_bricks", corbel=BRICK, battlement=spire is None)
    if spire:
        roofs.spire(b, cx, cz, top + 4, r + .4, SPIRE, height=spire, overhang=.6, flare=.16, tip="lightning_rod")
        return
    shapes.cylinder(b, cx, cz, top + 1, top + 1, r, FLAGS)
    brazier(b, cx, top + 2, cz)


def hatch(b, at, top):
    """A ladder from the room of an open tower to its deck, on the side of the court."""
    side = -1 if at[1] > 0 or at[1] == -8 else 1
    x, z, f = at[0], at[1] + 2 * side, "south" if side < 0 else "north"
    for y in range(WALK + 1, top + 1):
        b.set(x, y, z, f"ladder[facing={f}]")
    b.set(x, top + 1, z, f"crimson_trapdoor[facing={BACK[f]},half=top,open=false]")


def doorway(b, at, r, to, y):
    """A passage through the wall of a round tower, from its room at floor y towards `to`."""
    length = math.dist(at, to)
    ux, uz = (to[0] - at[0]) / length, (to[1] - at[1]) / length
    for x, z in disc(*at, r + 2):
        along, off = (x - at[0]) * ux + (z - at[1]) * uz, abs((z - at[1]) * ux - (x - at[0]) * uz)
        if along > r - 1.5 and off <= .75:
            for k in (1, 2, 3):
                if not (k == 3 and along > r + .9):
                    b.set(x, y + k, z, "air")
            if (b.get(x, y, z) == AIR or "wool" in b.get(x, y, z)) and not any("_stairs" in b.get(x, y - k, z) for k in (1, 2, 3)):
                b.set(x, y, z, FLAGS)


def storey(b, cx, cz, r, y, spec="crimson_planks"):
    """The floor of a round room, open above the last steps of a spiral stair."""
    for x, z in disc(cx, cz, r):
        if "_stairs" not in b.get(x, y, z):
            b.set(x, y, z, AIR if any("_stairs" in b.get(x, y - k, z) for k in (1, 2, 3)) else spec)


def lancet(b, x, y, z, facing, height=4, glass="orange_stained_glass_pane"):
    """A tall pointed window: a red frame, coloured glass one block in. None where a tower or a roof stands before it."""
    dx, dz = SIDES[facing]
    if any(b.get(x + dx, y + k, z + dz) != AIR for k in range(height + 1)):
        return
    elements.window(b, x, y, z, facing, height=height, glass=glass, sill=RED)
    b.set(x, y + height - 1, z, f"{RED}_stairs[facing={facing},half=top]")
    b.set(x + dx, y + height, z + dz, f"{RED}_stairs[facing={BACK[facing]},half=top]")


def banner(b, x, y, z, facing):
    b.set(x, y, z, f"red_wall_banner[facing={facing}]")


def brazier(b, x, y, z, soul=False):
    """A bowl of fire on a short pillar."""
    b.set(x, y, z, "polished_blackstone_wall")
    b.set(x, y + 1, z, "chiseled_polished_blackstone")
    b.set(x, y + 2, z, f"{'soul_' if soul else ''}campfire[lit=true,facing=south,signal_fire=false]")
    for f, (dx, dz) in SIDES.items():
        b.set(x + dx, y + 1, z + dz, f"{BRICK}_stairs[facing={BACK[f]},half=top]")


def outer_walls(b):
    west, east = GATES[0], GATES[1]
    ring = [west, FRONT[0], NORTH[0], NORTH[1], NORTH[2], NORTH[3], FRONT[1], east]
    for p, q in zip(ring, ring[1:]):
        curtain(b, p, q)
    for i, at in enumerate(ring[1:-1]):
        top, spire = ((17, 19), (15, None), (19, 20), (15, None), (18, 19), (16, 18))[i]
        tower(b, at, 3, top, spire, solid=WALK - 1, bands=(7, 14))
        shapes.cylinder(b, *at, WALK, WALK, 2, FLAGS)
        if not spire:
            hatch(b, at, top)
        for to in (ring[i], ring[i + 2]):
            doorway(b, at, 3, to, WALK)
        f = BACK[towards(*at)]
        dx, dz = SIDES[f]
        elements.window(b, at[0] + 3 * dx, WALK + 2, at[1] + 3 * dz, f, height=3, glass="air")
    for x0, x1, z in ((-24, -19, 4),):               # the postern, to the western bridge
        b.fill(x0, 1, z - 1, x1, 3, z + 1, AIR)
        b.fill(x0, 0, z - 1, x1, 0, z + 1, FLAGS)
        for x in (x0, x1):
            for zz, f in ((z - 1, "south"), (z + 1, "north")):
                if b.get(x, 4, zz) != AIR:
                    b.set(x, 3, zz, f"{BRICK}_stairs[facing={BACK[f]},half=top]")
        b.fill(-22, 3, z - 1, -22, 3, z + 1, "iron_bars")


SKULL = {19: (3, ()), 18: (4, ()), 17: (5, ()), 16: (5, ()), 15: (5, ()), 14: (5, (2, 3, 4)), 13: (5, (2, 3, 4)), 12: (5, (2, 3)), 11: (4, (0,)), 10: (4, (0, 1)),
         9: (4, ()), 8: (3, ())}


def gatehouse(b):
    """Two towers and, between them, the face of a skull: the gate is its mouth."""
    b.fill(-7, 0, 16, 7, 18, 21, WALL)
    for x in range(-7, 8):
        for z in (15, 22):
            b.set(x, 18, z, f"{BRICK}_stairs[facing={'south' if z == 15 else 'north'},half=top]")
            b.set(x, 19, z, "polished_blackstone_bricks")
            if x % 3:
                b.set(x, 20, z, "polished_blackstone_bricks")
        b.fill(x, 19, 16, x, 19, 21, AIR)
    b.fill(-6, WALK + 1, 17, 6, WALK + 6, 20, AIR)            # the winch room
    b.fill(-6, WALK, 17, 6, WALK, 20, "crimson_planks")
    b.fill(-2, 1, 14, 2, 6, 24, AIR)                         # the passage
    b.fill(-2, 0, 14, 2, 0, 24, FLAGS)
    for z in range(16, 22):
        for x, f in ((-2, "west"), (2, "east")):
            b.set(x, 6, z, f"{BRICK}_stairs[facing={f},half=top]")
    b.fill(-2, 5, 19, 2, 6, 19, "iron_bars")
    b.set(0, 6, 17, "soul_lantern[hanging=true]")
    for y, (half, holes) in SKULL.items():
        for x in range(-half, half + 1):
            deep = 22 + (y > 14 and abs(x) < half - 1) + (y in (15, 16) and abs(x) < 3)
            if abs(x) in holes:
                b.set(x, y, 22, AIR)
                b.set(x, y, 21, "blackstone" if y < 12 else "shroomlight")
                continue
            b.fill(x, y, 22, x, y, deep, "bone_block[axis=y]")
    for x in range(-5, 6):                           # the brow, over the eyes
        b.set(x, 15, 23, "bone_block[axis=x]" if abs(x) < 5 else "smooth_quartz_stairs[facing=north,half=top]")
    for x in (-4, 4):                                # cheekbones
        b.set(x, 11, 23, "smooth_quartz_stairs[facing=north,half=top]")
    for x in range(-3, 4):                           # the teeth
        b.set(x, 7, 22, "bone_block[axis=y]" if x % 2 else "quartz_slab[type=top]")
        if abs(x) == 3:
            b.fill(x, 5, 22, x, 6, 22, "bone_block[axis=y]")
            b.set(x, 4, 22, "quartz_stairs[facing=north,half=top]")
    for x in (-3, 3):
        b.fill(x, 1, 22, x, 3, 22, PILLAR)
    for at in GATES:
        tower(b, at, 3, 21, bands=(7, 14, 19))
        elements.spiral_stairs(b, *at, 1, WALK, 2, BRICK, core="polished_blackstone_bricks", arrive="west" if at[0] > 0 else "east")
        storey(b, *at, 2, WALK)
        storey(b, *at, 2, 17)
        doorway(b, at, 3, (0, 19), WALK)
        doorway(b, at, 3, FRONT[at[0] > 0], WALK)
        b.set(at[0], 1, at[1] - 4, AIR)
        b.set(at[0], 2, at[1] - 4, AIR)
        b.set(at[0], 0, at[1] - 4, FLAGS)
        elements.door(b, at[0], 1, at[1] - 3, "north", wood="crimson")
        hatch(b, at, 21)
        b.set(at[0], 17, at[1] - 2, "ladder[facing=south]")
        for y in (4, 12, 18):
            elements.window(b, at[0], y, at[1] + 3, "south", height=3 if y > 4 else 2, glass="red_stained_glass_pane" if y > 4 else "iron_bars")
            banner(b, at[0], 9, at[1] + 4, "south")
    b.fill(0, WALK + 1, 16, 0, WALK + 3, 16, "red_stained_glass_pane")


def keep(b):
    """The heart: four corner towers, a throne hall two storeys high, a library, and the great spire over its roof."""
    x0, z0, x1, z1 = KEEP
    b.fill(x0, 0, z0, x1, 21, z1, WALL)
    b.fill(x0 + 1, 1, z0 + 1, x1 - 1, 12, z1 - 1, AIR)
    b.fill(x0 + 1, 14, z0 + 1, x1 - 1, 20, z1 - 1, AIR)
    b.fill(x0 + 1, 0, z0 + 1, x1 - 1, 0, z1 - 1, FLAGS)
    b.fill(x0 + 1, 13, z0 + 1, x1 - 1, 13, z1 - 1, "crimson_planks")
    elements.trim(b, x0, z0, x1, z1, 13, RED)
    for x in range(x0, x1 + 1, 4):                   # pilasters
        for z in (z0 - 1, z1 + 1):
            if (x, z) != (0, z1 + 1):                # the great door is there
                b.fill(x, 0, z, x, 20, z, PILLAR)
    for z in (-10, -6, -2):
        for x in (x0 - 1, x1 + 1):
            b.fill(x, 0, z, x, 20, z, PILLAR)
    elements.machicolation(b, x0, z0, x1, z1, 21, "polished_blackstone_bricks", corbel=BRICK)
    b.fill(x0, 21, z0, x1, 21, z1, FLAGS)
    for (x, z), top, spire in (((x0, z1), 24, 21), ((x1, z1), 24, 21), ((x0, z0), 28, 23)):
        tower(b, (x, z), 3, top, spire, solid=top, bands=(7, 13, 20))
    stair = (x1, z0)
    tower(b, stair, 3, 32, 25, bands=(7, 13, 20, 27))
    elements.spiral_stairs(b, *stair, 1, 21, 2, BRICK, core="polished_blackstone_bricks", arrive="west", landings=[13])
    for x, z in disc(*stair, 2):                     # head room over the last steps before the library
        if any("_stairs" in b.get(x, 13 - k, z) for k in (1, 2)) and "_stairs" not in b.get(x, 13, z):
            b.set(x, 13, z, AIR)
    storey(b, *stair, 2, 21, FLAGS)
    storey(b, *stair, 2, 27)
    for y in range(22, 27):                          # a ladder to the room under its spire
        b.set(stair[0] + 1, y, stair[1] - 2, "ladder[facing=south]")
    b.set(stair[0] + 1, 27, stair[1] - 2, "crimson_trapdoor[facing=north,half=top,open=false]")
    for y in (0, 13, 21):                            # from its stairs into the halls, and out on the roof
        for x in range(4, 7):
            for z in (z0 + 1, z0 + 2) if y < 21 else (z0, z0 + 1):
                if (x - stair[0]) ** 2 + (z - stair[1]) ** 2 > 5:
                    b.fill(x, y + 1, z, x, y + 3, z, AIR)
        doorway(b, stair, 3, (0, z0 + (3 if y < 21 else 1)), y)
    for y in (4, 10, 17, 24):
        elements.window(b, x1 + 3, y, z0, "east", height=2, glass="orange_stained_glass_pane")
        elements.window(b, x1, y + 1, z0 - 3, "north", height=2, glass="orange_stained_glass_pane")
    facade(b, z1)
    for z in (-8, -4):                               # over the wings, and upstairs
        for x, f in ((x0, "west"), (x1, "east")):
            lancet(b, x, 15, z, f, 4)
    for x in (-2, 2):
        lancet(b, x, 15, z0, "north", 4)
        lancet(b, x, 5, z0, "north", 6)
    great_spire(b)


def facade(b, z):
    """The great door under a rose of fire."""
    for x in range(-3, 4):
        for y in range(1, 13):
            d = math.hypot(x, y - 8.5)
            if d < 3 and y > 4:                          # the rose
                b.set(x, y, z, "shroomlight" if d < .8 else "orange_stained_glass" if d < 2.2 else "red_stained_glass")
                if x in (-1, 1) and d > 1.2 and d < 2.9 and y not in (8, 9):
                    b.set(x, y, z, "polished_blackstone_bricks")
            if 3 <= d < 4.4 and y > 4:
                b.set(x, y, z + 1, "red_nether_bricks")
    b.fill(-2, 0, z + 1, 2, 0, z + 2, FLAGS)
    b.fill(-1, 1, z, 1, 4, z, AIR)
    for x, f in ((-1, "west"), (1, "east")):
        b.fill(2 * x, 1, z + 1, 2 * x, 4, z + 1, "chiseled_polished_blackstone")
        b.set(2 * x, 5, z + 1, f"{RED}_stairs[facing={f},half=bottom]")
        b.fill(x, 1, z, x, 4, z, "polished_blackstone_bricks")               # solid beside the door, no gap
    b.set(0, 4, z, "polished_blackstone_bricks")
    b.set(0, 3, z, "polished_blackstone_bricks")
    elements.door(b, 0, 1, z, "south", wood="crimson")
    b.fill(-1, 5, z + 1, 1, 5, z + 1, "red_nether_bricks")
    b.set(0, 5, z + 1, "gold_block")
    for x in (-2, 0, 2):
        lancet(b, x, 15, z, "south", 5)


def great_spire(b):
    """A square lantern tower on the roof of the keep, with buttresses and the tallest roof."""
    x0, z0, x1, z1 = -4, -10, 4, -2
    b.fill(x0, 21, z0, x1, 37, z1, WALL)
    for y, h in ((22, 6), (29, 8)):
        b.fill(x0 + 1, y, z0 + 1, x1 - 1, y + h - 1, z1 - 1, AIR)
    b.fill(x0 + 1, 28, z0 + 1, x1 - 1, 28, z1 - 1, "crimson_planks")
    b.fill(x0 + 1, 21, z0 + 1, x1 - 1, 21, z1 - 1, FLAGS)
    for y in (28, 36):
        elements.trim(b, x0, z0, x1, z1, y, RED)
    for x in (x0, x1):
        for z in (z0, z1):
            b.fill(x, 22, z, x, 37, z, PILLAR)
            ox, oz = (1 if x > 0 else -1), (1 if z == z1 else -1)
            b.fill(x + ox, 25, z + oz, x + ox, 26, z + oz, PILLAR)          # flying buttresses on the diagonal:
            b.set(x + ox, 26, z, PILLAR)                                     # one walks round the roof below them
            b.set(x, 26, z + oz, PILLAR)
            b.set(x + ox, 27, z + oz, "gold_block")
            b.set(x + ox, 28, z + oz, "blackstone_wall")
            b.set(x + ox, 29, z + oz, "soul_lantern")
    for k in (-2, 0, 2):
        lancet(b, k, 30, z1, "south", 6, "orange_stained_glass_pane")
        lancet(b, k, 30, z0, "north", 6, "orange_stained_glass_pane")
        lancet(b, x0, 30, k - 6, "west", 6, "orange_stained_glass_pane")
        lancet(b, x1, 30, k - 6, "east", 6, "orange_stained_glass_pane")
    for z in (-8, -4):
        lancet(b, x0, 23, z, "west", 4)
        lancet(b, x1, 23, z, "east", 4)
    elements.machicolation(b, x0, z0, x1, z1, 38, "polished_blackstone_bricks", corbel=BRICK)
    for x in (x0 - 1, x1 + 1):                       # a pinnacle on each corner
        for z in (z0 - 1, z1 + 1):
            b.fill(x, 39, z, x, 41, z, PILLAR)
            b.set(x, 42, z, "cinnabar_brick_wall")
            b.set(x, 43, z, "lightning_rod[facing=up]")
    roofs.spire(b, 0, -6, 39, 5, SPIRE, height=37, overhang=.4, flare=.14, tip="lightning_rod")
    b.fill(0, 22, z1, 0, 23, z1, AIR)
    elements.door(b, 0, 22, z1, "south", wood="crimson")
    for y in range(22, 29):                          # a ladder to the watch room
        b.set(0, y, z0 + 1, "ladder[facing=south]")
    b.set(0, 28, z0 + 1, "crimson_trapdoor[facing=north,half=top,open=false]")


def wing(b, side):
    """A long hall against the keep, under a steep red roof."""
    x0, x1, z0, z1 = (-18, -9, -10, -1) if side == "west" else (9, 18, -10, -1)
    end = x0 if side == "west" else x1
    b.fill(x0, 0, z0, x1, 7, z1, WALL)
    b.fill(x0 + 1, 0, z0 + 1, x1 - 1, 0, z1 - 1, FLAGS)
    b.fill(x0 + (side == "west"), 1, z0 + 1, x1 - (side == "east"), 7, z1 - 1, AIR)
    for x in range(x0, x1 + 1, 3):
        for z, f in ((z0 - 1, "south"), (z1 + 1, "north")):
            b.fill(x, 0, z, x, 5, z, PILLAR)
            b.set(x, 6, z, f"{BRICK}_stairs[facing={f},half=bottom]")
    roofs.pitched(b, x0, z0, x1, z1, 8, ROOF, ridge="x", pitch="steep", trim=RED, gable_fill=WALL)
    mid = [x for x in range(x0 + 1, x1) if (x - x0) % 3]
    for x in mid[::2]:
        if abs(x) > 12:                              # the towers of the keep hide the others
            lancet(b, x, 2, z0, "north", 4)
        if x != mid[2] and abs(x) > 12:
            lancet(b, x, 2, z1, "south", 4)
    d = mid[2]
    b.fill(d, 1, z1, d, 2, z1, AIR)
    elements.door(b, d, 1, z1, "south", wood="crimson")
    b.set(d, 3, z1 + 1, f"{RED}_slab[type=top]")
    for z in (-5, -3):
        lancet(b, end, 9, z, side, 4, "orange_stained_glass_pane")
        lancet(b, end, 2, z, side, 4)
    for x in range(x0 + 2, x1, 3):                   # tie beams
        b.fill(x, 8, z0 + 1, x, 8, z1 - 1, "stripped_crimson_stem[axis=z]")


def court(b):
    """A fountain of lava, a bed of nether wart, and an old portal."""
    for x in range(-19, 20):
        for z in range(2, 17):
            if b.get(x, 0, z) == AIR:
                b.set(x, 0, z, FLAGS)
    for x, z in disc(0, 8, 3):
        edge = (x * x + (z - 8) ** 2) > 6.3
        b.set(x, 1, z, "polished_blackstone_bricks" if edge else "lava")
        if edge and (x + z) % 2:
            b.set(x, 2, z, "polished_blackstone_brick_slab[type=bottom]")
    b.fill(0, 1, 8, 0, 4, 8, "chiseled_polished_blackstone")
    b.set(0, 5, 8, "lava")
    for dx, dz in SIDES.values():
        b.set(dx, 5, 8 + dz, "lava[level=1]")
        b.fill(dx, 2, 8 + dz, dx, 4, 8 + dz, "lava[level=8]")
    for x in range(-17, -11):                        # the garden
        for z in range(8, 13):
            if x in (-17, -12) or z in (8, 12):
                b.set(x, 1, z, "nether_brick_slab[type=bottom]" if (x, z) not in ((-17, 8), (-12, 8), (-17, 12), (-12, 12)) else "nether_brick_wall")
            else:
                b.set(x, 0, z, "soul_sand")
                b.set(x, 1, z, f"nether_wart[age={min(3, int(4.4 * hash01(x, 1, z, SEED)))}]")
    for x, z in disc(15, 8, 3):                      # the portal on its dais
        if z >= 5:
            b.set(x, 1, z, "polished_blackstone_bricks" if (x - 15) ** 2 + (z - 8) ** 2 < 7 else "polished_blackstone_brick_slab[type=bottom]")
    for z in range(6, 11):
        for y in range(1, 7):
            if z in (6, 10) or y in (1, 6):
                b.set(16, y, z, "crying_obsidian" if z in (6, 10) and y in (1, 6) else "obsidian")     # only corners may weep
            else:
                b.set(16, y, z, "nether_portal[axis=z]")
    for z in (5, 11):
        b.set(16, 1, z, "gold_block" if z == 5 else "polished_blackstone_bricks")
        b.set(16, 2, z, "blackstone_wall")
    b.set(16, 7, 6, "blackstone_slab[type=bottom]")
    b.set(16, 7, 10, "gold_block")
    for x, z in ((-5, 4), (5, 4), (-5, 13), (5, 13)):
        brazier(b, x, 1, z, soul=True)
    props.crates(b, 10, 1, 3, 4, seed=3)


def rooms(b):
    x0, z0, x1, z1 = KEEP
    b.fill(-1, 1, -9, 1, 1, 0, "red_carpet")          # the throne hall
    b.fill(-3, 1, -12, 3, 1, -10, "polished_blackstone_bricks")
    for x in range(-3, 4):
        b.set(x, 1, -9, f"{BRICK}_stairs[facing=north,half=bottom]")
    b.fill(-1, 2, -11, 1, 2, -10, "red_carpet")
    b.set(0, 2, -12, "polished_blackstone_stairs[facing=north,half=bottom]")
    for x in (-1, 1):
        b.set(x, 2, -12, "gold_block")
        b.set(x, 3, -12, "polished_blackstone_wall")
        b.set(x, 4, -12, "soul_lantern")
    b.fill(-1, 5, -12, 1, 5, -12, AIR)
    banner(b, 0, 5, -12, "south")
    for x in (-4, 4):
        for z in (-8, -4):
            b.fill(x, 1, z, x, 11, z, PILLAR)
            b.set(x, 1, z, "chiseled_polished_blackstone")
            b.set(x, 12, z, "chiseled_polished_blackstone")
            banner(b, x + (1 if x < 0 else -1), 6, z, "east" if x < 0 else "west")
    for z in (-10, -6, -2):                          # beams, and lamps on long chains
        b.fill(-7, 12, z, 7, 12, z, "stripped_crimson_stem[axis=x]")
        b.fill(0, 8, z, 0, 11, z, "iron_chain[axis=y]")
        b.set(0, 7, z, "lantern[hanging=true]")
    for x in (-6, 6):
        brazier(b, x, 1, -6)
    way = {(x, z) for x in range(2, 8) for z in range(-12, -9)}
    interiors.furnish(b, -7, -9, 7, -3, 14, "library", "crimson", "red", None, keep=way | {(0, z) for z in range(-9, -2)}, seed=3)
    b.fill(-3, 14, -11, 1, 14, -10, "red_carpet")
    for x in (-4, 4):
        b.set(x, 20, -6, "lantern[hanging=true]")
    b.fill(-2, 14, -1, 2, 14, -1, "crimson_slab[type=top]")
    for x in (-1, 1):
        b.set(x, 14, -2, "crimson_stairs[facing=north,half=bottom]")
    b.set(0, 15, -1, "candle[candles=3,lit=true]")
    ladder = {(0, z) for z in range(-9, -2)}
    interiors.furnish(b, -3, -9, 3, -3, 22, "storage", "crimson", "red", None, keep=ladder, seed=5)
    b.set(3, 22, -8, "gold_block")
    b.set(3, 22, -7, "raw_gold_block")
    brazier(b, 0, 29, -6)
    interiors.furnish(b, -17, -9, -10, -2, 1, "tavern", "crimson", "red", BRICK, keep={(x, -2) for x in range(-17, -9)}, seed=2)
    interiors.furnish(b, 10, -9, 17, -2, 1, "workshop", "crimson", "red", BRICK, keep={(x, -2) for x in range(10, 18)}, seed=4)
    interiors.furnish(b, -6, 17, 6, 20, WALK + 1, "storage", "crimson", "red", None, keep={(x, z) for x in range(-6, 7) for z in (18, 19)}, seed=7)


def fortress():
    b = Build("fortress")
    outer_walls(b)
    wing(b, "west")
    wing(b, "east")
    keep(b)
    gatehouse(b)
    court(b)
    rooms(b)
    paint.weather(b, WALL, DARK, reach=5, scale=5, seed=SEED)
    return b


# --- around it ------------------------------------------------------------------------------------------
def span(b, g, cells, piers, y, half, facing, broken=()):
    """A bridge of red arches on tall piers. cells: its axis, one (x, z) per row; piers: which rows stand in the lava."""
    ax = facing in ("east", "west")
    for i, (x, z) in enumerate(cells):
        near = min(abs(i - p) for p in piers)
        gap = [p for p in piers if p <= i][-1:] + [p for p in piers if p > i][:1]
        wide = (gap[1] - gap[0]) / 2 if len(gap) == 2 else 6
        t = min(1.0, max(0.0, (wide - near) / wide))
        low = y - 1 - round(6 * (1 - math.sqrt(max(0.0, 1 - t * t)))) if near > 1 else None
        for k in range(-half - 1, half + 2):
            c = (x, z + k) if ax else (x + k, z)
            if c not in g:
                continue
            ruin = i in broken and min(i - broken[0], broken[-1] - i) >= int(3.4 * hash01(k, 3, 0, SEED))         # ragged ends
            foot = g[c] if low is None else max(low, g[c])
            for yy in range(foot + (low is None), y):
                if not ruin or low is None and yy < y - 4:
                    b.set(c[0], yy, c[1], "red_nether_bricks" if low is not None and yy == low else PIERS)
            if ruin:
                continue
            b.set(c[0], y, c[1], FLAGS)
            b.fill(c[0], y + 1, c[1], c[0], y + 3, c[1], AIR)
            if abs(k) == half + 1:
                b.set(c[0], y + 1, c[1], "polished_blackstone_bricks" if near == 0 else f"{BRICK}_wall")
                if near == 0:
                    b.set(c[0], y + 2, c[1], f"{BRICK}_wall")
                    b.set(c[0], y + 3, c[1], "soul_lantern")


def bridges(b, g):
    south = [(CX, z) for z in range(CZ + 25, CZ + 50)]
    span(b, g, south, (6, 17), TOP, 2, "south")
    for x in (CX - 5, CX + 5):                       # two pylons where it lands
        z = CZ + 50
        for i in range(-1, 2):
            for j in range(-1, 2):
                y0 = g[(x + i, z + j)]
                b.fill(x + i, y0, z + j, x + i, TOP + (6 if i or j else 7), z + j, "polished_blackstone_bricks" if i or j else "blackstone")
        for y in (TOP + 3, TOP + 6):
            for i in range(-1, 2):
                for j in range(-1, 2):
                    if i or j:
                        b.set(x + i, y, z + j, "red_nether_bricks")
        b.set(x, TOP + 7, z, "netherrack")
        b.set(x, TOP + 8, z, "campfire[lit=true,facing=south,signal_fire=false]")
        for f, (dx, dz) in SIDES.items():
            b.set(x + dx, TOP + 7, z + dz, f"{BRICK}_stairs[facing={BACK[f]},half=bottom]")
        banner(b, x, TOP + 5, z + 2, "south")
    west = [(x, CZ + 4) for x in range(CX - 25, 9, -1)]
    span(b, g, west, (5, 16, 27, 36), TOP, 1, "west", broken=range(9, 25))


def fossil(b, g, x, z, ribs=5):
    """The bones of something large, half sunk in the soul sand."""
    for i, j in disc(0, 0, 7):
        c = (x + i, z + j)
        if c in g and c not in g.water and hash01(*c, 5, SEED) < 1.35 - math.hypot(i, j) / 7:
            b.set(c[0], g[c], c[1], "soul_sand" if value_noise3(*c, 2, 3, SEED) > .4 else "soul_soil")
    base = min(g[(x + i, z + j)] for i in (-4, 0, 4) for j in range(-6, 7, 3))
    for k in range(ribs):
        zz = z - 6 + 3 * k
        r = 4.4 - .35 * abs(k - 1.5)
        for a in range(0, 181, 6):
            xx, yy = round(x + r * math.cos(math.radians(a))), round(base + 1.35 * r * math.sin(math.radians(a)))
            if not (k == 3 and 100 < a < 150):       # one is broken
                b.set(xx, yy, zz, f"bone_block[axis={'y' if min(a, 180 - a) < 50 else 'x'}]")
        for d in range(3 if k < ribs - 1 else 1):
            b.set(x, round(base + 1.35 * r), zz + d, "bone_block[axis=z]")


def wilds(b, g):
    for x, z, r, h, k in ((CX - 41, CZ - 27, 9, 17, 1), (CX + 41, CZ - 22, 9, 20, 2), (CX + 33, CZ + 34, 6, 9, 3), (CX - 32, CZ + 34, 5, 8, 4)):
        cells = {c for c in disc(x, z, r + 2) if math.hypot(c[0] - x, c[1] - z) < r + 3 * (value_noise3(c[0], 8, c[1], 4, SEED) - .5)}
        nature.basalt(b, cells, g, height=h, seed=SEED + k)
    for x, z, r in ((22, 120, 5), (118, 124, 6)):
        cells = {c for c in disc(x, z, r + 1) if math.hypot(c[0] - x, c[1] - z) < r + 3 * (value_noise3(c[0], 8, c[1], 4, SEED + 1) - .5)}
        land.dig(b, g, cells, depth=3, water=True, seed=SEED)
    way = [[(CX, CZ + 51), (CX + 1, CZ + 60), (CX - 3, CZ + 66), (CX - 2, SIZE - 1)], [(CX - 1, CZ + 62), (52, 134), (34, 132), (16, 138), (0, 134)],
           [(CX, CZ + 62), (92, 133), (108, 134), (126, 132), (SIZE - 1, 128)]]
    before = {c: b.get(c[0], y, c[1]) for c, y in g.items()}
    for i, w in enumerate(way):
        nature.trail(b, w, g, 4 - (i > 0), seed=SEED + i)
    kept = {(x + i, z + j) for (x, z), s in before.items() if b.get(x, g[(x, z)], z) != s for i in (-1, 0, 1) for j in (-1, 0, 1)}
    fossil(b, g, 38, 122)
    kept |= set(disc(38, 122, 8)) | {(x, z) for x in range(CX - 9, CX + 10) for z in range(CZ + 40, SIZE)}
    dry = {c: y for c, y in g.items() if c not in g.water}
    view = {c for c in dry if math.hypot(c[0] - CX, c[1] - CZ) < 62 and c[1] > CZ}         # low ones where they would hide the walls
    nature.woods(b, dry, ("crimson", "warped"), .62, ("medium", "medium", "large", "huge"), keep=kept | view, seed=SEED + 20)
    nature.woods(b, {c: dry[c] for c in view}, ("crimson", "warped"), .4, ("small", "small", "medium"), keep=kept, seed=SEED + 21)
    return kept


def make_nether_fortress():
    b, g = landscape()
    part = fortress()
    for x, z in {(p[0], p[2]) for p, s in part if p[1] == 0}:              # down to the rock
        for y in range(g[(x + CX, z + CZ)], TOP):
            b.set(x + CX, y, z + CZ, rock)
    b.paste(part, CX, TOP, CZ)
    bridges(b, g)
    g = land.read(b)
    kept = wilds(b, g)
    for x, z, r in ((CX + 9, CZ + 55, 1.8), (50, 124, 2.2), (100, 122, 2.4)):
        nature.boulders(b, x, z, g, r, seed=x)
    nature.undergrowth(b, g, .14, seed=SEED + 23, keep=kept)
    for p in [p for p in b.blocks if p[1] < 0]:
        del b.blocks[p]
    light.brighten(b)
    physics.mend(b)
    return b


if __name__ == "__main__":
    run(make_nether_fortress, "nether_fortress")
