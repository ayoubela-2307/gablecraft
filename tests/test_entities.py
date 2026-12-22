"""Block entities: shulker boxes, banners, heads, pots... The game has no block model for them."""
import json
import os
import tempfile
import unittest

import _paths  # noqa: F401
from mcbuild import Build
from mcbuild.render.models import model_for
from mcbuild.render.png import read_png, write_png
from mcbuild.render.quads import quads_for
from mcbuild.render.raster import render
from mcbuild.render.textures import TextureChain

SHEETS = {"shulker/shulker": (64, 64), "shulker/shulker_red": (64, 64), "banner/banner_base": (64, 64), "banner/base": (64, 64),
          "skeleton/skeleton": (64, 32), "skeleton/wither_skeleton": (64, 32), "zombie/zombie": (64, 64), "creeper/creeper": (64, 32),
          "piglin/piglin": (64, 64), "player/wide/steve": (64, 64), "enderdragon/dragon": (256, 256),
          "decorated_pot/decorated_pot_base": (32, 32), "decorated_pot/decorated_pot_side": (16, 16), "conduit/base": (32, 16),
          "copper_golem/copper_golem": (64, 64), "copper_golem/copper_golem_oxidized": (64, 64), "bell/bell_body": (32, 32),
          "enchantment/enchanting_table_book": (64, 32), "end_portal/end_portal": (256, 256)}
OLDER = {"bed/red": (64, 64), "signs/oak": (64, 32), "signs/hanging/oak": (64, 32)}
DRAWN = {}
FACES = ("up", "down", "north", "south", "east", "west")
OUT = {"up": (0, 1, 0), "down": (0, -1, 0), "north": (0, 0, -1), "south": (0, 0, 1), "east": (1, 0, 0), "west": (-1, 0, 0)}


def pack(folder, sheets=SHEETS, times=1, files=None):
    """A made-up pack: the colour of every texel is its place, (x, y)."""
    base = os.path.join(folder, "assets", "minecraft")
    for name, (w, h) in sheets.items():
        path = os.path.join(base, "textures", "entity", *name.split("/")) + ".png"
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if (w, h, times) not in DRAWN:
            write_png(path, w * times, h * times,
                      b"".join(bytes((x, y, 77, 255)) * times for y in range(h) for _ in range(times) for x in range(w)))
            with open(path, "rb") as f:
                DRAWN[w, h, times] = f.read()
        with open(path, "wb") as f:
            f.write(DRAWN[w, h, times])
    for name, data in (files or {}).items():
        path = os.path.join(base, *name.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)
    return folder


class Kept:
    """The textures of a pack, once its folder is gone."""
    def __init__(self, source, sheets):
        self.files = {"entity/" + name: source.read("entity/" + name) for name in sheets}

    def read(self, name):
        return self.files.get(name)

    def read_file(self, path):
        return None


def cross(a, b):
    return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def corners(quad):
    return [[c * 16 for c in quad["pos"][i:i + 3]] for i in range(0, 12, 3)]


def seen(chain, state, side, *point):
    """The texel (x, y) a player sees at this point (in sixteenths) when looking at that side of the block."""
    look, best, found = OUT[side], None, None
    for q in quads_for("minecraft:" + state, chain)["quads"]:
        p = corners(q)
        a, b = [p[1][i] - p[0][i] for i in range(3)], [p[3][i] - p[0][i] for i in range(3)]
        n = cross(b, a)                              # corners run clockwise: this points outwards
        if dot(n, look) <= 1e-6:
            continue
        t = dot([p[0][i] - point[i] for i in range(3)], n) / dot(look, n)
        hit = [point[i] + t * look[i] - p[0][i] for i in range(3)]
        nn = dot(n, n)
        s, r = dot(cross(b, hit), n) / nn, dot(cross(hit, a), n) / nn
        if not (0 <= s < 1 and 0 <= r < 1) or best is not None and t <= best:
            continue
        uv = q["uv"]
        u, v = (uv[i] + s * (uv[2 + i] - uv[i]) + r * (uv[6 + i] - uv[i]) for i in (0, 1))
        tex = chain.get(q["tex"])
        best, found = t, tuple(tex.sample(u, v)[:2]) if tex else q["tex"]
    return found


def size(chain, state):
    points = [p for q in quads_for("minecraft:" + state, chain)["quads"] for p in corners(q)]
    return [(round(min(p[i] for p in points), 1), round(max(p[i] for p in points), 1)) for i in range(3)]


