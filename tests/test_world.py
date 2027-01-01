"""A build written as a world of its own: regions, settings, signs that take the player from place to place."""
import contextlib
import gzip
import io
import os
import re
import shutil
import tempfile
import unittest
import zlib
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the path)
from mcbuild import Build, props, settings, world
from mcbuild.blockstate import format_state, normalize
from mcbuild.formats import save as save_file
from mcbuild.nbt import _Reader, read_nbt


def field(size=20, y=64, x0=0, z0=0):
    b = Build("field")
    for x in range(x0, x0 + size):
        for z in range(z0, z0 + size):
            for h, s in ((y - 2, "stone"), (y - 1, "dirt"), (y, "grass_block")):
                b.set(x, h, z, s)
    return b


def compound(data):
    r = _Reader(data)
    r.unpack(">b"), r.string()
    return r.payload(10)


class Saved:
    """The files of a world, read again without the code that wrote them."""

    def __init__(self, folder, dim="overworld"):
        self.chunks, self.folder = {}, folder
        region = os.path.join(folder, "dimensions", "minecraft", dim, "region")
        for f in os.listdir(region):
            with open(os.path.join(region, f), "rb") as h:
                raw = h.read()
            rx, rz = map(int, f.split(".")[1:3])
            assert len(raw) % 4096 == 0
            for i in range(1024):
                at, n = int.from_bytes(raw[4 * i:4 * i + 3], "big"), raw[4 * i + 3]
                if at:
                    size = int.from_bytes(raw[at * 4096:at * 4096 + 4], "big")
                    assert size + 4 <= n * 4096 and raw[at * 4096 + 4] == 2
                    c = compound(zlib.decompress(raw[at * 4096 + 5:at * 4096 + 4 + size]))
                    assert (int(c["xPos"]), int(c["zPos"])) == (rx * 32 + i % 32, rz * 32 + i // 32)
                    self.chunks[int(c["xPos"]), int(c["zPos"])] = c

    def _cell(self, kind, least, x, y, z):
        c = self.chunks[x >> 4, z >> 4]
        box = next((s[kind] for s in c["sections"] if int(s["Y"]) == y >> 4), None)
        if box is None:
            return "minecraft:air"
        names, i = box["palette"], (y & 15) * 256 + (z & 15) * 16 + (x & 15)
        if "data" in box:
            bits = max(least, (len(names) - 1).bit_length())
            per = 64 // bits
            assert len(box["data"]) == -(-4096 // per), "one value for each of the 4096 blocks"
            i = (int(box["data"][i // per]) >> (i % per * bits)) & ((1 << bits) - 1)
        else:
            assert len(names) == 1
            i = 0
        e = names[i]
        e = e.get("", e) if isinstance(e, dict) else e
        return e if isinstance(e, str) else format_state(e["id"], {k: str(v) for k, v in e["properties"].items()})

    def block(self, x, y, z):
        return self._cell("block_states", 4, x, y, z)

    def biome(self, x, y, z):
        return self._cell("biomes", 1, x, y, z)

    def tile(self, x, y, z):
        return next((t for t in self.chunks[x >> 4, z >> 4]["block_entities"] if (int(t["x"]), int(t["y"]), int(t["z"])) == (x, y, z)), None)

    def data(self, name):
        return read_nbt(os.path.join(self.folder, *name.split("/")))[1]


class WorldTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)

    def save(self, b, name="Test", **k):
        k.setdefault("spawn", (5, 65, 5))
        self.said = io.StringIO()
        with contextlib.redirect_stdout(self.said):
            return world.save(b, name, folder=self.dir, **k)

    # --- blocks
    def test_every_block_is_where_it_was_put(self):
        b = field(40, x0=-20, z0=-20)
        kinds = ["stone", "oak_log[axis=x]", "red_wool", "oak_slab[type=top]", "lantern[hanging=false]"] + [f"{c}_concrete" for c in ("red", "blue", "lime", "pink", "cyan", "gray", "black", "white", "brown", "green", "orange", "purple", "yellow")]
        for i in range(600):
            b.set(i % 37 - 18, 65 + i % 23, i % 31 - 15, kinds[i % len(kinds)])
        w = Saved(self.save(b, spawn=(-20, 65, -20)))
        for (x, y, z), s in b.blocks.items():
            self.assertEqual(w.block(x, y, z), normalize(s))

    def test_the_land_goes_down_to_bedrock_and_the_sea_lies_around(self):
        w = Saved(self.save(field()))
        self.assertEqual([w.block(5, y, 5) for y in (-64, -30, 20, 61)], ["minecraft:bedrock", "minecraft:deepslate[axis=y]", "minecraft:stone", "minecraft:stone"])
        self.assertEqual([w.block(25, y, 25) for y in (62, 63)], ["minecraft:water[level=0]", "minecraft:air"])
        self.assertEqual(w.block(25, -64, 25), "minecraft:bedrock")
        flat = w.data("data/minecraft/world_gen_settings.dat")["data"]["dimensions"]["minecraft:overworld"]["generator"]
        self.assertEqual(flat["type"], "minecraft:flat")
        heights = [(l["block"], int(l["height"])) for l in flat["settings"]["layers"]]
        self.assertEqual(-64 + sum(h for _, h in heights), 63)
        y = -64
        for name, h in heights:                      # no step where the build ends and the generator begins
            self.assertEqual({w.block(25, y, 25).partition("[")[0], w.block(25, y + h - 1, 25).partition("[")[0]}, {name})
            y += h

    def test_grass_or_nothing_around(self):
        w = Saved(self.save(field(), around="grass"))
        self.assertEqual([w.block(25, y, 25) for y in (64, 65)], ["minecraft:grass_block[snowy=false]", "minecraft:air"])    # at the height of its border
        w = Saved(self.save(field(), "Void", around="void"))
        self.assertEqual({w.block(25, y, 25) for y in (-64, 0, 64)} | {w.block(5, 20, 5)}, {"minecraft:air"})
        with self.assertRaisesRegex(ValueError, "around"):
            self.save(field(), around="lava")

    def test_a_bridge_past_the_shore_hangs_over_the_water(self):
        b = field()
        for x in range(20, 28):
            b.set(x, 66, 5, "oak_planks")
        w = Saved(self.save(b))
        self.assertEqual([w.block(26, y, 5) for y in (62, 63, 65, 66)], ["minecraft:water[level=0]", "minecraft:air", "minecraft:air", "minecraft:oak_planks"])

    def test_air_put_on_purpose_stays(self):
        b = field()
        b.set(5, 40, 6, "air")
        self.assertEqual(Saved(self.save(b)).block(5, 40, 6), "minecraft:air")

    def test_too_high_or_too_low_is_said(self):
        for y in (320, -65):
            b = field()
            b.set(3, y, 3, "stone")
            with self.assertRaisesRegex(ValueError, "-64 to 319"):
                self.save(b)

    # --- what blocks keep
    def test_chests_signs_and_their_like_have_their_data(self):
        b = field()
        for i, s in enumerate(("chest[facing=south]", "red_bed[facing=east,part=foot]", "white_banner[rotation=0]", "furnace[facing=north]", "campfire", "oak_shelf[facing=north]", "piston[facing=up]")):
            b.set(2 * i + 1, 65, 3, s)
        props.sign(b, 5, 65, 8, "south", ["Hello", "there"])
        w = Saved(self.save(b, spawn=(0, 65, 0)))      # a bed keeps nothing any more
        self.assertEqual([(w.tile(2 * i + 1, 65, 3) or {}).get("id") for i in range(7)],
                         ["minecraft:chest", None, "minecraft:banner", "minecraft:furnace", "minecraft:campfire", "minecraft:shelf", None])
        said = w.tile(5, 65, 8)["front_text"]["messages"]
        self.assertEqual([str(t.get("text", t.get(""))) if isinstance(t, dict) else str(t) for t in said], ["", "Hello", "there", ""])

    # --- biomes
    def test_biomes(self):
        w = Saved(self.save(field(), biome="forest", biomes=[(((2, 2), (6, 6)), "cherry_grove")]))
        self.assertEqual([w.biome(*p) for p in ((3, 64, 3), (6, 80, 6), (7, 64, 7), (15, 64, 15))],
                         ["minecraft:cherry_grove"] * 2 + ["minecraft:forest"] * 2)
        with self.assertRaisesRegex(ValueError, "cherry_grove"):
            self.save(field(), biome="cherry_groove")

    # --- travel
    def test_a_travel_sign_takes_the_player_there(self):
        b = field()
        world.travel(b, 5, 65, 8, "south", ["Harbour", "click"], (12, 65, 12), yaw=90)
        t = Saved(self.save(b)).tile(5, 65, 8)
        lines = t["front_text"]["messages"]
        self.assertEqual({str(e["click_event"]["command"]) for e in lines}, {"tp @s 12.5 65 12.5 90 0"})
        self.assertEqual({str(e["click_event"]["action"]) for e in lines}, {"run_command"})
        self.assertEqual((int(t["allow_op_features"]), int(t["is_waxed"])), (1, 1))      # since 26.4 it does nothing without the first

    def test_only_travel_signs_may_run_something(self):
        b = field()
        props.sign(b, 5, 65, 8, "south", ["Hello"])
        b.set(7, 65, 8, "chest[facing=south]")
        b.data[7, 65, 8] = ("minecraft:chest", "", {"allow_op_features": 1})
        w = Saved(self.save(b))
        self.assertFalse(any("allow_op_features" in w.tile(x, 65, 8) for x in (5, 7)))
        with self.assertRaises((TypeError, ValueError)):
            world.travel(field(), 5, 65, 8, "south", ["x"], ("0 0 0 run op @s", 1, 2))

    def test_a_travel_sign_is_plain_in_a_schematic(self):
        b = field()
        world.travel(b, 5, 65, 8, "south", ["Harbour"], (12, 65, 12))
        path = os.path.join(self.dir, "a.litematic")
        save_file(b, path)
        with gzip.open(path) as f:
            raw = f.read()
        self.assertIn(b"Harbour", raw)
        self.assertNotIn(b"run_command", raw)

    def test_arrivals_in_a_wall_or_in_the_air_are_refused(self):
        for y, what in ((64, "inside"), (70, "floor")):
            b = field()
            world.travel(b, 5, 65, 8, "south", ["There"], (12, y, 12))
            with self.assertRaisesRegex(ValueError, what):
                self.save(b)
        with self.assertRaisesRegex(ValueError, "spawn.*inside"):
            self.save(field(), spawn=(5, 64, 5))

    def test_arrival_on_a_slab_or_a_step_is_on_top_of_it(self):
        for s, y in (("stone_slab[type=bottom]", "65.5"), ("stone_stairs[facing=south,half=bottom]", "66")):
            b = field()
            b.set(12, 65, 12, s)
            world.travel(b, 5, 65, 8, "south", ["Step"], (12, 65, 12))
            t = Saved(self.save(b)).tile(5, 65, 8)
            self.assertEqual(str(t["front_text"]["messages"][0]["click_event"]["command"]), f"tp @s 12.5 {y} 12.5 0 0")

    def test_to_the_nether_and_back(self):
        hell = Build("nether")
        for x in range(16):
            for z in range(16):
                hell.set(x, 40, z, "netherrack")
        b = field()
        world.travel(b, 5, 65, 8, "south", ["Nether"], (8, 41, 8), dim="nether")
        world.travel(hell, 4, 41, 4, "south", ["Home"], (5, 65, 5), dim="overworld")
        path = self.save(b, nether=hell)
        over, under = Saved(path), Saved(path, "the_nether")
        self.assertEqual(str(over.tile(5, 65, 8)["front_text"]["messages"][0]["click_event"]["command"]), "execute in minecraft:the_nether run tp @s 8.5 41 8.5 0 0")
        self.assertIn("in minecraft:overworld", str(under.tile(4, 41, 4)["front_text"]["messages"][0]["click_event"]["command"]))
        self.assertEqual((under.block(3, 40, 3), under.block(3, 0, 3), under.biome(3, 40, 3)), ("minecraft:netherrack", "minecraft:bedrock", "minecraft:nether_wastes"))
        with self.assertRaisesRegex(ValueError, "nether"):
            self.save(b, "Other")                    # a sign to a Nether that is not there

    # --- settings
    def test_the_settings_of_the_world(self):
        w = Saved(self.save(field(), "My Land", spawn=(5, 65, 5), yaw=90))
        d = w.data("level.dat")["Data"]
        self.assertEqual((d["LevelName"], int(d["GameType"]), int(d["allowCommands"]), d["difficulty_settings"]["difficulty"]), ("My Land", 1, 1, "peaceful"))
        self.assertEqual(([int(v) for v in d["spawn"]["pos"]], float(d["spawn"]["yaw"])), ([5, 65, 5], 90.0))
        rules = w.data("data/minecraft/game_rules.dat")["data"]
        self.assertEqual((int(rules["minecraft:mob_griefing"]), int(rules["minecraft:respawn_radius"])), (0, 0))
        d = Saved(self.save(field(), "Hard", mode="survival")).data("level.dat")["Data"]
        self.assertEqual((int(d["GameType"]), int(d["allowCommands"]), d["difficulty_settings"]["difficulty"]), (0, 0, "normal"))
        with self.assertRaisesRegex(ValueError, "mode"):
            self.save(field(), mode="hardcore")

    # --- where it goes
    def test_a_world_that_was_played_is_never_replaced(self):
        first = self.save(field())
        self.assertEqual(self.save(field()), first)                       # never opened: the same world, corrected
        open(os.path.join(first, "session.lock"), "w").close()            # the game writes it when it opens a world
        second = self.save(field())
        self.assertNotEqual(second, first)
        self.assertTrue(os.path.exists(os.path.join(first, "session.lock")))
        self.assertEqual(Saved(second).data("level.dat")["Data"]["LevelName"], "Test (2)")

    def test_a_folder_of_someone_else_is_never_replaced(self):
        theirs = os.path.join(self.dir, "Test")
        os.makedirs(theirs)
        with open(os.path.join(theirs, "level.dat"), "w") as f:
            f.write("mine")
        self.assertNotEqual(self.save(field()), theirs)
        with open(os.path.join(theirs, "level.dat")) as f:
            self.assertEqual(f.read(), "mine")

    def test_names_that_are_not_folders(self):
        for name in ("", "..", "a/b", "a:b", "con?"):
            with self.assertRaisesRegex(ValueError, "name"):
                self.save(field(), name)

    def in_the_game_of(self, version):
        game = os.path.join(self.dir, "minecraft")
        for f in ("schematics", "saves"):
            os.makedirs(os.path.join(game, f), exist_ok=True)
        known, said = {"game_folder": os.path.join(game, "schematics"), "version": version}, io.StringIO()
        with mock.patch.object(settings, "get", lambda k, d=None: known.get(k) or d), \
                mock.patch.dict(os.environ, {"GABLECRAFT_DIR": os.path.join(self.dir, "shared")}), contextlib.redirect_stdout(said):
            return world.save(field(), "Mine", spawn=(5, 65, 5)), said.getvalue()

    def test_it_goes_into_the_game_beside_the_schematics(self):
        for version in (None, "26.4"):
            shutil.rmtree(os.path.join(self.dir, "minecraft"), True)
            path, _ = self.in_the_game_of(version)
            self.assertEqual(path, os.path.join(self.dir, "minecraft", "saves", "Mine"))
            self.assertTrue(os.path.isfile(os.path.join(path, "level.dat")))

    def test_it_stays_out_of_a_game_that_cannot_open_it(self):
        path, said = self.in_the_game_of("26.3")
        self.assertEqual(path, os.path.join(self.dir, "shared", "worlds", "Mine"))
        self.assertEqual(os.listdir(os.path.join(self.dir, "minecraft", "saves")), [])
        self.assertIn("26.3", said)

    def test_an_older_game_is_refused(self):
        with self.assertRaisesRegex(ValueError, "26.4"):
            self.save(field(), version="1.21.4")

    def test_it_says_what_to_open(self):
        path = self.save(field())
        self.assertRegex(self.said.getvalue(), re.escape(path))
        self.assertIn("26.4", self.said.getvalue())

    def test_the_sea_that_would_run_in_is_said(self):
        b = field()
        for y in (60, 61, 62):
            b.set(0, y, 5, "air")
        b.set(0, 59, 5, "stone")
        self.save(b)
        self.assertIn("run in", self.said.getvalue())

    def test_command_line(self):
        from mcbuild.__main__ import main
        path = os.path.join(self.dir, "field.litematic")
        save_file(field(), path)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            main(["world", path, "--name", "From a file", "--out", self.dir])
        d = Saved(os.path.join(self.dir, "From a file")).data("level.dat")["Data"]
        self.assertEqual(d["LevelName"], "From a file")


if __name__ == "__main__":
    unittest.main()
