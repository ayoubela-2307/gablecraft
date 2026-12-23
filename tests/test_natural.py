"""Trees that grow like real ones, woods, trails, overgrowth and the small outdoor things."""
import math
import unittest

from _paths import SCRIPTS  # noqa: F401
from mcbuild import Build, lint, nature, physics, props, trees
from mcbuild.noise import hash01

AIR = "minecraft:air"


def grow(kind, size, seed=1, **kw):
    b = Build(kind)
    trees.tree(b, 0, 0, 0, kind, size=size, seed=seed, **kw)
    wood = {p for p, s in b if "_wood" in s or "_hyphae" in s}
    leaf = {p for p, s in b if "leaves" in s or "wart_block" in s}                   # the caps of huge fungi
    return b, wood, leaf


def plot(r=10, amp=0):
    b = Build("plot")
    return b, nature.terrain(b, -r, -r, r, r, 0, amp, scale=12, seed=3)


class Trees(unittest.TestCase):
    def test_every_kind_and_size_stands_whole(self):
        for kind in trees.KINDS:
            for size in trees.SIZES:
                with self.subTest(kind=kind, size=size):
                    b, wood, leaf = grow(kind, size)
                    self.assertTrue(wood)
                    self.assertEqual(bool(leaf), kind != "dead")
                    self.assertEqual(min(y for (_, y, _), _ in b), 0)
                    self.assertEqual([i.message for i in lint(b) if i.kind in ("floating", "unknown_block")], [])
                    self.assertEqual(grow(kind, size)[0].blocks, b.blocks)             # same seed, same tree
                    self.assertNotEqual(grow(kind, size, seed=2)[0].blocks, b.blocks)

    def test_sizes_grow(self):
        for kind in trees.KINDS:
            h = [sum(grow(kind, s, seed)[0].bounds()[1][1] for seed in range(4)) / 4 for s in trees.SIZES]
            self.assertEqual(h, sorted(h), kind)

    def test_asked_height(self):
        for kind in ("oak", "spruce", "birch", "willow", "palm"):
            for h in (9, 20, 45):
                got = grow(kind, "huge" if h > 30 else "medium", height=h)[0].bounds()[1][1]
                self.assertLessEqual(abs(got - h), max(3, h * 0.15), (kind, h))

    def test_like_the_measured_ones(self):
        """Large broad trees: a wide foot that tapers, a lean, leaves close to the wood, sky between the tufts."""
        for kind in ("oak", "dark_oak", "cherry", "azalea"):
            with self.subTest(kind=kind):
                foot = quarter = lean = 0
                for seed in range(6):
                    b, wood, leaf = grow(kind, "large", seed)
                    h = b.bounds()[1][1]
                    foot += sum(y == 0 for _, y, _ in wood) / 6
                    quarter += sum(y == h // 4 for _, y, _ in wood) / 6
                    top = max(y for _, y, _ in wood)
                    lean += math.dist(*[[sum(p[i] for p in c) / len(c) for i in (0, 2)] for c in
                                        ([p for p in wood if p[1] == 0], [p for p in wood if p[1] >= top - 2])]) / 6
                    far = [min(math.dist(p, w) for w in wood) for p in sorted(leaf)[::40]]
                    self.assertLess(max(far), 6)
                    box = math.prod(max(p[i] for p in leaf) - min(p[i] for p in leaf) + 1 for i in range(3))
                    self.assertLess(len(leaf) / box, 0.4)                              # not a ball
                self.assertGreater(foot, quarter * 2)
                self.assertGreater(lean, 1.0)

    def test_conifers_are_narrow_and_pointed(self):
        for size in ("medium", "large", "huge"):
            b, wood, leaf = grow("spruce", size)
            w, h, l = b.bounds()[1]
            self.assertGreater(h, 2 * max(w, l))
            low = [p for p in leaf if p[1] < h * 0.4]
            high = [p for p in leaf if p[1] > h * 0.8]
            reach = [max(math.hypot(p[0], p[2]) for p in c) for c in (low, high)]
            self.assertGreater(reach[0], reach[1] + 0.8)
            top = max(y for _, y, _ in leaf)
            self.assertEqual(sum(y == top for _, y, _ in leaf), 1)

    def test_willow_weeps(self):
        _, _, leaf = grow("willow", "large")
        _, _, oak = grow("oak", "large")

        def strands(cells):
            return sum((x, y + 1, z) in cells and (x, y - 1, z) not in cells and sum((x + a, y, z + c) in cells for a, c in ((1, 0), (-1, 0), (0, 1), (0, -1))) < 2
                       for x, y, z in cells)
        self.assertGreater(strands(leaf), 3 * strands(oak))
        self.assertLess(min(y for _, y, _ in leaf), 6)

    def test_never_grows_into_a_house(self):
        b = Build("h")
        b.fill(3, 0, -6, 14, 9, 6, "stone")
        b.fill(4, 1, -5, 13, 8, 5, "air")
        walls = {p for p, s in b}
        trees.tree(b, -1, 0, 0, "oak", size="large", seed=3)
        self.assertTrue(all("stone" in b.blocks[p] for p in walls))
        self.assertTrue(all(b.get(x, y, z) == AIR for x in range(4, 14) for y in range(1, 9) for z in range(-5, 6)))

    def test_other_leaves(self):
        b, _, _ = grow("oak", "medium", leaves=["cherry", "birch"])
        self.assertEqual({s.split("_leaves")[0] for _, s in b if "leaves" in s}, {"minecraft:cherry", "minecraft:birch"})

    def test_one_colour_per_poplar(self):
        seen = set()
        for seed in range(12):
            b, _, _ = grow("poplar", "medium", seed)
            colours = {s for _, s in b if "leaves" in s}
            self.assertEqual(len(colours), 1)
            seen |= colours
        self.assertEqual(len(seen), 3)

    def test_bad_input(self):
        for kw in ({"kind": "plastic"}, {"size": "tiny"}, {"height": 2}):
            with self.assertRaises(ValueError):
                trees.tree(Build(), 0, 0, 0, **kw)


class TallPlants(unittest.TestCase):
    """What takes the place of one half of a two-block plant takes the other half away too."""
    def meadow(self, plant="tall_grass", r=9):
        b, ground = plot(r)
        for x, z in ground:
            b.set(x, 1, z, f"{plant}[half=lower]")
            b.set(x, 2, z, f"{plant}[half=upper]")
        return b, ground

    def whole(self, b, plant="tall_grass"):
        halves = {p: "upper" in s for p, s in b if plant in s}
        for (x, y, z), upper in halves.items():
            self.assertEqual(halves.get((x, y - 1 if upper else y + 1, z)), not upper, (x, y, z))
        self.assertGreater(len(halves), 100)

    def test_a_tree(self):
        for kind, size, plant in (("oak", "large", "tall_grass"), ("birch", "small", "large_fern"), ("spruce", "medium", "rose_bush"), ("willow", "large", "tall_grass")):
            with self.subTest(kind=kind):
                b, _ = self.meadow(plant)
                trees.tree(b, 0, 1, 0, kind, size=size, seed=2)
                self.whole(b, plant)

    def test_a_wood_on_a_meadow(self):
        b, ground = self.meadow(r=20)
        self.assertGreater(len(nature.woods(b, ground, density=0.5, clearings=0, seed=3)), 5)
        self.whole(b)

    def test_a_stump_a_fallen_trunk_and_a_rock(self):
        for name, put in (("stump", lambda b, g: nature.stump(b, 0, 1, 0, height=1, seed=4)), ("trunk", lambda b, g: nature.fallen_log(b, -4, 1, 0, "oak", 6, seed=1)),
                          ("rock", lambda b, g: nature.rock(b, 0, 1, 0, 2.5, seed=2)), ("boulders", lambda b, g: nature.boulders(b, 0, 0, g, 2.0, 4, seed=1))):
            with self.subTest(name):
                b, ground = self.meadow()
                self.assertTrue(put(b, ground))
                self.whole(b)

    def test_a_door_is_no_plant(self):
        b, _ = plot(9)
        b.set(1, 1, 0, "oak_door[half=lower]")
        trees.tree(b, 0, 1, 0, "oak", size="large", seed=2)
        self.assertIn("oak_door", b.get(1, 1, 0))


class Woods(unittest.TestCase):
    def test_spacing_kinds_and_clear_places(self):
        b, ground = plot(30, 2)
        b.fill(-4, 1, -4, 4, 8, 4, "stone_bricks")
        keep = {(x, z) for x in range(-30, 31) for z in (14, 15, 16)}
        placed = nature.woods(b, ground, ("oak", "birch", "spruce"), 0.6, keep=keep, seed=2)
        self.assertGreater(len(placed), 12)
        self.assertGreater(len({p[3] for p in placed}), 1)
        self.assertGreater(len({p[4] for p in placed}), 1)
        for i, p in enumerate(placed):
            self.assertNotIn((p[0], p[2]), keep)
            self.assertFalse(abs(p[0]) <= 5 and abs(p[2]) <= 5)
            for q in placed[:i]:
                self.assertGreater(math.hypot(p[0] - q[0], p[2] - q[2]), 2.4)
        for x in range(-4, 5):
            self.assertEqual(b.get(x, 5, -4), "minecraft:stone_bricks")
        self.assertEqual([i.message for i in lint(b) if i.kind == "floating"], [])

    def test_denser_means_more_trees(self):
        n = []
        for d in (0.2, 0.6, 1.0):
            b, ground = plot(26)
            n.append(len(nature.woods(b, ground, density=d, clearings=0, floor=False, seed=1)))
        self.assertTrue(n[0] < n[1] < n[2], n)

    def test_floor_fits_the_trees(self):
        b, ground = plot(20)
        nature.woods(b, ground, ("spruce",), 0.8, clearings=0, seed=1)
        self.assertIn("minecraft:podzol", b.blocks.values())
        b, ground = plot(20)
        nature.woods(b, ground, ("oak",), 0.8, clearings=0, litter=False, seed=1)
        self.assertFalse(any("leaf_litter" in s for s in b.blocks.values()))
        b, ground = plot(20)
        nature.woods(b, ground, ("oak",), 0.8, clearings=0, litter=True, seed=1)
        self.assertTrue(any("leaf_litter" in s for s in b.blocks.values()))


class Ground(unittest.TestCase):
    def test_trail_goes_through_its_points_in_patches(self):
        b, ground = plot(20, 2)
        pts = [(-18, -5), (0, 3), (18, -2)]
        nature.trail(b, pts, ground, 3, seed=1)
        soil = {c: b.get(c[0], ground[c], c[1]).partition("[")[0][10:] for c in ground}
        path = {c for c, s in soil.items() if s != "grass_block"}
        for p in pts:
            self.assertTrue(any(math.dist(p, c) <= 1.5 for c in path), p)
        same = total = 0
        for x, z in path:
            for n in ((x + 1, z), (x, z + 1)):
                if n in path:
                    total += 1
                    same += soil[n] == soil[(x, z)]
        self.assertGreater(same / total, 0.5)                                          # no chessboard
        self.assertGreater(len({soil[c] for c in path}), 1)

    def test_trails_that_cross_keep_their_pebbles_off_the_path(self):
        for seed in range(6):
            b, ground = plot(16, 2)
            nature.trail(b, [(-14, -3), (14, 3)], ground, 3, seed=seed)
            nature.trail(b, [(-3, -14), (3, 14)], ground, 3, seed=seed + 1)
            nature.trail(b, [(-14, 5), (14, -6)], ground, 2, seed=seed + 2)
            on = [(x, y, z) for (x, y, z), s in b if "stone_button" in s or "_slab" in s]
            self.assertGreater(len(on), 3)
            self.assertEqual([p for p in on if "dirt_path" in b.get(p[0], p[1] - 1, p[2])], [])

    def test_trail_leaves_walls_alone(self):
        b, ground = plot(12)
        b.fill(-2, 0, -12, 2, 3, 12, "stone_bricks")
        nature.trail(b, [(-11, 0), (11, 0)], ground, 3)
        self.assertEqual(b.get(0, 0, 0), "minecraft:stone_bricks")

    def test_boulders_leave_a_path_clean(self):
        for seed in range(6):
            b = Build("t")
            b.fill(0, 0, 0, 20, 0, 20, "grass_block")
            b.fill(0, 0, 7, 20, 0, 8, "dirt_path")
            nature.boulders(b, 10, 11, {(x, z): 0 for x in range(21) for z in range(21)}, 2, seed=seed)
            self.assertEqual([], [str(t.message) for t in physics.troubles(b)])
            self.assertFalse([(x, z) for x in range(21) for z in (7, 8) if b.get(x, 0, z) == "minecraft:dirt_path" and "button" in b.get(x, 1, z)])

    def test_boulders_rest_on_the_ground(self):
        for seed in range(6):
            b, ground = plot(12, 2)
            self.assertGreater(nature.boulders(b, 0, 0, ground, 2.5, 4, seed=seed), 10)
            self.assertEqual([i.message for i in lint(b) if i.kind == "floating"], [])

    def test_fallen_log(self):
        for kind in ("oak", "birch", "spruce", "pine", "jungle"):
            for facing in ("north", "south", "east", "west"):
                b, ground = plot(16)
                nature.fallen_log(b, 0, 1, 0, kind, facing=facing, seed=3)
                logs = [p for p, s in b if "_log" in s]
                self.assertGreaterEqual(len(logs), 5)
                self.assertTrue(all(b.get(x, y - 1, z) != AIR for x, y, z in logs))
        with self.assertRaises(ValueError):
            nature.fallen_log(Build(), 0, 0, 0, facing="up")

    def test_pond_has_life_and_no_sand_ring(self):
        b, ground = plot(16)
        nature.pond(b, 0, 0, 8, ground, depth=3, seed=2)
        states = [s.partition("[")[0][10:] for _, s in b]
        for plant in ("lily_pad", "sugar_cane", "seagrass"):
            self.assertIn(plant, states)
        bare, g = plot(16)
        nature.pond(bare, 0, 0, 8, g, depth=3, seed=2, decor=False)
        self.assertNotIn("minecraft:lily_pad", bare.blocks.values())

    def test_bush_is_darker_below(self):
        b = Build()
        nature.bush(b, 0, 0, 0, 2, seed=1)
        kinds = {s.split("_leaves")[0][10:] for _, s in b}
        self.assertEqual(kinds, {"oak", "spruce"})
        b = Build()
        nature.bush(b, 0, 0, 0, 2, seed=1, shade=False)
        self.assertEqual({s.split("_leaves")[0][10:] for _, s in b}, {"oak"})


class Overgrow(unittest.TestCase):
    def wall(self, amount):
        b, _ = plot(10)
        b.walls(-5, 1, -5, 5, 6, 5, "stone_bricks")
        b.set(0, 1, 5, "oak_door[facing=south,half=lower]")
        b.set(0, 2, 5, "oak_door[facing=south,half=upper]")
        b.fill(3, 2, 5, 3, 3, 5, "glass_pane")
        before = {p: s for p, s in b}
        n = nature.overgrow(b, amount=amount, seed=1)
        return b, before, n

    def test_only_adds_on_walls(self):
        b, before, n = self.wall(0.5)
        self.assertGreater(n, 10)
        self.assertTrue(all(b.blocks[p] == s for p, s in before.items()))
        self.assertTrue(all(b.get(0, y, 6) == AIR for y in (1, 2)))                    # the door stays free
        sides = {"north": (0, -1), "south": (0, 1), "east": (1, 0), "west": (-1, 0)}
        for (x, y, z), s in b:
            if "vine" in s:
                dx, dz = sides[s.split("[")[1].split("=")[0]]
                self.assertEqual(b.get(x + dx, y, z + dz), "minecraft:stone_bricks")   # it clings to something

    def test_amount(self):
        n = [self.wall(a)[2] for a in (0.1, 0.35, 0.9)]
        self.assertTrue(n[0] < n[1] < n[2], n)

    def test_box(self):
        b, _ = plot(10)
        b.walls(-5, 1, -5, 5, 6, 5, "stone_bricks")
        nature.overgrow(b, box=((-5, 1, 5), (5, 6, 5)), amount=0.9, seed=1)
        self.assertTrue(all(z >= 4 for (x, y, z), s in b if "vine" in s))


class Props(unittest.TestCase):
    def check(self, build, least):
        b, _ = plot(9)
        before = len(b.blocks)
        build(b)
        self.assertGreaterEqual(len(b.blocks) - before, least)
        self.assertEqual([i.message for i in lint(b) if i.kind in ("floating", "unknown_block")], [])
        return b

    def test_all(self):
        self.check(lambda b: props.well(b, 0, 1, 0), 20)
        for style in props.LAMPS:
            for facing in ("north", "east"):
                b = self.check(lambda b: props.lamp_post(b, 0, 1, 0, style, facing=facing), 4)
                self.assertTrue(any("lantern" in s for s in b.blocks.values()))
        for facing in ("north", "south", "east", "west"):
            self.check(lambda b: props.bench(b, 0, 1, 0, facing, length=3), 5)
            self.check(lambda b: props.woodpile(b, 0, 1, 0, facing), 6)
            self.check(lambda b: props.scarecrow(b, 0, 1, 0, facing), 5)
            for load in props.LOADS:
                b = plot(6)[0]
                props.cart(b, 0, 1, 0, facing, load=load, seed=3)
                self.assertEqual([t.message for t in physics.troubles(b)], [], load)
                self.check(lambda b: props.cart(b, 0, 1, 0, facing, load=load), 12)
        self.check(lambda b: props.crates(b, 0, 1, 0, 6, seed=2), 4)
        self.check(lambda b: props.campfire_ring(b, 0, 1, 0), 3)
        self.check(lambda b: props.garden_bed(b, -4, -3, 4, 3, 0), 20)
        for back in ("north", "south", "east", "west"):
            self.check(lambda b: props.flower_bed(b, -3, -3, 3, 0, 0, back=back, edge="cobblestone"), 12)

    def test_fence_follows_the_ground_without_holes(self):
        b, ground = plot(12, 3)
        props.fence_line(b, [(-11, -8), (10, -8), (10, 9)], ground, worn=0, posts=0, gates=[(0, -8)])
        for x in range(-11, 11):
            s = b.get(x, ground[(x, -8)] + 1, -8)
            self.assertIn("fence", s, x)
        self.assertIn("gate", b.get(0, ground[(0, -8)] + 1, -8))

    def test_tall_flowers_at_the_back(self):
        b, _ = plot(9)
        props.flower_bed(b, -4, -3, 4, 1, 0, back="north", seed=1)
        tall = [z for (x, y, z), s in b if "half=upper" in s]
        self.assertTrue(tall and max(tall) <= -2)

    def test_wrong_names(self):
        for bad in (lambda: props.lamp_post(Build(), 0, 0, 0, "disco"), lambda: props.cart(Build(), 0, 0, 0, load="gold"),
                    lambda: props.bench(Build(), 0, 0, 0, facing="up"), lambda: props.garden_bed(Build(), 0, 0, 2, 2, 0)):
            with self.assertRaises(ValueError):
                bad()


class WaterWheel(unittest.TestCase):
    def plot(self):
        b = Build("t")
        b.fill(-9, -4, -9, 9, 0, 9, "stone")
        b.fill(-9, -2, -9, 9, 0, 9, "water")
        return b

    def test_it_is_round_and_turns_on_its_axle(self):
        for axis in "xz":
            b = Build("t")
            self.assertGreater(props.water_wheel(b, 0, 10, 0, 4, axis), 60)
            at = (lambda i, y, k: b.get(i, y, k)) if axis == "x" else (lambda i, y, k: b.get(k, y, i))
            for i in (-1, 0, 1):
                self.assertIn(f"axis={axis}", at(i, 10, 0))
            for i in (-1, 1):
                for y, k in ((14, 0), (6, 0), (10, 4), (10, -4)):
                    self.assertIn("planks", at(i, y, k))
            self.assertEqual({p[1] for p, s in b}, set(range(6, 15)))
            self.assertEqual(sum(1 for p, s in b if p[0 if axis == "x" else 2] == -1), sum(1 for p, s in b if p[0 if axis == "x" else 2] == 1))

    def test_its_foot_stands_in_the_water_without_a_hole(self):
        b = self.plot()
        props.water_wheel(b, 0, 3, 0, 4, "z")
        under = [(p, s) for p, s in b if p[1] == 0 and ("fence" in s or "slab" in s or "stairs" in s)]
        self.assertTrue(under)
        self.assertEqual([p for p, s in under if "waterlogged=true" not in s], [])
        self.assertEqual([p for p, s in b if p[1] > 0 and "waterlogged=true" in s], [])
        self.assertEqual([str(t.message) for t in physics.troubles(b)], [])

    def test_the_shaft_goes_into_the_mill(self):
        b = self.plot()
        b.fill(4, 1, -4, 4, 8, 4, "stone_bricks")
        props.water_wheel(b, 0, 3, 0, 4, "x", shaft=4)
        for x in range(2, 5):
            self.assertIn("_log[axis=x]", b.get(x, 3, 0))
        self.assertEqual(b.get(4, 4, 0), "minecraft:stone_bricks")

    def test_it_says_what_is_wrong(self):
        for bad in (dict(axis="y"), dict(radius=2), dict(width=1)):
            with self.assertRaises(ValueError):
                props.water_wheel(Build("t"), 0, 5, 0, **bad)


class Deterministic(unittest.TestCase):
    def test_same_seed_same_scene(self):
        def scene():
            b, ground = plot(18, 2)
            nature.trail(b, [(-18, 0), (18, 3)], ground, 3, seed=4)
            nature.boulders(b, 5, -8, ground, 2, 3, seed=4)
            nature.woods(b, ground, ("oak", "cherry"), 0.5, seed=4)
            nature.undergrowth(b, ground, 0.2, seed=4)
            return b.blocks
        self.assertEqual(scene(), scene())
        self.assertNotEqual(hash01(1, 2, 3, 4), hash01(1, 2, 3, 5))


if __name__ == "__main__":
    unittest.main()
