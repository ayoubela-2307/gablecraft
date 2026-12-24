"""Gothic stonework: pointed arches, windows, roses, rib vaults, flying buttresses, pinnacles, portals and spires."""
import unittest

import _paths  # noqa: F401
from mcbuild import Build, gothic, lint, physics
from mcbuild.build import AIR

FACES = {"north": (0, -1), "south": (0, 1), "west": (-1, 0), "east": (1, 0)}


def solid(b):
    return {p: s for p, s in b.blocks.items() if s != AIR}


def pieces(cells, corners=True):
    """How many pieces the cells make."""
    cells, n = set(cells), 0
    while cells:
        todo, n = [cells.pop()], n + 1
        while todo:
            x, y, z = todo.pop()
            near = {(x + i, y + j, z + k) for i in (-1, 0, 1) for j in (-1, 0, 1) for k in (-1, 0, 1) if corners or abs(i) + abs(j) + abs(k) == 1} & cells
            cells -= near
            todo += near
    return n


def wall(facing, half=9, height=24, thick=2):
    """A wall whose outer face passes through (0, *, 0) and looks to `facing`."""
    b, (i, j) = Build("wall"), FACES[facing]
    for a in range(-half, half + 1):
        for k in range(thick):
            b.fill(a * abs(j) - i * k, 0, a * abs(i) - j * k, a * abs(j) - i * k, height - 1, a * abs(i) - j * k, "stone")
    return b


def leaks(b, start, out):
    """Can one fly from `start` to a cell where out(cell) is true, through the air only? Stops 3 cells out of the build."""
    (x0, y0, z0), (w, h, l) = b.bounds()
    seen, todo = {start}, [start]
    while todo:
        x, y, z = todo.pop()
        if out((x, y, z)):
            return (x, y, z)
        for q in ((x + 1, y, z), (x - 1, y, z), (x, y + 1, z), (x, y - 1, z), (x, y, z + 1), (x, y, z - 1)):
            if q not in seen and x0 <= q[0] < x0 + w and y0 <= q[1] <= y0 + h and z0 <= q[2] < z0 + l and b.get(*q) == AIR:
                seen.add(q)
                todo.append(q)
    return None


class Arches(unittest.TestCase):
    def test_the_curve(self):
        for span, rise in ((5, 5), (13, 12), (7, 12), (3, 2.6)):
            top = [gothic.rise_at(u / 4, span, rise) for u in range(0, 2 * span + 1)]
            self.assertAlmostEqual(top[0], rise)
            self.assertAlmostEqual(top[-1], 0, places=5)
            self.assertEqual(top, sorted(top, reverse=True))
            self.assertAlmostEqual(gothic.rise_at(-1, span, rise), gothic.rise_at(1, span, rise))
        self.assertEqual(gothic.rise_at(9, 5, 5), 0)

    def test_an_opening_in_a_wall(self):
        for facing, (i, j) in FACES.items():
            with self.subTest(facing):
                b = wall(facing)
                cut = gothic.arch(b, 0, 2, 0, facing, width=5, height=10, depth=2, frame="calcite")
                at = lambda a, y, k: (a * abs(j) - i * k, y, a * abs(i) - j * k)
                for k in (0, 1):
                    rows = {y: [a for a in range(-9, 10) if b.get(*at(a, y, k)) == AIR] for y in range(24)}
                    self.assertEqual(rows[2], [-2, -1, 0, 1, 2])
                    self.assertEqual(rows[11], [0])
                    self.assertEqual((rows[1], rows[12]), ([], []))
                    self.assertTrue(all(r == [-a for a in reversed(r)] for r in rows.values()))
                self.assertEqual(cut, {p for p, s in b.blocks.items() if s == AIR})
                self.assertEqual({p for p, s in b.blocks.items() if s == "minecraft:calcite"} & {at(a, y, 1) for a in range(-9, 10) for y in range(24)}, set())
                for y in range(2, 8):
                    self.assertEqual(b.get(*at(3, y, 0)), "minecraft:calcite")

    def test_a_middle_is_needed(self):
        with self.assertRaisesRegex(ValueError, "odd"):
            gothic.arch(wall("south"), 0, 2, 0, "south", width=4, height=9)
        with self.assertRaisesRegex(ValueError, "height"):
            gothic.arch(wall("south"), 0, 2, 0, "south", width=7, height=4)


