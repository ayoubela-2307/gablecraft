"""Steam and copper: cog wheels, clocks, pipes, factory chimneys, barrel roofs and an airship."""
import math
import unittest

import _paths  # noqa: F401
from mcbuild import Build, light, physics, roofs, steam
from mcbuild.build import AIR

FACES = {"north": (0, -1), "south": (0, 1), "west": (-1, 0), "east": (1, 0)}


def solid(b):
    return {p: s for p, s in b.blocks.items() if s != AIR}


def one_piece(cells):
    """Do the cells hold together, corners included?"""
    cells = set(cells)
    todo = [cells.pop()]
    while todo:
        x, y, z = todo.pop()
        near = {(x + i, y + j, z + k) for i in (-1, 0, 1) for j in (-1, 0, 1) for k in (-1, 0, 1)} & cells
        cells -= near
        todo += near
    return not cells


class GearTests(unittest.TestCase):
    def test_a_gear_is_a_flat_toothed_ring_on_a_hub(self):
        for axis, flat in (("x", 0), ("y", 1), ("z", 2)):
            b = Build("t")
            n = steam.gear(b, 10, 20, 30, axis, 5, "copper_block", hub="gold_block")
            cells = solid(b)
            self.assertEqual(n, len(cells))
            self.assertEqual({p[flat] for p in cells}, {(10, 20, 30)[flat]}, axis)
            self.assertEqual(b.get(10, 20, 30), "minecraft:gold_block")
            far = [math.dist(p, (10, 20, 30)) for p in cells]
            self.assertTrue(5.5 < max(far) < 7, max(far))
            self.assertTrue(one_piece(cells), axis)

    def test_the_teeth_go_round_with_gaps_between_them(self):
        b = Build("t")
        steam.gear(b, 0, 0, 0, "z", 8, "copper_block", tooth="gold_block", teeth=12, hub="copper_block")
        teeth = {p for p, s in solid(b).items() if s == "minecraft:gold_block"}
        sizes = []
        while teeth:
            todo = [teeth.pop()]
            sizes.append(0)
            while todo:
                x, y, _ = todo.pop()
                sizes[-1] += 1
                near = {(x + i, y + j, 0) for i in (-1, 0, 1) for j in (-1, 0, 1)} & teeth
                teeth -= near
                todo += near
        self.assertEqual(len(sizes), 12, sizes)
        self.assertLessEqual(max(sizes) - min(sizes), 2, sizes)

    def test_no_spokes_leaves_the_wheel_open_and_no_hub_too(self):
        b = Build("t")
        b.fill(-9, -9, 0, 9, 9, 0, "glass")
        steam.gear(b, 0, 0, 0, "z", 6, "copper_block", spokes=0, hub=None)
        self.assertEqual({b.get(x, 0, 0) for x in range(-3, 4)}, {"minecraft:glass"})

    def test_bad_values(self):
        for bad in ({"axis": "w"}, {"radius": 0}, {"teeth": 2}, {"spokes": -1}):
            with self.assertRaises(ValueError, msg=str(bad)):
                steam.gear(Build("t"), 0, 0, 0, **bad)


