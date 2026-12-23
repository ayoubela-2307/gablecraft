"""The Nether: huge fungi and what grows under them, lava where other lands have water, plants that hold on nylium."""
import unittest

from _paths import SCRIPTS  # noqa: F401
from mcbuild import Build, land, light, lint, nature, physics

AIR = "minecraft:air"
KINDS = {"crimson": "nether_wart_block", "warped": "warped_wart_block"}


def kinds(b):
    return {physics.name(s) for _, s in b}


def world(size=48, height=lambda x, z: 12, top="netherrack", rock="netherrack"):
    b = Build("nether")
    for x in range(size):
        for z in range(size):
            h = height(x, z)
            for y in range(h + 1):
                b.set(x, y, z, top if y == h else rock)
    return b


def lava_sea(level=10):
    """Netherrack at 12, a sea of lava west of x = 14."""
    b = world(height=lambda x, z: 5 if x < 14 else 12)
    b.fill(0, 6, 0, 13, level, 47, "lava")
    return b


def stays(test, b):
    test.assertEqual([str(t.message) for t in physics.troubles(b)], [])


class Fungi(unittest.TestCase):
    def test_a_huge_fungus_has_a_stem_a_cap_and_lights(self):
        for kind, cap in KINDS.items():
            for size in ("small", "medium", "large", "huge"):
                for seed in range(4):
                    b = Build("t")
                    b.fill(-14, 0, -14, 14, 0, 14, f"{kind}_nylium")
                    nature.tree(b, 0, 1, 0, kind, size=size, seed=seed)
                    self.assertLessEqual(kinds(b), {f"{kind}_nylium", f"{kind}_hyphae", f"{kind}_stem", cap, "shroomlight", "weeping_vines", "weeping_vines_plant"})
                    self.assertIn(cap, kinds(b))
                    if size != "small":
                        self.assertIn("shroomlight", kinds(b), (kind, size, seed))
                    self.assertEqual([i.message for i in lint(b) if i.kind in ("floating", "unknown_block")], [], (kind, size, seed))
                    stays(self, b)
                    top = max(p[1] for p, s in b)
                    self.assertIn(cap, {physics.name(s) for p, s in b if p[1] == top})
                    wide = {(p[0], p[2]) for p, s in b if cap in s}
                    self.assertGreater(len(wide), 8)

    def test_sizes_and_seeds_differ(self):
        def grown(**k):
            b = Build("t")
            nature.tree(b, 0, 1, 0, "crimson", **k)
            return dict(b.blocks)
        self.assertNotEqual(grown(seed=1), grown(seed=2))
        self.assertEqual(grown(seed=3), grown(seed=3))
        self.assertGreater(len(grown(seed=1, size="huge")), 3 * len(grown(seed=1, size="medium")))

    def test_the_land_sees_a_plant_not_a_building(self):
        for kind in KINDS:
            b = world(40, top=f"{kind}_nylium")
            nature.tree(b, 20, 13, 20, kind, size="large", seed=2)
            g = land.read(b)
            self.assertEqual(g.built, set())
            self.assertEqual(len(g.trees), 1)
            self.assertTrue(all(y == 12 for y in g.values()))


class Shade(unittest.TestCase):
    """A cap is no ceiling: no lamps in a forest. A roof of the same block still is one."""

    def hut(self, post, wall, roof):
        b = Build("t")
        b.fill(-3, 0, -3, 11, 0, 11, "crimson_nylium")
        b.fill(0, 6, 0, 8, 6, 8, roof)
        for x, z in ((0, 0), (0, 8), (8, 0), (8, 8)):
            b.fill(x, 1, z, x, 5, z, post)
        for k in range(1, 8):
            for x, z in ((k, 0), (k, 8), (0, k), (8, k)):
                b.fill(x, 1 if wall != roof else 2, z, x, 5, z, wall)
        return b

    def test_no_lamps_under_a_cap(self):
        for kind, cap in KINDS.items():
            for post in (f"{kind}_hyphae[axis=y]", f"{kind}_stem[axis=y]"):
                b = self.hut(post, cap, cap)                 # a cap whose rim hangs low all around
                self.assertEqual(light.dark(b), [], post)
                self.assertEqual(light.brighten(b), 0, post)

    def test_a_house_with_a_roof_of_wart_is_lit(self):
        for post in ("polished_basalt[axis=y]", "crimson_stem[axis=y]"):
            b = self.hut(post, "polished_blackstone_bricks", "nether_wart_block")
            self.assertGreater(len(light.dark(b)), 0, post)
            self.assertGreater(light.brighten(b), 0, post)
            self.assertEqual(light.dark(b), [], post)

    def test_things_grow_under_the_caps(self):
        b = self.hut("warped_hyphae[axis=y]", "air", "warped_wart_block")
        nature.undergrowth(b, {(x, z): 0 for x in range(-3, 12) for z in range(-3, 12)}, 0.9, seed=3)
        self.assertGreater(sum(physics.name(b.get(x, 1, z)) != "air" for x in range(1, 8) for z in range(1, 8)), 5)