class Glass(unittest.TestCase):
    def test_a_window_is_closed_symmetric_and_coloured(self):
        for facing, (i, j) in FACES.items():
            for width, height in ((1, 5), (3, 9), (5, 13), (7, 18)):
                with self.subTest(facing=facing, width=width):
                    b = wall(facing)
                    gothic.window(b, 0, 2, 0, facing, width=width, height=height, depth=2, frame="calcite")
                    self.assertIsNone(leaks(b, (0, 6, 0), lambda p: p[0] * i + p[2] * j < -1))
                    glass = {p: s for p, s in b.blocks.items() if "stained_glass" in s}
                    self.assertFalse([s for s in glass.values() if "pane" in s])
                    self.assertGreaterEqual(len(set(glass.values())), 2 if width < 3 else 3)
                    for (x, y, z), s in glass.items():
                        self.assertEqual(b.get(-x if j else x, y, -z if i else z), s)
                        self.assertEqual(x * i + z * j, -1, "the glass stands back from the face")
                    self.assertEqual(physics.troubles(b), [])

    def test_a_wide_window_has_mullions(self):
        b = wall("south")
        gothic.window(b, 0, 2, 0, "south", width=5, height=13, frame="calcite")
        self.assertEqual(b.get(0, 4, -1), "minecraft:calcite")
        self.assertIn("glass", b.get(1, 4, -1))
        self.assertIn("glass", b.get(0, 13, -1))

    def test_a_rose(self):
        for facing, (i, j) in FACES.items():
            for r in (3, 5, 6, 8):
                with self.subTest(facing=facing, radius=r):
                    b = wall(facing, half=11, height=26)
                    gothic.rose(b, 0, 12, 0, facing, radius=r, stone="calcite")
                    self.assertIsNone(leaks(b, (r * abs(j) - (2 if r > 3 else 1) * abs(j), 12, r * abs(i) - (2 if r > 3 else 1) * abs(i)), lambda p: p[0] * i + p[2] * j < -1))
                    plane = {((p[0] if j else p[2]), p[1] - 12): s for p, s in b.blocks.items() if p[0] * i + p[2] * j == -1 and "stone" not in s.split(":")[1][:5]}
                    glass = {p: s for p, s in plane.items() if "glass" in s}
                    self.assertTrue(all(plane.get((-a, y)) == s and plane.get((a, -y)) == s for (a, y), s in plane.items()))
                    self.assertGreaterEqual(len(set(glass.values())), 3)
                    self.assertGreater(len(glass), 1.2 * r * r)
                    self.assertEqual(pieces((a, y, 0) for (a, y), s in plane.items() if s == "minecraft:calcite"), 1)


