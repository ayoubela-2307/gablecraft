"""Words on signs: set by props.sign, kept by copies and turns, saved as the game reads them, read back from files."""
import json
import os
import tempfile
import unittest

import _paths  # noqa: F401
from mcbuild import Build, compose, props, render
from mcbuild.formats import load, save
from mcbuild.live.session import _about
from mcbuild.nbt import read_nbt


def wall(facing="south", lines=("DO NOT", "TOUCH"), **kw):
    b = Build("s")
    b.fill(0, 0, 0, 4, 3, 0, "stone")
    b.set(4, 0, 3, "stone")
    props.sign(b, 2, 1, 1 if facing == "south" else -1, facing, lines, **kw)
    return b


class Sign(unittest.TestCase):
    def test_on_a_wall_and_on_the_ground(self):
        b = wall()
        self.assertEqual(b.get(2, 1, 1), "minecraft:oak_wall_sign[facing=south,waterlogged=false]")
        self.assertEqual(b.texts[2, 1, 1].lines, ("", "DO NOT", "TOUCH", ""))          # two lines stand in the middle
        b.set(9, 0, 9, "stone")
        props.sign(b, 9, 1, 9, "east", ["Way out"], wood="warped", colour="white", glow=True)
        self.assertEqual(b.get(9, 1, 9), "minecraft:warped_sign[rotation=12,waterlogged=false]")
        self.assertEqual((b.texts[9, 1, 9].colour, b.texts[9, 1, 9].glow), ("white", True))

    def test_what_cannot_be_read_is_refused(self):
        with self.assertRaises(ValueError):                    # nothing behind it, nothing under it: it would drop
            props.sign(wall(), 2, 3, 5, "south", ["x"])
        for bad in (dict(lines=["a", "b", "c", "d", "e"]), dict(lines=["a line that is far too long for a sign"]), dict(colour="beige"), dict(facing="up"), dict(wood="granite")):
            with self.assertRaises(ValueError, msg=str(bad)):
                wall(**bad)

    def test_copies_turns_and_pastes_keep_the_words(self):
        b = wall()
        n = b.texts[2, 1, 1]
        self.assertEqual(b.copy().texts, {(2, 1, 1): n})
        for q in range(4):
            t = b.rotated(q)
            self.assertEqual(list(t.texts.values()), [n])
            self.assertIn("wall_sign", t.get(*next(iter(t.texts))))
        for axis in "xz":
            t = b.mirrored(axis)
            self.assertIn("wall_sign", t.get(*next(iter(t.texts))))
        c = Build("c")
        c.paste(b, 10, 0, 0)
        self.assertEqual(c.texts, {(12, 1, 1): n})
        c = Build("c")
        compose.repeat(c, b, 2, dz=9)
        self.assertEqual(set(c.texts), {(2, 1, 1), (2, 1, 10)})
        self.assertEqual(set(render.crop(b, (0, 0, 4, 1)).texts), {(2, 1, 1)})

    def test_a_sign_over_nothing_is_a_trouble(self):
        from mcbuild import physics
        b = wall()
        b.set(9, 0, 9, "stone")
        props.sign(b, 9, 1, 9, "south", ["x"])
        self.assertEqual(physics.troubles(b), [])
        b.set(9, 0, 9, "air")
        self.assertIn((9, 1, 9), [t.where for t in physics.troubles(b)])

    def test_a_block_set_later_takes_the_words_away(self):
        b = wall()
        b.set(2, 1, 1, "air")
        with tempfile.TemporaryDirectory() as d:
            save(b, os.path.join(d, "a.litematic"))
            region = next(iter(read_nbt(os.path.join(d, "a.litematic"))[1]["Regions"].values()))
            self.assertEqual(list(region["TileEntities"]), [])


class Saved(unittest.TestCase):
    def test_every_format_and_both_ages_of_the_game(self):
        """Since 1.21.5 a line is the text itself; before, a piece of JSON: the wrong one shows its quotes, or nothing."""
        b = wall(colour="red", glow=True)
        with tempfile.TemporaryDirectory() as d:
            for ext in ("litematic", "schem", "nbt"):
                for version, line in (("1.21.4", '{"text":"DO NOT"}'), ("1.21.9", "DO NOT")):
                    path = os.path.join(d, f"a.{ext}")
                    save(b, path, version=version)
                    _, root = read_nbt(path)
                    if ext == "litematic":
                        held, = next(iter(root["Regions"].values()))["TileEntities"]
                    elif ext == "schem":
                        held, = root["BlockEntities"]
                    else:
                        held, = [e["nbt"] for e in root["blocks"] if "nbt" in e]
                    self.assertEqual(str(held.get("id", held.get("Id"))), "minecraft:sign")
                    front = held["front_text"]
                    got = str(front["messages"][1])
                    self.assertEqual(json.loads(got) if got[0] == "{" else got, json.loads(line) if line[0] == "{" else line)
                    self.assertEqual((len(front["messages"]), str(front["color"]), int(front["has_glowing_text"])), (4, "red", 1))
                    back = load(path)
                    self.assertEqual(back.texts[2, 1, 1], b.texts[2, 1, 1], f"{ext} {version}")
                    self.assertEqual(_about(path)[1], [], "nothing the user would lose")

    def test_other_contents_are_still_announced(self):
        from mcbuild.nbt import write_nbt
        b = wall()
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "a.litematic")
            save(b, path)
            _, root = read_nbt(path)
            region = next(iter(root["Regions"].values()))
            region["TileEntities"][0]["id"] = "minecraft:chest"
            write_nbt(path, root)
            self.assertEqual(_about(path)[1], ["contents"])

    def test_words_on_the_back_are_announced(self):
        """Only the front is kept: a sign of the user's with two sides would lose the other one without a word."""
        from mcbuild.nbt import write_nbt
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "a.litematic")
            save(wall(), path)
            _, root = read_nbt(path)
            region = next(iter(root["Regions"].values()))
            region["TileEntities"][0]["back_text"]["messages"][2] = "back"
            write_nbt(path, root)
            self.assertEqual(_about(path)[1], ["contents"])


if __name__ == "__main__":
    unittest.main()