class Forest(unittest.TestCase):
    GREEN = {"short_grass", "fern", "tall_grass", "podzol", "coarse_dirt", "rooted_dirt", "leaf_litter", "oak_leaves", "brown_mushroom", "grass_block",
             "poppy", "cornflower", "oxeye_daisy"}

    def test_a_forest_of_fungi(self):
        for kind, other in (("crimson", "warped"), ("warped", "crimson")):
            b = world(top=f"{kind}_nylium")
            g = land.read(b)
            placed = nature.woods(b, g, (kind,), .7, seed=3)
            self.assertGreater(len(placed), 3)
            nature.undergrowth(b, g, .3, seed=4)
            self.assertFalse(kinds(b) & self.GREEN)
            self.assertFalse([k for k in kinds(b) if k.startswith(other)])
            self.assertIn(f"{kind}_roots", kinds(b))
            self.assertIn(f"{kind}_fungus", kinds(b))
            stays(self, b)

    def test_each_fungus_keeps_to_its_own_nylium(self):
        b = world(60)
        for x in range(60):
            for z in range(60):
                b.set(x, 12, z, "crimson_nylium" if x < 30 else "warped_nylium")
        placed = nature.woods(b, land.read(b), ("crimson", "warped"), .7, seed=3)
        self.assertEqual({(kind, x < 30) for x, _, _, kind, _ in placed}, {("crimson", True), ("warped", False)})

    def test_nothing_green_on_bare_netherrack(self):
        b = world()
        self.assertEqual(nature.undergrowth(b, land.read(b), .4), 0)