class ClockTests(unittest.TestCase):
    def dial(self, facing, hour, minute):
        """The cells of the hands as (right, up) for someone who looks at the clock."""
        b = Build("t")
        dx, dz = FACES[facing]
        b.fill(-8, 0, -8, 8, 16, 8, "bricks")
        steam.clock(b, 8 * dx, 8, 8 * dz, facing, 5, hour=hour, minute=minute, hand="black_concrete", mark="gray_concrete", dial="white_concrete")
        right = (dz, -dx)
        return {(x * right[0] + z * right[1], y - 8) for (x, y, z), s in b.blocks.items() if s == "minecraft:black_concrete"}, b

    def test_the_hands_show_the_time_on_every_side(self):
        for facing in FACES:
            hands, _ = self.dial(facing, 3, 0)
            self.assertEqual(max(v for u, v in hands if u == 0), 4, facing)           # the long hand up
            self.assertEqual(max(u for u, v in hands if v == 0), 3, facing)           # the short one to the right
            self.assertEqual(min(u for u, v in hands), 0, facing)
            self.assertEqual(min(v for u, v in hands), 0, facing)
            hands, _ = self.dial(facing, 9, 30)
            self.assertLess(min(u for u, v in hands), -1, facing)
            self.assertEqual(min(v for u, v in hands), -4, facing)

    def test_the_dial_is_in_the_wall_and_its_ring_in_front(self):
        for facing, (dx, dz) in FACES.items():
            _, b = self.dial(facing, 10, 10)
            self.assertEqual(b.get(8 * dx, 8 + 2, 8 * dz)[10:], "white_concrete")
            out = [p for p in solid(b) if p[0] * dx + p[2] * dz == 9]
            self.assertGreater(len(out), 20, facing)
            self.assertTrue(all(math.hypot(p[1] - 8, p[0] * dz + p[2] * dx) > 5 for p in out), facing)

    def test_bad_values(self):
        for bad in ({"facing": "up"}, {"radius": 2}, {"hour": 25}, {"minute": 60}):
            args = dict({"facing": "south"}, **bad)
            with self.assertRaises(ValueError, msg=str(bad)):
                steam.clock(Build("t"), 0, 0, 0, **args)


class PipeTests(unittest.TestCase):
    def test_a_pipe_follows_its_points_with_a_joint_at_each_bend(self):
        b = Build("t")
        n = steam.pipe(b, [(0, 0, 0), (0, 6, 0), (7, 6, 0), (7, 6, -3)], "copper_block", "cut_copper")
        cells = solid(b)
        self.assertEqual((n, len(cells)), (17, 17))
        for p in ((0, 0, 0), (0, 6, 0), (7, 6, 0), (7, 6, -3)):
            self.assertEqual(cells[p], "minecraft:cut_copper", p)
        self.assertEqual(cells[(3, 6, 0)], "minecraft:copper_block")

    def test_a_thin_pipe_is_made_of_rods_that_lie_along_it(self):
        b = Build("t")
        steam.pipe(b, [(0, 0, 0), (0, 4, 0), (5, 4, 0)], thin=True)
        self.assertIn("facing=up", b.get(0, 2, 0))
        self.assertIn("lightning_rod", b.get(0, 2, 0))
        self.assertIn("facing=east", b.get(3, 4, 0))

    def test_a_slanted_leg_or_a_single_point_is_refused(self):
        for bad in ([(0, 0, 0), (3, 3, 0)], [(0, 0, 0)], [(0, 0, 0), (0, 0, 0)]):
            with self.assertRaises(ValueError, msg=str(bad)):
                steam.pipe(Build("t"), bad)


class SmokestackTests(unittest.TestCase):
    def build(self, **more):
        b = Build("t")
        b.fill(-8, -1, -8, 8, -1, 8, "stone")
        steam.smokestack(b, 0, 0, 0, 40, **more)
        return b

    def test_it_narrows_as_it_rises_and_ends_with_a_crown(self):
        b = self.build(radius=4, top=2)
        wide = [max(p[0] for p in solid(b) if p[1] == y) for y in range(41)]
        self.assertEqual(sorted(wide[4:37], reverse=True), wide[4:37])
        self.assertGreater(wide[5], wide[30])
        self.assertGreater(wide[39], wide[34])

    def test_the_smoke_rises_high_and_nothing_burns_or_falls(self):
        b = self.build()
        fires = [p for p, s in solid(b).items() if "campfire" in s]
        self.assertTrue(fires)
        for x, y, z in fires:
            self.assertIn("hay_block", b.get(x, y - 1, z))
            self.assertIn("signal_fire=true", b.get(x, y, z))
            self.assertTrue(all(b.get(x, k, z) == AIR for k in range(y + 1, 44)))
        self.assertEqual(physics.troubles(b), [])
        self.assertFalse([p for p, s in solid(self.build(smoke=False)).items() if "campfire" in s or "hay" in s])

    def test_the_shaft_is_closed_all_round(self):
        b = self.build(radius=3)
        for y in (6, 20, 33):
            r = max(p[0] for p in solid(b) if p[1] == y)
            for k in range(0, 360, 10):
                a = math.radians(k)
                self.assertTrue(any(b.get(round(d * math.cos(a)), y, round(d * math.sin(a))) != AIR for d in (r, r - .5, r - 1)), (y, k))

    def test_bad_values(self):
        for bad in ({"radius": 1}, {"radius": 3, "top": 4}, {"top": 0}):
            with self.assertRaises(ValueError, msg=str(bad)):
                self.build(**bad)
        with self.assertRaises(ValueError):
            steam.smokestack(Build("t"), 0, 0, 0, 8)