class Game(unittest.TestCase):
    sheets = SHEETS
    made = {}

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        if tuple(cls.sheets) not in cls.made:        # the same textures for all the classes
            cls.made[tuple(cls.sheets)] = TextureChain(pack(cls.tmp.name, cls.sheets))
            cls.made[tuple(cls.sheets)].sources[0] = Kept(cls.made[tuple(cls.sheets)].sources[0], cls.sheets)
        cls.chain = cls.made[tuple(cls.sheets)]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def at(self, state, side, *point):
        return seen(self.chain, state, side, *point)

    def size(self, state):
        return size(self.chain, state)


class Shulkers(Game):
    def test_standing(self):
        for name in ("shulker_box", "red_shulker_box"):
            self.assertEqual(self.size(name + "[facing=up]"), [(0, 16)] * 3)
            self.assertEqual(self.at(name + "[facing=up]", "south", .5, 15.5, 8), (16, 16))     # the lid, over...
            self.assertEqual(self.at(name + "[facing=up]", "south", 15.5, .5, 8), (31, 51))     # ...the base
            self.assertEqual(self.at(name + "[facing=up]", "up", .5, 8, .5), (16, 0))
            self.assertEqual(self.at(name + "[facing=up]", "up", 15.5, 8, 15.5), (31, 15))

    def test_on_its_side(self):
        self.assertEqual(self.at("shulker_box[facing=north]", "north", 15.5, 15.5, 8), (16, 0))
        for side, point in (("north", (8, 8, 8)), ("south", (8, 8, 8)), ("east", (8, 8, 8)), ("west", (8, 8, 8)), ("down", (8, 8, 8))):
            u, v = self.at(f"shulker_box[facing={side}]", side, *point)
            self.assertTrue(16 <= u < 32 and v < 16, side)                    # its top
            back = {"north": "south", "south": "north", "east": "west", "west": "east", "down": "up"}[side]
            u, v = self.at(f"shulker_box[facing={side}]", back, *point)
            self.assertTrue(32 <= u < 48 and 28 <= v < 44, side)              # its bottom

    def test_it_hides_what_it_touches(self):
        for facing in FACES:
            self.assertEqual(quads_for(f"minecraft:red_shulker_box[facing={facing}]", self.chain)["solid"], 63)

    def test_a_hole_in_the_lid_shows_the_base(self):
        with tempfile.TemporaryDirectory() as tmp:
            pack(tmp)
            path = os.path.join(tmp, "assets", "minecraft", "textures", "entity", "shulker", "shulker.png")
            with open(path, "rb") as f:
                w, h, px = read_png(f.read())
            for x in range(64):
                px[(27 * w + x) * 4 + 3] = 0                                  # the last row of the lid's sides
            write_png(path, w, h, px)
            chain = TextureChain(tmp)
            self.assertEqual(seen(chain, "shulker_box[facing=up]", "south", .5, 4.5, 8), (16, 47))
            self.assertEqual(seen(chain, "shulker_box[facing=up]", "south", .5, 5.5, 8), (16, 26))


class Heads(Game):
    def test_on_the_ground(self):
        for name in ("skeleton_skull", "wither_skeleton_skull", "creeper_head"):
            self.assertEqual(self.size(name + "[rotation=0]"), [(4, 12), (0, 8), (4, 12)], name)
            for turn, side, point in ((0, "north", (11.5, 7.5, 8)), (4, "east", (8, 7.5, 11.5)),
                                      (8, "south", (4.5, 7.5, 8)), (12, "west", (8, 7.5, 4.5))):
                self.assertEqual(self.at(f"{name}[rotation={turn}]", side, *point), (8, 8), (name, side))

    def test_turned_by_less_than_a_quarter(self):
        self.assertAlmostEqual(self.size("creeper_head[rotation=2]")[0][1], 8 + 4 * 2 ** .5, 1)

    def test_on_a_wall(self):
        for name in ("skeleton_wall_skull", "zombie_wall_head", "player_wall_head"):
            low = [v[0] for v in self.size(name + "[facing=south]")]
            self.assertAlmostEqual(low[1], 4, delta=.3)
            self.assertAlmostEqual(low[2], 0, delta=.3)
            u, v = self.at(name + "[facing=south]", "south", 4.6, 11.4, 8)
            self.assertIn((u % 32, v), ((8, 8),), name)                       # the face, or the hat over it
            self.assertEqual(self.at(name + "[facing=east]", "east", 8, 8.5, 8)[1], 11, name)

    def test_a_player_has_a_hat(self):
        self.assertEqual(self.size("player_head[rotation=0]")[1], (-.2, 8.2))
        self.assertEqual(self.at("player_head[rotation=0]", "north", 8.1, 4.1, 8), (43, 11))

    def test_piglin_and_dragon(self):
        self.assertEqual(self.at("piglin_head[rotation=0]", "north", 8.5, 3.5, 8), (33, 2))     # the snout
        wide = self.size("piglin_head[rotation=0]")[0]
        self.assertTrue(wide[0] < 3 and wide[1] > 13, "ears")
        box = self.size("dragon_head[rotation=0]")
        self.assertLess(box[2][0], -9)                                        # its muzzle, over the next block
        u, v = self.at("dragon_head[rotation=0]", "up", 8.1, 8, 8.1)
        self.assertTrue(128 <= u < 144 and 30 <= v < 46)


