import unittest

import _paths  # noqa: F401
from mcbuild import Build
from mcbuild.blockstate import parse_state
from mcbuild.connect import finalize


def props(b, x, y, z):
    return parse_state(b.get(x, y, z))[1]


class ConnectTests(unittest.TestCase):
    def test_pane_row_connects(self):
        b = Build()
        b.fill(0, 0, 0, 2, 0, 0, "glass_pane")
        p = props(finalize(b), 1, 0, 0)
        self.assertEqual((p["north"], p["east"], p["south"], p["west"]),
                         ("false", "true", "false", "true"))

    def test_copper_bars_join_like_iron_bars(self):
        for bars in ("copper_bars", "waxed_copper_bars", "weathered_copper_bars", "waxed_oxidized_copper_bars"):
            b = Build()
            b.fill(0, 0, 0, 2, 0, 0, bars)
            b.set(0, 0, 1, "stone_brick_wall")
            b.set(2, 0, 1, "glass_pane")
            f = finalize(b)
            self.assertEqual(props(f, 1, 0, 0), {"north": "false", "east": "true", "south": "false", "west": "true"}, bars)
            self.assertEqual(props(f, 0, 0, 0)["south"], "true")
            self.assertEqual(props(f, 0, 0, 1)["north"], "low")
            self.assertEqual(props(f, 2, 0, 1)["north"], "true")

    def test_panes_and_fences_join_the_tall_side_of_a_stair(self):
        for block in ("glass_pane", "oak_fence", "cobblestone_wall"):
            no, yes = ("none", "low") if block.endswith("wall") else ("false", "true")
            for facing, want in (("west", yes), ("east", no), ("north", no)):
                b = Build()
                b.set(0, 0, 0, block)
                b.set(1, 0, 0, f"stone_brick_stairs[facing={facing}]")
                self.assertEqual(props(finalize(b), 0, 0, 0)["east"], want, (block, facing))
        b = Build()                                      # an inner corner has two tall sides, an outer one has none
        b.set(1, 0, 0, "oak_stairs[facing=south]")
        b.set(1, 0, -1, "oak_stairs[facing=west]")
        b.set(0, 0, 0, "glass_pane")
        f = finalize(b)
        self.assertEqual(props(f, 1, 0, 0)["shape"][:5], "inner")
        self.assertEqual(props(f, 0, 0, 0)["east"], "true")

    def test_panes_join_a_double_slab_and_an_open_trapdoor_but_not_a_pumpkin(self):
        for block, want in (("oak_slab[type=double]", "true"), ("oak_slab[type=top]", "false"),
                            ("oak_trapdoor[facing=east,open=true]", "true"), ("oak_trapdoor[facing=west,open=true]", "false"),
                            ("pumpkin", "false"), ("melon", "false"), ("carved_pumpkin", "false"), ("jack_o_lantern", "false"),
                            ("red_shulker_box", "false")):
            b = Build()
            b.set(0, 0, 0, "glass_pane")
            b.set(1, 0, 0, block)
            self.assertEqual(props(finalize(b), 0, 0, 0)["east"], want, block)

    def test_explicit_props_kept(self):
        b = Build()
        b.fill(0, 0, 0, 2, 0, 0, "glass_pane")
        b.set(1, 0, 0, "glass_pane[east=false]")
        p = props(finalize(b), 1, 0, 0)
        self.assertEqual((p["east"], p["west"]), ("false", "true"))

    def test_fence_to_solid(self):
        b = Build()
        b.set(0, 0, 0, "oak_fence")
        b.set(0, 0, 1, "stone")
        p = props(finalize(b), 0, 0, 0)
        self.assertEqual((p["south"], p["north"]), ("true", "false"))

    def test_fence_gate_across(self):
        b = Build()
        b.set(0, 0, 0, "oak_fence")
        b.set(1, 0, 0, "oak_fence_gate[facing=north]")
        b.set(0, 0, 1, "oak_fence_gate[facing=north]")
        p = props(finalize(b), 0, 0, 0)
        self.assertEqual((p["east"], p["south"]), ("true", "false"))

    def test_wall_corner_post(self):
        b = Build()
        b.fill(0, 0, 0, 2, 0, 0, "cobblestone_wall")
        b.fill(0, 0, 1, 0, 0, 2, "cobblestone_wall")
        f = finalize(b)
        corner = props(f, 0, 0, 0)
        self.assertEqual((corner["up"], corner["east"], corner["south"]), ("true", "low", "low"))
        middle = props(f, 1, 0, 0)
        self.assertEqual((middle["up"], middle["east"], middle["west"], middle["north"]),
                         ("false", "low", "low", "none"))

    def test_wall_tall_under_block(self):
        b = Build()
        b.fill(0, 0, 0, 2, 0, 0, "cobblestone_wall")
        b.set(1, 1, 0, "stone")
        self.assertEqual(props(finalize(b), 1, 0, 0)["east"], "tall")

    def test_a_post_on_a_wall_does_not_make_its_arms_tall(self):
        b = Build()
        b.fill(0, 0, 0, 2, 0, 0, "cobblestone_wall")
        b.set(0, 1, 0, "cobblestone_wall")                    # a lone post on the end of the row
        self.assertEqual(props(finalize(b), 0, 0, 0)["east"], "low")
        b.fill(1, 1, 0, 2, 1, 0, "cobblestone_wall")          # a second row on the first
        self.assertEqual(props(finalize(b), 0, 0, 0)["east"], "tall")

    def test_stairs_corners(self):
        cases = [((0, 0, -1), "west", "outer_left"),
                 ((0, 0, 1), "west", "inner_left"),
                 ((0, 0, -1), "east", "outer_right"),
                 ((0, 0, 1), "east", "inner_right")]
        for pos, other, shape in cases:
            with self.subTest(pos=pos, other=other):
                b = Build()
                b.set(0, 0, 0, "oak_stairs[facing=north,half=bottom,shape=straight]")
                b.set(*pos, f"oak_stairs[facing={other},half=bottom,shape=straight]")
                self.assertEqual(props(finalize(b), 0, 0, 0)["shape"], shape)

    def test_stairs_different_half_stay_straight(self):
        b = Build()
        b.set(0, 0, 0, "oak_stairs[facing=north,half=bottom]")
        b.set(0, 0, -1, "oak_stairs[facing=west,half=top]")
        self.assertEqual(props(finalize(b), 0, 0, 0)["shape"], "straight")

    def test_door_completed(self):
        b = Build()
        b.set(0, 0, 0, "oak_door[facing=east,half=lower,hinge=right]")
        p = props(finalize(b), 0, 1, 0)
        self.assertEqual((p["half"], p["facing"], p["hinge"]), ("upper", "east", "right"))

    def test_bed_completed(self):
        b = Build()
        b.set(1, 0, 0, "red_bed[facing=west,part=head]")
        p = props(finalize(b), 2, 0, 0)
        self.assertEqual((p["part"], p["facing"]), ("foot", "west"))

    def test_double_block_conflict(self):
        b = Build()
        b.set(0, 0, 0, "oak_door[facing=east,half=lower]")
        b.set(0, 1, 0, "stone")
        with self.assertRaises(ValueError):
            finalize(b)

    def test_finalize_does_not_mutate(self):
        b = Build()
        b.fill(0, 0, 0, 2, 0, 0, "glass_pane")
        before = dict(b.blocks)
        finalize(b)
        self.assertEqual(b.blocks, before)

    def test_empty_build_raises(self):
        with self.assertRaisesRegex(ValueError, "build is empty"):
            finalize(Build())


class PathTests(unittest.TestCase):
    def test_a_path_under_something_solid_is_dirt(self):
        """The game turns it to dirt; under a fence gate, a carpet or a flower it stays."""
        for s, stays in (("campfire[facing=north,lit=true]", False), ("oak_slab[type=bottom]", False), ("oak_fence", False), ("chest[facing=north]", False),
                         ("oak_stairs[facing=north,half=bottom]", False), ("cobblestone_wall", False), ("oak_fence_gate[facing=north]", True),
                         ("white_carpet", True), ("poppy", True)):
            b = Build("p")
            b.set(0, 0, 0, "dirt_path")
            b.set(0, 1, 0, s)
            with self.subTest(s=s):
                self.assertEqual(finalize(b).get(0, 0, 0), "minecraft:dirt_path" if stays else "minecraft:dirt")


if __name__ == "__main__":
    unittest.main()
