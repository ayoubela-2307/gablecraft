"""Changing land that is already there: hills, cliffs, hollows, gentle slopes, and the seams around them."""
import math
import unittest
from collections import Counter

import _paths  # noqa: F401  (puts scripts/ on the path)
from mcbuild import Build, caves, land, light, nature, physics
from mcbuild.noise import hash01, value_noise3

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
    def test_a_pebble_of_a_trail_is_not_a_building(self):
        b = world()
        b.set(10, 13, 10, "mossy_cobblestone_slab[type=bottom]")                # as nature.trail lays them
        b.set(30, 13, 30, "stone_bricks")
        b.set(31, 13, 30, "mossy_cobblestone_slab[type=bottom]")                # the foot of a wall
        ground = land.read(b)
        self.assertEqual(ground.built, {(30, 30), (31, 30)})
        land.hill(b, ground, ((2, 2), (22, 22)), 5)
        self.assertGreater(ground[(10, 10)], 13)
        self.assertEqual(kind(b, 10, ground[(10, 10)] + 1, 10), "mossy_cobblestone_slab")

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
    "canyon": lambda b, g, a: land.canyon(b, g, a, 7),
    "waterfall": lambda b, g, a: land.waterfall(b, g, a, 7, facing="south"),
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
                if not flat or name in ("hill", "dig", "lake", "cliff", "mountain", "canyon", "waterfall"):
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
        for name in ("hill", "dig", "smooth", "cliff", "flatten", "mountain", "canyon", "waterfall"):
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
        for name, was, b, before, ground, changed in self.each(make, but=("mountain", "canyon", "waterfall")):      # see theirs: they need more room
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
        for name, was, b, before, ground, changed in self.each(make, flat=True, but=("mountain", "canyon", "waterfall")):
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
            self.assertGreater(left, 0 if name in ("lake", "cliff", "mountain", "waterfall") else 40, name)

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

    def test_ore_is_never_the_rock_of_the_place(self):
        """A copy from a server that hides its ores is full of false ones."""
        fakes = ("raw_gold_block", "raw_iron_block", "ancient_debris", "infested_stone", "diamond_ore", "nether_quartz_ore")
        b = world(rough)
        for (x, y, z), s in list(b.blocks.items()):
            if s == "minecraft:stone" and hash01(x, y, z, 5) < .9:
                b.blocks[(x, y, z)] = "minecraft:" + fakes[int(hash01(x, y, z, 6) * 2.99 if hash01(x, y, z, 7) < .8 else 3 + hash01(x, y, z, 6) * 2.99)]
        ground = land.read(b)
        self.assertEqual(land._look(b, ground, set(ground)).rock, "minecraft:stone")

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