class Banners(Game):
    def test_standing(self):
        box = self.size("red_banner[rotation=0]")
        self.assertAlmostEqual(box[1][1], 44 * 2 / 3, delta=.1)               # nearly two blocks high
        self.assertEqual(self.at("red_banner[rotation=0]", "south", 1.7, 29, 8), (1, 1))
        self.assertEqual(self.at("red_banner[rotation=8]", "north", 14.3, 29, 8), (1, 1))
        self.assertEqual(self.at("red_banner[rotation=0]", "south", 14.3, 3, 8), (20, 40))
        self.assertEqual(self.at("red_banner[rotation=0]", "north", 8.5, 1, 8)[0], 50)          # the pole behind

    def test_on_a_wall(self):
        for facing, axis, low in (("south", 2, True), ("north", 2, False), ("east", 0, True), ("west", 0, False)):
            box = self.size(f"red_wall_banner[facing={facing}]")
            self.assertLess(box[1][0], -12, facing)                           # it hangs over the block below
            self.assertLessEqual(box[1][1], 16)
            self.assertTrue(box[axis][1] < 5 if low else box[axis][0] > 11, facing)
            self.assertGreaterEqual(box[axis][0], -.1)
            self.assertLessEqual(box[axis][1], 16.1)
        self.assertEqual(self.at("red_wall_banner[facing=south]", "south", 1.7, 13.4, 8), (1, 1))

    def test_colours(self):
        def tint(state):
            return {tuple(q["tint"]) for q in quads_for("minecraft:" + state, self.chain)["quads"]}
        self.assertEqual(tint("red_banner[rotation=3]"), {(255, 255, 255), (176, 46, 38)})
        self.assertEqual(tint("light_blue_wall_banner[facing=north]"), {(255, 255, 255), (58, 179, 218)})

    def test_a_picture_shows_all_of_it(self):
        b = Build("flag")
        b.set(0, 0, 0, "stone")
        b.set(0, 1, 0, "red_banner[rotation=0]")
        path = os.path.join(self.tmp.name, "flag.png")
        render(b, path, view="south", scale=16, chain=self.chain)
        with open(path, "rb") as f:
            self.assertGreaterEqual(read_png(f.read())[1], 45)


