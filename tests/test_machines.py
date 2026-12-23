"""Machines inside a build: redstone dust, a secret door in a wall, a circuit from a file, and nothing that breaks them."""
import unittest

import _paths  # noqa: F401
from mcbuild import Build, light, lint, machines, paint, physics
from mcbuild.build import AIR
from mcbuild.formats import load, save
from mcbuild.transform import rotate_state

TURNS = {"south": 0, "west": 1, "north": 2, "east": 3}
STEP = {"south": (0, 1), "west": (-1, 0), "north": (0, -1), "east": (1, 0)}


def cliff(rock="stone", face="andesite"):
    """A block of rock, 24 x 12 x 24, on a floor; its outer layer is of `face`."""
    b = Build("cliff")
    b.fill(-4, -3, -4, 27, -1, 27, "grass_block")
    b.fill(0, 0, 0, 23, 11, 23, face)
    b.fill(1, 0, 1, 22, 10, 22, rock)
    return b


def way(b, facing):
    """A secret door in the middle of one side of the cliff, with a way that goes on behind it."""
    x, z = {"south": (11, 22), "north": (12, 1), "west": (1, 11), "east": (22, 12)}[facing]
    dx, dz = STEP[facing]
    d = machines.secret_door(b, x, 0, z, facing)
    for ox, oy, oz in d.opening:
        for k in range(5, 10):
            b.set(ox - dx * k, oy, oz - dz * k, "air")
    return d


def reached(b, start):
    """The cells one can see from a cell of air."""
    seen, todo = {start}, [start]
    (x0, y0, z0), (w, h, l) = b.bounds()
    while todo:
        x, y, z = todo.pop()
        for q in ((x + 1, y, z), (x - 1, y, z), (x, y + 1, z), (x, y - 1, z), (x, y, z + 1), (x, y, z - 1)):
            if q in seen or not (x0 - 1 <= q[0] <= x0 + w and y0 <= q[1] <= y0 + h and z0 - 1 <= q[2] <= z0 + l):
                continue
            seen.add(q)
            if physics.passable(b.get(*q)):
                todo.append(q)
    return seen


class Dust(unittest.TestCase):
    def shape(self, cells, more=()):
        b = Build("d")
        b.fill(-3, -1, -3, 5, -1, 5, "stone")
        for p, s in more:
            b.set(*p, s)
        machines.dust(b, cells)
        return b

    def test_a_line_runs_both_ways(self):
        b = self.shape([(0, 0, 0), (1, 0, 0), (2, 0, 0)])
        for x in range(3):
            self.assertEqual(b.get(x, 0, 0), "minecraft:redstone_wire[east=side,north=none,power=0,south=none,west=side]")

    def test_alone_it_is_a_cross(self):
        self.assertIn("east=side,north=side,power=0,south=side,west=side", self.shape([(0, 0, 0)]).get(0, 0, 0))

    def test_it_climbs_a_step_and_holds_on_stone(self):
        b = self.shape([(0, 0, 0), (1, 1, 0)])
        self.assertEqual(b.get(1, 0, 0), "minecraft:stone")
        self.assertIn("east=up", b.get(0, 0, 0))
        self.assertIn("west=side", b.get(1, 1, 0))
        self.assertEqual(b.get(0, 1, 0), AIR)

    def test_it_meets_the_ends_of_a_repeater_only(self):
        b = self.shape([(0, 0, 0)], [((1, 0, 0), "repeater[facing=west,delay=1,locked=false,powered=false]"),
                                     ((0, 0, 1), "repeater[facing=west,delay=1,locked=false,powered=false]")])
        self.assertIn("east=side,north=none,power=0,south=none,west=side", b.get(0, 0, 0))