class Canyon(Land):
    SIZE = 72
    PLACE = ((4, 14), (67, 57))

    def cut(self, depth=15, make=None, place=None, **how):
        b = make() if make else world(lambda x, z: 26, self.SIZE)
        ground = land.read(b)
        before = dict(ground)
        changed = land.canyon(b, ground, place or self.PLACE, depth, **how)
        return b, before, ground, changed

    def walk(self, ground, start):
        """The columns reached on foot, a block up or down at a time."""
        seen, todo = set(start), list(start)
        while todo:
            x, z = todo.pop()
            for i, j in SIDE:
                c = (x + i, z + j)
                if c in ground and c not in seen and c not in ground.water and abs(ground[c] - ground[(x, z)]) <= 1:
                    seen.add(c)
                    todo.append(c)
        return seen

    def test_you_walk_through_it(self):
        for seed in (0, 1, 2):
            b, before, ground, changed = self.cut(seed=seed)
            self.sound(b, ground, before)
            low = min(ground.values())
            self.assertLessEqual(abs(26 - 15 - low), 1)
            floor = {c for c in ground if ground[c] <= low + 2}
            self.assertGreater(max(x for x, z in floor) - min(x for x, z in floor), 24)
            reached = self.walk(ground, [c for c in ground if c not in changed])
            self.assertGreater(len(floor & reached), .85 * len(floor), seed)

    def test_it_winds_between_steep_walls(self):
        for seed in (0, 1, 2):
            b, before, ground, changed = self.cut(seed=seed)
            low = min(ground.values())
            middle = [sum(zs) / len(zs) for zs in ([z for z in range(self.SIZE) if ground[(x, z)] <= low + 2] for x in range(self.SIZE)) if zs]
            self.assertGreater(max(middle) - min(middle), 5, seed)
            steep = sum(ground[(x, z)] - min(ground[(x + i, z + j)] for i, j in SIDE) >= 3 for x, z in changed)
            self.assertGreater(steep, 100)

    def test_the_rock_lies_in_layers(self):
        for tops, wanted in ((("grass_block", "dirt", "stone"), land.ROCK), (("red_sand", "red_sand", "red_sandstone"), {"terracotta", "orange_terracotta"})):
            b, before, ground, changed = self.cut(make=lambda: world(lambda x, z: 26, self.SIZE, *tops))
            layers = {}
            for x, z in changed:
                for i, j in SIDE:
                    for y in range(ground[(x, z)] + 1, ground[(x + i, z + j)] - 3):
                        layers.setdefault(y, []).append(kind(b, x + i, y, z + j))
            main = {y: max(set(row), key=row.count) for y, row in layers.items() if len(row) > 20}
            self.assertGreaterEqual(len(set(main.values())), 2)
            self.assertGreater(sum(layers[y].count(n) for y, n in main.items()), .5 * sum(len(layers[y]) for y in main))
            self.assertTrue({n for row in layers.values() for n in row} & wanted)

    def test_a_stream_at_the_bottom(self):
        b, before, ground, changed = self.cut(water=True)
        self.sound(b, ground, before)
        self.assertGreater(len(ground.water), 50)
        self.assertEqual(len(set(ground.water.values())), 1)
        reached = self.walk(ground, [c for c in ground if c not in changed])
        low = next(iter(ground.water.values()))
        self.assertGreater(len([c for c in reached if ground[c] <= low + 2]), 60)

    def test_it_opens_on_lower_land(self):
        b, before, ground, changed = self.cut(12, lambda: world(lambda x, z: 26 if x < 54 else 13, self.SIZE))
        self.sound(b, ground, before)
        self.assertLessEqual(min(ground[(50, z)] for z in range(14, 58)), 16)

    def test_along_a_path_of_your_own(self):
        b, before, ground, changed = self.cut(12, place=((2, 2), (69, 69)), path=((8, 8), (30, 50), (62, 60)), width=14)
        self.sound(b, ground, before)
        self.assertLessEqual(ground[(30, 48)], 26 - 8)
        self.assertEqual(ground[(60, 12)], 26)

    def test_a_house_and_a_cellar_beside_it_stay(self):
        def make():
            b = world(lambda x, z: 26, self.SIZE)
            house(b, 32, 26, 16)
            b.fill(20, 15, 46, 27, 22, 53, "stone_bricks")                   # and a cellar under the grass
            b.fill(21, 16, 47, 26, 21, 52, AIR)
            b.set(23, 16, 49, "chest")
            return b
        for seed in (0, 1, 2):
            was = make()
            b, before, ground, changed = self.cut(10, make, seed=seed)
            self.sound(b, ground, before)
            self.assertLessEqual(min(ground.values()), 18)
            for p in set(was.blocks) | set(b.blocks):
                if 30 <= p[0] <= 42 and 14 <= p[2] <= 25:                    # the house and two blocks around
                    self.assertEqual(was.get(*p), b.get(*p), p)
            for p, s in was:
                if "stone_bricks" in s or "chest" in s:
                    self.assertEqual(b.get(*p), s, p)
            self.assertGreaterEqual(min(ground[(x, z)] for x in range(20, 28) for z in range(46, 54)), 23)

    def test_it_needs_room(self):
        b = world()
        with self.assertRaisesRegex(ValueError, "room"):
            land.canyon(b, land.read(b), ((10, 10), (16, 20)))
        with self.assertRaises(ValueError):
            land.canyon(b, land.read(b), AREA, 0)

    def test_a_refusal_changes_nothing(self):
        """Nor do a cave, an arch or a waterfall that find no room."""
        b = world(rough)
        house(b, 20, 14, 20)
        oak(b, 16, rough(16, 30) + 1, 30)
        untouched = dict(b.blocks)
        ground = land.read(b)
        before = dict(ground)
        small = ((16, 16), (32, 31))
        for tool in (lambda: land.canyon(b, ground, AREA, 7), lambda: land.waterfall(b, ground, AREA, 7, facing="south"),
                     lambda: land.cave(b, ground, small), lambda: land.arch(b, ground, small),
                     lambda: land.arch(b, ground, ((3, 3), (44, 16)), 4), lambda: land.cave(b, ground, AREA)):
            with self.assertRaisesRegex(ValueError, "room|deep"):
                tool()
            self.assertEqual(b.blocks, untouched)
            self.assertEqual(dict(ground), before)