class Lava(unittest.TestCase):
    def test_a_lake_in_the_nether_is_lava(self):
        for top in ("netherrack", "crimson_nylium"):
            b = world(top=top)
            g = land.read(b)
            land.dig(b, g, ((8, 8), (38, 38)), depth=6, water=True, seed=2)
            self.assertIn("lava", kinds(b))
            self.assertFalse(kinds(b) & {"water", "sand", "clay", "dirt", "seagrass", "sugar_cane"}, kinds(b))
            stays(self, b)

    def test_the_sea_of_lava_is_read_and_widened(self):
        b = lava_sea()
        g = land.read(b)
        self.assertEqual(g.water[(5, 20)], 10)
        self.assertEqual(g[(5, 20)], 5)
        self.assertEqual(g.built, set())
        before = sum(s == "minecraft:lava" for _, s in b)
        land.dig(b, g, ((8, 10), (34, 36)), depth=6, seed=1)
        self.assertGreater(sum(s == "minecraft:lava" for _, s in b), before)
        self.assertNotIn("water", kinds(b))
        stays(self, b)

    def test_a_pool_of_lava_among_the_grass_is_left_alone(self):
        b = world(top="grass_block", rock="stone")
        b.fill(20, 11, 20, 23, 12, 23, "lava")
        pool = {p for p, s in b if s == "minecraft:lava"}
        g = land.read(b)
        self.assertNotIn((21, 21), g.water)
        land.hill(b, g, ((6, 6), (40, 40)), 6, seed=2)
        self.assertEqual({p for p, s in b if s == "minecraft:lava"}, pool)
        land.dig(b, land.read(b), ((26, 26), (46, 46)), depth=5, water=True, seed=2)
        self.assertIn("water", kinds(b))

    def test_a_river_and_a_fall_of_lava(self):
        b = world(80, top="crimson_nylium")
        g = land.read(b)
        land.waterfall(b, g, ((10, 6), (70, 56)), 12, facing="south", seed=3)
        self.assertIn("minecraft:lava[level=8]", {s for _, s in b})
        out = max((c for c, v in g.water.items() if v == min(g.water.values())), key=lambda c: c[1])
        nature.river(b, g, [out, (out[0] + 4, 64), (out[0], 76)], width=5, seed=3)
        self.assertFalse(kinds(b) & {"water", "sand", "clay", "dirt", "grass_block", "mud", "coarse_dirt", "seagrass", "lily_pad", "sugar_cane", "short_grass", "fern"},
                         kinds(b))
        stays(self, b)

    def test_a_stream_of_lava_down_a_cliff(self):
        b = world(40, height=lambda x, z: 26 if z < 12 else 18 if z < 20 else 9)
        g = land.read(b)
        nature.cascade(b, g, [(20, 3), (20, 30)], seed=2)
        self.assertIn("minecraft:lava[level=8]", {s for _, s in b})
        self.assertFalse(kinds(b) & {"water", "stone", "andesite", "cobblestone", "mossy_cobblestone"}, kinds(b))
        stays(self, b)

    def test_a_stream_ends_in_the_lake_it_meets(self):
        for fluid, rock in (("lava", "netherrack"), ("water", "stone")):
            b = world(40, height=lambda x, z: 26 if z < 12 else 18 if z < 20 else 4, top=rock, rock=rock)
            b.fill(0, 5, 20, 39, 9, 39, fluid)
            g = land.read(b)
            lake = {p for p, s in b if s == "minecraft:" + fluid}
            wet = nature.cascade(b, g, [(20, 3), (20, 30)], seed=2)
            self.assertEqual({p for p in lake if b.get(*p) != "minecraft:" + fluid}, set())
            self.assertFalse(wet & {(x, z) for x, _, z in lake})
            self.assertEqual({g.water[c] for c in wet if c[1] == 19}, {9})
            stays(self, b)

    def test_a_sea_of_lava(self):
        b = Build("sea")
        g = land.sea(b, ((0, 0), (59, 59)), y=20, depth=8, seed=1, fluid="lava")
        self.assertEqual(set(g.water.values()), {20})
        land.island(b, g, ((8, 8), (52, 52)), 12, seed=2)
        self.assertFalse(kinds(b) & {"water", "sand", "gravel", "stone", "dirt", "grass_block", "clay"}, kinds(b))
        self.assertGreater(max(g.values()), 26)
        stays(self, b)
        with self.assertRaises(ValueError):
            land.sea(Build("t"), ((0, 0), (9, 9)), fluid="milk")

    def test_no_snow_in_the_nether(self):
        b = world(90, top="crimson_nylium")
        land.mountain(b, land.read(b), ((2, 2), (88, 88)), 32, seed=4)
        self.assertFalse([k for k in kinds(b) if "snow" in k])


    def test_a_path_and_boulders_of_the_nether(self):
        b = world(top="warped_nylium")
        g = land.read(b)
        nature.trail(b, [(4, 10), (24, 20), (44, 12)], g, seed=2)
        nature.boulders(b, 24, 34, g, 2.5, 3, seed=2)
        self.assertIn("soul_soil", kinds(b))
        self.assertFalse(kinds(b) & (Forest.GREEN | {"stone", "andesite", "dirt_path", "stone_button", "mossy_cobblestone", "mossy_cobblestone_slab", "moss_block"}), kinds(b))
        stays(self, b)


