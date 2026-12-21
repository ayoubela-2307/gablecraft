"""Round walls and rooms, rivers and boats: the shapes fresh builders had to invent by hand."""
import unittest

import _paths  # noqa: F401  (puts scripts/ on the path)
from mcbuild import Build, elements, interiors, nature, props, shapes
from mcbuild.lint import BUGS, lint

AIR = "minecraft:air"
WATER = "minecraft:water"
STEPS = {"east": (1, 0), "west": (-1, 0), "south": (0, 1), "north": (0, -1)}


def layer(b, y):
    return {(x, z) for (x, yy, z), s in b.blocks.items() if yy == y and s != AIR}


def bugs(b):
    return [i.message for i in lint(b) if i.kind in BUGS]


class RoundedBox(unittest.TestCase):
    def test_corners_are_round_and_sides_straight(self):
        b = Build("box")
        shapes.rounded_box(b, 0, 0, 12, 8, 0, 0, 3, "stone")
        cells = layer(b, 0)
        self.assertNotIn((0, 0), cells)
        self.assertNotIn((12, 8), cells)
        for side in ((6, 0), (6, 8), (0, 4), (12, 4), (3, 0), (0, 3)):
            self.assertIn(side, cells)
        self.assertEqual(cells, {(12 - x, z) for x, z in cells})          # same corners on both sides
        self.assertEqual(cells, {(x, 8 - z) for x, z in cells})

    def test_no_radius_is_a_plain_box(self):
        b = Build("box")
        shapes.rounded_box(b, 0, 0, 6, 4, 0, 2, 0, "stone")
        self.assertEqual(len(b.blocks), 7 * 5 * 3)

    def test_hollow_keeps_the_inside_closed(self):
        b = Build("box")
        shapes.rounded_box(b, 0, 0, 14, 10, 0, 3, 4, "stone", hollow=True)
        wall = layer(b, 1)
        self.assertNotIn((7, 5), wall)
        seen, todo = {(7, 5)}, [(7, 5)]                  # walk from the middle: never out of the box
        for x, z in todo:
            self.assertTrue(0 <= x <= 14 and 0 <= z <= 10, (x, z))
            for dx, dz in STEPS.values():
                n = (x + dx, z + dz)
                if n not in wall and n not in seen:
                    seen.add(n)
                    todo.append(n)

    def test_radius_too_big(self):
        with self.assertRaises(ValueError):
            shapes.rounded_box(Build("box"), 0, 0, 6, 4, 0, 0, 3, "stone")


class AroundARoundWall(unittest.TestCase):
    def test_cells_on_the_wall_facing_out(self):
        for r in (3, 4, 5, 7):
            shell = Build("t")
            shapes.cylinder(shell, 0, 0, 0, 0, r, "stone", hollow=True)
            wall = layer(shell, 0)
            disc = Build("d")
            shapes.cylinder(disc, 0, 0, 0, 0, r, "stone")
            inside = layer(disc, 0) - wall
            spots = shapes.around(0, 0, r, 8)
            self.assertEqual(len(spots), 8, r)
            self.assertEqual(len({(x, z) for x, z, _ in spots}), 8, r)
            for x, z, facing in spots:
                dx, dz = STEPS[facing]
                self.assertIn((x, z), wall, (r, x, z))
                self.assertNotIn((x + dx, z + dz), layer(disc, 0), (r, x, z, facing))
                self.assertIn((x - dx, z - dz), inside, (r, x, z, facing))

    def test_first_one_faces_the_start_angle(self):
        x, z, facing = shapes.around(0, 0, 6, 4)[0]
        self.assertEqual(facing, "east")
        x, z, facing = shapes.around(0, 0, 6, 4, start=90)[0]
        self.assertEqual(facing, "south")

    def test_windows_all_round_a_tower(self):
        b = Build("tower")
        shapes.cylinder(b, 0, 0, 0, 0, 5, "stone")
        shapes.cylinder(b, 0, 0, 1, 6, 5, "stone_bricks", hollow=True)
        for x, z, facing in shapes.around(0, 0, 5, 8):
            elements.window(b, x, 2, z, facing)
        panes = [p for p, s in b.blocks.items() if "glass" in s]
        self.assertGreaterEqual(len(panes), 8)