class SecretDoor(unittest.TestCase):
    def test_open_it_lets_one_through_and_closed_it_is_rock(self):
        for facing in TURNS:
            with self.subTest(facing=facing):
                b = cliff()
                d = way(b, facing)
                self.assertEqual(len(d.opening), 4)
                self.assertTrue(all(b.get(*p) == AIR for p in d.opening))
                dx, dz = STEP[facing]
                self.assertTrue(all(b.get(x + dx, y, z + dz) == AIR for x, y, z in d.opening), "the rock before it is open")
                d.close()
                self.assertEqual({b.get(*p) for p in d.opening}, {"minecraft:andesite"}, "it wears the blocks of the wall")
                d.open()
                self.assertTrue(all(b.get(*p) == AIR for p in d.opening))

    def test_no_part_of_the_machine_shows(self):
        for facing in TURNS:
            for closed in (False, True):
                with self.subTest(facing=facing, closed=closed):
                    b = cliff()
                    d = way(b, facing)
                    if closed:
                        d.close()
                    seen = reached(b, (-1, 5, -1)) | reached(b, tuple(d.opening[0][i] - (STEP[facing][0], 0, STEP[facing][1])[i] * 4 for i in range(3)))
                    parts = {b.get(*p).split("[")[0][10:] for p in seen & set(d.cells)}
                    self.assertLessEqual(parts, {"air", "andesite", "stone", "grass_block", "stone_button"}, parts)

    def test_both_buttons_can_be_pressed(self):
        for facing in TURNS:
            with self.subTest(facing=facing):
                b = cliff()
                d = way(b, facing)
                for p in (d.outside, d.inside):
                    self.assertIn("stone_button", b.get(*p))
                self.assertIn(d.outside, reached(b, (-1, 5, -1)))
                self.assertFalse(physics.troubles(b))

    def test_it_is_the_same_machine_on_every_side(self):
        """Turned back to the south, the four doors are one."""
        shapes = set()
        for facing, q in TURNS.items():
            b = cliff()
            d = way(b, facing)
            ox, oy, oz = d.at
            cells = set()
            for x, y, z in d.cells:
                dx, dz = x - ox, z - oz
                for _ in range(-q % 4):
                    dx, dz = -dz, dx
                cells.add((dx, y - oy, dz, rotate_state(b.get(x, y, z), -q % 4)))
            shapes.add(frozenset(cells))
        self.assertEqual(len(shapes), 1)

    def test_moving_blocks_are_ones_a_piston_can_push(self):
        b = cliff(face="obsidian")
        d = way(b, "south")
        d.close()
        self.assertEqual({b.get(*p) for p in d.opening}, {"minecraft:stone"})


class Movable(unittest.TestCase):
    def test_what_can_be_the_leaf_of_a_door(self):
        for s in ("stone", "oak_planks", "mossy_cobblestone", "spruce_log[axis=y]", "deepslate_tiles", "white_wool", "sandstone", "packed_ice", "mud_bricks", "bookshelf"):
            self.assertTrue(machines.movable("minecraft:" + s), s)
        for s in ("air", "obsidian", "oak_stairs[facing=north,half=bottom,shape=straight]", "glass", "white_stained_glass", "ice", "sand", "red_sand",
                  "gravel", "lime_concrete_powder", "chest[facing=north]", "oak_leaves[persistent=true]", "redstone_block", "copper_bulb[lit=false,powered=false]",
                  "redstone_lamp[lit=false]", "observer[facing=north,powered=false]", "furnace[facing=north,lit=false]", "grass_block", "farmland[moisture=0]",
                  "moss_block", "glowstone", "sea_lantern", "jack_o_lantern[facing=north]", "budding_amethyst", "chiseled_bookshelf[facing=north]", "mud"):
            self.assertFalse(machines.movable("minecraft:" + s), s)


class Kept(unittest.TestCase):
    def test_what_other_tools_change_comes_back(self):
        b = cliff()
        d = way(b, "south")
        d.close()
        before = {p: b.get(*p) for p in d.cells}
        paint.weather(b, ["stone", "andesite"], ["andesite", "stone", "cobblestone"])
        light.brighten(b)
        b.set(*d.inside, "lantern[hanging=true]")
        self.assertGreater(machines.keep(b), 0)
        after = {p: b.get(*p) for p in d.cells}
        self.assertEqual({p for p in before if before[p] != after[p] and before[p][10:] not in ("stone", "andesite")}, set())
        self.assertEqual(machines.keep(b), 0)

    def test_lamps_are_hung_beside_the_machine(self):
        for closed in (False, True):
            with self.subTest(closed=closed):
                b = cliff()
                d = way(b, "south")
                b.fill(5, 0, 5, 18, 4, 12, "air")
                b.fill(5, -1, 5, 18, -1, 12, "oak_planks")
                if closed:
                    d.close()
                self.assertGreater(light.brighten(b), 0)
                self.assertEqual(machines.keep(b), 0)
                self.assertEqual(light.dark(b), [])

    def test_no_monster_appears_on_dust_or_rails(self):
        """The game puts none in a block that gives power, nor on rails: such a corridor needs no lamp."""
        for s, dark in (("air", True), ("redstone_wire", False), ("rail[shape=north_south]", False), ("moss_carpet", True)):
            with self.subTest(s=s):
                b = cliff()
                b.fill(10, -1, 5, 10, -1, 18, "stone")
                b.fill(10, 0, 5, 10, 1, 18, "air")
                b.fill(10, 0, 5, 10, 0, 18, s)
                self.assertEqual(bool(light.dark(b)), dark)

    def test_the_lint_says_when_a_machine_is_damaged(self):
        b = cliff()
        d = way(b, "south")
        self.assertFalse([i for i in lint(b) if i.kind == "machine"])
        piston = next(p for p in d.cells if "sticky_piston" in b.get(*p))
        b.set(*piston, "stone")
        found = [i for i in lint(b) if i.kind == "machine"]
        self.assertEqual(len(found), 1)
        self.assertIn(str(piston), found[0].message)

    def test_a_machine_follows_its_build(self):
        b = cliff()
        way(b, "south")
        scene = Build("scene")
        scene.paste(b, 100, 0, 0)
        self.assertEqual(machines.keep(scene), 0)
        self.assertEqual(machines.keep(b.copy()), 0)
        x, y, z = next(p for p, s in scene.blocks.items() if "copper_bulb" in s)
        scene.set(x, y, z, "stone")
        self.assertEqual(machines.keep(scene), 1)