class Basalt(unittest.TestCase):
    def test_pillars_of_uneven_height(self):
        b = world(60)
        g = land.read(b)
        area = {(x, z) for x in range(10, 50) for z in range(10, 50) if (x - 30) ** 2 + (z - 30) ** 2 < 300}
        done = nature.basalt(b, area, g, height=12, seed=4)
        self.assertEqual(done, sum(physics.name(s) in ("basalt", "smooth_basalt") for _, s in b))
        tops = {g[c] for c in area}
        self.assertGreater(len(tops), 5)
        self.assertGreater(max(tops), 20)
        self.assertLessEqual(max(tops), 12 + 12)
        for x, z in area:                                # solid from the ground to its top, and the ground knows it
            self.assertNotEqual(b.get(x, g[(x, z)], z), AIR)
            self.assertEqual(b.get(x, g[(x, z)] + 1, z), AIR)
        self.assertTrue(all(g[c] == 12 for c in g if c not in area))
        level = sum(g[c] == g[(c[0] + 1, c[1])] for c in area if (c[0] + 1, c[1]) in area)
        self.assertGreater(level, .5 * len(area))        # pillars several blocks wide, not noise
        stays(self, b)

    def test_a_pillar_spares_what_is_built(self):
        b = world(40)
        b.fill(14, 13, 14, 20, 17, 20, "nether_bricks")
        g = land.read(b)
        before = {p: s for p, s in b if "nether_bricks" in s}
        nature.basalt(b, {(x, z) for x in range(5, 35) for z in range(5, 35)}, g, height=9, seed=1)
        self.assertEqual(before, {p: s for p, s in b if "nether_bricks" in s})


class Holding(unittest.TestCase):
    def trouble(self, *blocks):
        b = Build("t")
        b.fill(0, 0, 0, 4, 0, 4, "stone")
        for x, y, z, s in blocks:
            b.set(x, y, z, s)
        return [t.message for t in physics.troubles(b)]

    def test_nether_plants(self):
        for plant in ("crimson_roots", "warped_fungus", "nether_sprouts"):
            self.assertTrue(self.trouble((2, 1, 2, plant)), plant)
            self.assertFalse(self.trouble((2, 0, 2, "warped_nylium"), (2, 1, 2, plant)), plant)
            self.assertFalse(self.trouble((2, 0, 2, "soul_soil"), (2, 1, 2, plant)), plant)
        self.assertTrue(self.trouble((2, 1, 2, "nether_wart[age=3]")))
        self.assertFalse(self.trouble((2, 0, 2, "soul_sand"), (2, 1, 2, "nether_wart[age=3]")))

    def test_nether_vines(self):
        self.assertTrue(self.trouble((2, 3, 2, "weeping_vines[age=25]")))
        self.assertFalse(self.trouble((2, 1, 2, "stone"), (2, 2, 2, "stone"), (2, 3, 2, "stone"), (2, 4, 2, "stone"), (3, 4, 2, "stone"),
                                      (3, 3, 2, "weeping_vines_plant"), (3, 2, 2, "weeping_vines[age=25]")))
        self.assertTrue(self.trouble((2, 1, 2, "torch"), (2, 2, 2, "twisting_vines[age=25]")))
        self.assertFalse(self.trouble((2, 1, 2, "twisting_vines_plant"), (2, 2, 2, "twisting_vines[age=25]")))

    def portal(self, frame="obsidian", odd="obsidian"):
        """A portal along z in the plane x = 2; `odd` is one block of its frame."""
        out = [(2, y, z, "nether_portal[axis=z]" if z in (1, 2) and y in (2, 3, 4) else frame)
               for z in range(4) for y in range(1, 6) if not (z in (0, 3) and y in (1, 5))]     # corners are not needed
        return out + [(2, 3, 0, odd)]

    def test_a_portal_needs_a_whole_frame_of_obsidian(self):
        self.assertFalse(self.trouble(*self.portal()))
        for odd in ("crying_obsidian", "blackstone", "air"):
            found = self.trouble(*self.portal(odd=odd))
            self.assertTrue(found and "obsidian" in found[0], (odd, found))

    def test_mend_keeps_the_portal_lit(self):
        for odd, lit in (("crying_obsidian", 6), ("air", 0)):    # the frame is repaired; one with a hole goes out, as in the game
            b = Build("t")
            for x, y, z, s in self.portal(odd=odd):
                b.set(x, y, z, s)
            physics.mend(b)
            self.assertEqual(sum("nether_portal" in s for _, s in b), lit, odd)
            self.assertFalse(physics.troubles(b))


if __name__ == "__main__":
    unittest.main()
