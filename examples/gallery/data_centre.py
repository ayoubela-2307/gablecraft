"""A data centre one can visit: two halls of servers whose lights never stop, a core of light in a glass hall, a control room over the lobby, and on its desk one lever that starts an
unbearable noise, hidden in the ceilings. Cooling towers that smoke, generators, solar panels, a car park. Front to the south."""
import math
import random

from _common import run
from mcbuild import Build, Material, light, machines, nature, physics, props, shapes, signals
from mcbuild.physics import passable

WHITE, STONE, GREY, BLACK, DARK, LAMP = "white_concrete", "smooth_stone", "gray_concrete", "black_concrete", "polished_blackstone", "sea_lantern"
SLAB, AIR = "smooth_stone_slab[type=bottom]", "minecraft:air"
WARM, COLD = "waxed_copper_block", "waxed_oxidized_copper"   # the pipes: what leaves the machines, what comes back
OUT = {1: "east", -1: "west"}
ROWS = (20, 28, 36, 44)                                     # the middles of the rows of cabinets, on each side
WIRES = 11                                                  # the layer of the hidden lines, over the ceilings
CORE = (0, 13, -3)
LOOK = {1: ("lime_stained_glass", "light_blue_stained_glass", "waxed_oxidized_cut_copper", WARM, COLD),
        -1: ("cyan_stained_glass", "blue_stained_glass", DARK, "orange_concrete", "light_blue_concrete")}


def box(b, s, x0, x1, z0, z1, y0, y1, spec):
    """A box on the side s (1 east, -1 west), x counted from the axis."""
    b.fill(s * x0, y0, z0, s * x1, y1, z1, spec)


def vent(facing, half="bottom", up=True):
    return f"iron_trapdoor[facing={facing},half={half},open={'true' if up else 'false'}]"


# --- the shell ---------------------------------------------------------------------------------------
def shell(b):
    """Full floors and full ceilings: the circuits are cut in them, and no monster finds a room there."""
    b.fill(-14, -3, -17, 14, -1, 26, "stone")
    for s in (1, -1):
        box(b, s, 14, 50, -23, 17, -3, -1, "stone")
        box(b, s, 14, 50, -23, 17, 0, 0, STONE)
        box(b, s, 14, 50, -23, 17, 1, 13, GREY)
        box(b, s, 15, 49, -22, 16, 9, 13, "stone")
        box(b, s, 15, 49, -22, 16, 1, 7, "air")
    b.fill(-14, 0, -17, 14, 0, 26, DARK)
    b.fill(-14, 1, -17, 14, 20, 26, WHITE)
    b.fill(-14, 21, -17, 14, 21, 26, "stone")
    b.fill(-13, 1, -16, 13, 20, 25, "air")
    b.fill(-13, 8, 11, 13, 13, 25, GREY)                    # the lobby below, the control room above
    b.fill(-13, 9, 11, 13, 12, 25, "stone")


def halls_outside(b):
    """A dark plinth, pale fins, dark slits of glass, a line of light under a white edge."""
    for s in (1, -1):
        for z, d in ((17, 1), (-23, -1)):
            for x in range(15, 51):
                m = (x - 15) % 4
                b.set(s * x, 1, z + d, "polished_deepslate")
                if m == 0:
                    b.fill(s * x, 2, z + d, s * x, 11, z + d, WHITE)
                elif m == 2:
                    b.fill(s * x, 3, z, s * x, 7, z, "black_stained_glass" if d > 0 else BLACK)
                b.set(s * x, 10, z, LAMP if m else GREY)
                b.fill(s * x, 12, z + d, s * x, 13, z + d, WHITE)
        for z in range(-24, 19):
            b.set(s * 51, 1, z, "polished_deepslate")
            b.fill(s * 51, 12, z, s * 51, 13, z, WHITE)
            if (z + 24) % 4 == 1:
                b.fill(s * 51, 2, z, s * 51, 11, z, WHITE)
            else:
                b.set(s * 50, 10, z, LAMP)
        for z0 in (-15, -7, 1, 9):                          # air intakes
            for z in range(z0, z0 + 3):
                for y in range(3, 8):
                    b.set(s * 50, y, z, BLACK)
                    b.set(s * 51, y, z, vent(OUT[s], "bottom" if y % 2 else "top"))
        for x in range(14, 52):                             # the edge of the roof
            for z in (-24, 18):
                b.set(s * x, 14, z, SLAB)
        box(b, s, 51, 51, -23, 17, 14, 14, SLAB)


LETTERS = {"D": ("110", "101", "101", "101", "110"), "A": ("010", "101", "111", "101", "101"), "T": ("111", "010", "010", "010", "010"),
           "I": ("111", "010", "010", "010", "111")}


