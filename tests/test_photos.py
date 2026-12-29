"""Building after photos: where each was taken from, the walls put straight, what is seen and what is not."""
import math
import os
import random
import tempfile
import unittest

import _paths  # noqa: F401
from mcbuild import Build, photos, physics, plans, texels
from mcbuild.camera import Camera
from mcbuild.render.png import read_png, write_png
from mcbuild.render.shot import shot

CORNERS = {"sw": (0, 0, "d"), "se": ("w", 0, "d"), "ne": ("w", 0, 0), "nw": (0, 0, 0),
           "sw top": (0, "eaves", "d"), "se top": ("w", "eaves", "d"), "ne top": ("w", "eaves", 0), "nw top": (0, "eaves", 0),
           "west peak": (0, "ridge", "d/2"), "east peak": ("w", "ridge", "d/2")}
TRUE = {"w": 15, "d": 9, "eaves": 6, "ridge": 11}
VIEWS = {"front": Camera(yaw=20, pitch=8, roll=0.5, zoom=0.95, at=(-2, 3, 32), tall=0.75),
         "side": Camera(yaw=-65, pitch=5, roll=-1, zoom=1.1, at=(38, 4, 16), tall=0.75),
         "back": Camera(yaw=160, pitch=-32, roll=0, zoom=0.8, at=(1, 20, -20), tall=0.6)}
SEEN = {"front": ("sw", "se", "nw", "sw top", "se top", "nw top", "west peak"), "side": ("se", "sw", "ne", "se top", "ne top", "sw top", "east peak"),
        "back": ("nw", "ne", "nw top", "ne top", "sw top", "west peak", "east peak")}


def house():
    b, p = Build("house"), plans.Plan((0, 0, 14, 8))
    plans.storey(b, p, 0, 5, None, "stone_bricks")
    b.fill(3, 2, 8, 4, 3, 8, "blue_wool")                  # a window in the south wall
    b.fill(10, 0, 8, 11, 3, 8, "oak_planks")               # a door
    plans.roof(b, [(0, 0, 14, 8, "x")], 6, "dark_oak", overhang=0, gable_fill="white_wool")
    return b


def shoot(noise=0.0, seed=1, names=("front", "side", "back"), sizes=None, folder=None):
    r = random.Random(seed)
    s = photos.Shoot(CORNERS, sizes=sizes or {"w": 15, "d": 14, "eaves": 9, "ridge": 14}, fixed="w")
    for n in names:
        marks = {}
        for c in SEEN[n]:
            u, v = VIEWS[n].see(s.place(c, TRUE))
            marks[c] = (u + r.gauss(0, noise), v + r.gauss(0, noise))
        s.add(n, os.path.join(folder, n + ".png") if folder else None, marks, tall=VIEWS[n].tall)
    return s


class CameraTests(unittest.TestCase):
    def test_what_lies_ahead_is_in_the_middle(self):
        for yaw, ahead in ((0, (0, 0, -10)), (90, (10, 0, 0)), (180, (0, 0, 10)), (270, (-10, 0, 0))):
            u, v = Camera(yaw=yaw).see(ahead)
            self.assertAlmostEqual(u, 0.5)
            self.assertAlmostEqual(v, 0.5)
        u, v = Camera(yaw=0).see((3, 2, -10))
        self.assertTrue(u > 0.5 > v)                       # east is on the right when one looks north, up is up
        self.assertIsNone(Camera(yaw=0).see((0, 0, 5)))


