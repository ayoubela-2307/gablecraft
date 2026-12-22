"""Chests: the game draws them with textures of their own (entity/chest), not with a block model."""
import os
import tempfile
import unittest

import _paths  # noqa: F401
from mcbuild.render.models import model_for
from mcbuild.render.png import write_png
from mcbuild.render.quads import quads_for
from mcbuild.render.textures import TextureChain

SIDES = {"north": (2, 0), "south": (2, 16), "west": (0, 0), "east": (0, 16)}     # axis, coordinate
KINDS = ("normal", "normal_left", "normal_right", "ender", "copper", "copper_oxidized")


def texel(x, y):
    return (x * 4, y * 4, 77, 255)


def pack(folder, kinds=KINDS):
    """A made-up pack whose every texel tells where it is."""
    where = os.path.join(folder, "assets", "minecraft", "textures", "entity", "chest")
    os.makedirs(where)
    px = bytearray(c for y in range(64) for x in range(64) for c in texel(x, y))
    for kind in kinds:
        write_png(os.path.join(where, kind + ".png"), 64, 64, px)
    return folder


def pixel(tex, x, y):
    return tuple(tex.sample((x + .5) / 16, (y + .5) / 16))


class PlainPack(unittest.TestCase):
    """The bundled pack has no chest texture: planks, but still the shape of a chest."""
    chain = TextureChain("bundled")

    def test_the_latch_is_in_front(self):
        for name in ("chest", "trapped_chest", "ender_chest", "copper_chest", "waxed_weathered_copper_chest"):
            for facing, (axis, at) in SIDES.items():
                boxes = model_for(f"minecraft:{name}[facing={facing}]", self.chain)
                latch = boxes[-1]
                self.assertLessEqual(latch.to[1] - latch.frm[1], 4, name)
                self.assertIn(at, (latch.frm[axis], latch.to[axis]), f"{name} {facing}")

    def test_the_seam_stands_out_on_every_free_side(self):
        # flush with the wood it would flicker
        for half, open_sides in (("single", ("north", "south", "west", "east")), ("left", ("north", "south", "east")),
                                 ("right", ("north", "south", "west"))):
            wood, seam = model_for(f"minecraft:chest[facing=south,type={half}]", self.chain)[:2]
            for side in open_sides:
                axis, at = SIDES[side]
                out = seam.to[axis] - wood.to[axis] if at else wood.frm[axis] - seam.frm[axis]
                self.assertGreater(out, .05, f"{half} {side}")

    def test_no_gap_in_a_double_chest(self):
        # LEFT goes on clockwise of the front, RIGHT the other way
        for facing, left in (("north", "east"), ("east", "south"), ("south", "west"), ("west", "north")):
            right = {"north": "south", "south": "north", "east": "west", "west": "east"}[left]
            for half, side in (("left", left), ("right", right)):
                axis, at = SIDES[side]
                box = model_for(f"minecraft:chest[facing={facing},type={half}]", self.chain)[0]
                self.assertEqual((box.frm if at == 0 else box.to)[axis], at, f"{facing} {half}")
                self.assertNotIn(side, box.faces)
                self.assertEqual(box.frm[axis] if at else 16 - box.to[axis], 1)      # the outer end


class GameTextures(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.chain = TextureChain(pack(cls.tmp.name))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def face(self, state, face, box=0):
        return self.chain.get(model_for("minecraft:" + state, self.chain)[box].faces[face])

    def test_front_of_a_single_chest(self):
        for facing in SIDES:
            tex = self.face(f"chest[facing={facing},type=single]", facing)
            self.assertEqual(tex.size, 16)
            self.assertEqual(pixel(tex, 1, 2), texel(55, 18))         # top left of the lid
            self.assertEqual(pixel(tex, 14, 2), texel(42, 18))
            self.assertEqual(pixel(tex, 1, 15), texel(55, 33))        # foot of the body
            self.assertEqual(pixel(tex, 8, 8), texel(48, 40))         # behind the latch

    def test_the_other_sides(self):
        back = self.face("chest[facing=south]", "north")
        self.assertEqual(pixel(back, 1, 15), texel(27, 33))
        self.assertEqual(pixel(self.face("chest[facing=south]", "west"), 1, 15), texel(13, 33))
        self.assertEqual(pixel(self.face("chest[facing=south]", "east"), 1, 15), texel(41, 33))
        self.assertEqual(pixel(self.face("chest[facing=east]", "south"), 1, 15), texel(13, 33))

    def test_the_lid_turns_with_the_chest(self):
        # the corner of the lid at the front right hand of the chest (its own south east), as seen from above
        for facing, corner in (("south", (14, 14)), ("west", (1, 14)), ("north", (1, 1)), ("east", (14, 1))):
            self.assertEqual(pixel(self.face(f"chest[facing={facing}]", "up"), *corner), texel(41, 0), facing)

    def test_the_bottom_turns_with_the_chest(self):
        for facing, corner in (("south", (14, 1)), ("west", (1, 1)), ("north", (1, 14)), ("east", (14, 14))):
            self.assertEqual(pixel(self.face(f"chest[facing={facing}]", "down"), *corner), texel(27, 19), facing)

    def test_halves(self):
        left = self.face("chest[facing=south,type=left]", "south")
        self.assertEqual((pixel(left, 0, 15), pixel(left, 14, 15)), (texel(57, 33), texel(43, 33)))
        right = self.face("chest[facing=south,type=right]", "south")
        self.assertEqual((pixel(right, 1, 15), pixel(right, 15, 15)), (texel(57, 33), texel(43, 33)))

    def test_latch(self):
        latch = model_for("minecraft:chest[facing=south]", self.chain)[-1]
        self.assertEqual((latch.frm, latch.to), ((7, 7, 15), (9, 11, 16)))
        self.assertEqual(pixel(self.chain.get(latch.faces["south"]), 7, 5), texel(5, 4))
        self.assertEqual(pixel(self.chain.get(latch.faces["south"]), 8, 8), texel(4, 1))

    def test_kinds(self):
        for name in ("ender_chest", "copper_chest", "waxed_copper_chest", "oxidized_copper_chest"):
            self.assertEqual(pixel(self.face(name + "[facing=south]", "south"), 1, 2), texel(55, 18), name)

    def test_the_page_gets_them_too(self):
        quads = quads_for("minecraft:chest[facing=south,type=right]", self.chain)["quads"]
        front = [q for q in quads if q["face"] == 3 and q["tex"].startswith("chest/")]
        self.assertEqual(max(max(q["pos"][0::3]) for q in front), 1)
        self.assertTrue(all(self.chain.get(q["tex"]) for q in front))

    def test_packs_of_old_versions_are_left_aside(self):
        # before 1.15 the texture was upside down, and a double chest one wide picture
        with tempfile.TemporaryDirectory() as tmp:
            chain = TextureChain(pack(tmp, ("normal", "normal_double")), default_dir=tmp)
            boxes = model_for("minecraft:chest[facing=south]", chain)
            self.assertFalse(boxes and any(f.startswith("chest/") for f in boxes[0].faces.values()))


if __name__ == "__main__":
    unittest.main()
