"""What three Claudes who only had the skill stumbled on: a house, a survival base and a watchtower, from one sentence each."""
import contextlib
import io
import os
import tempfile
import unittest

import _paths  # noqa: F401
from mcbuild import Build, elements, finish, interiors, light, lint, physics, plans, props, roofs, study
from mcbuild.__main__ import main

AIR = "minecraft:air"
L = ((0, -1, 17, 11), (9, -1, 17, 18))
SIDES = {"north": (0, -1), "south": (0, 1), "east": (1, 0), "west": (-1, 0)}


def said(*args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = main(list(args))
        except SystemExit as e:
            code = e.code
    return code, out.getvalue(), err.getvalue()


def plot(size=20):
    b = Build("plot")
    b.fill(0, -2, 0, size, 0, size, "grass_block")
    return b


class FlushWing(unittest.TestCase):
    """A wing whose side is flush with the gable of the main roof."""

    def roof(self, pitch, wing=(9, 5, 17, 18, "z")):
        b = Build("r")
        plans.storey(b, plans.Plan(*L), 0, 4, "dark_oak", "calcite")
        plans.roof(b, [(0, -1, 17, 11, "x"), wing], 5, "deepslate_tile", trim="oak", pitch=pitch, gable_fill="calcite")
        return b

    def test_its_eaves_stop_at_the_gable(self):
        for pitch in roofs.PITCHES:
            for wing in ((9, 5, 17, 18, "z"), (9, -1, 17, 18, "z")):
                b = self.roof(pitch, wing)
                seen = [p for p, s in b if p[0] == 18 and 1 <= p[2] <= 9 and "deepslate" in s]
                self.assertEqual(seen, [], (pitch, wing))

    def test_no_end_of_a_verge_is_left_in_the_eaves(self):
        for pitch in roofs.PITCHES:
            b = self.roof(pitch)
            self.assertEqual([p for p, s in b if p[0] == 18 and 13 <= p[2] <= 17 and "oak" in s], [], pitch)
            self.assertEqual([z for z in range(12, 19) if not any((18, y, z) in b.blocks for y in range(2, 9))], [], pitch)

    def test_the_attic_is_closed(self):
        for pitch in roofs.PITCHES:
            b = self.roof(pitch)
            for x, z in plans.Plan(*L).ring:
                self.assertIn((x, 5, z), b.blocks, pitch)

    def test_no_slit_in_the_valley(self):
        """Half a block of sky between a step of one roof and the lower step of the other beside it."""
        for pitch in roofs.PITCHES:
            for wing in ((9, 5, 17, 18, "z"), (9, -1, 17, 18, "z"), (4, 5, 12, 18, "z")):
                b, low, top = Build("r"), {}, {}
                plans.roof(b, [(0, -1, 17, 11, "x"), wing], 5, "deepslate_tile", pitch=pitch, gable_fill="calcite")
                for (x, y, z), s in b:
                    low[(x, z)], top[(x, z)] = min(y, low.get((x, z), 99)), max(y, top.get((x, z), -99))
                slits = []
                for (x, z), y in low.items():
                    for side, (dx, dz) in SIDES.items():
                        n = (x - dx, z - dz)                     # `side` leads from n up to this column
                        s = b.get(n[0], y - 1, n[1])
                        if top.get(n) == y - 1 and not (f"facing={side}" in s or "type=top" in s or "type=double" in s or "[" not in s):
                            slits.append(((x, y, z), n, s))
                inside = {(x, z) for x in range(1, 17) for z in range(0, 11)} | {(x, z) for x in range(wing[0] + 1, wing[2]) for z in range(0, 18)}
                self.assertEqual([t for t in slits if (t[0][0], t[0][2]) in inside and t[1] in inside], [], (pitch, wing))


class VersionTests(unittest.TestCase):
    def test_finish_names_the_block_that_asks_for_it(self):
        b = plot(6)
        b.set(2, 1, 2, "leaf_litter")
        b.set(3, 1, 3, "iron_chain")
        out = io.StringIO()
        with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(out):
            r = finish(b, os.path.join(d, "x"), views=(), formats=("litematic",), version="26.3")
        line = next(t for t in out.getvalue().splitlines() if "needs Minecraft" in t)
        self.assertIn("1.21.9", line)
        self.assertIn("iron_chain", line)
        self.assertIn('version="1.21.5"', out.getvalue())              # the rename alone asks for 1.21.9
        self.assertEqual(r["needs"], "1.21.9")


class ContrastTests(unittest.TestCase):
    def test_the_frame_is_not_the_wall(self):
        b, p = Build("h"), plans.Plan((0, 0, 14, 8))
        plans.storey(b, p, 0, 4, "dark_oak", "calcite", step=3)
        plans.roof(b, [(0, 0, 14, 8, "x")], 5, "stone_brick")
        c = study.contrast(b)
        self.assertEqual(c["walls"][0], "calcite")
        self.assertTrue(c["enough"])


class DocTests(unittest.TestCase):
    def test_a_wrong_name_does_not_stop_the_others(self):
        code, out, err = said("doc", "nature.hill", "roofs.dormer")
        self.assertIn("roofs.dormer(", out)
        self.assertIn("land.hill", out + err)
        self.assertNotEqual(code, 0)

    def test_a_class_lists_what_it_can_do(self):
        code, out, _ = said("doc", "photos.Shoot")
        self.assertEqual(code, 0)
        self.assertIn(".only_seen(", out)
        self.assertIn(".lens(", out)
        code, out, _ = said("doc", "photos.Shoot.wall")
        self.assertEqual(code, 0)
        self.assertIn("photos.Shoot.wall(", out)
        self.assertIn("build: leaves out", out)
        self.assertNotEqual(said("doc", "photos.Shoot.nope")[0], 0)
        self.assertIn("interiors.ROOMS = ('living'", said("doc", "interiors.ROOMS")[1])

    def test_a_near_name(self):
        _, out, err = said("doc", "elements.stairs")
        self.assertIn("interiors.staircase", out + err)


class SmallThings(unittest.TestCase):
    def test_the_chimney_of_an_annex_beside_a_tower(self):
        b = Build("t")
        b.fill(0, 0, 0, 5, 30, 5, "stone")
        b.fill(6, 0, 0, 12, 5, 5, "stone")
        elements.chimney(b, 8, 3)
        self.assertLess(max(y for (x, y, z), s in b if (x, z) == (8, 3)), 12)

    def test_a_chimney_still_passes_a_steep_ridge(self):
        b = Build("t")
        roofs.pitched(b, 0, 0, 14, 8, 5, "spruce", pitch="steep")
        ridge = max(y for (_, y, _), _ in b)
        elements.chimney(b, 7, 1)
        self.assertGreater(max(y for (_, y, _), _ in b), ridge)

    def test_the_dormer_speaks_of_the_place_it_was_given(self):
        b = Build("t")
        roofs.gable(b, 0, 0, 12, 4, 5, "spruce", ridge="x")
        with self.assertRaises(ValueError) as e:
            roofs.dormer(b, 6, 5, 2, "south", "spruce", "calcite")
        self.assertIn("(6, 5, 2)", str(e.exception))

    def test_a_blind_window_names_what_blocks_it(self):
        b = plot()
        b.walls(4, 1, 4, 12, 5, 12, "stone_bricks")
        b.fill(7, 2, 4, 9, 3, 4, "glass_pane")
        b.fill(6, 1, 5, 10, 4, 5, "bricks")
        said_ = [i.message for i in lint(b) if i.kind == "blind_window"]
        self.assertTrue(said_)
        self.assertIn("bricks at (", said_[0])

    def test_floor_pictures_are_not_mostly_empty(self):
        from mcbuild.render import floors
        from mcbuild.render.png import read_png
        b = Build("h")
        b.fill(0, 0, 0, 14, 0, 14, "spruce_planks")
        b.walls(0, 1, 0, 14, 3, 14, "stone_bricks")
        with tempfile.TemporaryDirectory() as d:
            path = floors(b, os.path.join(d, "f.png"), [0], cell=900)
            with open(path, "rb") as f:
                w, h, _ = read_png(f.read())
        self.assertLess(h, 0.8 * w)


class LeanTo(unittest.TestCase):
    def test_it_falls_to_its_side_and_covers_all(self):
        for facing, (dx, dz) in SIDES.items():
            b = Build("l")
            top = roofs.lean_to(b, 0, 0, 5, 7, 4, facing, "spruce", trim="oak")
            cells = {(x, z): (y, s) for (x, y, z), s in b}
            self.assertTrue({(x, z) for x in range(6) for z in range(8)} <= set(cells), facing)
            self.assertEqual(max(y for y, _ in cells.values()), top)

            def height(c):
                return cells[c][0] + (0.5 if "type=top" in cells[c][1] else 0)
            for c in cells:
                n = (c[0] + dx, c[1] + dz)
                if n in cells:
                    self.assertEqual(height(c) - height(n), 0.5, facing)


class Loft(unittest.TestCase):
    def test_boards_everywhere_and_no_gap_under_the_rafters(self):
        b, p = Build("h"), plans.Plan((0, 0, 14, 10))
        plans.storey(b, p, 0, 5, "oak", "calcite")
        plans.roof(b, [(0, 0, 14, 10, "x")], 6, "spruce", gable_fill="calcite")
        stand = plans.loft(b, p, 5, "spruce_planks")
        self.assertTrue(stand)
        for x, z in p.inner | p.room:
            self.assertIn("planks", b.get(x, 5, z))
            free = b.get(x, 6, z) == AIR and b.get(x, 7, z) == AIR
            self.assertEqual(free, (x, z) in stand, (x, z))
            self.assertTrue(free or b.get(x, 6, z) != AIR, (x, z))


class Farm(unittest.TestCase):
    def test_every_plant_is_watered_fenced_and_reached(self):
        for box, gate in (((3, 3, 13, 11), "south"), ((2, 2, 18, 17), "east"), ((4, 4, 8, 8), "north")):
            b = plot(22)
            n = props.farm(b, *box, 0, gate=gate)
            self.assertGreater(n, 0)
            water = [p for p, s in b if "waterlogged=true" in s]
            soil = [p for p, s in b if "farmland" in s]
            self.assertTrue(soil)
            for x, y, z in soil:
                self.assertTrue(any(abs(x - a) <= 4 and abs(z - c) <= 4 and y == h for a, h, c in water), (box, x, z))
            self.assertEqual(sum("fence_gate" in s for _, s in b), 1)
            x0, z0, x1, z1 = box
            edge = {(x, z) for x in range(x0, x1 + 1) for z in range(z0, z1 + 1) if x in (x0, x1) or z in (z0, z1)}
            self.assertEqual([c for c in edge if "fence" not in b.get(c[0], 1, c[1])], [])
            self.assertEqual(physics.troubles(b), [])
            self.assertEqual([p for p in light.dark(b) if x0 < p[0] < x1 and z0 < p[2] < z1], [])

    def test_too_small(self):
        with self.assertRaises(ValueError):
            props.farm(plot(), 3, 3, 5, 9, 0)


class ChestWall(unittest.TestCase):
    def test_double_chests_that_join_and_their_labels(self):
        turn = {"north": "east", "east": "south", "south": "west", "west": "north"}
        for facing, (dx, dz) in SIDES.items():
            b = Build("s")
            b.walls(0, 0, 0, 12, 5, 12, "stone_bricks")
            x, z = {"north": (3, 11), "south": (3, 1), "east": (1, 3), "west": (11, 3)}[facing]
            n = interiors.chest_wall(b, x, 1, z, facing, 6, labels=("Wood", "Stone", "Food"))
            self.assertEqual(n, 6)                               # double chests: 3 pairs, 2 high
            chests = {p: s for p, s in b if "chest[" in s}
            self.assertEqual(len(chests), 12)
            for (cx, cy, cz), s in chests.items():
                self.assertIn(f"facing={facing}", s)
                if "type=left" in s:
                    ox, oz = SIDES[turn[facing]]
                    self.assertIn("type=right", chests[(cx + ox, cy, cz + oz)])
            self.assertEqual(sum("wall_sign" in s for _, s in b), 3)
            self.assertEqual(physics.troubles(b), [])

    def test_an_odd_length_ends_with_a_barrel(self):
        b = Build("s")
        interiors.chest_wall(b, 0, 0, 0, "south", 5)
        self.assertEqual(sum("barrel" in s for _, s in b), 2)


class SurvivalBase(unittest.TestCase):
    def test_variants_are_sound(self):
        import re
        with open(os.path.join(_paths.REPO, "references", "recipes", "survival-base.md"), encoding="utf-8") as f:
            ns = {}
            exec(re.search(r"```python\n(.*?)```", f.read(), re.S).group(1), ns)
        for kw in ({}, {"store": 13, "seed": 4}, {"wood": "oak", "trim": "oak"}):
            b = ns["build"](**kw)
            self.assertEqual([i.message for i in lint(b)], [], kw)
            self.assertEqual((light.dark(b), physics.troubles(b)), ([], []), kw)
            self.assertGreaterEqual(sum("chest[" in s for _, s in b), 32, kw)
            crops = sum(any(k in s for k in ("wheat", "carrots", "potatoes", "beetroots")) for _, s in b)
            self.assertGreater(crops, 60, kw)
            self.assertFalse(any("lit=true" in s for _, s in b if "furnace" in s or "smoker" in s))


if __name__ == "__main__":
    unittest.main()