class Vaults(unittest.TestCase):
    def room(self, x1, z1, y=8, rise=7, **k):
        b = Build("room")
        b.walls(-1, 0, -1, x1 + 1, y + rise + 4, z1 + 1, "stone")
        gothic.rib_vault(b, 0, 0, x1, z1, y, rise, web="calcite", rib="stone_bricks", boss="gold_block", **k)
        return b

    def test_a_bay_is_closed_and_as_high_as_asked(self):
        for x1, z1 in ((12, 8), (6, 6), (5, 8), (12, 12), (4, 4)):
            for walls in ("xz", "x", ""):
                with self.subTest(size=(x1, z1), walls=walls):
                    b = self.room(x1, z1, walls=walls)
                    mid = (x1 // 2, 2, z1 // 2)
                    self.assertIsNone(leaks(b, mid, lambda p: p[1] > 8 + 7 + 2))
                    under = min(y for y in range(8, 24) if b.get(x1 // 2, y, z1 // 2) != AIR)
                    self.assertIn(under, (13, 14, 15) if x1 == 4 else (14, 15))              # a narrow bay is steep, its ribs hang lower
                    self.assertTrue(all(b.get(x, y, z) == AIR for x in range(x1 + 1) for z in range(z1 + 1) for y in range(0, 7)))
                    for (x, y, z), s in b.blocks.items():
                        self.assertEqual(b.get(x1 - x, y, z), s)
                        self.assertEqual(b.get(x, y, z1 - z), s)
                    self.assertEqual(pieces(p for p, s in b.blocks.items() if s in ("minecraft:stone_bricks", "minecraft:gold_block")), 1)

    def test_bays_in_a_row_make_one_vault(self):
        b = Build("nave")
        b.walls(-1, 0, -1, 13, 22, 25, "stone")
        for z in (0, 8, 16):
            gothic.rib_vault(b, 0, z, 12, z + 8, 8, 9, walls="x")
        self.assertIsNone(leaks(b, (6, 2, 12), lambda p: p[1] > 20))
        heights = [min(y for y in range(8, 24) if b.get(6, y, z) != AIR) for z in range(25)]
        self.assertGreaterEqual(min(heights), 15)

    def test_round_the_choir(self):
        for facing, (i, j) in FACES.items():
            with self.subTest(facing):
                b = Build("apse")
                for x in range(-18, 19):
                    for z in range(-18, 19):
                        r = (x * x + z * z) ** .5
                        if x * i + z * j >= 0 and (6.5 <= r < 8.5 or 14.5 <= r < 16.5):
                            b.fill(x, 0, z, x, 30, z, "stone")
                        elif x * i + z * j == -1 and r < 17:
                            b.fill(x, 0, z, x, 30, z, "stone")
                gothic.apse_vault(b, 0, 0, facing, 6.5, 10, 9)
                gothic.apse_vault(b, 0, 0, facing, 14.5, 5, 5, inner=8.5)
                self.assertIsNone(leaks(b, (3 * i, 2, 3 * j), lambda p: p[1] > 21))
                self.assertIsNone(leaks(b, (11 * i, 2, 11 * j), lambda p: p[1] > 12))
                self.assertEqual(b.get(3 * i, 6, 3 * j), AIR)


    def test_openings_and_windows_of_a_round_end(self):
        for facing in ("north", "east", (.588, .809)):
            for glass in (None, "blue"):
                with self.subTest(facing=facing, glass=glass):
                    b = Build("ring")
                    for x in range(-20, 21):
                        for z in range(-20, 21):
                            if 10.5 <= (x * x + z * z) ** .5 < 12.5:
                                b.fill(x, 0, z, x, 16, z, "stone")
                    b.fill(-20, 17, -20, 20, 18, 20, "stone")          # a lid, or one flies over the wall
                    n = gothic.apse_openings(b, 0, 0, facing, 10.5, 12.5, 2, width=5, height=10, bays=5, glass=glass, frame="calcite")
                    self.assertGreater(n, 5 * 2 * 40 if glass is None else 5 * 40)
                    out = leaks(b, (0, 4, 0), lambda p: p[1] < 14 and (p[0] ** 2 + p[2] ** 2) ** .5 > 13)
                    self.assertEqual(out is None, glass is not None)
                    i, j = FACES[facing] if isinstance(facing, str) else facing
                    behind = [p for p, s in b.blocks.items() if s != "minecraft:stone" and p[0] * i + p[2] * j < -2.5]
                    self.assertEqual(behind, [], "only the side it looks to")


class Outside(unittest.TestCase):
    def test_a_flying_buttress_leans_on_its_pier(self):
        for facing, (i, j) in FACES.items():
            with self.subTest(facing):
                b = Build("f")
                b.fill(-6 * abs(j), 0, -6 * abs(i), 6 * abs(j), 30, 6 * abs(i), "stone")
                b.fill(9 * i, 0, 9 * j, 11 * i, 22, 11 * j, "stone")
                n = gothic.flying_buttress(b, i, 26, j, facing, reach=8, drop=6, spec="calcite")
                self.assertGreater(n, 16)
                self.assertEqual(pieces(solid(b)), 1)
                for k in range(1, 9):
                    column = [y for y in range(0, 31) if b.get(k * i, y, k * j) != AIR]
                    self.assertTrue(column and column[-1] - column[0] == len(column) - 1)
                    self.assertGreaterEqual(column[0], 9)
                self.assertEqual(physics.troubles(b), [])

    def test_a_flying_buttress_in_any_direction(self):
        b = Build("f")
        n = gothic.flying_buttress(b, 6, 26, 8, (.6, .8), reach=10, drop=6)
        self.assertGreater(n, 16)
        self.assertEqual(pieces(solid(b)), 1)
        far = max(solid(b), key=lambda p: p[0] + p[2])
        self.assertEqual((far[0], far[2]), (11, 15))

    def test_a_buttress_steps_back_as_it_rises(self):
        for facing, (i, j) in FACES.items():
            b = Build("b")
            gothic.buttress(b, 0, 0, 0, facing, [(6, 4), (12, 2)], width=3, spec="calcite", cap="stone_brick")
            deep = lambda y: sum(b.get(i * k, y, j * k) != "minecraft:air" for k in range(6))
            with self.subTest(facing=facing):
                self.assertEqual([deep(y) for y in (0, 5, 6, 7, 11, 12, 13)], [4, 4, 4, 2, 2, 2, 0])
                back = {"north": "south", "south": "north", "east": "west", "west": "east"}[facing]
                for y, k in ((6, 3), (12, 1)):
                    self.assertIn(f"stone_brick_stairs[facing={back}", b.get(i * k, y, j * k))
                self.assertEqual({(p[0] * j, p[2] * i) for p in b.blocks} - {(a * j, a * i) for a in (-1, 0, 1)}, set())
        for bad in ([], [(6, 2), (5, 1)], [(6, 2), (9, 3)]):
            with self.assertRaises(ValueError):
                gothic.buttress(Build("b"), 0, 0, 0, "south", bad)

    def test_a_roof_goes_round_the_end(self):
        from mcbuild import roofs
        for facing, (i, j) in FACES.items():
            b = Build("r")
            x0, z0, x1, z1 = (-6, 0, 6, 20) if facing == "north" else (-6, -20, 6, 0) if facing == "south" else (0, -6, 20, 6) if facing == "west" else (-20, -6, 0, 6)
            roofs.pitched(b, x0, z0, x1, z1, 10, "deepslate_tile", ridge="z" if j else "x", pitch="steep", overhang=0)
            before = dict(b.blocks)
            n = gothic.round_roof(b, 0, 0, facing, 6.5, 10)
            with self.subTest(facing=facing):
                self.assertGreater(n, 100)
                self.assertEqual({p: b.blocks[p] for p in before}, before)
                new = set(b.blocks) - set(before)
                self.assertTrue(all(p[0] * i + p[2] * j > 0 for p in new))
                for a in range(-6, 7):                          # closed from above, as high as the straight roof at the same distance
                    for k in range(1, 7):
                        if (a * a + k * k) ** .5 < 6.5:
                            x, z = a * abs(j) + k * i, a * abs(i) + k * j
                            r = min(6, round((a * a + k * k) ** .5))
                            top = max(p[1] for p in before if (p[0], p[2]) == ((r, -j) if j else (-i, r)))
                            self.assertEqual(max(p[1] for p in b.blocks if (p[0], p[2]) == (x, z)), top)

    def test_an_arcade(self):
        for facing in FACES:
            b = Build("a")
            n = gothic.arcade(b, 0, 0, 0, facing, 3, 4, back="deepslate_tiles")
            along = lambda a, h, k=0: (a if facing in ("north", "south") else -k * FACES[facing][0], h, a if facing in ("east", "west") else -k * FACES[facing][1])
            with self.subTest(facing=facing):
                self.assertEqual(n, 40)
                for a in range(10):
                    self.assertEqual("wall" in b.get(*along(a, 0)), a % 3 == 0)
                    self.assertEqual(b.get(*along(a, 2)) == "minecraft:air", a % 3 != 0)
                    self.assertIn("deepslate_tiles", b.get(*along(a, 1, 1)))
                left, right = b.get(*along(1, 3)), b.get(*along(2, 3))      # two stairs that lean on the posts
                self.assertIn("facing=" + ("west" if facing in ("north", "south") else "north"), left)
                self.assertIn("facing=" + ("east" if facing in ("north", "south") else "south"), right)
        with self.assertRaises(ValueError):
            gothic.arcade(Build("a"), 0, 0, 0, "south", 0)

    def test_a_gable(self):
        for fill in (None, "calcite"):
            b = Build("g")
            n = gothic.gable(b, 0, 10, 0, "south", 9, 8, fill=fill)
            with self.subTest(fill=fill):
                self.assertEqual(n, len(b.blocks))
                self.assertEqual({p[2] for p in b.blocks}, {0})
                self.assertEqual({p: 1 for p in b.blocks}, {(-x, y, z): 1 for x, y, z in b.blocks})
                self.assertEqual(max(p[1] for p in b.blocks), 19)
                self.assertEqual(pieces(solid(b)), 1)
                self.assertEqual(b.get(0, 12, 0), "minecraft:air" if fill is None else "minecraft:calcite")
        with self.assertRaises(ValueError):
            gothic.gable(Build("g"), 0, 0, 0, "south", 1, 5)

    def test_a_flying_buttress_is_no_flight_of_stairs(self):
        b = Build("f")
        b.fill(-3, 0, 0, 3, 24, 1, "calcite")                                 # the high wall
        b.fill(-1, 0, 9, 1, 14, 12, "calcite")                                # the pier
        gothic.flying_buttress(b, 0, 20, 2, "south", 7, 6)
        self.assertNotIn("bad_steps", [i.kind for i in lint(b)])

    def test_a_rib_before_a_corner_of_a_window_does_not_make_it_blind(self):
        for hidden, blind in ((2, False), (11, True)):
            b = Build("w")
            b.fill(-6, 0, 0, 6, 16, 1, "calcite")
            gothic.window(b, 0, 2, 1, "south", 5, 11)
            b.fill(-6, 13 - hidden, -1, 6, 16, -1, "stone_bricks")            # the vault, or a wall nobody cut
            self.assertEqual("blind_window" in [i.kind for i in lint(b)], blind, hidden)

    def test_a_pinnacle(self):
        for size in (1, 3):
            b = Build("p")
            gothic.pinnacle(b, 0, 5, 0, height=8, size=size)
            cells = solid(b)
            self.assertEqual((min(y for _, y, _ in cells), max(y for _, y, _ in cells)), (5, 12))
            self.assertEqual(pieces(cells), 1)
            self.assertLessEqual(max(abs(x) for x, _, _ in cells), size // 2 + 1)
            self.assertEqual([p for p in cells if p[1] == 12], [(0, 12, 0)])

    def test_a_spire_narrows_to_a_point(self):
        b = Build("s")
        b.fill(-5, 0, -5, 5, 0, 5, "stone")
        gothic.spire(b, 0, 0, 1, 5, 26)
        cells = solid(b)
        wide = [max(abs(x) for x, y, z in cells if y == k) for k in range(1, 26)]
        self.assertTrue(all(a + 1 >= c for a, c in zip(wide, wide[1:])))
        self.assertLessEqual(wide[-1], 1)
        self.assertEqual(pieces(cells), 1)
        self.assertEqual(b.get(0, 3, 0), AIR)
        self.assertEqual(max(y for _, y, _ in cells), 26)

    def test_a_portal_one_can_walk_through(self):
        for facing, (i, j) in FACES.items():
            for width, height, doors in ((3, 9, True), (5, 13, True), (3, 8, False)):
                with self.subTest(facing=facing, width=width):
                    b = wall(facing, half=12, height=26, thick=4)
                    b.fill(-14, -1, -14, 14, -1, 14, "stone")
                    gothic.portal(b, 0, 0, 0, facing, width=width, height=height, orders=3, doors=doors)
                    at = lambda a, y, k: (a * abs(j) - i * k, y, a * abs(i) - j * k)
                    ways = [a for a in range(-2, 3) if all(physics.passable(b.get(*at(a, y, k))) or "_door[" in b.get(*at(a, y, k)) for y in (0, 1) for k in range(4))]
                    self.assertTrue(ways)
                    wide = [sum(b.get(*at(a, 1, k)) == AIR or "_door[" in b.get(*at(a, 1, k)) for a in range(-12, 13)) for k in range(4)]
                    self.assertGreater(wide[0], wide[2])
                    self.assertEqual(any("_door[" in s for s in b.blocks.values()), doors)
                    self.assertEqual(physics.troubles(b), [])


if __name__ == "__main__":
    unittest.main()
