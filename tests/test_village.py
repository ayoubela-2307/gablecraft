"""Houses that are relatives, not twins; plots on a slope; streets nobody has to jump on; doors that open on a street."""
import unittest
from collections import deque

import _paths  # noqa: F401
from mcbuild import Build, land, light, lint, nature, physics, village
from mcbuild.build import AIR
from mcbuild.lint import BUGS

STEP = {"south": (0, 1), "west": (-1, 0), "north": (0, -1), "east": (1, 0)}


def field(height=lambda x, z: 0, x0=-30, z0=-30, x1=30, z1=30):
    b = Build("field")
    nature.terrain(b, x0, z0, x1, z1, 0, 0, heightmap=height)
    return b, land.read(b)


def free(b, p):
    s = b.get(*p)
    n = physics.name(s)
    return physics.passable(s) or n.endswith(("_door", "carpet")) or n in physics.FLOWERS


def stand(b, p):
    x, y, z = p
    n = physics.name(b.get(x, y - 1, z))
    return free(b, p) and free(b, (x, y + 1, z)) and not free(b, (x, y - 1, z)) and not n.endswith(("_wall", "fence", "campfire", "pane"))


def walk(b, start, jump=True):
    """Every cell one can stand in from `start`. jump=False: up by half blocks only, on slabs and stairs."""
    seen, todo = {start}, deque([start])
    low = lambda p: physics.name(b.get(*p)).endswith(("_slab", "_stairs")) and "top" not in b.get(*p) and "double" not in b.get(*p)
    while todo:
        x, y, z = todo.popleft()
        for i, j in STEP.values():
            around = [(x + i, y, z + j)]
            if free(b, (x, y + 2, z)) and (jump or low((x, y - 1, z)) or low((x + i, y, z + j))):
                around.append((x + i, y + 1, z + j))
            around += [(x + i, y - k, z + j) for k in (1, 2, 3) if all(free(b, (x + i, y - m, z + j)) for m in range(-1, k))]
            for q in around:
                if q not in seen and stand(b, q):
                    seen.add(q)
                    todo.append(q)
    return seen


class Houses(unittest.TestCase):
    KINDS = {
        "two floors": dict(),
        "one floor": dict(storeys=1, ground="timber", rooms=("living",)),
        "gable to the street": dict(width=10, ridge="z", jetty=("south", "east"), dormers=0, wall="cream"),
        "a wing behind": dict(width=12, wing=(2, -7, 9, 1), rooms=("kitchen", "bedroom", "storage")),
        "a wing beside": dict(width=12, depth=11, wing=(10, 2, 18, 8), ground="brick"),
        "mirrored": dict(width=14, depth=11, flip=True, ground="rubble", dormers=2),
    }

    def test_every_floor_is_reached_lit_and_holds(self):
        for name, k in self.KINDS.items():
            with self.subTest(name):
                b, gate = village.house(**k)
                for x in range(-10, 25):
                    for z in range(-12, 20):
                        if b.get(x, 0, z) == AIR:
                            b.set(x, 0, z, "grass_block")
                seen = walk(b, (gate[0], 1, gate[1]))
                w, d = k.get("width", 11), k.get("depth", 9)
                inside = [(x, y, z) for x in range(2, w - 2) for z in range(2, d - 2) for y in (2, 3)]
                self.assertGreater(len(seen & set(inside)), 8)
                if k.get("storeys", 2) > 1:
                    self.assertGreater(sum(1 for x, y, z in seen if y == 8 and 1 <= x < w - 1 and 1 <= z < d - 1), 12)
                if "wing" in k:
                    x0, z0, x1, z1 = k["wing"]
                    out = {(x, z) for x in range(x0 + 2, x1 - 1) for z in range(z0 + 2, z1 - 1) if not (0 <= x < w and 0 <= z < d)}
                    self.assertGreater(sum(1 for x, y, z in seen if (x, z) in out and y == 2), 3)
                light.brighten(b)
                self.assertEqual(light.dark(b), [])
                self.assertEqual([t.message for t in physics.troubles(b)], [])
                self.assertEqual([i for i in lint(b) if i.kind in BUGS and i.kind != "floating"], [])

    def test_the_door_is_on_the_street_side(self):
        b, (x, z) = village.house(width=12, depth=9)
        self.assertGreaterEqual(z, 9)
        self.assertTrue(any("_door" in b.get(x, 2, z - k) for k in (1, 2, 3)))

    def test_relatives_not_twins(self):
        kin = village.relatives(12, seed=4)
        self.assertEqual(len(kin), 12)
        for a, c in zip(kin, kin[1:]):
            self.assertGreaterEqual(sum(a[k] != c[k] for k in ("roof", "wall", "ridge", "storeys", "ground", "colour")), 2, (a, c))
        self.assertEqual({k["wood"] for k in kin}, {"dark_oak"})
        self.assertEqual(kin, village.relatives(12, seed=4))
        for k in kin:
            village.house(**k)

    def test_too_small_for_its_stairs(self):
        with self.assertRaisesRegex(ValueError, "wide"):
            village.house(width=8)


