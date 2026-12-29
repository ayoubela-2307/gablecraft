"""The shapes are placed: the photos are lined up with the build, and each block, stairs and slabs too, gets its material."""
import os
import tempfile
import unittest

import _paths  # noqa: F401
from mcbuild import Build, photos, skins
from mcbuild.camera import Camera
from mcbuild.render.png import write_png
from mcbuild.render.shot import shot
from test_lens import video

W = 720
VIEWS = {"left": Camera(yaw=28, pitch=-14, zoom=0.8, at=(-3.5, 11, 15), tall=0.5625), "right": Camera(yaw=-24, pitch=-10, zoom=0.8, at=(12.5, 10, 16), tall=0.5625)}


def roof(tiles, odd, ridge="dark_oak_slab", wall="stone_bricks", gable="spruce_planks", turn=False):
    """A wall under a roof that slopes to the south, most of it of one material and a few stairs of another."""
    b = Build("roof")
    b.fill(0, 0, -7, 9, 2, 0, wall)
    b.fill(0, 3, -6, 9, 7, -1, gable)
    for i in range(6):
        for x in range(10):
            b.set(x, 3 + i, 1 - i, f"{odd if (3 * x + 5 * i) % 11 < 2 else tiles}_stairs[facing=north,half=bottom,shape=straight]")
    b.fill(0, 9, -5, 9, 9, -5, f"{ridge}[type=bottom]")
    return b


def base(state):
    return state.replace("minecraft:", "").split("[")[0]


class Pictures(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        cls.real = roof("deepslate_tile", "polished_blackstone_brick")
        cls.paths = {n: cls.photo(cls.real, n, cam) for n, cam in VIEWS.items()}

    @classmethod
    def tearDownClass(cls):
        cls.dir.cleanup()

    @classmethod
    def photo(cls, build, name, cam):
        w, h, px, _ = shot(build, cam, W)
        path = os.path.join(cls.dir.name, name + ".png")
        write_png(path, w, h, video(px, w, h, light=(0.75, 0.72, 0.68)))
        return path

    def shoot(self, dyaw=0.0, dpitch=0.0, paths=None, views=None):
        """The photos, their cameras turned a little: as marks read by eye give them."""
        s = photos.Shoot()
        for n, cam in (views or VIEWS).items():
            s.add(n, (paths or self.paths)[n], {})
            s.photos[n].camera = Camera(cam.yaw + dyaw, cam.pitch + dpitch, cam.roll, cam.zoom, cam.at, cam.tall)
        return s

    def off(self, s, views=None):
        """How far the corners of the roof are from where they show, in pixels, at worst."""
        return max(abs(a - b) * W for n, cam in (views or VIEWS).items() for p in ((0, 3, 2), (10, 3, 2), (0, 9, -4), (10, 9, -4), (5, 0, 1))
                   for a, b in zip(s.photos[n].camera.see(p), cam.see(p)))


class LineUpTests(Pictures):
    def test_the_build_corrects_the_cameras(self):
        """Marks read by eye are off by some pixels, a third of a block: too much to read a texture. The build, even with wrong names here and there, says how far."""
        s, build = self.shoot(0.5, -0.4), roof("deepslate_tile", "deepslate_brick", gable="oak_planks")
        self.assertGreater(self.off(s), 5)
        moved = s.line_up(build)
        self.assertLess(self.off(s), 1.2)
        self.assertEqual(set(moved), {"left", "right"})
        self.assertTrue(all(3 < m < 15 for m in moved.values()), moved)

    def test_a_build_too_far_from_the_photo_moves_nothing(self):
        s, wrong = self.shoot(0.5, -0.4), Build("wrong")
        wrong.fill(0, 0, -7, 9, 2, 0, "bricks")
        wrong.fill(0, 3, -6, 9, 7, -1, "cobblestone")
        before = [p.camera for p in s.photos.values()]
        self.assertEqual(s.line_up(wrong), {"left": None, "right": None})
        self.assertEqual([p.camera for p in s.photos.values()], before)


class MaterialsTests(Pictures):
    def test_stairs_slabs_and_blocks_get_their_material(self):
        s, build = self.shoot(), roof("stone_brick", "stone_brick", "spruce_slab", "andesite", "oak_planks")
        found = s.materials(build)
        roofs = [c for c in found.found if 3 <= c[1] <= 8 and c[2] == 4 - c[1]]
        right = [c for c in roofs if base(found.at(c)) == base(self.real.get(*c))]
        self.assertGreater(len(roofs), 45)
        self.assertGreater(len(right), 0.9 * len(roofs))
        wrong = [c for c in found.found if found.sure(c) and base(found.at(c)) != base(self.real.get(*c))]
        self.assertLessEqual(len(wrong), 1, [(c, found.at(c)) for c in wrong])
        found.put(build)
        self.assertEqual(build.get(4, 4, 0), self.real.get(4, 4, 0))                   # the shape and its direction stay
        self.assertEqual(base(build.get(4, 9, -5)), "dark_oak_slab")
        self.assertEqual(base(build.get(4, 1, 0)), "stone_bricks")
        self.assertIn("deepslate_tile_stairs", str(found))

    def test_only_some_cells_and_some_names(self):
        s = self.shoot()
        found = s.materials(self.real, cells=[(4, 4, 0), (5, 4, 0), (4, 1, -4)], only=("deepslate",))
        self.assertEqual(set(found.found), {(4, 4, 0), (5, 4, 0)})                     # the third is inside
        self.assertTrue(all("deepslate" in n for v in found.found.values() for _, n in v))

    def test_a_lonely_odd_name_is_not_believed(self):
        """Where the build has a block and the photo shows something else, the likeliest name is nonsense: the one of the build stays. Many alike are believed."""
        def rows(*names):
            return [(0.2 + 0.05 * i, "minecraft:" + n) for i, n in enumerate(names)]
        found = {(x, 0, 0): rows("deepslate_tiles", "stone") for x in range(8)}
        found[(8, 0, 0)] = rows("melon", "deepslate_tiles", "oak_planks")
        found[(9, 0, 0)] = rows("melon", "pumpkin", "oak_planks")
        m = skins.Materials(found, {c: 0.5 for c in found}, {c: "minecraft:oak_planks" for c in found})
        self.assertEqual([base(m.at((x, 0, 0))) for x in (0, 8, 9)], ["deepslate_tiles", "deepslate_tiles", "oak_planks"])

    def test_a_house_turned_round_shows_its_tops_turned(self):
        """Nobody knows where north is on a picture: seen from above, the pattern may lie the other way round."""
        real, views = Build("floor"), {"left": Camera(yaw=28, pitch=-45, zoom=0.8, at=(1, 8, 9), tall=0.5625)}
        real.fill(0, 0, 0, 9, 0, 6, "cobbled_deepslate")
        real.fill(0, 0, 0, 9, 0, 2, "deepslate_tiles")
        c = views["left"]
        path = self.photo(real, "floor", c)
        turned = Build("turned")
        for (x, y, z), state in real.blocks.items():
            turned.set(9 - x, y, 6 - z, state)
        s = self.shoot(paths={"left": path}, views={"left": Camera(c.yaw + 180, c.pitch, 0, c.zoom, (10 - c.at[0], c.at[1], 7 - c.at[2]), c.tall)})
        found = s.materials(turned)
        self.assertGreater(len(found.found), 50)
        self.assertGreater(sum(base(found.at(c)) == base(turned.get(*c)) for c in found.found), 0.9 * len(found.found))


if __name__ == "__main__":
    unittest.main()