def hillside(top="grass_block", under="dirt", rock="stone"):
    return world(lambda x, z: 14 if z < 18 else min(38, 14 + 3 * (z - 18)), 56, top, under, rock)


class Cave(Land):
    PLACE = ((3, 8), (52, 52))

    def dig(self, make=hillside, place=None, **how):
        b = make()
        was = dict(b.blocks)
        ground = land.read(b)
        before = dict(ground)
        changed = land.cave(b, ground, place or self.PLACE, **how)
        hollow = {p for p, s in was.items() if land._kind(s) == land.EARTH and land._kind(b.get(*p)) in (land.NONE, land.PLANT)}
        return b, was, before, ground, changed, hollow

    def floor(self, b, hollow):
        open_ = lambda p: land._kind(b.get(*p)) in (land.NONE, land.PLANT) and "dripstone" not in b.get(*p) and "azalea" not in b.get(*p)
        return {p for p in hollow if open_(p) and not open_((p[0], p[1] - 1, p[2])) and open_((p[0], p[1] + 1, p[2]))}, open_

    def reached(self, b, ground, before, hollow):
        floor, open_ = self.floor(b, hollow)
        stand = lambda p: open_(p) and open_((p[0], p[1] + 1, p[2])) and not open_((p[0], p[1] - 1, p[2]))
        start = [(x, y + 1, z) for (x, z), y in ground.items() if before[(x, z)] == y]
        seen, todo = set(start), start[:]
        while todo:
            x, y, z = todo.pop()
            for i, j in SIDE:
                for k in (0, 1, -1):
                    p = (x + i, y + k, z + j)
                    if p not in seen and (p[0], p[2]) in ground and stand(p):
                        seen.add(p)
                        todo.append(p)
        return floor, floor & seen

    def test_you_walk_in(self):
        for make in (hillside, lambda: world(lambda x, z: 34, 56)):
            for seed in (0, 1, 2):
                b, was, before, ground, changed, hollow = self.dig(make, seed=seed)
                self.sound(b, ground, before)
                floor, reached = self.reached(b, ground, before, hollow)
                self.assertGreater(len(floor), 150)
                self.assertGreater(len(reached), .85 * len(floor), seed)
                self.assertTrue({(p[0], p[2]) for p in hollow} <= changed)

    def test_the_land_above_does_not_move(self):
        b, was, before, ground, changed, hollow = self.dig()
        moved = {c for c in ground if ground[c] != before[c]}
        under = {(x, z) for x, y, z in hollow}
        self.assertTrue(moved)                                               # the way in
        self.assertLess(len(moved), .4 * len(under))
        for x, z in under - moved:
            for y in range(before[(x, z)] - 3, before[(x, z)] + 1):
                self.assertEqual(b.get(x, y, z), was[(x, y, z)])

    def test_it_opens_at_its_way_in_and_nowhere_else(self):
        """A valley crosses the hill above it."""
        for valley in (20, 24):
            make = lambda: world(lambda x, z: valley if 27 <= z <= 33 else 14 if z < 18 else min(38, 14 + 3 * (z - 18)), 56)
            for seed in (0, 1, 2, 3):
                b, was, before, ground, changed, hollow = self.dig(make, seed=seed)
                self.sound(b, ground, before)
                moved = {c for c in ground if ground[c] != before[c]}
                todo, one = [min(moved)], {min(moved)}
                while todo:
                    x, z = todo.pop()
                    near = {(x + i, z + j) for i in (-1, 0, 1) for j in (-1, 0, 1)} & moved - one
                    one |= near
                    todo += near
                self.assertEqual(moved, one, (valley, seed))
                floor, reached = self.reached(b, ground, before, hollow)
                self.assertGreater(len(reached), .85 * len(floor), (valley, seed))

    def test_no_chamber_is_cut_off(self):
        """The tunnel of a side chamber met the way in, at another height, and the rubble between them closed it."""
        flat = lambda seed: world(lambda x, z: 30, 56)
        bumpy = lambda seed: world(lambda x, z: 28 + int(7 * value_noise3(x, 1, z, 9, seed)), 56)
        for make, seed in ((flat, 100), (bumpy, 3), (bumpy, 5), (bumpy, 6)):
            b, was, before, ground, changed, hollow = self.dig(lambda: make(seed), seed=seed)
            floor, reached = self.reached(b, ground, before, hollow)
            self.assertGreater(len(reached), .93 * len(floor), seed)

    def test_a_high_place_in_the_tunnel_does_not_come_out(self):
        b = world(lambda x, z: 30, 56)
        rock = caves._Rock(b, land.read(b), land.columns(((3, 3), (52, 52))))
        way = [caves._Blob(x, 24, max(17, 37 - x), 13 if x == 38 else 5, 2.6, True) for x in range(6, 46)]
        low, high, open_ = caves._dig_out(rock, way, 0)
        self.assertTrue(open_)
        self.assertLess(max(x for x, z in open_), 24)
        self.assertGreaterEqual(high[(38, 24)] - low[(38, 24)], 4)
        b.fill(40, 21, 25, 40, 30, 25, AIR)                                  # nor does it under a hole in the ground
        rock = caves._Rock(b, land.read(b), land.columns(((3, 3), (52, 52))))
        self.assertNotIn((40, 25), caves._dig_out(rock, way, 0)[2])

    def test_no_dark_corner(self):
        """Monsters appear at light 0."""
        for lush in (False, True):
            b, was, before, ground, changed, hollow = self.dig(lush=lush)
            floor, open_ = self.floor(b, hollow)
            lights = light.levels(b)
            covered = [p for p in floor if ground[(p[0], p[2])] > p[1] and land._kind(b.get(p[0], p[1] - 1, p[2])) == land.EARTH]
            self.assertEqual([p for p in covered if not lights.get(p)], [])
        b, was, before, ground, changed, hollow = self.dig(lit=False)
        self.assertFalse([s for p, s in b if "lichen" in s])

    def test_what_hangs_and_what_grows_holds(self):
        for lush in (False, True):
            b, was, before, ground, changed, hollow = self.dig(lush=lush, seed=3)
            solid = lambda x, y, z: land._kind(b.get(x, y, z)) == land.EARTH
            seen = {}
            for (x, y, z), s in b:
                n = kind(b, x, y, z)
                seen[n] = seen.get(n, 0) + 1
                if n == "pointed_dripstone":
                    k = 1 if "direction=down" in s else -1
                    self.assertTrue(solid(x, y + k, z) or kind(b, x, y + k, z) == n)
                elif n.startswith("cave_vines"):
                    self.assertTrue(solid(x, y + 1, z) or kind(b, x, y + 1, z) == "cave_vines_plant")
                    self.assertEqual(n == "cave_vines", not kind(b, x, y - 1, z).startswith("cave_vines"))
                elif n == "glow_lichen":
                    side = next(k for k in physics.SIDES if f"{k}=true" in s)
                    i, k, j = physics.SIDES[side]
                    self.assertTrue(solid(x + i, y + k, z + j), (x, y, z))
                elif n in ("azalea", "flowering_azalea", "moss_carpet"):
                    self.assertTrue(solid(x, y - 1, z))
                elif n == "spore_blossom":
                    self.assertTrue(solid(x, y + 1, z))
            self.assertTrue({"moss_block", "cave_vines"} <= set(seen) if lush else "pointed_dripstone" in seen, seen)

    def test_sand_does_not_come_down(self):
        b, was, before, ground, changed, hollow = self.dig(lambda: hillside("sand", "sand", "sandstone"))
        self.sound(b, ground, before)

    def test_over_an_underground_lake(self):
        def make():
            b = hillside()
            b.fill(4, 6, 20, 51, 13, 51, "water")                            # right under the floor of the cave
            return b
        for seed in (0, 1, 2):
            b, was, before, ground, changed, hollow = self.dig(make, seed=seed)
            self.assertEqual([str(t) for t in physics.troubles(b)], [])

    def test_neither_under_a_house_nor_into_the_water(self):
        def make():
            b = hillside()
            house(b, 24, 38, 32)
            for x in range(6, 14):
                for z in range(30, 40):
                    for y in range(20, 38):
                        if y < b_top(x, z):
                            b.set(x, y, z, "water")
            return b
        b_top = lambda x, z: min(38, 14 + 3 * (z - 18))
        for seed in (0, 1, 2):
            b, was, before, ground, changed, hollow = self.dig(make, seed=seed)
            for x, y, z in hollow:
                self.assertFalse(22 <= x <= 34 and 30 <= z <= 41)
                for i, k, j in physics.SIDES.values():
                    self.assertNotIn("water", b.get(x + i, y + k, z + j))
            self.assertEqual([str(t) for t in physics.troubles(b) if "flow" in t.kind], [])

    def test_it_needs_room(self):
        b = world(lambda x, z: 7)
        with self.assertRaisesRegex(ValueError, "deep"):
            land.cave(b, land.read(b), AREA)
        b = hillside()
        with self.assertRaisesRegex(ValueError, "room"):
            land.cave(b, land.read(b), ((10, 10), (16, 16)))

    def test_same_seed_same_cave(self):
        self.assertEqual(self.dig(seed=5)[0].blocks, self.dig(seed=5)[0].blocks)


