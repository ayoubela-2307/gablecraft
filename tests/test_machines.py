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


class HiddenStairs(unittest.TestCase):
    """Steps that come out of a wall, up to the floor above it, and go back in."""
    SPOT = {"south": (14, 28), "north": (14, 0), "west": (0, 14), "east": (28, 14)}

    def set_in(self, facing="south", up="left", steps=7, **more):
        b = Build("cliff")
        b.fill(-4, -3, -4, 32, -1, 32, "stone_bricks")
        b.fill(0, 0, 0, 28, steps + 1, 28, "andesite")           # its top is the floor to reach
        x, z = self.SPOT.get(facing, (14, 28))
        return b, machines.hidden_stairs(b, x, 0, z, facing, up, steps, **more)

    def test_in_it_is_a_wall_and_out_one_climbs(self):
        for facing, (dx, dz) in STEP.items():
            for up in ("left", "right"):
                for steps in (2, 7, 12):
                    with self.subTest(facing=facing, up=up, steps=steps):
                        b, s = self.set_in(facing, up, steps)
                        self.assertEqual(len(s.steps), steps)
                        self.assertTrue(all(b.get(*p) == AIR for p in s.steps))
                        for x, y, z in s.steps:
                            self.assertEqual(b.get(x - dx, y, z - dz), "minecraft:andesite")
                        s.out()
                        way = s.steps + [s.sill]
                        for (x, y, z), (x2, y2, z2) in zip(way, way[1:]):
                            self.assertEqual((y2 - y, abs(x2 - x) + abs(z2 - z)), (1, 1))
                        for x, y, z in way:
                            self.assertTrue(physics.is_full(b.get(x, y, z)))
                            self.assertEqual([b.get(x, y + k, z) for k in (1, 2)], [AIR, AIR])
                        x, y, z = s.sill                          # from the last one, onto the floor above
                        self.assertEqual((y, b.get(x - dx, y + 1, z - dz), b.get(x - dx, y + 2, z - dz)), (steps, "minecraft:andesite", AIR))
                        s.back()
                        self.assertTrue(all(b.get(*p) == AIR for p in s.steps))

    def test_it_is_the_same_machine_on_every_side(self):
        for up in ("left", "right"):
            _, south = self.set_in("south", up)
            ox, oz = self.SPOT["south"]
            want = {(x - ox, y, z - oz): s for (x, y, z), s in south.cells.items()}
            for facing, q in TURNS.items():
                _, s = self.set_in(facing, up)
                cx, cz = self.SPOT[facing]
                got = {}
                for (x, y, z), state in s.cells.items():
                    i, k = x - cx, z - cz
                    for _ in range(-q % 4):
                        i, k = -k, i
                    got[(i, y, k)] = rotate_state(state, -q % 4)
                self.assertEqual(got, want, facing)

    def test_the_power_goes_from_each_lever_to_each_step(self):
        for up in ("left", "right"):
            for steps in (2, 5, 8, 12):
                with self.subTest(up=up, steps=steps):
                    b, s = self.set_in(up=up, steps=steps)
                    power, kinds = {}, {p: physics.name(t) for p, t in s.cells.items()}
                    joins = lambda p: [k for k, v in physics.parse_state(b.get(*p))[1].items() if k in STEP and v != "none"]

                    def spread(start, level):
                        todo, end = [(start, level)], set()
                        while todo:
                            p, v = todo.pop()
                            if v <= power.get(p, 0):
                                continue
                            power[p] = v
                            for side in joins(p):
                                dx, dz = STEP[side]
                                for dy in (0, 1, -1):
                                    q = (p[0] + dx, p[1] + dy, p[2] + dz)
                                    if kinds.get(q) == "redstone_wire":
                                        todo.append((q, v - 1))
                                    elif dy == 0:
                                        end.add(q)
                        return {q for q in end if kinds.get(q) == "repeater"}
                    ends = []
                    for (x, y, z), behind in ((s.top, (0, -2, 0)), (s.foot, (0, 0, -2))):
                        eye = (x, y - 1, z) if behind[1] else (x, y, z - 1)
                        self.assertEqual(kinds[eye], "observer")
                        self.assertIn("facing=up" if behind[1] else "facing=south", b.get(*eye))
                        power.clear()
                        ends.append(spread((x + behind[0], y + behind[1], z + behind[2]), 15))
                    self.assertEqual(ends[0], ends[1])
                    self.assertEqual(len(ends[0]), 1)             # both reach the same repeater: that of the bulb that remembers
                    guard = next(p for p, t in s.cells.items() if "repeater[delay=4" in t)
                    side = -1 if up == "left" else 1
                    power.clear()
                    spread((guard[0] + side, guard[1], guard[2]), 15)
                    for x, y, z in s.steps:                       # dust on the block behind each piston
                        self.assertIn("sticky_piston[extended=false,facing=south]", b.get(x, y, z - 2))
                        self.assertGreater(power.get((x, y + 1, z - 3), 0), 0)
                        self.assertTrue(physics.is_full(b.get(x, y, z - 3)))

    def test_nothing_of_it_shows_but_the_levers(self):
        b, s = self.set_in()
        x, y, z = s.steps[0]
        for look in (False, True):
            s.out() if look else s.back()
            seen = {physics.name(b.get(*p)) for p in reached(b, (x, y, z + 3))}
            self.assertFalse(seen & {"redstone_wire", "repeater", "comparator", "waxed_copper_bulb", "sticky_piston"}, seen)
            self.assertLessEqual({"lever", "observer"}, seen)

    def test_one_can_jump_from_each_step_to_the_next(self):
        b = Build("cellar")
        b.fill(0, 0, 0, 24, 13, 16, "stone")
        b.fill(4, 5, 9, 20, 5, 14, AIR)                          # as low as a crawl space: the tool makes the room it needs
        s = machines.hidden_stairs(b, 13, 5, 8, "south", "left", 7)
        for x, y, z in s.steps + [s.sill]:
            self.assertEqual([b.get(x, y + k, z) for k in (1, 2, 3)], [AIR] * 3)

    def test_the_floor_above_can_be_furnished(self):
        b, s = self.set_in()
        above = {p for p in s.cells if p[1] > 8 and p[2] <= 28}
        self.assertEqual(above, {s.top})

    def test_a_lawn_above_stays_green(self):
        b = Build("cellar")
        b.fill(0, 0, 0, 24, 12, 16, "stone")
        b.fill(0, 13, 0, 24, 13, 16, "grass_block")
        b.fill(4, 5, 9, 20, 12, 14, AIR)
        b.fill(6, 13, 9, 13, 13, 10, AIR)
        s = machines.hidden_stairs(b, 13, 5, 8, "south", "left", 7)
        x, y, z = s.top
        self.assertEqual({(i, k) for i in range(25) for k in range(9) if "grass_block" not in b.get(i, 13, k)}, {(x, z)})

    def test_steps_of_another_block(self):
        b, s = self.set_in(tread="waxed_cut_copper")
        x, y, z = s.steps[0]
        self.assertEqual((b.get(x, y, z - 1), b.get(*s.sill)), ("minecraft:waxed_cut_copper",) * 2)
        for bad in ({"tread": "glass"}, {"steps": 1}, {"steps": 13}, {"up": "north"}, {"facing": "up"}):
            with self.assertRaises(ValueError):
                self.set_in(**bad)

    def test_lamps_and_plants_leave_it_whole(self):
        b, s = self.set_in()
        light.brighten(b)
        physics.mend(b)
        machines.keep(b)
        self.assertEqual((machines.damaged(b), physics.troubles(b)), ([], []))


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