class Others(Game):
    def test_pot(self):
        self.assertEqual(self.size("decorated_pot[facing=north]"), [(1, 15), (0, 19.9), (1, 15)])
        for side, point in (("north", (14.5, 15.5, 8)), ("south", (1.5, 15.5, 8)), ("east", (8, 15.5, 14.5)), ("west", (8, 15.5, 1.5))):
            self.assertEqual(self.at("decorated_pot[facing=north]", side, *point), (1, 0), side)
        u, v = self.at("decorated_pot[facing=north]", "up", 1.5, 8, 1.5)
        self.assertTrue(14 <= u < 28 and 13 <= v < 27)

    def test_conduit(self):
        self.assertEqual(self.size("conduit"), [(5, 11)] * 3)

    def test_golem_statue(self):
        for pose in ("standing", "sitting", "running", "star"):
            box = self.size(f"copper_golem_statue[copper_golem_pose={pose},facing=north]")
            self.assertAlmostEqual(box[1][0], 0, delta=.6, msg=pose)
            self.assertTrue(16 < box[1][1] <= 24.1, (pose, box))
        for facing, point in (("north", (8.5, 13.5, 8)), ("south", (7.5, 13.5, 8)), ("east", (8, 13.5, 8.5)), ("west", (8, 13.5, 7.5))):
            for name in ("copper_golem_statue", "waxed_oxidized_copper_golem_statue"):
                u, v = self.at(f"{name}[copper_golem_pose=standing,facing={facing}]", facing, *point)
                self.assertTrue(10 <= u < 18 and 10 <= v < 15 or u >= 56 and v < 5, (name, facing, u, v))    # face or nose

    def test_end(self):
        self.assertEqual({q["face"] for q in quads_for("minecraft:end_portal", self.chain)["quads"]}, {0, 1})
        self.assertEqual(self.size("end_portal")[1], (6, 12))
        self.assertEqual(self.size("end_gateway"), [(0, 16)] * 3)
        dark = self.chain.get(quads_for("minecraft:end_portal", self.chain)["quads"][0]["tex"])
        self.assertLessEqual(dark.size, 64)

    def test_every_face_looks_outwards(self):
        # the page does not draw the back of a face
        states = ["shulker_box[facing=%s]" % f for f in FACES] + ["red_banner[rotation=5]", "red_wall_banner[facing=west]"]
        states += [f"{k}[rotation={r}]" for k in ("player_head", "piglin_head", "dragon_head") for r in (0, 3, 9)]
        states += ["decorated_pot[facing=east]", "conduit", "copper_golem_statue[copper_golem_pose=star,facing=east]", "end_portal"]
        for state in states:
            for q in quads_for("minecraft:" + state, self.chain)["quads"]:
                p = corners(q)
                a, b = [p[1][i] - p[0][i] for i in range(3)], [p[3][i] - p[0][i] for i in range(3)]
                self.assertGreater(dot(cross(b, a), OUT[FACES[q["face"]]]), 0, state)

    def test_any_resolution(self):
        with tempfile.TemporaryDirectory() as tmp:
            chain = TextureChain(pack(tmp, {k: v for k, v in SHEETS.items() if "dragon" not in k and "portal" not in k}, times=2))
            for state, side, point, texel in (("shulker_box[facing=up]", "south", (15.5, .5, 8), (31, 51)),
                                              ("creeper_head[rotation=0]", "north", (11.5, 7.5, 8), (8, 8)),
                                              ("red_banner[rotation=0]", "south", (14.3, 3, 8), (20, 40))):
                self.assertEqual(seen(chain, state, side, *point), texel, state)

    def test_names_of_older_versions(self):
        old = {"banner_base": (64, 64), "banner/base": (64, 64), "enchanting_table_book": (64, 32), "end_portal": (256, 256),
               "steve": (64, 64), "copper_golem/oxidized_copper_golem": (64, 64)}
        with tempfile.TemporaryDirectory() as tmp:
            chain = TextureChain(pack(tmp, old))
            for state, tall in (("red_banner[rotation=0]", 20), ("player_head[rotation=0]", 8), ("oxidized_copper_golem_statue", 20)):
                self.assertGreater(size(chain, state)[1][1], tall, state)


class Extras(Game):
    """Blocks with a model in the game, that lacks the part which moves."""
    cube = {"elements": [{"from": [0, 0, 0], "to": [16, 1, 16], "faces": {"up": {"texture": "#all"}}}], "textures": {"all": "block/stone"}}

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        files = {"models/block/plate.json": cls.cube}
        for name in ("bell", "enchanting_table", "lectern"):
            files[f"blockstates/{name}.json"] = {"variants": {"": {"model": "block/plate"}}}
        files["blockstates/heavy_core.json"] = {"variants": {"": {"model": "block/heavy_core"}}}
        files["models/block/heavy_core.json"] = {"textures": {"all": "block/stone"}, "elements": [
            {"from": [4, 0, 4], "to": [12, 8, 12], "faces": {"up": {"texture": "all"}}}]}
        cls.chain = TextureChain(pack(cls.tmp.name, files=files))

    def test_bell(self):
        for where in ("floor", "ceiling", "single_wall", "double_wall"):
            state = f"bell[attachment={where},facing=north]"
            self.assertEqual(self.size(state)[1], (1, 13), where)
            self.assertEqual(self.at(state, "south", 8.5, 9.5, 8)[1], 9, where)

    def test_book(self):
        self.assertGreater(self.size("enchanting_table")[1][1], 13)
        self.assertGreater(self.size("lectern[facing=north,has_book=true]")[1][1], 14)
        self.assertEqual(self.size("lectern[facing=north,has_book=false]")[1], (1, 1))
        self.assertEqual(self.size("lectern[facing=north]")[1], (1, 1))

    def test_the_open_book_leans_to_the_reader(self):
        # the front of a lectern is its low side
        for facing, axis, sign in (("north", 2, -1), ("south", 2, 1), ("east", 0, 1), ("west", 0, -1)):
            pages = [corners(q) for q in quads_for(f"minecraft:lectern[facing={facing},has_book=true]", self.chain)["quads"][1:]]
            points = [p for c in pages for p in c]
            low, high = min(points, key=lambda p: p[1]), max(points, key=lambda p: p[1])
            self.assertGreater((low[axis] - high[axis]) * sign, 3, facing)

    def test_heavy_core(self):
        # its model names the texture without the usual #
        self.assertEqual(self.size("heavy_core"), [(4, 12), (8, 8), (4, 12)])


