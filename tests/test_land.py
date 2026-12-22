"""Changing land that is already there: hills, cliffs, hollows, gentle slopes, and the seams around them."""
import math
import unittest

import _paths  # noqa: F401  (puts scripts/ on the path)
from mcbuild import Build, land, nature, physics

AIR = "minecraft:air"
SIDE = ((1, 0), (-1, 0), (0, 1), (0, -1))
N = 48


def kind(b, x, y, z):
    return b.get(x, y, z).partition("[")[0][10:]


def world(height=lambda x, z: 12, size=N, top="grass_block", under="dirt", rock="stone"):
    b = Build("world")
    for x in range(size):
        for z in range(size):
            h = height(x, z)
            for y in range(h + 1):
                b.set(x, y, z, top if y == h else under if y > h - 4 else rock)
    return b


def riverside(level=11):
    """Flat land with a river along the west side, four blocks deep."""
    b = world(lambda x, z: 7 if x < 8 else 12)
    for x in range(8):
        for z in range(N):
            for y in range(8, level + 1):
                b.set(x, y, z, "water")
            b.set(x, 7, z, "gravel")
    return b


def house(b, x0, y, z0, w=8, l=7, wall="stone_bricks", roof="cobblestone"):
    b.fill(x0, y, z0, x0 + w, y, z0 + l, "oak_planks")
    b.walls(x0, y + 1, z0, x0 + w, y + 4, z0 + l, wall)
    b.fill(x0, y + 5, z0, x0 + w, y + 5, z0 + l, roof)
    b.set(x0 + 3, y + 1, z0 + 3, "crafting_table")


def oak(b, x, y, z, h=5):
    for k in range(h):
        b.set(x, y + k, z, "oak_log[axis=y]")
    for dx in (-2, -1, 0, 1, 2):
        for dz in (-2, -1, 0, 1, 2):
            for dy in (h - 2, h - 1, h):
                if abs(dx) + abs(dz) < 4 and (dx or dz or dy == h):
                    b.set(x + dx, y + dy, z + dz, "oak_leaves[persistent=false,distance=2]")
    return [(p, s) for p, s in b if ("oak_l" in s) and abs(p[0] - x) < 3 and abs(p[2] - z) < 3]


BOX = ((10, 10), (37, 37))
AREA = [(x, z) for x in range(10, 38) for z in range(10, 38)]


def steps(ground, cells):
    return max(abs(ground[c] - ground[(c[0] + i, c[1] + j)]) for c in cells for i, j in SIDE if (c[0] + i, c[1] + j) in ground)


class Land(unittest.TestCase):
    def sound(self, b, ground, was=None):
        """What must be true after any change."""
        again = land.read(b)
        self.assertEqual(dict(ground), dict(again))                         # the ground given back is the ground there is
        self.assertEqual(ground.water, again.water)
        self.assertEqual([str(t) for t in physics.troubles(b)], [])         # nothing falls, nothing spills
        for (x, z), y in ground.items():
            self.assertNotIn(kind(b, x, y, z), ("air", "water"))
            for d in range(1, 4):                                           # no thin crust over a hole
                if was is None or was.get((x, z)) != y:
                    self.assertNotIn(kind(b, x, y - d, z), ("air", "water", "grass_block"), (x, y - d, z))