class Arch(Land):
    PLACE = ((6, 24), (57, 39))

    def raise_(self, height=17, make=lambda: world(size=64), place=None, **how):
        b = make()
        was = dict(b.blocks)
        ground = land.read(b)
        changed = land.arch(b, ground, place or self.PLACE, height, **how)
        again = land.read(b)
        self.assertEqual((dict(ground), ground.water), (dict(again), again.water))
        self.assertEqual([str(t) for t in physics.troubles(b)], [])
        new = {p for p, s in b if was.get(p) != s and land._kind(s) == land.EARTH}
        self.assertTrue({(p[0], p[2]) for p in new} <= changed <= land.columns(place or self.PLACE))
        return b, was, ground, new

    def test_two_legs_and_a_way_under(self):
        for seed in (0, 1, 2):
            b, was, ground, new = self.raise_(seed=seed)
            top = max(y for x, y, z in new)
            self.assertLessEqual(abs(top - 12 - 17), 2)
            for x in range(27, 37):                                          # nothing in the way in the middle
                self.assertFalse([p for p in new if p[0] == x and 13 <= p[1] <= 18], (seed, x))
            crown = [sum((x, y, z) in new for y in range(13, top + 1)) for x in range(28, 36) for z in range(24, 40)]
            self.assertGreaterEqual(max(crown), 2)
            for side in (range(6, 24), range(40, 58)):
                self.assertTrue([p for p in new if p[0] in side and p[1] == 13])
            seen = {next(p for p in new if p[1] == 13)}                      # in one piece
            todo = list(seen)
            while todo:
                x, y, z = todo.pop()
                for i, k, j in physics.SIDES.values():
                    p = (x + i, y + k, z + j)
                    if p in new and p not in seen:
                        seen.add(p)
                        todo.append(p)
            self.assertGreater(len(seen), .99 * len({p for p in new if p[1] >= 13}))

    def test_grass_on_top_rock_below(self):
        b, was, ground, new = self.raise_()
        names = [kind(b, *p) for p in new]
        self.assertGreater(names.count("grass_block"), 20)
        self.assertGreater(sum(n in land.ROCK for n in names), .7 * len(names))
        b, was, ground, new = self.raise_(make=lambda: world(size=64, top="sand", under="sand", rock="sandstone"))
        self.assertFalse({kind(b, *p) for p in new} & {"grass_block", "dirt", "stone"})

    def test_from_the_bed_of_the_sea(self):
        b, was, ground, new = self.raise_(12, sea)
        self.assertLessEqual(abs(max(y for x, y, z in new) - 14 - 12), 2)
        for x in range(28, 36):
            for z in range(24, 40):
                self.assertEqual(kind(b, x, 14, z), "water")

    def test_any_length_and_nothing_below_the_file(self):
        shallow = lambda: world(lambda x, z: 1, 64, "sand", "sand")
        for long in range(20, 50, 3):
            b, was, ground, new = self.raise_(None, shallow, ((6, 24), (6 + long, 36)), seed=long)
            self.assertGreaterEqual(min(y for x, y, z in b.blocks), 0)

    def test_out_at_sea_it_is_as_green_as_the_coast(self):
        def make(top="grass_block", under="dirt"):
            b = world(lambda x, z: 20 if z < 14 else 5, 64, "sand", "sand")
            for x in range(64):
                for z in range(64):
                    if z < 14:
                        b.set(x, 20, z, top)
                        b.fill(x, 17, z, x, 19, z, under)
                    else:
                        b.fill(x, 6, z, x, 14, z, "water")
            return b
        tops = lambda b, new: Counter(kind(b, x, max(y for a, y, c in new if (a, c) == (x, z)), z) for x, z in {(p[0], p[2]) for p in new})
        b, was, ground, new = self.raise_(14, make, ((6, 40), (57, 58)))
        seen = tops(b, new)
        self.assertGreater(seen["grass_block"], 40)
        self.assertFalse(seen["sand"])
        b, was, ground, new = self.raise_(14, lambda: make("sand", "sand"), ((6, 40), (57, 58)))
        self.assertFalse(tops(b, new)["grass_block"])                        # and off a desert it stays bare

    def test_no_sea_plant_is_cut_in_two(self):
        def make():
            b = sea()
            for x in range(64):
                for z in range(20, 44):
                    if (x + z) % 2:
                        b.set(x, 6, z, "tall_seagrass[half=lower]")
                        b.set(x, 7, z, "tall_seagrass[half=upper]")
                    else:
                        for y in range(6, 12):
                            b.set(x, y, z, "kelp_plant")
                        b.set(x, 12, z, "kelp[age=20]")
            return b
        for seed in (0, 1, 2):
            b, was, ground, new = self.raise_(12, make, seed=seed)
            for (x, y, z), s in b:
                if "half=lower" in s:
                    self.assertIn("half=upper", b.get(x, y + 1, z))
                elif "half=upper" in s:
                    self.assertIn("half=lower", b.get(x, y - 1, z))
                elif s.endswith("kelp_plant"):
                    self.assertIn("kelp", b.get(x, y + 1, z))
                if "kelp" in s:
                    self.assertTrue("kelp" in b.get(x, y - 1, z) or land._kind(b.get(x, y - 1, z)) == land.EARTH)

    def test_not_through_a_house(self):
        def make():
            b = world(size=64)
            house(b, 28, 12, 28)
            return b
        with self.assertRaisesRegex(ValueError, "room"):
            self.raise_(make=make, place=((22, 24), (42, 39)))
        b, was, ground, new = self.raise_(None, make, ((6, 10), (57, 50)))   # with room beside the house it goes beside
        self.assertFalse([p for p in new if 26 <= p[0] <= 38 and 26 <= p[2] <= 37])

    def test_it_needs_room(self):
        b = world()
        with self.assertRaisesRegex(ValueError, "room"):
            land.arch(b, land.read(b), ((10, 10), (18, 14)))