class SolveTests(unittest.TestCase):
    def test_exact_marks_give_the_places_and_the_sizes(self):
        s = shoot()
        s.solve()
        for k, v in TRUE.items():
            self.assertAlmostEqual(s.sizes[k], v, delta=0.1, msg=k)
        for n, cam in VIEWS.items():
            for a, c in zip(s.photos[n].camera.at, cam.at):
                self.assertAlmostEqual(a, c, delta=0.6, msg=n)

    def test_marks_read_by_eye_are_enough(self):
        far = []
        for seed in range(4):
            s = shoot(noise=0.006, seed=seed)
            s.solve()
            far += [abs(s.sizes[k] / v - 1) for k, v in TRUE.items()]
        self.assertLess(max(far), 0.15)
        self.assertLess(sorted(far)[len(far) // 2], 0.05)

    def test_solved_cameras_are_kept_for_the_next_script(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "cams.json")
            s, again, moved = shoot(), shoot(), shoot()
            self.assertFalse(s.load(path))
            s.solve()
            s.snap()
            s.save(path)
            self.assertTrue(again.load(path))
            self.assertEqual(again.sizes, s.sizes)
            self.assertEqual(again.report(), s.report())
            for n in s.photos:
                self.assertEqual(again.photos[n].camera.see((3, 2, 1)), s.photos[n].camera.see((3, 2, 1)))
            moved.photos["front"].marks["sw"] = (0.3, 0.3)          # another mark: the file is about something else
            self.assertFalse(moved.load(path))
            self.assertIsNone(moved.photos["front"].camera)
            with open(path, "w") as f:
                f.write("{")
            self.assertFalse(again.load(path))

    def test_one_photo_with_known_sizes(self):
        s = shoot(names=("front",), sizes=dict(TRUE))
        s.solve(keep=True)
        self.assertLess(s.photos["front"].error, 0.002)
        self.assertIn("south", s.report())
        self.assertIn("west", s.report())

    def test_a_wrong_mark_is_named(self):
        s = shoot()
        u, v = s.photos["side"].marks["ne top"]
        s.photos["side"].marks["ne top"] = (u + 0.12, v + 0.05)
        s.solve()
        self.assertIn("ne top", s.report())
        self.assertEqual(s.worst()[:2], ("side", "ne top"))
        self.assertAlmostEqual(s.sizes["d"], 9, delta=0.7)    # one bad mark does not spoil the rest

    def test_too_few_marks(self):
        s = shoot(names=("front",))
        s.photos["front"].marks = dict(list(s.photos["front"].marks.items())[:3])
        with self.assertRaises(ValueError) as e:
            s.solve()
        self.assertIn("front", str(e.exception))

    def test_a_scale_on_a_small_size_is_named(self):
        s = shoot(sizes={**TRUE, "step": 2})
        s.solve(keep=True)
        self.assertNotIn("longest", s.report())
        s.fixed = ["step"]
        self.assertIn("longest", s.report())

    def test_an_unknown_size_is_refused(self):
        with self.assertRaises(ValueError):
            photos.Shoot({"a": ("width", 0, 0)}, sizes={"w": 3}, fixed="w")

    def test_a_place_seen_on_two_photos(self):
        s = shoot(sizes=dict(TRUE))
        s.solve(keep=True)
        top = (11, 14, 3)                                  # a chimney
        at, error = s.spot({n: VIEWS[n].see(top) for n in ("front", "back")})
        for a, b in zip(at, top):
            self.assertAlmostEqual(a, b, delta=0.2)
        self.assertLess(error, 0.01)
        with self.assertRaises(ValueError):
            s.spot({"front": (0.5, 0.5)})
        at, _ = s.spot({"front": VIEWS["front"].see((4, 3, 9))}, z=9)     # one photo is enough on a known wall
        self.assertAlmostEqual(at[0], 4, delta=0.1)
        self.assertAlmostEqual(at[1], 3, delta=0.1)

    def test_a_ridge_of_slabs_ends_on_a_half_block(self):
        true, s = {**TRUE, "ridge": 11.5}, shoot(names=())
        for n in VIEWS:
            s.add(n, None, {c: VIEWS[n].see(s.place(c, true)) for c in SEEN[n]}, tall=VIEWS[n].tall)
        s.solve()
        s.snap()
        self.assertEqual(s.sizes, true)                    # rounded to 11 or 12 it would turn every camera
        s.snap(ridge=12)
        self.assertEqual(s.sizes["ridge"], 12)

    def test_whole_blocks(self):
        s = shoot(noise=0.003)
        s.solve()
        s.snap()
        self.assertEqual(s.sizes, TRUE)
        self.assertLess(s.photos["front"].error, 0.02)


GAME = {"front": ((-2, 3, 24), -160, -6), "side": ((30, 6, 14), 105, 10), "back": ((2, 9, -14), -15, 12)}      # eye, yaw and pitch as the game writes them


def game_camera(name, fov=110, tall=0.5625):
    at, yaw, pitch = GAME[name]
    return Camera(yaw + 180, -pitch, 0, photos.game_zoom(fov, tall), at, tall)


class GameTests(unittest.TestCase):
    """Screenshots of Minecraft: the lens is known, the camera never leans, the textures name the blocks."""

    def marks(self, s, name, fov=110):
        cam, out = game_camera(name, fov), {}
        for c in s.corners:
            m = cam.see(s.place(c, TRUE))
            if m and all(0 <= v <= 1 for v in m):
                out[c] = m
        return out

    def test_the_lens_of_the_game(self):
        self.assertAlmostEqual(photos.game_zoom(90, 1.0), 0.5)
        self.assertAlmostEqual(photos.game_zoom(110, 0.5625), 0.197, places=3)      # Quake Pro, far wider than a phone

    def test_screenshots_in_quake_pro(self):
        for given in (110, True):
            s = photos.Shoot(CORNERS, sizes={"w": 15, "d": 13, "eaves": 8, "ridge": 14}, fixed="w", game=given)
            for n in GAME:
                s.add(n, None, self.marks(s, n), tall=0.5625)
            s.solve()
            for k, v in TRUE.items():
                self.assertAlmostEqual(s.sizes[k], v, delta=0.2, msg=(given, k))
            self.assertAlmostEqual(s.fov, 110, delta=3)
            self.assertIn("field of view", s.report())

    def test_images_of_a_video_each_with_its_own_view(self):
        """Sprinting, flying and cinematic cameras: the field of view changes from one shot to the next."""
        noise = random.Random(2)
        s = photos.Shoot(CORNERS, sizes={"w": 15, "d": 11, "eaves": 7, "ridge": 13}, fixed="w", game="video")
        for n, fov in zip(GAME, (90, 104, 80)):
            s.add(n, None, {c: tuple(v + noise.gauss(0, 0.001) for v in m) for c, m in self.marks(s, n, fov).items()}, tall=0.5625)
        s.solve()
        for k, v in TRUE.items():
            self.assertAlmostEqual(s.sizes[k], v, delta=0.3, msg=k)
        self.assertEqual({k: s.snap()[k] for k in TRUE}, TRUE)
        self.assertIn("field of view", s.report())
        self.assertRaises(ValueError, photos.Shoot, CORNERS, {"w": 15}, "w", "film")

    def test_a_video_filmed_with_one_view_keeps_it(self):
        """Marks on one wall fit many views, each from another place: the view that all images share decides, and the report says which image is weak."""
        noise = random.Random(5)
        door = {"door a": (6, 3, "d"), "door b": (9, 3, "d")}
        s = photos.Shoot({**CORNERS, **door}, sizes={"w": 15, "d": 11, "eaves": 7, "ridge": 13}, fixed="w", game="video")
        for n in GAME:
            marks = {c: tuple(v + noise.gauss(0, 0.0007) for v in m) for c, m in self.marks(s, n, 98).items()}
            if n == "front":                          # only what is on the south wall
                marks = {c: m for c, m in marks.items() if s.corners[c][2] == "d"}
            s.add(n, None, marks, tall=0.5625)
        s.solve()
        self.assertIn("the same for all", s.report())
        self.assertRegex(s.report(), "front: all its marks are on one wall that runs east to west")
        self.assertNotRegex(s.report(), "(back|side): all its marks")
        for n in GAME:
            self.assertAlmostEqual(math.degrees(2 * math.atan(0.5625 / 2 / s.photos[n].camera.zoom)), 98, delta=2.5, msg=n)
            self.assertLess(math.dist(s.photos[n].camera.at, GAME[n][0]), 1.5, n)

    def test_the_black_bars_of_a_player_are_cut(self):
        w, h, px = 120, 90, bytearray()
        for y in range(h):
            for x in range(w):
                inside = 10 <= y < 80
                px += bytes((90 + x, 120, 60, 255) if inside else (3, 2, 4, 255))
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "a.png")
            write_png(path, w, h, px)
            for box, size in ((None, (120, 70)), ((0.25, 0.2, 0.75, 0.7), (60, 45))):
                with open(photos.frame(path, os.path.join(d, "b.png"), box), "rb") as f:
                    a, b, out = read_png(f.read())
                self.assertEqual((a, b), size)
            write_png(path, w, h, bytes((0, 0, 0, 255)) * (w * h))
            self.assertRaises(ValueError, photos.frame, path, os.path.join(d, "b.png"))

    def test_the_numbers_of_f3_are_enough(self):
        s = photos.Shoot(game=110)
        (x, y, z), yaw, pitch = GAME["front"]
        s.stand("front", None, (x, y - 1.62, z), yaw, pitch, tall=0.5625)          # F3 gives the feet
        cam = game_camera("front")
        for p in ((0, 0, 9), (15, 6, 9), (0, 11, 4.5)):
            for a, b in zip(s.photos["front"].camera.see(p), cam.see(p)):
                self.assertAlmostEqual(a, b, places=6)
        self.assertIn("F3", s.report())

    def test_blocks_named_by_their_texture(self):
        b = Build("wall")
        rows = ["stone_bricks", "cobblestone", "oak_planks", "spruce_planks", "bricks", "white_concrete", "calcite", "deepslate_tiles", "stone", "bookshelf"]
        for x, n in enumerate(rows):
            b.fill(x, 0, 0, x, 3, 0, n)
        with tempfile.TemporaryDirectory() as d:
            for name, light in (("day", (1, 1, 1)), ("night", (0.42, 0.33, 0.24))):
                cam = Camera(-8, 0, 0, photos.game_zoom(70, 0.5625), (6, 2, 7), 0.5625)
                path = photos.picture(b, cam, os.path.join(d, name + ".png"), 1280)
                with open(path, "rb") as f:
                    w, h, px = read_png(f.read())
                px = bytearray(px)
                for i in range(0, len(px), 4):
                    for k in range(3):
                        px[i + k] = int(px[i + k] * light[k])
                write_png(path, w, h, px)
                s = photos.Shoot(game=70)
                s.stand(name, path, (6, 2 - 1.62, 7), 172, 0)
                found = s.blocks("south", 1, (0, 10), (0, 4))
                right = sum(found.at(x, y) == rows[x] for x in range(10) for y in range(4))
                self.assertGreaterEqual(right, 36, (name, str(found)))

    def test_a_part_of_the_picture_is_the_same_as_in_the_whole(self):
        b = Build("wall")
        b.fill(0, 0, 0, 5, 3, 0, "bricks")
        cam = Camera(-20, -15, 0, 0.8, (5, 5, 7), 0.5)
        w, h, whole, _ = shot(b, cam, 400)
        pw, ph, part, _ = shot(b, cam, 100, box=(0.25, 0.4, 0.5, 0.8))
        self.assertEqual((w, h, pw, ph), (400, 200, 100, 40 * 2))
        same = sum(whole[4 * ((y + 80) * w + x + 100):4 * ((y + 80) * w + x + 100) + 3] == part[4 * (y * pw + x):4 * (y * pw + x) + 3] for x in range(pw) for y in range(ph))
        self.assertGreater(same, 0.98 * pw * ph)

    def test_trying_blocks_finds_the_signs_on_a_wall(self):
        """Signs of one wood on planks of another look like a ledge: only the block itself, drawn from the same place, tells."""
        def wall(band):
            b = Build("wall")
            b.fill(0, 0, -1, 8, 4, -1, "spruce_planks")
            for x in (0, 4, 8):
                b.fill(x, 0, -1, x, 4, -1, "stripped_spruce_log[axis=y]")
            for x in (1, 2, 3, 5, 6, 7):
                for (dx, dy, dz), n in band.items():
                    b.set(x + dx, 2 + dy, -1 + dz, n)
            return b
        cells = [(x, 2, -1) for x in (1, 2, 3, 5, 6, 7)]
        trims = photos.trims("spruce", "oak")
        for truth in ("spruce sign on oak planks", "spruce stairs", "oak planks"):
            with tempfile.TemporaryDirectory() as d:
                cam = Camera(-25, -30, 0, 0.6, (8, 8, 9), 0.5625)
                path = photos.picture(wall(trims[truth]), cam, os.path.join(d, "a.png"), 1100)
                with open(path, "rb") as f:
                    w, h, px = read_png(f.read())
                px = bytearray(px)
                for i in range(0, len(px), 4):
                    for k, light in enumerate((0.6, 0.52, 0.45)):
                        px[i + k] = int(px[i + k] * light)
                write_png(path, w, h, px)
                s = photos.Shoot(game=True)
                s.photos["a"] = photos.Photo("a", path, {}, 0.5625, [])
                s.photos["a"].camera = cam
                found = s.trial("a", cells, trims, build=wall({(0, 0, 0): "spruce_planks"}), out=os.path.join(d, "t.png"))
                self.assertTrue(os.path.exists(os.path.join(d, "t.png")))
            self.assertEqual(found[0][1], truth, found[:4])

    def test_when_they_are_equal_a_surface_is_planks_and_a_line_a_log(self):
        """Doubts as measured on the image of a video: 0.01 to 0.05 between the two on the planks, 0.04 to 0.08 on the posts."""
        def cell(log, planks):
            return [(log, "stripped_spruce_log[axis=x]"), (log, "stripped_spruce_log[axis=y]"), (planks, "spruce_planks"), (0.09, "spruce_trapdoor[facing=south,half=bottom,open=true]")]
        found = {(x, y): cell(0.0, 0.076) if x in (0, 4) else cell(0.0, 0.013 + 0.01 * x) for x in range(5) for y in range(3)}
        found[(6, 0)] = found[(6, 1)] = cell(0.0, 0.04)         # a post by itself, read badly
        found[(3, 2)] = [(0.02, "oak_planks")]
        texels.settle(found)
        self.assertEqual({c for c, rows in found.items() if rows[0][1] == "spruce_planks"}, {(1, 0), (2, 0), (3, 0), (1, 1), (2, 1), (3, 1), (1, 2), (2, 2)})
        self.assertEqual([n.split("[")[0] for _, n in found[(1, 1)]], ["spruce_planks", "stripped_spruce_log", "stripped_spruce_log", "spruce_trapdoor"])

    def test_a_blurred_wall_is_planks_and_its_posts_are_logs(self):
        """Blurred by a video, the planks and the stripped log of a wood are the same brown: a surface is planks, a line is a log."""
        b = Build("wall")
        b.fill(0, 0, 0, 8, 5, 0, "spruce_planks")
        for x in (0, 4, 8):
            b.fill(x, 0, 0, x, 5, 0, "stripped_spruce_log[axis=y]")
        for x in (1, 2, 3, 5, 6, 7):
            b.set(x, 4, 0, "mud_bricks")
        with tempfile.TemporaryDirectory() as d:
            cam = Camera(-6, -12, 0, photos.game_zoom(70, 0.5625), (5.5, 5, 9.5), 0.5625)
            path = photos.picture(b, cam, os.path.join(d, "v.png"), 1280)
            with open(path, "rb") as f:
                w, h, px = read_png(f.read())
            grey = [bytearray(px[k::4]) for k in range(3)]
            for _ in range(3):                       # a soft image, as compressed
                for g in grey:
                    for step, first in ((1, 1), (w, w)):
                        old = bytes(g)
                        for i in range(first, w * h - first):
                            g[i] = (old[i - step] + 2 * old[i] + old[i + step]) // 4
            soft = bytearray(px)
            for k, light in enumerate((0.8, 0.8, 0.85)):
                soft[k::4] = bytes(int(v * light) + 6 for v in grey[k])
            write_png(path, w, h, soft)
            s = photos.Shoot(game=70)
            s.stand("v", path, (5.5, 5 - 1.62, 9.5), 174, 12)
            found = s.blocks("south", 1, (0, 9), (0, 6))
        planks = sum(found.at(x, y) == "spruce_planks" for x in (1, 2, 3, 5, 6, 7) for y in (0, 1, 2, 3))
        posts = sum((found.at(x, y) or "").startswith("stripped_spruce") for x in (0, 4, 8) for y in range(6))
        self.assertGreaterEqual(planks, 22, str(found))
        self.assertGreaterEqual(posts, 16, str(found))

    def test_a_small_wall_is_read_in_the_light_of_a_large_one(self):
        """Two or three blocks alone do not say what the light is: a bay of the storey above is read with the light of the wall below."""
        b, rows = Build("wall"), ["stone_bricks", "oak_planks", "spruce_planks", "bricks", "calcite", "stone", "cobblestone", "deepslate_tiles"]
        for x, n in enumerate(rows):
            b.fill(x, 0, 0, x, 2, 0, n)
        small = {(2, 4): "white_concrete", (3, 4): "calcite", (4, 4): "stone"}
        for (x, y), n in small.items():
            b.set(x, y, 0, n)
        with tempfile.TemporaryDirectory() as d:
            cam = Camera(-4, 0, 0, photos.game_zoom(70, 0.5625), (4, 2.5, 6), 0.5625)
            path = photos.picture(b, cam, os.path.join(d, "dusk.png"), 1000)
            with open(path, "rb") as f:
                w, h, px = read_png(f.read())
            px = bytearray(px)
            for i in range(0, len(px), 4):
                for k, light in enumerate((0.62, 0.42, 0.22)):
                    px[i + k] = int(px[i + k] * light)
            write_png(path, w, h, px)
            s = photos.Shoot(game=70)
            s.stand("dusk", path, (4, 2.5 - 1.62, 6), 176, 0)
            s.blocks("south", 1, (0, 8), (0, 3))
            found = s.blocks("south", 1, (2, 5), (4, 5))
        self.assertEqual({c: found.at(*c) for c in small}, small)

    def test_a_wall_lit_by_a_torch_at_one_end(self):
        """Blue night on the left, a torch on the right, plain and patterned blocks: the blocks go into the build, the hole stays a hole."""
        b, want = Build("wall"), {}
        for x in range(11):
            for y in range(5):
                n = "dark_oak_log[axis=x]" if y in (0, 4) else "dark_oak_log[axis=y]" if x % 5 == 0 else "stripped_spruce_log[axis=y]" if x % 5 == 1 else "calcite"
                want[(x, y)] = n.split("[")[0]
                b.set(x, y, 0, n)
        with tempfile.TemporaryDirectory() as d:
            cam = Camera(-6, 0, 0, photos.game_zoom(70, 0.5625), (6, 2.5, 7.5), 0.5625)
            path = photos.picture(b, cam, os.path.join(d, "torch.png"), 1100)
            with open(path, "rb") as f:
                w, h, px = read_png(f.read())
            px = bytearray(px)
            for i in range(0, len(px), 4):
                t = (i // 4 % w) / w
                for k, (left, right) in enumerate(((0.22, 0.75), (0.24, 0.62), (0.34, 0.42))):
                    px[i + k] = int(px[i + k] * (left + (right - left) * t))
            write_png(path, w, h, px)
            s = photos.Shoot(game=70)
            s.stand("torch", path, (6, 2.5 - 1.62, 7.5), 174, 0)
            found = s.blocks("south", 1, (0, 11), (0, 6))
        right = sum((found.at(*c) or "").split("[")[0] == n for c, n in want.items())
        self.assertGreaterEqual(right, 50, str(found))
        seen = Build("seen")
        seen.set(4, 2, 0, "gold_block")
        left = found.put(seen)
        self.assertEqual(seen.get(4, 2, 0), "minecraft:gold_block")                # what is there already stays
        self.assertEqual({p[2] for p in seen.blocks}, {0})
        for c in found.doubts():
            self.assertIn(c, left)
        wrong = [p for p, n in seen.blocks.items() if p != (4, 2, 0) and p[1] < 5 and want[p[:2]] not in n]
        self.assertLessEqual(len(wrong), 2, wrong)

    def test_the_hand_and_the_bar_hide_what_is_behind(self):
        s = photos.Shoot(game=110)
        s.stand("a", None, (0, 0, 9), 180, 0, tall=0.5625, hud=True)
        self.assertTrue(s.photos["a"].hidden(0.5, 0.97))
        self.assertTrue(s.photos["a"].hidden(0.82, 0.9))
        self.assertFalse(s.photos["a"].hidden(0.3, 0.5))


class MuralTests(unittest.TestCase):
    def test_a_drawing_in_blocks(self):
        with tempfile.TemporaryDirectory() as d:
            w, h, px = 40, 20, bytearray()
            for y in range(h):
                for x in range(w):
                    px += bytes((200, 30, 30, 255) if x < 20 else (250, 250, 250, 255) if y < 10 else (0, 0, 0, 0))
            write_png(os.path.join(d, "flag.png"), w, h, px)
            b = photos.mural(os.path.join(d, "flag.png"), 8, kinds=("wool",))
            self.assertEqual(b.get(0, 0, 0), "minecraft:red_wool")
            self.assertEqual(b.get(7, 3, 0), "minecraft:white_wool")
            self.assertEqual(b.get(7, 0, 0), "minecraft:air")      # what is transparent stays open
            self.assertEqual(max(p[1] for p in b.blocks), 3)
            flat = photos.mural(os.path.join(d, "flag.png"), 8, kinds=("concrete",), flat=True)
            self.assertEqual({p[1] for p in flat.blocks}, {0})
            self.assertEqual(flat.get(7, 0, 0), "minecraft:white_concrete")    # top of the drawing to the north


class PictureTests(unittest.TestCase):
    """The same, with real pictures of a build we know."""

    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        cls.house = house()
        for n, cam in VIEWS.items():
            photos.picture(cls.house, cam, os.path.join(cls.dir.name, n + ".png"), 640, sky=(150, 190, 230))
        cls.s = shoot(folder=cls.dir.name)
        cls.s.solve()
        cls.s.snap()

    @classmethod
    def tearDownClass(cls):
        cls.dir.cleanup()

    def out(self, name):
        return os.path.join(self.dir.name, name)

    def test_a_wall_put_straight(self):
        path = self.s.wall("south", 9, (0, 15), (0, 6), self.out("wall.png"), scale=20, ruler=False)
        with open(path, "rb") as f:
            w, h, px = read_png(f.read())
        self.assertEqual((w, h), (300, 120))

        def at(x, y):
            i = (int((6 - y) * 20) * w + int(x * 20)) * 4
            return px[i], px[i + 1], px[i + 2]
        r, g, b = at(4, 3)
        self.assertGreater(b, r + 40)                      # the blue window, where it is
        r, g, b = at(11, 2)
        self.assertGreater(r, b + 30)                      # the wooden door
        r, g, b = at(7, 3)
        self.assertLess(abs(r - b), 30)                    # stone between them

    def test_a_slope_put_straight(self):
        """The south half of the roof, from the end of the ridge down to the eaves."""
        path = self.s.slope((0, "ridge", "d/2"), ("w", 0, 0), (0, "eaves - ridge", "d/2"), self.out("slope.png"))
        with open(path, "rb") as f:
            w, h, px = read_png(f.read())
        self.assertGreater(w, h)
        i = (h // 2 * w + w // 2) * 4
        self.assertGreater(px[i], px[i + 2])               # brown wood, neither sky nor stone
        self.assertLess(px[i], 120)

    def test_the_cells_of_a_wall(self):
        c = self.s.cells("south", 9, (0, 15), (0, 6))
        window = c.at(3, 2)
        self.assertEqual({c.at(3, 2), c.at(4, 2), c.at(3, 3), c.at(4, 3)}, {window})
        self.assertEqual([(x, y) for x in range(15) for y in range(6) if c.at(x, y) == window], [(3, 2), (3, 3), (4, 2), (4, 3)])
        self.assertNotEqual(c.at(10, 1), c.at(7, 1))
        self.assertIn("blue", " ".join(c.blocks(window)))
        self.assertEqual(len(str(c).splitlines()[0]), len(str(c).splitlines()[1]))

    def test_only_what_is_seen(self):
        full = self.house
        near = shoot(folder=self.dir.name, names=("front",), sizes=dict(TRUE))
        near.solve(keep=True)
        part = near.only_seen(full)
        self.assertIn((7, 3, 8), part.blocks)               # the south wall
        self.assertNotIn((7, 3, 0), part.blocks)            # not the north one
        self.assertNotIn((14, 3, 4), part.blocks)
        self.assertNotIn((7, 3, 7), part.blocks)            # nor what is inside the wall
        self.assertTrue(set(part.blocks) <= set(full.blocks))
        gaps = near.gaps(full)
        self.assertEqual(gaps["north"], 0)
        self.assertGreater(gaps["south"], 90)
        self.assertGreater(self.s.gaps(full)["north"], 70)

    def test_what_holds_a_seen_block_comes_with_it(self):
        """A carpet hides the floor it lies on: without that floor the game drops the carpet."""
        full = Build("house")
        full.blocks.update(self.house.blocks)
        full.fill(2, -2, 10, 9, -1, 14, "stone")
        full.fill(2, 0, 10, 9, 0, 14, "red_carpet")
        near = shoot(folder=self.dir.name, names=("front",), sizes=dict(TRUE))
        near.solve(keep=True)
        bare, part = near.only_seen(full, held=False), near.only_seen(full)
        self.assertIn((6, 0, 12), part.blocks)
        self.assertNotIn((6, -1, 12), bare.blocks)
        self.assertIn((6, -1, 12), part.blocks)
        self.assertNotIn((6, -2, 12), part.blocks)           # nobody sees it, nothing needs it
        self.assertFalse([t for t in physics.troubles(part) if t.kind == "would_drop"])

    def test_what_hides_the_house_hides_it(self):
        s = shoot(folder=self.dir.name, names=("front",), sizes=dict(TRUE))
        s.solve(keep=True)
        s.photos["front"].hide = [[(0, 0), (1, 0), (1, 1), (0, 1)]]
        self.assertEqual(s.seen(self.house), {})

    def test_the_comparison_finds_a_window_that_is_missing(self):
        b = Build("wrong")
        b.blocks.update(self.house.blocks)
        b.fill(3, 2, 8, 4, 3, 8, "stone_bricks")
        r = self.s.compare(b, self.out("compare.png"))
        self.assertTrue(os.path.isfile(self.out("compare.png")))
        self.assertTrue(any("south" in n and "(3, 2, 8)" in n for n in r["notes"]), r["notes"])
        good = self.s.compare(self.house, self.out("compare2.png"))
        self.assertGreater(good["score"], r["score"])
        self.assertEqual(good["notes"], [])

    def test_the_comparison_says_where_the_build_is_too_big(self):
        b = Build("tall")
        b.blocks.update(self.house.blocks)
        b.fill(0, 11, 0, 14, 14, 8, "dark_oak_planks")
        notes = self.s.compare(b)["notes"]
        self.assertTrue(any("sky" in n for n in notes), notes)

    def test_ruler_and_overlay(self):
        for path in (photos.ruler(self.out("front.png"), self.out("ruler.png")), photos.ruler(self.out("front.png"), self.out("zoom.png"), box=(0.2, 0.2, 0.5, 0.6)),
                     self.s.check("front", self.out("check.png"))):
            with open(path, "rb") as f:
                w, h, _ = read_png(f.read())
            self.assertGreaterEqual(w, 600)

    def test_light_of_the_photo_is_taken_out(self):
        """An orange evening: the white gable is still white."""
        with open(self.out("side.png"), "rb") as f:
            w, h, px = read_png(f.read())
        px = bytearray(px)
        for i in range(0, len(px), 4):
            px[i + 2] = int(px[i + 2] * 0.6)
            px[i + 1] = int(px[i + 1] * 0.85)
        write_png(self.out("evening.png"), w, h, px)
        s = shoot(folder=self.dir.name, names=("side",), sizes=dict(TRUE))
        s.photos["side"].path = self.out("evening.png")
        s.solve(keep=True)
        spot = s.photos["side"].camera.see((15, 7.5, 4.5))
        self.assertNotIn("white", " ".join(photos.match(s.colour("side", spot), n=3)))
        with self.assertRaises(ValueError) as e:           # the dark roof is not white
            s.white("side", s.photos["side"].camera.see((13.5, 9, 7)))
        self.assertIn("dark", str(e.exception))
        s.white("side", spot)
        self.assertIn("white", " ".join(photos.match(s.colour("side", spot), n=3)))


if __name__ == "__main__":
    unittest.main()