class Saved(unittest.TestCase):
    def test_a_comparator_keeps_what_it_gives(self):
        """Without it a lit comparator gives nothing once pasted, and a door delivered shut opens at the first touch."""
        import os
        import tempfile
        from mcbuild.formats.structure import save_structure
        from mcbuild.live.session import _about
        from mcbuild.nbt import read_nbt
        b = Build("c")
        b.set(5, 1, 5, "comparator[facing=north,mode=compare,powered=true]")
        b.set(5, 1, 6, "redstone_wire[east=none,north=side,power=9,south=side,west=none]")
        b.set(7, 1, 5, "comparator[facing=north,mode=compare,powered=true]")
        b.set(9, 1, 5, "comparator[facing=north,mode=compare,powered=false]")
        b.set(5, 0, 5, "stone")
        d = tempfile.mkdtemp()
        want = {(0, 1, 0): 9, (2, 1, 0): 15}
        path = os.path.join(d, "a.litematic")
        save(b, path, finalize=False)
        region = next(iter(read_nbt(path)[1]["Regions"].values()))
        self.assertEqual({(int(t["x"]), int(t["y"]), int(t["z"])): int(t["OutputSignal"]) for t in region["TileEntities"]}, want)
        self.assertEqual({str(t["id"]) for t in region["TileEntities"]}, {"minecraft:comparator"})
        self.assertEqual(_about(path)[1], [], "nothing the user would lose")
        path = os.path.join(d, "a.schem")
        save(b, path, finalize=False)
        found = read_nbt(path)[1]["BlockEntities"]
        self.assertEqual({tuple(int(c) for c in t["Pos"]): (str(t["Id"]), int(t["OutputSignal"])) for t in found},
                         {p: ("minecraft:comparator", v) for p, v in want.items()})
        path = os.path.join(d, "a.nbt")
        save_structure(b, path, finalize=False)
        found = {tuple(int(c) for c in t["pos"]): int(t["nbt"]["OutputSignal"]) for t in read_nbt(path)[1]["blocks"] if "nbt" in t}
        self.assertEqual(found, want)


class FromAFile(unittest.TestCase):
    def test_a_circuit_is_set_in_a_wall(self):
        import os
        import tempfile
        m = Build("m")
        m.set(0, 0, 0, "sticky_piston[extended=false,facing=east]")
        m.set(1, 0, 0, "white_concrete")
        m.set(3, 0, 0, "lever[face=floor,facing=north,powered=false]")
        path = os.path.join(tempfile.mkdtemp(), "m.litematic")
        save(m, path)
        for given in (path, load(path)):
            b = cliff()
            f = machines.fit(b, given, 5, 3, 9, "west", skin={"white_concrete": "andesite"})
            self.assertEqual(b.get(5, 3, 9), "minecraft:sticky_piston[extended=false,facing=south]")
            self.assertEqual(b.get(5, 3, 10), "minecraft:andesite")
            self.assertEqual(b.get(5, 3, 11), AIR, "the room a piston needs is left free")
            self.assertEqual(len(f), 4)
            b.set(5, 3, 11, "stone")
            self.assertEqual(machines.keep(b), 1)


if __name__ == "__main__":
    unittest.main()