def centre_outside(b, name="AI DATA"):
    glass = "light_blue_stained_glass"
    for x in range(-13, 14):                                # two floors of glass
        b.fill(x, 1, 26, x, 7, 26, GREY if x % 6 == 0 and x else glass)
        b.fill(x, 14, 26, x, 19, 26, GREY if x % 6 == 0 else glass)
        b.set(x, 20, 26, STONE)
    b.fill(-14, 7, 27, 14, 7, 29, WHITE)                    # the canopy, and the name in front of it: further back, the canopy would hide its foot
    b.fill(-13, 8, 26, 13, 12, 28, BLACK)
    b.fill(-14, 13, 27, 14, 13, 28, WHITE)
    b.fill(-14, 20, 27, 14, 21, 28, WHITE)
    b.fill(-13, 20, 27, 13, 20, 27, LAMP)
    for x in (-14, 14):
        b.fill(x, 1, 27, x, 20, 27, WHITE)
        b.fill(x, 1, 28, x, 6, 29, GREY)
    b.fill(-13, 6, 29, 13, 6, 29, WHITE)
    b.fill(-12, 6, 28, 12, 6, 28, LAMP)
    x = -12
    for c in name:
        for r, row in enumerate(LETTERS.get(c, ())):
            for k, v in enumerate(row):
                if v == "1":
                    b.set(x + k, 12 - r, 28, LAMP)
        x += 4 if c in LETTERS else 2
    for s in (1, -1):                                       # the flanks, over the halls
        for z in range(-16, 26):
            low = 14 if z <= 17 else 1
            if (z + 16) % 6 in (2, 3, 4) and z < 8:
                b.fill(s * 14, 15, z, s * 14, 18, z, glass)
            if (z + 16) % 6 == 0 and z != 20:
                b.fill(s * 15, low + (z <= 17), z, s * 15, 19, z, STONE)
        box(b, s, 15, 15, -17, 27, 20, 21, WHITE)
        box(b, s, 14, 14, 19, 24, 2, 6, glass)
        box(b, s, 15, 15, 19, 25, 9, 15, BLACK)             # a chip, lit in the middle
        box(b, s, 15, 15, 21, 23, 11, 13, LAMP)
        for k in (0, 2, 4, 6):
            for y, z in ((9 + k, 18), (9 + k, 26), (8, 19 + k), (16, 19 + k)):
                b.set(s * 15, y, z, STONE)
        for y in (10, 14):
            for z in (20, 24):
                b.set(s * 15, y, z, LAMP)
    for x in range(-14, 15):
        b.fill(x, 20, -18, x, 21, -18, WHITE)
        if x % 5 == 0 and x:
            b.fill(x, 1, -18, x, 19, -18, STONE)
        if x % 5 in (2, 3):
            b.fill(x, 15, -17, x, 18, -17, glass)
    b.fill(-10, 21, -13, 10, 22, 7, WHITE)                  # the glass roof over the core
    b.fill(-8, 21, -11, 8, 22, 5, "air")
    for x in range(-8, 9):
        for z in range(-11, 6):
            b.set(x, 22, z, GREY if (x % 6 == 0 or (z + 3) % 6 == 0) and (x, z) != (0, -3) else "glass")


def stairs(b):
    """From the lobby to the gallery, thirteen steps along the west side."""
    b.fill(-13, 1, 12, -9, 20, 25, "air")
    b.fill(-13, 1, 12, -9, 13, 12, WHITE)
    for n in range(1, 14):
        z = 25 - n
        for x in (-13, -12, -11):
            if n > 1:
                b.fill(x, 1, z, x, n - 1, z, WHITE)
            b.set(x, n, z, f"{DARK}_stairs[facing=north,half=bottom]")
        if z > 12:
            b.fill(-10, 1, z, -10, n, z, WHITE if n % 3 else LAMP)
            b.set(-10, n + 1, z, "light_blue_stained_glass_pane")
    for z in range(13, 26):
        for y in range(1, 21):
            b.set(-8, y, z, GREY if y in (8, 9, 10, 11, 12, 13, 20) or z % 4 == 1 else "light_blue_stained_glass")
    b.fill(-8, 1, 12, -8, 20, 12, GREY)
    b.fill(-8, 1, 24, -8, 3, 25, "air")
    b.fill(-8, 4, 24, -8, 4, 25, LAMP)
    b.fill(-13, 21, 13, -9, 21, 25, STONE)
    for z in (14, 18, 22):
        b.set(-11, 21, z, LAMP)


# --- what flashes, what sounds: every circuit is drawn before the first one is laid --------------------
def circuits(b):
    """Returns the lamps of the big screen."""
    c = signals.Circuit(b, "stone")
    y = WIRES

    def lamp_at(*p):                                        # a red lamp and the glass under it
        b.set(*p, "redstone_lamp[lit=false]")
        c.add([p])

    for s, beat, noise, alarm in ((1, (20, -10), (17, -4), (17, -9)), (-1, (-20, -3), (-17, 5), (-17, -9))):
        way = OUT[s]
        end = signals.busy(c, beat[0], -3, beat[1], way).end                       # under the floor: the beat of the servers
        c.line(end, (s * 32, -2, -18))
        c.line((s * 31, -2, -18), (s * 20, -2, -18))
        c.line((s * 33, -2, -18), (s * 44, -2, -18))
        for i, x in enumerate(ROWS):
            delays = random.Random(i * 7 + (s > 0)).choices((1, 2, 2, 3, 4), k=9)
            signals.blinkers(c, s * x, -2, -17, "south", 31, delays, lamp=lambda n, high, side, i=i: (n * 5 + high * 3 + side * 2 + i) % 7 < 2)
        c.line((7 if s > 0 else 6, y, 12), (s * 15, y, 12), (s * 15, y, -9), (s * 16, y, -9))
        c.line(signals.noise(c, noise[0], y - 2, noise[1], way, 3).start)          # over the ceiling: a noise, and red lamps in two alleys
        a = signals.alarm(c, alarm[0], y, alarm[1], way)
        c.line(a.end, (s * 40, y, -9))
        for x in (32, 40):
            c.line((s * x, y, -10), (s * x, y, -20))
            c.line((s * x, y, -8), (s * x, y, 14))
            for z in range(-19, 15, 5):
                lamp_at(s * x, y - 2, z)
                b.set(s * x, 8, z, "red_stained_glass")

    b.fill(13, 13, 12, 14, 20, 25, BLACK)                   # the big screen of the control room has its own beat
    b.fill(15, 14, 12, 15, 21, 17, WHITE)
    b.fill(15, 9, 18, 15, 21, 26, WHITE)
    c.line(signals.busy(c, 29, y - 1, 16, "west").end, (17, y, 16), (13, y, 16), (13, y, 24))
    screen = signals.blinkers(c, 14, y, 24, "north", 13, (2, 1, 3, 2), sides=(1,), body=BLACK).lamps

    c.line(c.lever(3, 14, 13, "east"), (6, y, 13))          # the lever that must not be pulled
    c.line((-6, y, 13), (-6, y, 14))
    c.line(signals.noise(c, -5, y - 2, 15, "east", 4).start)
    a = signals.alarm(c, 11, y, 13, "south")
    c.line(a.end, (11, y, 25))
    for z in (18, 20, 22, 24):                              # red lamps in the ceiling of the lobby and in the floor of the control room
        c.line((10, y, z))
        lamp_at(9, y, z)
        lamp_at(11, y - 2, z)
        b.fill(9, y + 1, z, 9, 13, z, "red_stained_glass")
        b.set(11, 8, z, "red_stained_glass")
    c.done()
    return screen