class Reading(Land):
    def test_plants_and_trees_are_not_the_ground(self):
        b = world(lambda x, z: 10 + x // 12)
        b.set(4, 11, 4, "poppy")
        b.set(5, 11, 5, "tall_grass[half=lower]")
        b.set(5, 12, 5, "tall_grass[half=upper]")
        oak(b, 20, 12, 20)
        ground = land.read(b)
        self.assertEqual(len(ground), N * N)
        self.assertEqual({c: ground[c] for c in ((4, 4), (5, 5), (20, 20), (21, 20), (40, 3))},
                         {(4, 4): 10, (5, 5): 10, (20, 20): 11, (21, 20): 11, (40, 3): 13})
        self.assertFalse(ground.built)
        self.assertEqual(len(ground.trees), 1)

    def test_water_has_a_level_and_a_bed(self):
        ground = land.read(riverside())
        self.assertEqual((ground[(3, 3)], ground.water[(3, 3)]), (7, 11))
        self.assertNotIn((20, 3), ground.water)

    def test_deep_water_at_the_edge_of_the_file_is_no_building(self):
        b = world()
        for x in range(3):
            for z in range(N):
                for y in range(13):
                    b.set(x, y, z, "water")
        ground = land.read(b)
        self.assertFalse(ground.built)
        land.hill(b, ground, AREA, 5)
        self.assertEqual([str(t) for t in physics.troubles(b)], [])

    def test_a_house_is_built_whatever_its_roof(self):
        for roof in ("cobblestone", "stone", "oak_planks", "sandstone"):
            b = world()
            house(b, 20, 12, 20, roof=roof)
            ground = land.read(b)
            self.assertTrue({(x, z) for x in range(20, 29) for z in range(20, 28)} <= ground.built, roof)
            self.assertNotIn((10, 10), ground.built)
            self.assertLessEqual(ground[(24, 24)], 12)

    def test_a_log_cabin_is_not_a_tree(self):
        b = world()
        b.walls(20, 13, 20, 26, 16, 26, "spruce_log[axis=x]")
        b.fill(20, 17, 20, 26, 17, 26, "spruce_planks")
        ground = land.read(b)
        self.assertIn((20, 23), ground.built)
        self.assertFalse(ground.trees)

    def test_the_editor_selection_and_boxes_are_areas(self):
        cells = [(x, y, z) for x in range(3, 6) for y in range(9, 12) for z in range(2, 4)]
        self.assertEqual(land.columns(cells), {(x, z) for x in range(3, 6) for z in range(2, 4)})
        self.assertEqual(land.columns(((5, 3), (3, 2))), {(x, z) for x in range(3, 6) for z in range(2, 4)})
        self.assertEqual(land.columns(((3, 9, 2), (5, 11, 3))), {(x, z) for x in range(3, 6) for z in range(2, 4)})


OPS = {
    "smooth": lambda b, g, a: land.smooth(b, g, a),
    "walkable": lambda b, g, a: land.smooth(b, g, a, steepest=1),
    "hill": lambda b, g, a: land.hill(b, g, a, 9),
    "dig": lambda b, g, a: land.dig(b, g, a, 6),
    "lake": lambda b, g, a: land.dig(b, g, a, 5, water=True),
    "flatten": lambda b, g, a: land.flatten(b, g, a),
    "cliff": lambda b, g, a: land.cliff(b, g, a, 9, facing="south"),
    "mountain": lambda b, g, a: land.mountain(b, g, a, 18),
}


def rough(x, z):
    return 12 + int(5 * math.sin(x / 5) * math.cos(z / 6)) + (6 if z < 20 else 0)


class Everywhere(Land):
    """The same promises for every tool."""

    def each(self, make, flat=False, but=()):
        for name, op in OPS.items():
            if name in but:
                continue
            with self.subTest(name):
                b = make()
                was, ground = b.copy(), land.read(b)
                before = dict(ground)
                changed = op(b, ground, AREA)
                if not flat or name in ("hill", "dig", "lake", "cliff", "mountain"):
                    self.assertTrue(changed)
                yield name, was, b, before, ground, changed

    def test_rough_land(self):
        for name, was, b, before, ground, changed in self.each(lambda: world(rough)):
            self.sound(b, ground, before)
            self.assertTrue(changed <= set(AREA))
            for p in set(was.blocks) | set(b.blocks):
                if was.get(*p) != b.get(*p):
                    self.assertIn((p[0], p[2]), changed, name)

    def test_the_seam_does_not_show(self):
        for name, was, b, before, ground, changed in self.each(lambda: world(lambda x, z: 12), flat=True):
            inside = set(AREA)
            seam = [abs(ground[c] - ground[(c[0] + i, c[1] + j)]) for c in AREA for i, j in SIDE if (c[0] + i, c[1] + j) not in inside]
            self.assertLessEqual(max(seam), 1, name)

    def test_the_edge_of_the_file_stays(self):
        """It has to meet the world around it once pasted."""
        everything = [(x, z) for x in range(N) for z in range(N)]
        for name in ("hill", "dig", "smooth", "cliff", "flatten", "mountain"):
            b = world(rough)
            ground = land.read(b)
            before = dict(ground)
            OPS[name](b, ground, everything)
            for c in everything:
                if c[0] in (0, N - 1) or c[1] in (0, N - 1):
                    self.assertEqual(ground[c], before[c], (name, c))

    def test_buildings_and_what_is_around_them_stay(self):
        def make():
            b = world(rough)
            house(b, 20, 14, 20)
            for x in range(20, 29):                                         # its foundation
                for z in range(20, 28):
                    for y in range(rough(x, z) + 1, 14):
                        b.set(x, y, z, "cobblestone")
            return b
        for name, was, b, before, ground, changed in self.each(make, but=("mountain",)):      # see Mountain: it needs more room
            for p in set(was.blocks) | set(b.blocks):
                if 18 <= p[0] <= 30 and 18 <= p[2] <= 29:
                    self.assertEqual(was.get(*p), b.get(*p), (name, p))
            self.sound(b, ground, before)

    def test_a_cellar_keeps_its_ceiling(self):
        def make():
            b = world(lambda x, z: 14)
            b.fill(20, 6, 20, 27, 11, 27, "stone_bricks")
            b.fill(21, 7, 21, 26, 10, 26, AIR)
            b.set(23, 7, 23, "chest")
            return b
        for name, was, b, before, ground, changed in self.each(make, flat=True, but=("mountain",)):
            for p, s in was:
                if "stone_bricks" in s or "chest" in s:
                    self.assertEqual(b.get(*p), s, (name, p))
            self.assertGreaterEqual(min(ground[(x, z)] for x in range(20, 28) for z in range(20, 28)), 12, name)

    def test_flowers_follow_the_ground(self):
        def make():
            b = world(rough)
            for x in range(8, 40, 3):
                for z in range(8, 40, 3):
                    b.set(x, rough(x, z) + 1, z, "poppy")
            return b
        for name, was, b, before, ground, changed in self.each(make):
            for (x, y, z), s in b:
                if "poppy" in s:
                    self.assertEqual(y, ground[(x, z)] + 1, name)
            left = sum("poppy" in s for _, s in b)
            self.assertGreater(left, 0 if name in ("lake", "cliff", "mountain") else 40, name)

    def test_trees_move_whole_or_go_whole(self):
        def make():
            b = world(rough)
            self.trees = {}
            for x, z in ((16, 16), (24, 30), (31, 22), (14, 34)):
                self.trees[(x, z)] = oak(b, x, rough(x, z) + 1, z)
            return b
        for name, was, b, before, ground, changed in self.each(make):
            for (x, z), blocks in self.trees.items():
                dy = ground[(x, z)] - before[(x, z)]
                there = [b.get(p[0], p[1] + dy, p[2]) == s for p, s in blocks]
                near = [s for (px, _, pz), s in b if "oak_l" in s and abs(px - x) < 3 and abs(pz - z) < 3]
                if near:
                    self.assertGreater(sum(there), 0.9 * len(there), (name, x, z))
                    self.assertEqual(kind(b, x, ground[(x, z)] + 1, z), "oak_log")
            self.sound(b, ground, before)

    def test_the_river_neither_moves_nor_spills(self):
        for name, was, b, before, ground, changed in self.each(riverside, flat=True):
            self.sound(b, ground, before)
            for x in range(8):
                for z in range(N):
                    self.assertEqual(kind(b, x, 11, z), "water", name)

    def test_no_vine_is_left_without_its_wall(self):
        def make():
            b = world(lambda x, z: 12 if z > 24 else 20)
            for x in range(12, 36):
                for y in range(14, 20):
                    b.set(x, y, 25, "vine[north=true]")
            return b
        for name, was, b, before, ground, changed in self.each(make):
            self.sound(b, ground, before)

    def test_same_seed_same_land(self):
        for op in OPS.values():
            a, b = world(rough), world(rough)
            op(a, land.read(a), AREA)
            op(b, land.read(b), AREA)
            self.assertEqual(a.blocks, b.blocks)

    def test_a_desert_stays_a_desert(self):
        for name, was, b, before, ground, changed in self.each(lambda: world(rough, top="sand", under="sand", rock="sandstone")):
            seen = {kind(b, x, y, z) for (x, z), y in ground.items()}
            self.assertFalse(seen & {"grass_block", "dirt", "stone"}, (name, seen))
            self.sound(b, ground, before)

    def test_nothing_to_change_is_said(self):
        b = world()
        house(b, 10, 12, 10, 27, 27)
        for name, op in OPS.items():
            with self.assertRaisesRegex(ValueError, "building", msg=name):
                op(b, land.read(b), ((14, 14), (30, 30)))
            with self.assertRaisesRegex(ValueError, "area", msg=name):
                op(b, land.read(b), ((200, 200), (210, 210)))


class Smooth(Land):
    def test_it_takes_the_roughness_away(self):
        b = world(rough)
        ground = land.read(b)
        inside = [(x, z) for x in range(14, 34) for z in range(14, 34)]
        bumps = lambda: sum((ground[c] - ground[(c[0] + i, c[1] + j)]) ** 2 for c in inside for i, j in SIDE)
        before = bumps()
        land.smooth(b, ground, AREA)
        self.assertLess(bumps(), 0.5 * before)

    def test_steepest_lets_you_walk_up(self):
        b = world(lambda x, z: 12 if z > 24 else 19)
        ground = land.read(b)
        land.smooth(b, ground, AREA, steepest=1)
        way = [(x, z) for x in range(18, 30) for z in range(11, 37)]
        self.assertLessEqual(steps(ground, way), 1)

    def test_spikes_and_holes_go(self):
        b = world()
        b.fill(20, 13, 20, 20, 17, 20, "stone")
        b.fill(28, 9, 28, 28, 12, 28, AIR)
        ground = land.read(b)
        land.smooth(b, ground, AREA)
        self.assertLessEqual(steps(ground, AREA), 1)


class Hill(Land):
    def test_height_and_shape(self):
        b = world()
        ground = land.read(b)
        land.hill(b, ground, AREA, 10)
        self.assertIn(max(ground.values()), (21, 22, 23))
        x, z = max(ground, key=ground.get)
        self.assertTrue(16 <= x <= 31 and 16 <= z <= 31)
        corners = [ground[(10 + i, 10 + j)] - 12 for i in range(4) for j in range(4)]
        self.assertLessEqual(max(corners), 1)                               # round, not the box it was given
        self.assertEqual(kind(b, 12, ground[(12, 24)], 24), "grass_block")

    def test_sand_does_not_climb_a_green_hill(self):
        b = world()
        for x in range(20, 28):
            for z in range(20, 28):
                b.set(x, 12, z, "sand")
        ground = land.read(b)
        land.hill(b, ground, AREA, 9)
        self.assertEqual({kind(b, x, ground[(x, z)], z) for x in range(22, 26) for z in range(22, 26)} & {"sand"}, set())


class Dig(Land):
    def test_dry_hollow(self):
        b = world()
        ground = land.read(b)
        land.dig(b, ground, AREA, 5)
        self.assertIn(min(ground.values()), (6, 7, 8))
        self.assertFalse(ground.water)

    def test_a_puddle_stays(self):
        b = world()
        b.set(15, 12, 24, "water")
        ground = land.read(b)
        land.dig(b, ground, AREA, 6)
        self.sound(b, ground)

    def test_the_sugar_cane_of_the_neighbour_stays(self):
        b = riverside()
        b.set(9, 12, 20, "water")
        for y in (13, 14):
            b.set(10, y, 20, "sugar_cane")
        ground = land.read(b)
        land.hill(b, ground, ((11, 10), (37, 37)), 8)
        self.assertEqual(kind(b, 10, 14, 20), "sugar_cane")

    def test_beside_a_river_the_river_comes_in(self):
        b = riverside()
        ground = land.read(b)
        land.dig(b, ground, ((4, 12), (26, 36)), 6)
        new = [c for c in ground.water if c[0] >= 8]
        self.assertGreater(len(new), 60)
        self.assertEqual({ground.water[c] for c in new}, {11})
        self.assertFalse([c for c in new if kind(b, c[0], ground[c], c[1]) == "grass_block"])

    def test_a_lake_is_held_by_its_banks(self):
        b = world(lambda x, z: 12 + (x + z) // 24)
        ground = land.read(b)
        land.dig(b, ground, AREA, 6, water=True)
        self.assertGreater(len(ground.water), 100)
        self.assertEqual(len(set(ground.water.values())), 1)
        self.sound(b, ground)


    def test_the_river_fills_the_hollows_it_reaches(self):
        for seed in range(6):
            b = riverside()
            for x in range(9, 40):                                          # a dry ditch, lower than the river
                b.set(x, 12, 24, AIR)
                b.set(x, 11, 24, AIR)
                b.set(x, 10, 24, "grass_block")
            ground = land.read(b)
            land.dig(b, ground, ((4, 12), (26, 36)), 6, seed=seed)
            again = land.read(b)
            self.assertEqual(ground.water, again.water)

    def test_the_river_keeps_a_bank_before_a_ravine(self):
        for seed in range(6):
            b = riverside()
            b.fill(18, 5, 0, 24, 12, N - 1, AIR)                            # a ravine that goes on past the area
            b.fill(18, 4, 0, 24, 4, N - 1, "grass_block")
            ground = land.read(b)
            land.dig(b, ground, ((4, 12), (30, 36)), 7, seed=seed)
            self.sound(b, ground)
            self.assertGreater(len([c for c in ground.water if c[0] >= 8]), 30)
            self.assertFalse([c for c in ground.water if 18 <= c[0] <= 24])

    def test_a_lake_beside_a_river_has_its_level(self):
        for box in (((4, 12), (34, 36)), ((9, 12), (36, 36))):
            b = riverside()
            ground = land.read(b)
            land.dig(b, ground, box, 6, water=True)
            self.assertGreater(len([c for c in ground.water if c[0] >= 8]), 60)
            self.assertEqual(set(ground.water.values()), {11})
            self.sound(b, ground)


class Flatten(Land):
    def test_a_level_place_to_build(self):
        b = world(rough)
        ground = land.read(b)
        land.flatten(b, ground, AREA, 14)
        self.assertGreater(sum(ground[c] == 14 for c in AREA), 0.6 * len(AREA))
        middle = [(x, z) for x in range(17, 31) for z in range(17, 31)]
        self.assertEqual({ground[c] for c in middle}, {14})

    def test_its_own_height_moves_the_least_earth(self):
        b = world(lambda x, z: 12 if z > 16 else 20)
        ground = land.read(b)
        land.flatten(b, ground, AREA)
        self.assertEqual(ground[(24, 28)], 12)


class Cliff(Land):
    def face(self, ground, dx, dz):
        """How much rock face looks towards a side."""
        drops = (ground[(x, z)] - ground[(x + dx, z + dz)] for x, z in AREA)
        return sum(d for d in drops if d >= 3)

    def test_it_looks_the_way_asked(self):
        for facing, (dx, dz) in {"south": (0, 1), "north": (0, -1), "east": (1, 0), "west": (-1, 0)}.items():
            b = world()
            ground = land.read(b)
            land.cliff(b, ground, AREA, 10, facing=facing)
            faces = {(i, j): self.face(ground, i, j) for i, j in SIDE}
            self.assertGreater(faces.pop((dx, dz)), 2 * max(faces.values()), facing)
            self.assertGreaterEqual(max(ground[(x, z)] - ground[(x + dx, z + dz)] for x, z in AREA), 5)
            self.assertIn(max(ground.values()), range(20, 25))

    def test_the_face_is_rock_and_the_top_is_grass(self):
        b = world()
        ground = land.read(b)
        land.cliff(b, ground, AREA, 10, facing="south")
        faces = [kind(b, x, y, z) for x, z in AREA for y in range(ground.get((x, z + 1), 0) + 1, ground[(x, z)])
                 if ground[(x, z)] - ground[(x, z + 1)] >= 3]
        self.assertGreater(len(faces), 60)
        self.assertFalse(set(faces) & {"dirt", "grass_block", "sand"})
        tops = [kind(b, x, y, z) for (x, z), y in ground.items() if y >= 19]
        self.assertGreater(tops.count("grass_block"), 0.5 * len(tops))

    def test_a_slope_becomes_a_cliff_on_its_own_side(self):
        b = world(lambda x, z: 10 + max(0, min(12, (40 - x) // 2)))
        ground = land.read(b)
        land.cliff(b, ground, AREA)
        self.assertGreater(self.face(ground, 1, 0), 60)
        self.assertGreater(self.face(ground, 1, 0), 2 * self.face(ground, 0, 1))

    def test_flat_land_needs_a_side(self):
        b = world()
        with self.assertRaisesRegex(ValueError, "facing"):
            land.cliff(b, land.read(b), AREA, 8)


class Mountain(Land):
    SIZE = 72
    PLACE = ((4, 4), (67, 67))

    def rise(self, height=34, make=None, **how):
        b = make() if make else world(lambda x, z: 12, self.SIZE)
        ground = land.read(b)
        before = dict(ground)
        changed = land.mountain(b, ground, self.PLACE, height, **how)
        return b, before, ground, changed

    def test_it_is_as_high_as_asked_and_joins_the_land(self):
        b, before, ground, changed = self.rise()
        self.sound(b, ground, before)
        self.assertLessEqual(abs(max(ground.values()) - 12 - 34), 2)
        top = max(ground, key=ground.get)
        self.assertTrue(18 < top[0] < 54 and 18 < top[1] < 54, top)
        inside = land.columns(self.PLACE)
        self.assertTrue(changed <= inside)
        seam = [abs(ground[c] - ground[(c[0] + i, c[1] + j)]) for c in inside for i, j in SIDE if (c[0] + i, c[1] + j) not in inside]
        self.assertLessEqual(max(seam), 1)

    def test_valleys_lead_the_rain_down(self):
        """No closed hollow: from the limits you reach every place without going down."""
        for seed in (1, 2):
            b, before, ground, changed = self.rise(seed=seed)
            seen = {c for c in ground if c not in changed}
            todo = list(seen)
            while todo:
                x, z = todo.pop()
                for i, j in SIDE:
                    c = (x + i, z + j)
                    if c in ground and c not in seen and ground[c] >= ground[(x, z)]:
                        seen.add(c)
                        todo.append(c)
            self.assertGreater(len(seen), .985 * len(ground), seed)

    def test_ridges_and_valleys(self):
        """Walking around the summit you go up and down, over several ridges."""
        for seed in (1, 2, 3):
            b, before, ground, changed = self.rise(seed=seed)
            sx, sz = max(ground, key=ground.get)
            around = [ground[(int(sx + 13 * math.cos(a / 60 * math.pi)), int(sz + 13 * math.sin(a / 60 * math.pi)))] for a in range(120)]
            self.assertGreater(max(around) - min(around), 9, seed)
            turns, last, way = 0, around[0], 0
            for h in around:
                if abs(h - last) >= 3:
                    turns += way * (h - last) < 0
                    way, last = (1 if h > last else -1), h
                elif way * (h - last) > 0:
                    last = h
            self.assertGreaterEqual(turns, 5, seed)

    def test_grass_below_rock_on_the_faces_snow_above(self):
        b, before, ground, changed = self.rise(40)
        seen = {"low": [], "high": []}
        for c in changed:
            seen["low" if ground[c] < 12 + 8 else "high" if ground[c] > 12 + 32 else "middle"] = seen.get(
                "low" if ground[c] < 20 else "high" if ground[c] > 44 else "middle", []) + [kind(b, c[0], ground[c], c[1])]
        self.assertGreater(seen["low"].count("grass_block"), .6 * len(seen["low"]))
        self.assertNotIn("snow_block", seen["low"])
        self.assertNotIn("grass_block", seen["high"])
        self.assertGreater(seen["high"].count("snow_block"), .3 * len(seen["high"]))
        self.assertGreater(sum(n in land.ROCK for n in seen["middle"]), .2 * len(seen["middle"]))
        for (x, y, z), s in b:                                               # grass under snow is white in the game
            if "grass_block" in s:
                self.assertEqual("snowy=true" in s, kind(b, x, y + 1, z) == "snow", (x, y, z))

    def test_snow_is_a_choice(self):
        white = lambda b: [p[1] for p, s in b if "snow" in s.partition("[")[0]]
        self.assertFalse(white(self.rise(40, snow=False)[0]))
        self.assertGreater(min(white(self.rise(40, snow=30)[0])), 22)
        self.assertTrue(white(self.rise(16, snow=True)[0]))
        self.assertFalse(white(self.rise(14)[0]))                            # too low for snow by itself
        sand = lambda: world(lambda x, z: 12, self.SIZE, "sand", "sand", "sandstone")
        self.assertFalse(white(self.rise(40, sand)[0]))

    def test_a_village_stays_in_its_valley(self):
        def make():
            b = world(lambda x, z: 12, self.SIZE)
            house(b, 34, 12, 34)
            b.fill(12, 4, 40, 19, 9, 47, "stone_bricks")                      # and a cellar under the grass
            b.fill(13, 5, 41, 18, 8, 46, AIR)
            b.set(15, 5, 43, "chest")
            return b
        for seed in (0, 1, 2):
            was = make()
            b, before, ground, changed = self.rise(make=make, seed=seed)
            self.sound(b, ground, before)
            self.assertGreater(max(ground.values()), 30)
            for p in set(was.blocks) | set(b.blocks):
                if 32 <= p[0] <= 44 and 32 <= p[2] <= 43:                    # the house and two blocks around
                    self.assertEqual(was.get(*p), b.get(*p), p)
            for p, s in was:
                if "stone_bricks" in s or "chest" in s:
                    self.assertEqual(b.get(*p), s, p)
            self.assertGreaterEqual(min(ground[(x, z)] for x in range(12, 20) for z in range(40, 48)), 10)

    def test_it_needs_room(self):
        b = world()
        with self.assertRaisesRegex(ValueError, "room"):
            land.mountain(b, land.read(b), ((10, 10), (18, 40)))
        with_house = world()
        house(with_house, 20, 12, 20)
        untouched = dict(with_house.blocks)
        with self.assertRaisesRegex(ValueError, "room"):
            land.mountain(with_house, land.read(with_house), AREA)
        self.assertEqual(with_house.blocks, untouched)
        with self.assertRaises(ValueError):
            land.mountain(b, land.read(b), AREA, 0)
        ground = land.read(b)
        land.mountain(b, ground, AREA)                                       # its own height: what the place allows
        self.assertTrue(8 <= max(ground.values()) - 12 <= 24)


def sea(size=64, bed=5, level=14):
    b = world(lambda x, z: bed, size, "gravel", "stone")
    for x in range(size):
        for z in range(size):
            for y in range(bed + 1, level + 1):
                b.set(x, y, z, "water")
    return b


class Island(Land):
    PLACE = ((6, 6), (57, 57))

    def emerge(self, height=12, make=sea, **how):
        b = make()
        ground = land.read(b)
        before = dict(ground)
        changed = land.island(b, ground, self.PLACE, height, **how)
        return b, before, ground, changed

    def test_it_stands_out_of_the_sea(self):
        for height in (5, 12, 26):
            for seed in (1, 2):
                b, before, ground, changed = self.emerge(height, seed=seed)
                self.sound(b, ground, before)
                dry = [c for c in ground if c not in ground.water]
                self.assertGreater(len(dry), 500)
                self.assertLessEqual(abs(max(ground.values()) - 14 - height), 2)
                self.assertTrue(set(dry) <= changed <= land.columns(self.PLACE))
                self.assertTrue(all(8 <= x <= 55 and 8 <= z <= 55 for x, z in dry))     # water all around
                self.assertEqual(set(ground.water.values()), {14})

    def shore(self, ground):
        return [c for c in ground if c not in ground.water and any((c[0] + i, c[1] + j) in ground.water for i, j in SIDE)]

    def test_beaches_and_rocky_coasts(self):
        low = high = 0
        for seed in (1, 2, 3):
            b, before, ground, changed = self.emerge(16, seed=seed)
            for c in self.shore(ground):
                if ground[c] <= 15:
                    low += kind(b, c[0], ground[c], c[1]) == "sand"
                elif ground[c] >= 17:
                    high += 1
        self.assertGreater(low, 120)
        self.assertGreater(high, 25)

    def test_green_inside_and_shallow_water_around(self):
        b, before, ground, changed = self.emerge(12)
        dry = [c for c in ground if c not in ground.water]
        self.assertGreater(sum(kind(b, x, ground[(x, z)], z) == "grass_block" for x, z in dry), .4 * len(dry))
        shallow = [c for c in changed if c in ground.water and ground[c] >= 11]
        self.assertGreater(len(shallow), 100)
        self.assertTrue({kind(b, x, ground[(x, z)], z) for x, z in shallow} & {"sand"})
        self.assertFalse({kind(b, x, y, z) for (x, z), y in ground.items() if (x, z) in ground.water} & {"grass_block", "dirt_path"})

    def test_sea_plants_are_cut_to_the_water_left(self):
        def make():
            b = sea()
            for x in range(8, 56, 3):
                for z in range(8, 56, 3):
                    for y in range(6, 12):
                        b.set(x, y, z, "kelp_plant")
                    b.set(x, 12, z, "kelp[age=20]")
                    b.set(x + 1, 6, z, "tall_seagrass[half=lower]")
                    b.set(x + 1, 7, z, "tall_seagrass[half=upper]")
            return b
        b, before, ground, changed = self.emerge(make=make)
        self.sound(b, ground, before)
        left = 0
        for (x, y, z), s in b:
            above = kind(b, x, y + 1, z)
            if s.endswith("kelp_plant"):
                left += 1
                self.assertIn(above, ("kelp", "kelp_plant"))
            elif "half=lower" in s:
                self.assertEqual(above, "tall_seagrass")
            if "kelp" in s or "seagrass" in s:
                self.assertLessEqual(y, 14)
        self.assertGreater(left, 100)

    def test_a_river_keeps_running_on_both_sides(self):
        b = sea(48, 9, 14)
        for x in range(48):
            for z in range(48):
                if x < 12 or x > 35:
                    for y in range(10, 15):
                        b.set(x, y, z, "dirt" if y < 14 else "grass_block")
        ground = land.read(b)
        before = dict(ground)
        land.island(b, ground, ((8, 8), (40, 40)), 4)
        self.sound(b, ground, before)
        for z in range(48):
            self.assertIn((12, z), ground.water)
            self.assertIn((35, z), ground.water)
        self.assertNotIn((24, 24), ground.water)

    def test_it_needs_water(self):
        b = world()
        with self.assertRaisesRegex(ValueError, "water"):
            land.island(b, land.read(b), AREA)

    def test_small_waters_make_an_island_or_say_no(self):
        made = 0
        for size in range(9, 24):
            for seed in range(3):
                b = sea(size + 4)
                ground = land.read(b)
                try:
                    land.island(b, ground, ((2, 2), (size + 1, size + 1)), 4, seed)
                except ValueError as e:
                    self.assertIn("water", str(e))
                    continue
                made += 1
                self.sound(b, ground)
                self.assertTrue([c for c in ground if c not in ground.water])
        self.assertGreater(made, 12)

    def test_an_empty_sea_to_start_from(self):
        b = Build("isles")
        ground = land.sea(b, ((0, 0), (63, 63)), 62, 12, seed=4)
        self.assertEqual(dict(ground), dict(land.read(b)))
        self.assertEqual(ground.water, {(x, z): 62 for x in range(64) for z in range(64)})
        self.assertTrue(8 <= 62 - max(ground.values()) and 62 - min(ground.values()) <= 16)
        land.island(b, ground, self.PLACE, 12)
        self.sound(b, ground)

    def test_same_seed_same_island(self):
        self.assertEqual(self.emerge(seed=3)[0].blocks, self.emerge(seed=3)[0].blocks)


class Mending(unittest.TestCase):
    def test_a_whole_curtain_of_vines_goes_with_its_wall(self):
        b = Build("vines")
        b.fill(0, 0, 0, 4, 0, 4, "stone")
        for y in range(3, 9):
            b.set(2, y, 2, "vine[north=true]")
        self.assertEqual(physics.mend(b), 6)
        self.assertEqual([str(t) for t in physics.troubles(b)], [])


class WithNature(Land):
    def test_the_ground_read_serves_the_tools_of_nature(self):
        b = world(rough)
        ground = land.read(b)
        changed = land.hill(b, ground, AREA, 8)
        nature.undergrowth(b, {c: ground[c] for c in changed}, 0.3)
        nature.boulders(b, 24, 40, ground, 2.0)
        self.assertGreater(sum("short_grass" in s for _, s in b), 20)


if __name__ == "__main__":
    unittest.main()