class RoundRoom(unittest.TestCase):
    def tower(self, r):
        b = Build("tower")
        b.fill(-r - 3, 0, -r - 3, r + 3, 0, r + 3, "grass_block")      # ground all round: outside is free floor too
        shapes.cylinder(b, 0, 0, 0, 0, r, "stone")
        shapes.cylinder(b, 0, 0, 1, 5, r, "stone_bricks", hollow=True)
        shapes.cylinder(b, 0, 0, 5, 5, r, "spruce_planks")
        elements.door(b, 0, 1, r, "south", wood="spruce")
        return b

    def test_furnished_inside_the_wall_only(self):
        for r in (4, 5, 6):
            for room in ("living", "bedroom", "library", "kitchen"):
                b = self.tower(r)
                before = dict(b.blocks)
                n = interiors.furnish_round(b, 0, 0, r, 1, room)
                self.assertGreaterEqual(n, 4 + 2 * r, (r, room))
                disc, wall = Build("d"), Build("w")
                shapes.cylinder(disc, 0, 0, 0, 0, r, "stone")
                shapes.cylinder(wall, 0, 0, 0, 0, r, "stone", hollow=True)
                inside = layer(disc, 0) - layer(wall, 0)
                changed = [p for p, s in b.blocks.items() if before.get(p, AIR) != s]
                for x, y, z in changed:
                    self.assertIn((x, z), inside, (r, room, x, y, z))
                front = b.get(0, 1, r - 1)                                 # in front of the door: free to walk
                self.assertTrue(front == AIR or front.endswith("_carpet"), (r, room, front))
                self.assertEqual(bugs(b), [], (r, room))


class River(unittest.TestCase):
    POINTS = [(-28, -6), (-10, 4), (8, -4), (28, 6)]

    def scene(self, amplitude, width=5):
        b = Build("river")
        ground = nature.terrain(b, -32, -18, 32, 18, 4, amplitude, scale=14, seed=3)
        wet = nature.river(b, ground, self.POINTS, width=width, depth=2, seed=1)
        return b, ground, wet

    def test_water_stays_where_it_is(self):
        for amplitude in (0, 3):
            b, ground, wet = self.scene(amplitude)
            self.assertGreater(len(wet), 200)
            water = {p for p, s in b.blocks.items() if s.startswith(WATER)}
            top = max(y for _, y, _ in water)
            for x, y, z in water:
                for dx, dz in STEPS.values():
                    self.assertNotEqual(b.get(x + dx, y, z + dz), AIR, (amplitude, x, y, z))
                self.assertNotEqual(b.get(x, y - 1, z), AIR, (amplitude, x, y, z))
            surface = {y for x, y, z in water if not b.get(x, y + 1, z).startswith(WATER)}
            self.assertEqual(surface, {top}, amplitude)
            self.assertEqual(bugs(b), [], amplitude)

    def test_one_water_level(self):
        b, ground, wet = self.scene(3)
        tops = {max(y for (x, y, z) in b.blocks if (x, z) == c and b.get(x, y, z).startswith(WATER)) for c in wet}
        self.assertEqual(len(tops), 1)
        for c in wet:
            self.assertLess(ground[c], min(tops))                      # ground updated: the bed

    def test_width(self):
        for width in (3, 5, 8):
            b, ground, wet = self.scene(0, width)
            across = [z for x, z in wet if x == 0]
            self.assertTrue(width - 1 <= len(across) <= width + 2, (width, len(across)))

    def test_banks_slope_up(self):
        b, ground, wet = self.scene(0)
        far = ground[(0, 17)]
        for z in range(-18, 19):
            if (0, z) in ground and (0, z) not in wet:
                self.assertLessEqual(ground[(0, z)], far)


class Boats(unittest.TestCase):
    def sea(self):
        b = Build("sea")
        b.fill(-24, -4, -24, 24, -4, 24, "sand")
        b.fill(-24, -3, -24, 24, 0, 24, "water")
        return b

    def test_bow_points_where_asked(self):
        for kind, length in (("row", 6), ("sail", 13)):
            for facing, (dx, dz) in STEPS.items():
                b = self.sea()
                before = dict(b.blocks)
                props.boat(b, 0, 0, 0, facing, kind=kind, paint="mangrove")
                boat = [p for p, s in b.blocks.items() if before.get(p) != s and s not in (AIR, WATER)]
                along = [x * dx + z * dz for x, _, z in boat]
                side = [x * dz - z * dx for x, _, z in boat]
                self.assertEqual(min(along), 0, (kind, facing))
                self.assertGreaterEqual(max(along) + 1, length, (kind, facing))
                self.assertLessEqual(max(abs(s) for s in side), 2 if kind == "sail" else 1, (kind, facing))
                self.assertEqual(bugs(b), [], (kind, facing))

    def test_dry_inside(self):
        b = self.sea()
        props.boat(b, 0, 0, 0, "east", kind="row")
        self.assertEqual(b.get(2, 1, 0), AIR)
        self.assertFalse(b.get(3, 0, 0).startswith(WATER))

    def test_unknown_kind(self):
        with self.assertRaises(ValueError):
            props.boat(self.sea(), 0, 0, 0, "east", kind="galleon")



class CratesTests(unittest.TestCase):
    def test_nothing_stands_on_a_chest(self):
        for seed in range(40):
            b = Build("crates")
            b.fill(-3, 0, -3, 6, 0, 6, "stone")
            props.crates(b, 1, 1, 1, n=6, seed=seed)
            self.assertEqual([i.message for i in lint(b) if i.kind == "would_drop"], [], seed)


if __name__ == "__main__":
    unittest.main()