class Waterfall(Land):
    SIZE = 80
    PLACE = ((6, 10), (73, 69))

    def pour(self, height=13, make=None, place=None, facing="south", **how):
        b = make() if make else world(lambda x, z: 16 + round(1.4 * math.sin(x / 9) * math.cos(z / 8)), self.SIZE)
        ground = land.read(b)
        before = dict(ground)
        changed = land.waterfall(b, ground, place or self.PLACE, height, facing=facing, **how)
        return b, before, ground, changed

    def falls(self, b):
        """{column: (lowest, highest)} of the water that falls."""
        out = {}
        for (x, y, z), s in b:
            if s == "minecraft:water[level=8]":
                low, high = out.get((x, z), (y, y))
                out[(x, z)] = min(low, y), max(high, y)
        return out

    def pool(self, b, ground):
        """The still water where it lands."""
        falls = self.falls(b)
        level = min(low for low, _ in falls.values()) - 1
        return {c for c, y in ground.water.items() if y == level} | set(falls), level

    def test_it_drops_straight_into_a_pool(self):
        for seed in (0, 1, 2, 3):
            b, before, ground, changed = self.pour(seed=seed)
            self.sound(b, ground, before)
            falls = self.falls(b)
            self.assertIn(len(falls), range(2, 7), seed)
            pool, level = self.pool(b, ground)
            self.assertGreater(len(pool), 45, seed)
            for (x, z), (low, high) in falls.items():
                self.assertEqual(low, level + 1)                            # one drop, from the lip to the pool
                self.assertGreaterEqual(high - low, 9)
                self.assertEqual({b.get(x, y, z) for y in range(low, high + 1)}, {"minecraft:water[level=8]"})
                self.assertIn(b.get(x, level, z), ("minecraft:water", "minecraft:water[level=0]"))
                self.assertIn("water", b.get(x, high + 1, z))
            self.assertTrue(all(ground.water.get(c, level) <= level for c in changed if c not in falls and c in pool))
            above = {c for c, y in ground.water.items() if y > level and c not in falls}
            self.assertGreater(len(above), 10, seed)                        # the stream it comes from

    def test_it_looks_the_way_asked(self):
        for facing, (i, j) in land.FACING.items():
            b, before, ground, changed = self.pour(facing=facing, make=lambda: world(lambda x, z: 16, self.SIZE), place=((6, 6), (73, 73)))
            falls, (pool, level) = self.falls(b), self.pool(b, ground)
            stream = [c for c, y in ground.water.items() if c not in pool]
            along = lambda cells: sum(x * i + z * j for x, z in cells) / len(cells)
            self.assertGreater(along(pool), along(falls) + 1, facing)
            self.assertGreater(along(falls), along(stream) + 1, facing)

    def test_the_cliff_is_a_curve_of_rock_with_grass_on_top(self):
        for seed in (0, 1, 2):
            b, before, ground, changed = self.pour(seed=seed)
            wall = {c for c in changed if c not in ground.water and ground[c] - min(ground[(c[0] + i, c[1] + j)] for i, j in SIDE) >= 4}
            self.assertGreater(len(wall), 40)
            self.assertGreater(max(z for x, z in wall) - min(z for x, z in wall), 8, seed)     # no straight wall
            seen = Counter(kind(b, x, y, z) for x, z in wall for y in range(min(ground[(x + i, z + j)] for i, j in SIDE) + 2, ground[(x, z)]))
            self.assertFalse(set(seen) - land.ROCK, seen)
            self.assertGreater(len(seen), 2)
            tops = [kind(b, x, ground[(x, z)], z) for x, z in changed if ground[(x, z)] >= 26 and (x, z) not in ground.water]
            self.assertGreater(tops.count("grass_block"), .7 * len(tops), seed)

    def test_you_walk_from_the_pool_to_the_top_of_the_fall(self):
        for seed in range(5):
            b, before, ground, changed = self.pour(seed=seed)
            pool, level = self.pool(b, ground)
            beside = lambda cells: {(x + i, z + j) for x, z in cells for i, j in SIDE} - set(ground.water)
            stream = {c for c, y in ground.water.items() if y > level and c not in pool}
            reached, todo = beside(pool), list(beside(pool))
            while todo:
                x, z = todo.pop()
                for c in ((x + i, z + j) for i, j in SIDE):
                    if c in changed and c not in reached and c not in ground.water and abs(ground[c] - ground[(x, z)]) <= 1:
                        reached.add(c)
                        todo.append(c)
            self.assertTrue(reached & beside(stream), seed)

    def test_a_path_only_when_asked(self):
        b, before, ground, changed = self.pour()
        self.assertFalse(any("dirt_path" in s or "_log" in s for _, s in b))
        b, before, ground, changed = self.pour(path=True)
        self.sound(b, ground, before)
        path = {(p[0], p[2]) for p, s in b if any(n in s for n in ("dirt_path", "coarse_dirt", "rooted_dirt"))}
        self.assertGreater(len(path), 40)
        self.assertGreater(max(ground[c] for c in path) - min(ground[c] for c in path), 9)

    def test_a_hillside_gives_the_side_and_the_height(self):
        def slope():
            return world(lambda x, z: 14 + max(0, min(14, (58 - x) // 2)), self.SIZE)
        b, before, ground, changed = self.pour(None, slope, facing=None)
        self.sound(b, ground, before)
        falls, (pool, level) = self.falls(b), self.pool(b, ground)
        self.assertGreater(sum(x for x, z in pool) / len(pool), sum(x for x, z in falls) / len(falls) + 1)
        self.assertGreaterEqual(max(high for _, high in falls.values()) - level, 8)
        with self.assertRaisesRegex(ValueError, "facing"):
            self.pour(facing=None, make=lambda: world(size=self.SIZE))

    def test_from_a_mountain_side_and_over_falling_land(self):
        """The land goes on up behind it, and down before it: the stream has its bed, the pool its banks."""
        for seed in (0, 1, 2):
            b, before, ground, changed = self.pour(12, lambda: world(lambda x, z: max(8, 60 - int(.75 * z)), self.SIZE), seed=seed)
            self.sound(b, ground, before)
            self.assertGreater(len(self.falls(b)), 1)

    def test_other_lands(self):
        for top, under, rock in (("sand", "sand", "sandstone"), ("red_sand", "red_sand", "red_sandstone"), ("grass_block", "dirt", "deepslate")):
            b, before, ground, changed = self.pour(make=lambda: world(lambda x, z: 16, self.SIZE, top, under, rock), path=True)
            self.sound(b, ground, before)
            if "sand" in top:
                self.assertFalse({kind(b, *p) for p, _ in b} & {"grass_block", "stone", "mossy_cobblestone", "vine", "dirt"}, top)

    def test_a_house_a_cellar_and_a_wood_beside_it(self):
        def make():
            b = world(lambda x, z: 16, self.SIZE)
            house(b, 14, 16, 50)
            b.fill(58, 8, 52, 65, 13, 59, "stone_bricks")
            b.fill(59, 9, 53, 64, 12, 58, AIR)
            b.set(60, 9, 55, "chest")
            for x in range(8, 76, 9):
                for z in range(8, 48, 9):
                    oak(b, x, 17, z)
            return b
        for seed in (0, 1, 2):
            was = make()
            b, before, ground, changed = self.pour(make=make, seed=seed)
            self.sound(b, ground, before)
            for p in set(was.blocks) | set(b.blocks):
                if 12 <= p[0] <= 24 and 48 <= p[2] <= 59 or p[1] <= 13 and 58 <= p[0] <= 65 and 52 <= p[2] <= 59:
                    self.assertEqual(was.get(*p), b.get(*p), p)
                if was.get(*p) != b.get(*p):
                    self.assertIn((p[0], p[2]), changed)
            for (x, z) in ground.water:                                     # no trunk in the water, no leaves in the fall
                self.assertFalse([y for y in range(ground[(x, z)] + 1, ground.water[(x, z)] + 3) if "oak" in b.get(x, y, z)])

    def test_natural_caves_under_it_are_closed(self):
        """The water neither runs into a cave beside it nor stands on nothing."""
        def make():
            b = world(rough, 80)
            for x in range(80):
                for z in range(80):
                    for y in range(6, rough(x, z)):
                        if value_noise3(x, y, z, 5, 9) > .6:
                            b.blocks.pop((x, y, z), None)
            return b
        for seed in range(3):
            b = make()
            ground = land.read(b)
            land.waterfall(b, ground, ((6, 10), (73, 69)), 13, facing="south", seed=seed)
            self.assertFalse([t for t in physics.troubles(b) if t.kind == "would_flow"], seed)
            for (x, z), level in ground.water.items():
                self.assertNotEqual(kind(b, x, ground[(x, z)] - 1, z), "air", (seed, x, z))

    def test_it_needs_room(self):
        b = world()
        with self.assertRaisesRegex(ValueError, "room"):
            land.waterfall(b, land.read(b), ((10, 10), (22, 22)), 8, facing="south")
        with self.assertRaises(ValueError):
            land.waterfall(b, land.read(b), AREA, 2, facing="south")
        with self.assertRaisesRegex(ValueError, "deep"):
            thin = world(lambda x, z: 3)
            land.waterfall(thin, land.read(thin), AREA, 8, facing="south")


class Mending(unittest.TestCase):
    def test_a_whole_curtain_of_vines_goes_with_its_wall(self):
        b = Build("vines")
        b.fill(0, 0, 0, 4, 0, 4, "stone")
        for y in range(3, 9):
            b.set(2, y, 2, "vine[north=true]")
        self.assertEqual(physics.mend(b), 6)
        self.assertEqual([str(t) for t in physics.troubles(b)], [])


class WithNature(Land):
    def test_a_river_joins_the_waters_there(self):
        """From a pool to a lake: one level, no bank left between them, and their beds stay as they are."""
        b = world(lambda x, z: 12, 70)
        ground = land.read(b)
        for z in (10, 58):
            land.dig(b, ground, land.columns({(35, z)}, grow=7), depth=5, water=True)
        beds = {c: ground[c] for c in ground.water}
        levels = set(ground.water.values())
        self.assertEqual(len(levels), 1)
        wet = nature.river(b, ground, [(35, 10), (30, 26), (40, 42), (35, 58)], width=5)
        self.assertEqual({c: ground[c] for c in beds}, beds)
        self.assertEqual(set(ground.water.values()), levels)
        self.assertGreater(len(wet), 120)
        self.assertFalse([t for t in physics.troubles(b) if t.kind == "would_flow"])
        level, reached, todo = levels.pop(), set(), [(35, 10)]
        while todo:
            c = todo.pop()
            if c not in reached and "water" in b.get(c[0], level, c[1]):
                reached.add(c)
                todo += [(c[0] + i, c[1] + j) for i, j in SIDE]
        self.assertIn((35, 58), reached)

    def test_the_ground_read_serves_the_tools_of_nature(self):
        b = world(rough)
        ground = land.read(b)
        changed = land.hill(b, ground, AREA, 8)
        nature.undergrowth(b, {c: ground[c] for c in changed}, 0.3)
        nature.boulders(b, 24, 40, ground, 2.0)
        self.assertGreater(sum("short_grass" in s for _, s in b), 20)


if __name__ == "__main__":
    unittest.main()