class BarrelTests(unittest.TestCase):
    def roof(self, ridge="x", w=17, l=24, **more):
        b = Build("t")
        x1, z1 = (l - 1, w - 1) if ridge == "x" else (w - 1, l - 1)
        n = roofs.barrel(b, 0, 0, x1, z1, 10, "cut_copper", ridge, **more)
        return b, n, x1, z1

    def test_it_closes_the_top_and_starts_on_the_walls(self):
        for ridge in "xz":
            for w in (7, 8, 12, 17, 22):
                for rise in (None, 3, 6):
                    b, n, x1, z1 = self.roof(ridge, w, rise=rise)
                    cells = solid(b)
                    self.assertEqual(n, len(cells))
                    self.assertEqual({(x, z) for x, _, z in cells}, {(x, z) for x in range(-1, x1 + 2) for z in range(-1, z1 + 2)})
                    self.assertEqual(min(p[1] for p in cells), 10)

    def test_no_gap_between_two_steps_of_the_curve(self):
        for w in (7, 12, 17, 22, 31):
            for rise in (None, 4, 9):
                b, _, _, z1 = self.roof("x", w, rise=rise)
                layers = [{p[1] for p in solid(b) if p[0] == 5 and p[2] == z} for z in range(-1, z1 + 2)]
                for one, two in zip(layers, layers[1:]):
                    self.assertTrue(max(min(one), min(two)) <= min(max(one), max(two)) + 1, (w, rise, one, two))

    def test_both_sides_are_alike_and_the_steps_climb_to_the_ridge(self):
        b, _, x1, z1 = self.roof("x", 17)
        cells = solid(b)
        turned = {"north": "south", "south": "north"}
        for (x, y, z), s in cells.items():
            other = b.get(x, y, z1 - z)
            for a, c in turned.items():
                if f"facing={a}" in s:
                    self.assertIn(f"facing={c}", other)
                    self.assertEqual(a, "south" if z < z1 / 2 else "north")
                    break
            else:
                self.assertEqual(s, other)
        top = max(p[1] for p in cells)
        self.assertEqual({p[2] for p in cells if p[1] == top and p[2] == z1 // 2}, {z1 // 2})

    def test_rise(self):
        b, *_ = self.roof("x", 17, rise=5)
        self.assertEqual(max(p[1] for p in solid(b)), 14)
        b, *_ = self.roof("x", 17)                                                 # by default a flattened half circle
        self.assertIn(max(p[1] for p in solid(b)), (16, 17, 18))

    def test_ribs_glass_and_gables(self):
        b, _, x1, z1 = self.roof("x", 17, rib="waxed_oxidized_cut_copper", rib_every=6, glass="glass", gable_fill="bricks")
        names = {n: [p for p, s in solid(b).items() if s.startswith("minecraft:" + n)] for n in ("glass", "bricks", "waxed_oxidized")}
        self.assertTrue(all(abs(p[2] - z1 / 2) <= 2 for p in names["glass"]))
        self.assertGreater(len(names["glass"]), 40)
        self.assertEqual({p[0] for p in names["bricks"]}, {0, x1})
        ribs = {p[0] for p in names["waxed_oxidized"]}
        self.assertTrue({-1, x1 + 1} <= ribs and 3 <= len(ribs) <= 8, ribs)
        for y in range(10, 14):                                                   # the gable has no hole
            self.assertTrue(all(b.get(0, y, z) != AIR for z in range(3, z1 - 2)), y)

    def test_a_second_roof_can_be_cut_where_they_meet(self):
        b, *_ = self.roof("x", 17, cut=lambda x, y, z: x > 10)
        self.assertEqual(max(p[0] for p in solid(b)), 10)

    def test_bad_values(self):
        for bad in ({"ridge": "y"}, {"rise": 0}, {"rib_every": 1, "rib": "cut_copper"}, {"overhang": -1}):
            with self.assertRaises(ValueError, msg=str(bad)):
                roofs.barrel(Build("t"), 0, 0, 20, 12, 5, "cut_copper", **bad)


class AirshipTests(unittest.TestCase):
    def fly(self, facing="south", **more):
        b = Build("t")
        return b, steam.airship(b, 0, 60, 0, facing, **more)

    def test_the_deck_is_where_it_was_asked_and_the_bow_looks_the_right_way(self):
        for facing, (dx, dz) in FACES.items():
            b, ship = self.fly(facing)
            self.assertTrue(b.get(0, 60, 0).endswith("planks"), facing)
            self.assertEqual({b.get(0, y, 0) for y in (61, 62, 63)}, {AIR}, facing)
            along = [p[0] * dx + p[2] * dz for p in solid(b)]
            nose = [p for p in solid(b) if p[0] * dx + p[2] * dz == max(along)]
            self.assertTrue(all(abs(p[0] * dz) + abs(p[2] * dx) <= 1 for p in nose), facing)
            self.assertTrue(56 <= max(along) - min(along) + 1 <= 66, facing)

    def test_one_can_step_off_on_both_sides(self):
        for facing in FACES:
            b, ship = self.fly(facing)
            for side in (ship.port, ship.starboard):
                x, y, z = side
                self.assertEqual(y, 61)
                self.assertTrue(b.get(x, y - 1, z).endswith("planks"))
                self.assertIn("fence_gate", b.get(x, y, z))
                step = (x // max(1, abs(x)), z // max(1, abs(z)))
                for k in range(1, 4):                                          # nothing beyond it but air
                    self.assertEqual({b.get(x + step[0] * k, y + j, z + step[1] * k) for j in (0, 1)}, {AIR}, (facing, side, k))
            self.assertNotEqual(ship.port, ship.starboard)

    def test_the_whole_ship_holds_together_and_nothing_drops(self):
        for length in (52, 60, 75):
            b, _ = self.fly(length=length)
            self.assertTrue(one_piece(solid(b)), length)
            self.assertEqual(physics.troubles(b), [])

    def test_the_envelope_is_a_closed_hollow_shell(self):
        b, ship = self.fly()
        x, y, z = ship.balloon
        self.assertEqual(b.get(x, y, z), AIR)
        inside, todo = {(x, y, z)}, [(x, y, z)]
        while todo and len(inside) < 60000:
            p = todo.pop()
            for i, j, k in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
                q = (p[0] + i, p[1] + j, p[2] + k)
                if q not in inside and b.get(*q) == AIR:
                    inside.add(q)
                    todo.append(q)
        self.assertLess(len(inside), 12000)

    def test_no_monster_appears_on_board(self):
        b, _ = self.fly()
        self.assertEqual([p for p in light.dark(b) if p[1] < 66], [])

    def test_the_colours_are_free(self):
        b, _ = self.fly(canvas="white_wool", stripe="blue_wool", metal="waxed_cut_copper", wood="oak", emblem=None)
        names = {physics.name(s) for s in solid(b).values()}
        self.assertTrue({"white_wool", "blue_wool", "oak_planks"} <= names)
        self.assertFalse(names & {"smooth_sandstone", "red_wool", "spruce_planks", "brown_wool"}, names)
        b, _ = self.fly(metal="polished_andesite")                                 # for a game that has no copper lanterns yet
        self.assertFalse([n for n in {physics.name(s) for s in solid(b).values()} if "copper" in n or n == "waxed_lightning_rod"])

    def test_bad_values(self):
        for bad in ({"facing": "up"}, {"length": 40}, {"length": 120}, {"radius": 3}):
            with self.assertRaises(ValueError, msg=str(bad)):
                self.fly(**bad)


if __name__ == "__main__":
    unittest.main()