class Plots(unittest.TestCase):
    def test_on_the_four_sides_the_door_is_where_it_was_asked(self):
        for side, (i, j) in STEP.items():
            with self.subTest(side):
                b, g = field()
                spot = village.settle(b, g, *village.house(width=12, storeys=1, rooms=("living",)), at=(3, 2), side=side)
                self.assertEqual(spot.door, (3, 2))
                self.assertTrue(any("_door" in b.get(3 - i * k, spot.y + 2, 2 - j * k) for k in (1, 2, 3)))
                self.assertFalse(any("_door" in b.get(3 + i * k, spot.y + 2, 2 + j * k) for k in range(1, 9)))
                seen = walk(b, (3, spot.y + 1, 2))
                self.assertGreater(sum(1 for x, y, z in seen if (x, z) in spot.foot and y == spot.y + 2), 8)

    def test_a_slope_becomes_a_level_plot_that_joins_the_land(self):
        b, g = field(lambda x, z: (x + 30) // 5)
        spot = village.settle(b, g, *village.house(width=12, storeys=1, rooms=("living",)), at=(0, 8), side="south")
        for x, z in spot.foot:
            for i in (-1, 0, 1):
                self.assertIn(g[(x + i, z)], (spot.y,))
        steep = [(c, g[c], g[(c[0] + 1, c[1])]) for c in g if (c[0] + 1, c[1]) in g and abs(g[c] - g[(c[0] + 1, c[1])]) > 2]
        self.assertEqual(steep, [])
        for (x, z), y in g.items():
            if (x, z) not in spot.foot:
                self.assertNotEqual(b.get(x, y, z), AIR, (x, z))
                self.assertTrue(free(b, (x, y + 1, z)) or (x, z) in {(p[0] + i, p[1] + j) for p in spot.foot for i in (-1, 0, 1) for j in (-1, 0, 1)}, (x, z))

    def test_it_refuses_to_run_into_a_neighbour(self):
        b, g = field()
        part = village.house(width=12, storeys=1, rooms=("living",))
        village.settle(b, g, *part, at=(0, 8), side="south")
        before = dict(b.blocks)
        with self.assertRaisesRegex(ValueError, "runs into"):
            village.settle(b, g, *part, at=(9, 8), side="south")
        self.assertEqual(before, b.blocks)
        village.settle(b, g, *part, at=(16, 8), side="south")

    def test_trees_give_way_buildings_do_not(self):
        b, g = field()
        nature.tree(b, 0, 1, 3, "oak", size="large", seed=2)
        spot = village.settle(b, g, *village.house(width=12, storeys=1, rooms=("living",)), at=(0, 8), side="south")
        self.assertFalse([p for p, s in b.blocks.items() if s.startswith("minecraft:oak_l") and (p[0], p[2]) in spot.foot])


class Streets(unittest.TestCase):
    HILL = staticmethod(lambda x, z: round(7 * max(0, min(1, (x + 20) / 40)) ** 1.5))
    WAY = [(-26, -4), (-8, 6), (8, -3), (26, 5)]

    def test_nobody_jumps(self):
        b, g = field(self.HILL)
        ways = village.street(b, g, self.WAY, width=4)
        start = (-26, ways[(-26, -4)] + 1, -4)
        seen = walk(b, start, jump=False)
        self.assertTrue(any(x >= 25 for x, y, z in seen), max(seen))

    def test_it_follows_the_ground_and_is_paved(self):
        b, g = field(self.HILL)
        before = dict(g)
        ways = village.street(b, g, self.WAY, width=4, spec="cobblestone")
        self.assertGreater(len(ways), 180)
        for (x, z), y in ways.items():
            self.assertEqual(b.get(x, y, z), "minecraft:cobblestone")
            self.assertEqual(g[(x, z)], y)
            self.assertLessEqual(abs(y - before[(x, z)]), 2)

    def test_it_goes_round_nothing_but_leaves_houses_and_water_alone(self):
        b, g = field()
        spot = village.settle(b, g, *village.house(width=12, storeys=1, rooms=("living",)), at=(0, 4), side="south")
        land.dig(b, g, ((14, -6), (24, 6)), depth=3, water=True)
        house = {p: s for p, s in b.blocks.items() if (p[0], p[2]) in spot.foot}
        wet = dict(g.water)
        ways = village.street(b, g, [(-26, 0), (26, 0)], width=4)
        self.assertEqual(house, {p: b.blocks[p] for p in house})
        self.assertEqual(wet, dict(g.water))
        self.assertFalse(set(ways) & (spot.foot | set(wet)))

    def test_a_door_joins_its_street(self):
        b, g = field()
        ways = village.street(b, g, [(-26, 14), (26, 14)], width=4, spec="cobblestone")
        spot = village.settle(b, g, *village.house(width=12, storeys=1, rooms=("living",)), at=(0, 4), side="south")
        laid = village.doorstep(b, g, spot, ways, spec="cobblestone")
        self.assertIn(spot.door, laid)
        for z in range(4, 12):
            self.assertEqual(b.get(0, g[(0, z)], z), "minecraft:cobblestone", z)


class Market(unittest.TestCase):
    def test_a_square_is_level_and_joins_the_slope(self):
        b, g = field(lambda x, z: (x + 30) // 8)
        paved = village.square(b, g, 0, 0, 10, spec="cobblestone")
        y = paved[(0, 0)]
        self.assertGreater(len(paved), 250)
        self.assertEqual({y}, set(paved.values()))
        self.assertTrue(all(b.get(x, y, z) != AIR and free(b, (x, y + 1, z)) for x, z in paved))
        seen = walk(b, (0, y + 1, 0))
        self.assertTrue({(-28, g[(-28, 0)] + 1, 0), (28, g[(28, 0)] + 1, 0)} <= seen)

    def test_stalls_look_where_they_are_asked_and_hold(self):
        for goods in village.GOODS:
            for side, (i, j) in STEP.items():
                with self.subTest(goods=goods, side=side):
                    b, g = field()
                    village.stall(b, 0, 1, 0, side, goods=goods)
                    self.assertTrue(all(b.get(i * 0 + k * j, 1, k * i) != AIR for k in (-1, 0, 1)), "the counter")
                    self.assertTrue(free(b, (i, 1, j)))
                    self.assertEqual([t.message for t in physics.troubles(b)], [])
                    self.assertEqual([x for x in lint(b) if x.kind in BUGS], [])
        with self.assertRaisesRegex(ValueError, "bread"):
            village.stall(Build("s"), 0, 1, 0, "south", goods="swords")


class Recipe(unittest.TestCase):
    def test_one_walks_from_the_square_to_every_door(self):
        import os
        import re
        path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "references", "recipes", "village.md")
        with open(path, encoding="utf-8") as f:
            code = re.search(r"```python\n(.*?)```", f.read(), re.S).group(1)
        ns, spots, settle = {}, [], village.settle
        try:
            village.settle = lambda *a, **k: spots.append(settle(*a, **k)) or spots[-1]
            exec(code, ns)
            b = ns["build"]()
        finally:
            village.settle = settle
        self.assertEqual(len(spots), 11)
        x, z = 4, 4
        y = next(y for y in range(30, -5, -1) if stand(b, (x, y, z)))
        seen = walk(b, (x, y, z))
        for s in spots:
            self.assertIn((s.door[0], s.y + 2, s.door[1]), seen)          # on the step before the door
            self.assertGreater(sum(1 for p in seen if (p[0], p[2]) in s.foot and p[1] == s.y + 2), 8, s.door)


class Beds(unittest.TestCase):
    def test_sand_under_water_with_nothing_below_would_let_the_lake_out(self):
        b = Build("tank")
        b.fill(0, 0, 0, 6, 4, 6, "stone")
        b.fill(1, 0, 1, 5, 2, 5, "sand")
        b.fill(1, 3, 1, 5, 4, 5, "water")
        b.fill(8, 0, 0, 10, 2, 2, "sand")                        # a dry heap: it lies on the ground of the world
        physics.mend(b)
        self.assertEqual(b.get(3, 0, 3), "minecraft:stone")
        self.assertEqual(b.get(3, 1, 3), "minecraft:sand")
        self.assertEqual(b.get(9, 0, 1), "minecraft:sand")


if __name__ == "__main__":
    unittest.main()