class OlderGames(Game):
    """Until 26.1 beds and signs were drawn apart too."""
    sheets = OLDER

    def test_bed(self):
        for facing in ("north", "south", "east", "west"):
            for part in ("head", "foot"):
                self.assertEqual(self.size(f"red_bed[facing={facing},part={part}]"), [(0, 16), (0, 9), (0, 16)], (facing, part))
        # the pillow is at the far end of the head, the blanket on the foot
        self.assertEqual(self.at("red_bed[facing=north,part=head]", "up", .5, 5, .5), (6, 6))
        self.assertEqual(self.at("red_bed[facing=north,part=foot]", "up", .5, 5, .5), (6, 28))
        self.assertEqual(self.at("red_bed[facing=east,part=head]", "up", 15.5, 5, .5), (6, 6))

    def test_signs(self):
        self.assertEqual(self.at("oak_sign[rotation=0]", "south", .2, 17, 8), (2, 2))
        self.assertAlmostEqual(self.size("oak_sign[rotation=0]")[1][1], 8 + 28 / 3, 1)
        self.assertEqual(self.at("oak_sign[rotation=8]", "north", 15.8, 17, 8), (2, 2))
        box = self.size("oak_wall_sign[facing=south]")
        self.assertTrue(0 <= box[2][0] < box[2][1] < 2, box)
        self.assertEqual(self.at("oak_wall_sign[facing=south]", "south", .2, 12, 8), (2, 2))

    def test_hanging_signs(self):
        for state in ("oak_wall_hanging_sign[facing=south]", "oak_hanging_sign[attached=false,rotation=0]", "oak_hanging_sign[attached=true,rotation=0]"):
            self.assertEqual(self.size(state)[1], (0, 16), state)
            self.assertEqual(self.at(state, "south", 1.5, 9.5, 8), (2, 14), state)


class PlainPack(unittest.TestCase):
    """The free pack has none of these textures: plain shapes, but never a cube."""
    chain = TextureChain("bundled")

    def test_shapes(self):
        for state, top in (("bell[attachment=floor,facing=north]", 16), ("enchanting_table", 13), ("conduit", 11), ("end_portal", 12),
                           ("red_banner[rotation=0]", 16), ("player_head[rotation=0]", 8), ("copper_golem_statue", 14)):
            boxes = model_for("minecraft:" + state, self.chain)
            self.assertTrue(boxes, state)
            self.assertLessEqual(max(b.to[1] for b in boxes), top, state)
            self.assertNotEqual([(b.frm, b.to) for b in boxes], [((0, 0, 0), (16, 16, 16))], state)

    def test_heavy_core(self):
        # top, bottom and sides are three quarters of one texture
        boxes = {next(iter(b.faces)): b for b in model_for("minecraft:heavy_core", self.chain)}
        self.assertEqual({f: b.geo[3] for f, b in boxes.items() if f != "east"}, {
            "up": (0, 0, 8, 8), "down": (8, 0, 16, 8), "north": (0, 8, 8, 16), "south": (0, 8, 8, 16), "west": (0, 8, 8, 16)})
        self.assertEqual({b.faces[f] for f, b in boxes.items()}, {"block/heavy_core"})

    def test_a_bell_hangs_in_its_frame(self):
        for where, facing, count in (("floor", "north", 5), ("ceiling", "north", 3), ("single_wall", "east", 3), ("double_wall", "east", 3)):
            boxes = model_for(f"minecraft:bell[attachment={where},facing={facing}]", self.chain)
            self.assertEqual(len(boxes), count, where)

    def test_blocks_that_are_not_there(self):
        self.assertEqual(model_for("minecraft:moving_piston", self.chain), [])
        water, bubbles = (model_for("minecraft:" + n, self.chain) for n in ("water", "bubble_column"))
        self.assertEqual((bubbles[0].faces, bubbles[0].tint), (water[0].faces, water[0].tint))


if __name__ == "__main__":
    unittest.main()
