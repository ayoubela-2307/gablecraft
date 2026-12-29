"""The magnifier: one material seen on a few blocks of a picture, named by its pattern."""
import os
import random
import tempfile
import unittest

import _paths  # noqa: F401
from mcbuild import Build, photos
from mcbuild.camera import Camera
from mcbuild.render.png import read_png, write_png
from mcbuild.render.shot import shot

CAM = Camera(yaw=18, pitch=4, zoom=0.7, at=(-1.5, 3, 13), tall=0.5625)      # a wall that looks south, seen a little from the left
W = 640


def video(px, w, h, soft=1, light=(0.55, 0.55, 0.55), veil=9, noise=2.0, seed=3):
    """What a video does to a picture: softer, darker, a little grey, with noise."""
    r, out = random.Random(seed), bytearray(px)
    for y in range(h):
        for j in range(3):
            row = [px[(y * w + x) * 4 + j] for x in range(w)]
            for x in range(w):
                part = row[max(0, x - soft):x + soft + 1]
                out[(y * w + x) * 4 + j] = int(max(0, min(255, sum(part) / len(part) * light[j] + veil + r.gauss(0, noise))))
    mid = bytes(out)
    for y in range(soft, h - soft):
        for x in range(w):
            for j in range(3):
                i = (y * w + x) * 4 + j
                out[i] = sum(mid[i + 4 * w * k] for k in range(-soft, soft + 1)) // (2 * soft + 1)
    return out


class LensTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()

    @classmethod
    def tearDownClass(cls):
        cls.dir.cleanup()

    def out(self, name):
        return os.path.join(self.dir.name, name)

    def wall(self, blocks, name="wall.png", **how):
        """Bands of blocks two high, the first one at the bottom, eight long: the picture."""
        b = Build("wall")
        for i, block in enumerate(blocks):
            b.fill(0, 2 * i, 0, 7, 2 * i + 1, 0, block)
        w, h, px, _ = shot(b, CAM, W)
        write_png(self.out(name), w, h, video(px, w, h, **how))
        return self.out(name)

    def corners(self, x0, x1, y0, y1):
        return [CAM.see(p) for p in ((x0, y1, 1), (x1, y1, 1), (x1, y0, 1), (x0, y0, 1))]

    def test_the_textures_of_the_game_or_a_warning(self):
        """Screenshots show the game's textures: without them, the names mean little, and the answer says so."""
        from unittest import mock
        from mcbuild import settings
        from mcbuild.render import textures
        path = self.wall(("stone_bricks",))
        with mock.patch.dict(os.environ, {"GABLECRAFT_PACK": ""}):
            with mock.patch.object(settings, "_search", return_value={"jars": [], "schematics": []}):
                r = photos.lens(path, self.corners(1, 7, 0, 2), 6, 2, only=("bricks",))
                self.assertIn("client .jar", str(r))
                self.assertFalse(r.sure)
            with mock.patch.object(settings, "_search", return_value={"jars": [{"version": "26.4", "path": textures.DEFAULT_PACK}], "schematics": []}):
                self.assertEqual(photos._textures(), (textures.DEFAULT_PACK, True))         # even with GABLECRAFT_GAME=none: nothing is written
                r = photos.lens(path, self.corners(1, 7, 0, 2), 6, 2, only=("bricks",))
                self.assertNotIn("client .jar", str(r))
                self.assertEqual(r.names(1), ["stone_bricks"])
        self.assertNotIn("client .jar", str(photos.lens(path, self.corners(1, 7, 0, 2), 6, 2, only=("bricks",))))

    def test_materials_that_look_alike_by_their_colour(self):
        blocks = ("deepslate_bricks", "tuff", "spruce_planks")
        path = self.wall(blocks)
        for i, block in enumerate(blocks):
            with self.subTest(block):
                r = photos.lens(path, self.corners(1, 5, 2 * i, 2 * i + 2), 4, 2, pack="bundled")
                self.assertEqual(r.best, block, str(r))
                self.assertTrue(r.sure, str(r))

    def test_the_colour_of_a_torch_is_learnt_from_a_block_one_is_sure_of(self):
        path = self.wall(("stone_bricks", "polished_andesite"), "torch.png", light=(0.75, 0.6, 0.38), veil=0)
        r = photos.lens(path, self.corners(1, 5, 2, 4), 4, 2, sure={"stone_bricks": (self.corners(1, 5, 0, 2), 4, 2)}, pack="bundled")
        self.assertIn("polished_andesite", r.names(3), str(r))

    def test_a_floor_read_from_any_side(self):
        """Nobody knows where north lies on a picture: a top may be turned."""
        b, cam = Build("floor"), Camera(yaw=0, pitch=-50, zoom=0.7, at=(4, 7, 9), tall=0.5625)
        b.fill(0, 0, 0, 7, 0, 7, "tuff_bricks")
        w, h, px, _ = shot(b, cam, W)
        write_png(self.out("floor.png"), w, h, video(px, w, h))
        round_ = [cam.see(p) for p in ((2, 1, 3), (6, 1, 3), (6, 1, 6), (2, 1, 6))]
        for corners, across, down in ((round_, 4, 3), (round_[1:] + round_[:1], 3, 4), (round_[2:] + round_[:2], 4, 3)):
            r = photos.lens(self.out("floor.png"), corners, across, down, side="up", pack="bundled")
            self.assertEqual(r.names(1), ["tuff_bricks"], str(r))

    def test_the_sheet_to_judge_by_eye(self):
        path = self.wall(("bricks",), "one.png")
        r = photos.lens(path, self.corners(1, 5, 0, 2), 4, 2, out=self.out("sheet.png"), pack="bundled")
        with open(self.out("sheet.png"), "rb") as f:
            w, h, px = read_png(f.read())
        self.assertGreater(w, 700)
        self.assertLess(w, 1300)
        self.assertGreater(h, 200)
        self.assertEqual(r.names(1), ["bricks"])
        self.assertEqual(len(r.names(10)), 10)
        self.assertEqual(len(set(r.names(10))), 10)

    def test_it_says_when_two_blocks_are_too_close(self):
        path = self.wall(("smooth_sandstone",), "alike.png")
        r = photos.lens(path, self.corners(1, 5, 0, 2), 4, 2, pack="bundled", only=("sandstone",))
        r.pattern = 0.1
        self.assertTrue(all("sandstone" in n for n in r.names(10)))
        r.found = [(0.050, "smooth_sandstone"), (0.052, "sandstone"), (0.3, "stone")]
        self.assertFalse(r.sure)
        self.assertIn("sandstone", r.question())
        self.assertNotIn("stone,", r.question().replace("sandstone,", ""))
        r.found = [(0.02, "smooth_sandstone"), (0.3, "stone")]
        self.assertTrue(r.sure)
        r.pattern = 0.5                                    # the right colour, but not the pattern
        self.assertFalse(r.sure)
        with self.assertRaises(ValueError):
            photos.lens(path, self.corners(1, 5, 0, 2), 4, 2, pack="bundled", only=("no such block",))

    def test_blocks_of_a_wall_that_a_shoot_knows(self):
        path = self.wall(("deepslate_tiles", "mud_bricks"), "shoot.png")
        s = photos.Shoot(game=70)
        s.stand("a", path, (CAM.at[0], CAM.at[1] - 1.62, CAM.at[2]), CAM.yaw + 180, -CAM.pitch)
        s.photos["a"].camera = CAM
        self.assertEqual(s.lens("south", 1, [(x, y) for x in (1, 2, 4) for y in (2, 3)], pack="bundled").best, "mud_bricks")
        self.assertEqual(s.lens("south", 1, [(2, 0), (3, 1), (5, 0)], pack="bundled").best, "deepslate_tiles")

    def test_what_cannot_be_read_is_refused(self):
        path = self.wall(("stone",), "far.png")
        with self.assertRaises(ValueError):
            photos.lens(path, (0.40, 0.4, 0.42, 0.42), 8, 4, pack="bundled")      # three pixels for a block
        with self.assertRaises(ValueError):
            photos.lens(path, (0.4, 0.4, 0.4, 0.6), 2, 2, pack="bundled")


if __name__ == "__main__":
    unittest.main()