# --- the halls ----------------------------------------------------------------------------------------
def tube(b, x, y, z, h):
    """Water that bubbles in glass, on its bed of soul sand."""
    b.set(x, y - 1, z, "soul_sand")
    b.fill(x, y, z, x, y + h - 1, z, "bubble_column[drag=false]")
    b.set(x, y + h, z, GREY)
    for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        for j in range(h):
            if b.get(x + dx, y + j, z + dz) == AIR:
                b.set(x + dx, y + j, z + dz, "glass")


def hall(b, s):
    low, high, frame, *pipes = LOOK[s]
    rng = random.Random(5 + s)
    for x in range(15, 50):
        for z in range(-22, 17):
            b.set(s * x, 0, z, STONE if (x // 2 + z // 2) % 2 else "polished_andesite")
    for x in (16, 24, 32, 40, 48):                          # light in the ceiling, and through the vents of the floor
        for z in range(-21, 16):
            if "red" not in b.get(s * x, 8, z):
                b.set(s * x, 8, z, LAMP if (z + 21) % 6 else GREY)
            if z % 4 == 0 and -17 < z < 13:
                b.set(s * x, -1, z, LAMP)
                b.set(s * x, 0, z, vent("north", "top", False))
    for z in (-21, 15):
        box(b, s, 16, 48, z, z, 8, 8, LAMP)
    for xc in ROWS:
        for z in range(-18, 13):
            box(b, s, xc - 2, xc + 2, z, z, 6, 6, BLACK)
            for d, pipe in zip((-1, 1), pipes):
                b.set(s * (xc + d), 7, z, pipe)
            if z % 6 == 0:
                b.set(s * xc, 7, z, GREY)
            for side in (-1, 1):                            # the doors: glass before the lamps, vents between
                back, face = s * (xc + side), s * (xc + 2 * side)
                if z % 3 == 0:
                    b.fill(face, 1, z, face, 5, z, frame)
                    b.fill(back, 1, z, back, 5, z, BLACK)
                    continue
                for y in range(1, 6):
                    if "lamp" not in b.get(back, y, z):
                        b.set(back, y, z, LAMP if y in (1, 3) and rng.random() < 0.16 else BLACK)
                    b.set(face, y, z, {1: low, 3: high, 5: DARK}.get(y) or vent(OUT[s * side]))
        for z in (-18, 12):                                 # the ends of the row, each with its light
            box(b, s, xc - 2, xc + 2, z, z, 1, 6, frame)
            box(b, s, xc - 1, xc + 1, z, z, 1, 6, BLACK)
            b.fill(s * xc, 2, z, s * xc, 4, z, LAMP)
    for z in range(-22, 17):                                # columns and a pipe along the outer wall
        if (z + 22) % 6 == 0:
            b.fill(s * 49, 1, z, s * 49, 7, z, STONE)
        else:
            b.set(s * 49, 7, z, pipes[1])
    if s > 0:
        for x in (22, 30, 38, 46):
            tube(b, x, 1, 16, 6)
    for x in range(19, 49, 9):
        b.set(s * x, 1, -22, "barrel[facing=south]")
        b.set(s * (x + 1), 1, -22, GREY)
        b.set(s * (x + 1), 2, -22, "potted_bamboo" if x % 2 else "stone_pressure_plate")


def passages(b):
    """Glass between the core and the halls, a doorway on each side, one more to the yard."""
    for s in (1, -1):
        for z in range(-15, 10):
            for y in range(1, 7):
                b.set(s * 14, y, z, GREY if (z + 3) % 6 == 3 or y == 6 else "glass")
        box(b, s, 14, 14, -5, -1, 1, 4, GREY)
        box(b, s, 14, 14, -5, -1, 5, 5, LAMP)
        box(b, s, 14, 14, -4, -2, 1, 4, "air")
    b.fill(-2, 1, -17, 2, 4, -17, GREY)
    b.fill(-1, 1, -17, 1, 3, -17, "air")


# --- the core -----------------------------------------------------------------------------------------
def atrium(b):
    cx, cy, cz = CORE
    for x in range(-13, 14):
        for z in range(-16, 11):
            r = math.hypot(x, z - cz)                       # lines of light in a black floor
            b.set(x, 0, z, BLACK if r < 11 else "polished_deepslate")
            if (x == 0 or z == cz or abs(x) == abs(z - cz) and r < 13) and r > 4.6 or 10.2 <= r < 11.1:
                b.set(x, 0, z, "cyan_stained_glass" if 10.2 <= r < 11.1 else "light_blue_stained_glass")
                b.set(x, -1, z, LAMP)
            if abs(x) >= 10 or not -13 < z < 7:             # the gallery, as high as the control room
                edge = max(abs(x) - 10, abs(z - cz) - 10) == 0
                b.set(x, 13, z, STONE)
                b.set(x, 12, z, LAMP if edge else GREY)
                if edge:
                    b.set(x, 14, z, "light_blue_stained_glass_pane")
    for s in (1, -1):
        for z in range(-16, 11):
            b.fill(s * 14, 8, z, s * 14, 11, z, WHITE if (z + 3) % 6 else GREY)
            if "glass" not in b.get(s * 14, 16, z):
                b.fill(s * 14, 14, z, s * 14, 20, z, WHITE if (z + 16) % 6 else GREY)
        for z in (-15, -9, 3, 9):
            b.fill(s * 13, 1, z, s * 13, 12, z, GREY)
            b.fill(s * 13, 14, z, s * 13, 20, z, GREY)
        for x in (5, 10):
            b.fill(s * x, 1, -16, s * x, 12, -16, GREY)
            b.fill(s * x, 14, -16, s * x, 20, -16, GREY)
        box(b, s, 11, 13, -16, 10, 20, 20, GREY)
        box(b, s, 11, 11, -13, 7, 20, 20, LAMP)
    b.fill(-13, 20, -16, 13, 20, -14, GREY)
    b.fill(-13, 20, 8, 13, 20, 10, GREY)
    b.fill(-1, -2, cz - 1, 1, -2, cz + 1, "iron_block")     # the ray that goes up through everything
    b.set(0, -1, cz, "beacon")
    b.set(0, 0, cz, "light_blue_stained_glass")
    for x in range(-5, 6):
        for z in range(cz - 5, cz + 6):
            r, k = math.hypot(x, z - cz), z - cz
            if 4.6 <= r < 5.5:
                way = "west" if x > abs(k) else "east" if -x > abs(k) else "north" if k > 0 else "south"
                b.set(x, 1, z, f"{DARK}_stairs[facing={way},half=bottom]")
            elif 2.2 < r < 4.6:
                b.set(x, 1, z, DARK)
            elif r >= 1:
                b.set(x, 1, z, "light_blue_stained_glass")
                b.set(x, 0, z, LAMP)
    for dx in (3, -3):
        for dz in (3, -3):
            tube(b, dx, 2, cz + dz, 6)
    mind(b, cx, cy, cz)


def mind(b, cx, cy, cz):
    """A shell of lines and points of light around a bright heart, and two rings. It floats: a beam passes through it."""
    rng = random.Random(4)
    hues = ("blue", "light_blue", "cyan", "purple", "magenta")
    for x in range(-7, 8):
        for y in range(-7, 8):
            for z in range(-7, 8):
                r, p = math.sqrt(x * x + y * y + z * z), (cx + x, cy + y, cz + z)
                if 5.5 <= r < 6.5:
                    turn, rise = math.degrees(math.atan2(z, x)) % 45, math.degrees(math.asin(y / r))
                    if min(turn, 45 - turn) * math.cos(math.radians(rise)) < 4.5 or abs((rise + 90) % 30 - 15) > 11:
                        point = rng.random() < 0.22
                        b.set(*p, f"{hues[min(4, int((rise + 90) / 36))]}_stained_glass" if not point else "pearlescent_froglight[axis=y]" if y > 0 else LAMP)
                    elif rng.random() < 0.12:
                        b.set(*p, "white_stained_glass")
                elif 1.5 <= r < 3.1:
                    b.set(*p, "pearlescent_froglight[axis=y]" if rng.random() < 0.5 else "crying_obsidian" if rng.random() < 0.45 else "amethyst_block")
    for a in range(720):
        t = math.radians(a / 2)
        u, v = round(8.4 * math.cos(t)), round(8.4 * math.sin(t))
        b.set(cx + u, cy, cz + v, LAMP if u * v == 0 or abs(u) == abs(v) else WARM)
        u, v = round(7.5 * math.cos(t)), round(7.5 * math.sin(t))
        if u:
            b.set(cx + u, cy + v, cz, LAMP if abs(u) == abs(v) else COLD)
    for dx, dz, way in ((1, 0, "east"), (-1, 0, "west"), (0, 1, "south"), (0, -1, "north")):
        b.set(cx + 9 * dx, cy, cz + 9 * dz, WARM)
        for k in range(2, 6):                               # threads from the heart to the shell
            if b.get(cx + dx * k, cy, cz + dz * k) == AIR:
                b.set(cx + dx * k, cy, cz + dz * k, f"end_rod[facing={way}]" if k > 2 else "amethyst_block")
    for y in range(1, 22):
        if "glass" not in b.get(cx, y, cz):
            b.set(cx, y, cz, "air")


# --- the lobby and the control room -------------------------------------------------------------------
def lobby(b):
    for x in range(-7, 14):
        for z in range(12, 26):
            b.set(x, 0, z, "smooth_quartz" if (x + z) % 5 else "polished_diorite")
    for x in range(-13, 14):
        b.fill(x, 1, 11, x, 7, 11, GREY if x % 6 == 0 and x else "glass")
        if x % 6 and x > -8:
            for z in (14, 20):
                b.set(x, 8, z, LAMP)
    for z in (11, 26):                                      # the two doorways
        b.fill(-2, 1, z, 2, 4, z, GREY)
        b.fill(-1, 1, z, 1, 3, z, "air")
    b.fill(-2, 4, 11, 2, 4, 11, LAMP)
    b.fill(5, 1, 16, 10, 1, 16, WHITE)                      # the desk, a black wall behind it
    b.fill(5, 1, 17, 5, 1, 18, WHITE)
    for x, z in [(x, 16) for x in range(5, 11)] + [(5, 17), (5, 18)]:
        b.set(x, 2, z, "smooth_quartz_slab[type=bottom]")
    b.fill(5, 1, 12, 10, 6, 13, BLACK)
    b.fill(6, 3, 13, 9, 5, 13, LAMP)
    b.fill(6, 4, 13, 9, 4, 13, "cyan_stained_glass")
    for x in (7, 9):
        b.set(x, 1, 15, f"{DARK}_stairs[facing=north,half=bottom]")
        b.set(x + 2, 1, 24, "quartz_stairs[facing=south,half=bottom]")
    b.set(10, 1, 24, "quartz_stairs[facing=south,half=bottom]")
    for z in (19, 20, 21, 22):
        b.set(13, 1, z, "quartz_stairs[facing=east,half=bottom]")
    b.set(10, 1, 21, "smooth_quartz_slab[type=top]")
    b.set(10, 2, 21, "potted_fern")
    for x, z in ((13, 24), (13, 13), (-7, 20), (-7, 14)):
        b.set(x, 1, z, "moss_block")
        b.set(x, 2, z, "flowering_azalea" if x > 0 else "azalea")
    for x in (-3, 3):                                       # the gates
        b.fill(x, 1, 13, x, 1, 14, GREY)
        b.fill(x, 2, 13, x, 2, 14, "light_blue_stained_glass_pane")


def control(b, screen):
    for x in range(-13, 14):                                # the window on the core, its door, the opening on the gallery
        b.fill(x, 14, 11, x, 19, 11, GREY if x % 6 == 0 else "glass")
        b.set(x, 20, 11, GREY)
    b.fill(-6, 14, 11, -2, 17, 11, GREY)
    b.fill(-5, 14, 11, -3, 16, 11, "air")
    b.fill(-13, 14, 11, -9, 17, 11, "air")
    for x in range(-1, 10):                                 # the first desk: screens, and the lever between its stripes
        b.set(x, 14, 12, DARK)
        b.set(x, 15, 12, "light_blue_stained_glass" if x % 3 else DARK)
        if x != 3:
            b.set(x, 14, 13, "yellow_concrete" if x in (2, 4) else BLACK if x in (1, 5) else DARK)
    b.set(3, 14, 12, LAMP)
    b.set(3, 15, 12, "red_stained_glass")
    for x in (0, 7):
        b.set(x, 15, 13, "stone_button[face=floor,facing=north]")
    for x in (-1, 6, 9):
        b.set(x, 15, 13, f"{DARK}_pressure_plate")
    b.set(8, 15, 13, "potted_cactus")
    for x in (-1, 1, 5, 7, 9):
        b.set(x, 14, 15, f"{DARK}_stairs[facing=south,half=bottom]")
    for x0, glass in ((-4, "cyan"), (2, "light_blue")):     # the second desk: two places, each with a wide screen
        b.fill(x0, 14, 18, x0 + 4, 14, 19, DARK)
        b.fill(x0 + (x0 < 0), 15, 18, x0 + 3 + (x0 < 0), 15, 18, f"{glass}_stained_glass_pane")
        b.set(x0 + 2, 15, 19, "comparator[facing=south,mode=compare,powered=false]")
        b.set(x0 + 3, 15, 19, f"{DARK}_pressure_plate")
        b.set(x0 + 2, 14, 21, f"{DARK}_stairs[facing=south,half=bottom]")
    b.set(-4, 15, 18, "potted_fern")
    b.set(6, 15, 18, LAMP)
    hues, circuit = ("lime", "cyan", "light_blue", "blue"), set().union(*b.machines)
    for z in range(12, 26):                                 # the big screen: glass in front of its lamps, and lights that stay
        for y in range(14, 20):
            lit, edge = (13, y, z) in screen, y == 19 or z in (12, 25)
            b.set(12, y, z, BLACK if edge else f"{hues[(z + y) % 4]}_stained_glass" if lit else "blue_stained_glass" if y > 16 and z % 3 == 0 else "black_stained_glass")
            if not edge and (13, y, z) not in circuit:
                b.set(13, y, z, LAMP if (z * 7 + y * 5) % 9 < 3 else BLACK)
    for x in range(-7, 12):
        for z in (15, 22):
            b.set(x, 20, z, LAMP if x % 5 else GREY)
    for x in (-7, 11):
        b.set(x, 14, 25, "moss_block")
        b.set(x, 15, 25, "azalea")
    b.fill(-7, 14, 22, -7, 14, 24, DARK)
    b.set(-7, 15, 22, "brewing_stand[has_bottle_0=false,has_bottle_1=false,has_bottle_2=false]")
    b.set(-7, 15, 23, "potted_fern")


def signs(b):
    look = dict(wood="dark_oak", glow=True)
    props.sign(b, 3, 14, 14, "south", ["DO NOT", "TOUCH!"], colour="yellow", **look)
    props.sign(b, -2, 15, 10, "north", ["CONTROL", "ROOM"], colour="white", **look)
    props.sign(b, -13, 3, -1, "east", ["HALL A", "cooled by air"], colour="light_blue", **look)
    props.sign(b, 13, 3, -1, "west", ["HALL B", "cooled by water"], colour="lime", **look)
    props.sign(b, -7, 4, 24, "east", ["Stairs to the", "control room"], colour="white", **look)


# --- the roofs ----------------------------------------------------------------------------------------
def chiller(b, x, y, z):
    """A cooling unit with two fans, along z."""
    b.fill(x - 2, y, z, x + 2, y + 2, z + 11, WHITE)
    for j in range(12):
        for s in (1, -1):
            if j % 6 != 5:
                b.fill(x + s * 2, y + 1, z + j, x + s * 2, y + 2, z + j, BLACK)
                b.set(x + s * 3, y + 1, z + j, vent(OUT[s]))
                b.set(x + s * 3, y + 2, z + j, vent(OUT[s], "top"))
    for m in (z + 2, z + 8):
        for i in range(-2, 3):
            for k in range(-2, 3):
                if abs(i) + abs(k) < 4:
                    b.set(x + i, y + 3, m + k, GREY if 2 in (abs(i), abs(k)) else BLACK)
        for i, k, way in ((1, 0, "west"), (-1, 0, "east"), (0, 1, "north"), (0, -1, "south")):
            b.set(x + i, y + 4, m + k, vent(way, "bottom", False))


def dish(b, x, y, z):
    """A dish turned to the south, on its mast."""
    b.fill(x - 1, y, z - 1, x + 1, y, z + 1, GREY)
    b.fill(x, y + 1, z, x, y + 3, z, GREY)
    for i in range(-4, 5):
        for j in range(-4, 5):
            r = math.hypot(i, j)
            if r < 4.3:
                b.set(x + i, y + 5 + j, z + (2 if r > 3.4 else 1 if r > 2 else 0) - (j > 1) + (j < -1), WHITE if r < 3.4 else STONE)
    b.fill(x, y + 5, z + 1, x, y + 5, z + 2, "end_rod[facing=south]")


def roofs(b):
    for s in (1, -1):
        for x in (22, 31, 40):
            chiller(b, s * x, 14, -20)
            b.fill(s * x, 14, -7, s * x, 15, -7, COLD)
            b.set(s * x, 14, -8, COLD)
        box(b, s, 19, 43, -6, -5, 14, 14, COLD)
        box(b, s, 19, 43, -4, -4, 14, 14, WARM)
        box(b, s, 17, 18, -5, -4, 14, 16, WARM)
        for z in (1, 6, 11):                                # panels that face the sun
            for x in range(20, 46):
                if x % 9 != 1:
                    post = x % 9 in (0, 2)
                    b.set(s * x, 14, z, "iron_block" if post else "blue_concrete")
                    b.set(s * x, 15, z, f"{DARK}_slab[type=bottom]" if post else "blue_stained_glass")
                    b.set(s * x, 14, z + 1, f"{DARK}_slab[type=bottom]" if post else "blue_stained_glass")
        box(b, s, 47, 47, -20, -19, 14, 15, GREY)
    b.fill(-8, 22, 16, -4, 22, 20, GREY)                    # a radome, a dish, a shed for the machines, masts
    shapes.cylinder(b, -6, 18, 23, 23, 2.4, STONE)
    shapes.sphere(b, -6, 26, 18, 3.4, WHITE)
    dish(b, 4, 22, 20)
    b.fill(9, 22, 13, 12, 24, 20, WHITE)
    b.fill(9, 25, 13, 12, 25, 20, SLAB)
    b.fill(9, 23, 14, 9, 23, 19, BLACK)
    for z in range(14, 20):
        b.set(8, 23, z, vent("west"))
    for x, y, z, h in ((-13, 22, -16, 4), (13, 22, -16, 4), (-13, 22, 25, 4), (12, 26, 16, 7)):
        b.fill(x, y, z, x, y + h - 1, z, "iron_bars")
        b.set(x, y + h, z, "waxed_lightning_rod[facing=up]")


# --- the grounds --------------------------------------------------------------------------------------
def cooling_tower(b, x, z):
    """Dark louvres, a round mouth, a plume of white smoke: campfires on hay smoke higher."""
    b.fill(x - 4, 1, z - 4, x + 4, 1, z + 4, "polished_deepslate")
    b.fill(x - 4, 2, z - 4, x + 4, 8, z + 4, WHITE)
    for way, (dx, dz) in machines.SIDES.items():
        for i in range(-3, 4):
            for y in range(2, 7):
                u, v = x + dx * 4 + (i if dz else 0), z + dz * 4 + (i if dx else 0)
                b.set(u, y, v, GREY if i in (-3, 0, 3) else BLACK)
                if i not in (-3, 0, 3):
                    b.set(u + dx, y, v + dz, vent(way, "bottom" if y % 2 else "top"))
    b.fill(x - 3, 2, z - 3, x + 3, 8, z + 3, "stone")
    for i in range(-4, 5):
        for k in range(-4, 5):
            r = math.hypot(i, k)
            if 2 < r < 4.2:
                b.fill(x + i, 9, z + k, x + i, 11, z + k, STONE if r > 3.1 else GREY)
            if r <= 2.3:
                b.fill(x + i, 6, z + k, x + i, 11, z + k, "air")
                b.set(x + i, 5, z + k, BLACK)
    for i, k in ((0, 0), (1, 1), (-1, -1), (1, -1), (-1, 1)):
        b.set(x + i, 4, z + k, "hay_block[axis=y]")
        b.set(x + i, 5, z + k, "campfire[facing=north,lit=true,signal_fire=true,waterlogged=false]")


def generator(b, x, z):
    """A diesel set in its container."""
    b.fill(x, 1, z, x + 9, 1, z + 3, "polished_deepslate")
    b.fill(x, 2, z, x + 9, 4, z + 3, "cyan_terracotta")
    b.fill(x, 5, z, x + 9, 5, z + 3, SLAB)
    for i in range(1, 5):
        b.fill(x + i, 3, z + 3, x + i, 4, z + 3, BLACK)
        b.set(x + i, 3, z + 4, vent("south"))
        b.set(x + i, 4, z + 4, vent("south", "top"))
    b.fill(x + 7, 2, z + 3, x + 7, 3, z + 3, "yellow_concrete")
    b.set(x + 9, 3, z + 3, LAMP)
    b.fill(x + 8, 5, z + 1, x + 8, 7, z + 1, GREY)
    b.set(x + 8, 8, z + 1, vent("north", "bottom", False))


def transformer(b, x, z):
    b.fill(x - 2, 1, z - 1, x + 2, 1, z + 1, STONE)
    b.fill(x - 2, 2, z - 1, x + 2, 4, z + 1, "iron_bars")
    b.fill(x - 1, 2, z - 1, x + 1, 4, z + 1, GREY)
    for i in (-1, 0, 1):
        b.set(x + i, 5, z, "waxed_cut_copper")
        b.set(x + i, 6, z, "end_rod[facing=up]")
        b.set(x + i, 7, z, "waxed_lightning_rod[facing=up]")


def pylon(b, x, z):
    for y in range(1, 23):
        w = 2 if y < 8 else 1
        if y in (8, 14, 18):
            b.fill(x - w, y, z - w, x + w, y, z + w, "iron_bars")
        for i, k in ((w, w), (-w, w), (w, -w), (-w, -w)):
            b.set(x + i, y, z + k, "iron_bars" if y > 1 else GREY)
        if y in (14, 18, 22):
            b.fill(x - 5, y, z, x + 5, y, z, GREY)
            for i in (-5, 5):
                b.set(x + i, y - 1, z, "end_rod[facing=down]")
    b.set(x, 23, z, "waxed_lightning_rod[facing=up]")


def car(b, x, z, colour):
    """Along z, 3 wide and 6 long."""
    b.fill(x, 1, z, x + 2, 1, z + 5, f"{colour}_concrete")
    b.fill(x + 1, 1, z + 1, x + 1, 1, z + 4, BLACK)
    b.fill(x, 2, z + 1, x + 2, 2, z + 4, "black_stained_glass")
    b.fill(x, 2, z + 2, x + 2, 2, z + 3, "gray_stained_glass")
    b.fill(x, 3, z + 2, x + 2, 3, z + 3, f"{colour}_carpet")
    for i in (0, 2):
        for k in (1, 4):
            b.set(x + i, 1, z + k, BLACK)
        b.set(x + i, 2, z, "white_carpet" if colour != "white" else "gray_carpet")
        b.set(x + i, 2, z + 5, "red_carpet")


def street_lamp(b, x, z, dx, dz):
    b.fill(x, 1, z, x, 6, z, GREY)
    b.set(x + dx, 6, z + dz, GREY)
    b.set(x + 2 * dx, 6, z + 2 * dz, LAMP)
    b.fill(x, 7, z, x + 2 * dx, 7, z + 2 * dz, SLAB)


def gatehouse(b):
    b.fill(7, 1, 44, 12, 5, 49, WHITE)
    b.fill(8, 1, 45, 11, 4, 48, "air")
    for z in (44, 49):
        b.fill(8, 2, z, 11, 3, z, "gray_stained_glass")
    b.fill(7, 2, 45, 7, 3, 48, "gray_stained_glass")
    b.fill(6, 5, 43, 13, 5, 50, GREY)
    b.fill(6, 6, 43, 13, 6, 50, SLAB)
    b.fill(8, 5, 45, 11, 5, 48, LAMP)
    for y, half in ((1, "lower"), (2, "upper")):
        b.set(12, y, 46, f"iron_door[facing=west,half={half},hinge=left,open=false,powered=false]")
    b.set(13, 2, 47, "stone_button[face=wall,facing=east]")
    b.set(11, 2, 47, "stone_button[face=wall,facing=west]")
    b.fill(8, 1, 45, 8, 1, 47, "smooth_quartz_slab[type=top]")
    b.set(9, 1, 46, f"{DARK}_stairs[facing=east,half=bottom]")
    b.fill(5, 1, 47, 5, 2, 47, GREY)                        # the barrier is up
    b.set(5, 3, 47, "yellow_concrete")
    for y in range(4, 11):
        b.set(5, y, 47, "red_stained_glass_pane" if y % 2 else "white_stained_glass_pane")


WEST, EAST, NORTH, SOUTH = -62, 62, -50, 54


def grounds(b):
    grass = Material([("grass_block", 9), ("moss_block", 1)], scale=4, seed=2)
    road = Material([(GREY, 5), ("cyan_terracotta", 2)], scale=5, seed=3)
    paving = Material([(STONE, 5), ("polished_andesite", 1)], scale=2, seed=4)
    lawn = set()
    for x in range(WEST, EAST + 1):
        for z in range(NORTH, SOUTH + 1):
            for y in range(-5, 0):
                b.blocks.setdefault((x, y, z), "minecraft:stone" if y < -2 else "minecraft:dirt")
            if (x, 0, z) in b.blocks:
                continue
            if -48 < z < -24 and abs(x) < 56 or 51 < abs(x) < 56 and z < -10 and z > -48:
                b.set(x, 0, z, "gravel" if abs(x) < 15 and z < -28 else paving)
            elif abs(x) <= 4 and z > 38 or 32 <= z <= 38 and abs(x) <= 56 or 50 < abs(x) <= 57 and -30 < z <= 38:
                b.set(x, 0, z, road)
            elif 17 < z <= 31 and (abs(x) <= 15 or z <= 20) or abs(x) <= 2 and 0 < z < 33:
                b.set(x, 0, z, paving)
            else:
                b.set(x, 0, z, grass)
                lawn.add((x, z))
    for z in range(40, 54, 4):                              # lines on the roads
        b.fill(0, 0, z, 0, 0, z + 1, WHITE)
    for x in range(-54, 56, 5):
        if abs(x) > 5:
            b.fill(x, 0, 35, x + 1, 0, 35, WHITE)
    for s in (1, -1):
        for z in range(-26, 30, 5):
            b.fill(s * 54, 0, z, s * 54, 0, z + 1, WHITE)
        for x in (22, 33, 44):                              # towers, and the pipes that go to the halls
            cooling_tower(b, s * x, -36)
            box(b, s, x - 1, x - 1, -31, -27, 1, 1, WARM)
            box(b, s, x + 1, x + 1, -31, -26, 1, 1, COLD)
        box(b, s, 18, 46, -27, -27, 1, 1, WARM)
        box(b, s, 18, 46, -26, -26, 1, 1, COLD)
        for x in (20, 30, 40):
            box(b, s, x, x, -26, -24, 1, 1, COLD)
        for x in (7, 13):
            transformer(b, s * x, -46)
        for x in (12, 30, 48):
            street_lamp(b, s * x, 40, 0, -1)
        for z in (-12, 8, 28):
            street_lamp(b, s * 59, z, -s, 0)
        for x in range(17, 49):
            if x % 8 > 1:
                b.set(s * x, 1, 22, f"{'flowering_' if x % 8 == 4 else ''}azalea_leaves[persistent=true]")
    for z in (-34, -41):
        for x in (-13, 4):
            generator(b, x, z)
    shapes.cylinder(b, 0, -33, 1, 5, 2.4, WHITE)            # their tank
    shapes.cylinder(b, 0, -33, 6, 6, 1.6, STONE)
    b.set(0, 3, -31, "red_concrete")
    pylon(b, 0, -44)
    for i, colour in enumerate(("white", "black", "red", "gray", "blue", "white", "light_gray", "green")):
        for x, k in ((18 + i * 4, 3), (-20 - i * 4, 0)):    # the car park, not quite full
            b.fill(x, 0, 25, x + 2, 0, 31, road)
            b.fill(x - 1, 0, 25, x - 1, 0, 31, WHITE)
            if (i * 5 + k) % 7 not in (1, 4):
                car(b, x, 25, colour)
    gatehouse(b)
    for x in range(WEST + 2, EAST - 1):                     # the fence
        for z in (NORTH + 2, SOUTH - 2):
            if z < 0 or abs(x) > 5:
                fence(b, x, z, x % 6 == 0)
    for z in range(NORTH + 2, SOUTH - 1):
        for x in (WEST + 2, EAST - 2):
            fence(b, x, z, z % 6 == 0)
    for x in (-6, 6):
        b.fill(x, 1, 52, x, 5, 52, WHITE)
        b.set(x, 6, 52, LAMP)
    lawn = {(x, z) for x, z in lawn if (x, 1, z) not in b.blocks and "grass" in b.get(x, 0, z) or "moss" in b.get(x, 0, z)}
    rng, trees = random.Random(8), []
    places = sorted((x, z) for x, z in lawn if 15 < abs(x) < 58 and 40 < z < 50)
    for _ in range(400):
        x, z = rng.choice(places)
        if len(trees) < 26 and all(math.hypot(x - u, z - v) > 6.5 for u, v in trees):
            trees.append((x, z))
    for i, (x, z) in enumerate(trees):
        nature.tree(b, x, 1, z, ("birch", "oak", "cherry")[i % 3], size=("small", "medium")[i % 2], seed=i)
    nature.undergrowth(b, {(x, z): 0 for x, z in lawn if (x, 1, z) not in b.blocks}, density=0.16)


def fence(b, x, z, post):
    b.set(x, 1, z, GREY)
    b.fill(x, 2, z, x, 4 if post else 3, z, GREY if post else "iron_bars")


def ground_lights(b, reach=12):
    """Lamps level with the lawn and the paving, where nothing else gives light at night: no monster in the grounds."""
    outside = [(x, 1, z) for (x, y, z), s in b.blocks.items() if y == 0 and (z < -23 or z > 29 or abs(x) > 50 or "grass" in s) and s != AIR]
    outside = [p for p in outside if all(passable(b.get(p[0], y, p[2])) for y in (1, 2)) and "bars" not in b.get(p[0], 1, p[2])]
    for _ in range(2):
        lit = light.levels(b)
        dark = {(x, z) for x, y, z in outside if not lit.get((x, y, z))}
        spots = sorted((x, z) for x, z in dark if b.get(x, 1, z) == AIR and "concrete" not in b.get(x, 0, z) and "terracotta" not in b.get(x, 0, z))[::4]
        while dark and spots:
            def gain(q):
                return sum(abs(q[0] - x) + abs(q[1] - z) <= reach for x, z in dark)
            best = max(spots, key=gain)
            if gain(best) < 3:
                break
            b.set(best[0], 0, best[1], LAMP)
            dark = {(x, z) for x, z in dark if abs(best[0] - x) + abs(best[1] - z) > reach}
            spots.remove(best)


def make_data_centre():
    b = Build("data_centre")
    shell(b)
    halls_outside(b)
    centre_outside(b)
    stairs(b)
    screen = circuits(b)
    for s in (1, -1):
        hall(b, s)
    passages(b)
    atrium(b)
    lobby(b)
    control(b, screen)
    signs(b)
    roofs(b)
    grounds(b)
    ground_lights(b)
    light.brighten(b)
    physics.mend(b)
    machines.keep(b)                                        # last: every circuit as it was tested
    return b


if __name__ == "__main__":
    run(make_data_centre, "data_centre")
