"""Pistons, observers, repeaters and the like are drawn as they are in the game, turned the way they face."""
import unittest

import _paths  # noqa: F401
from mcbuild.render.models import model_for
from mcbuild.render.textures import TextureChain

CHAIN = TextureChain()
WAYS = {"up": (0, 1, 0), "down": (0, -1, 0), "north": (0, 0, -1), "south": (0, 0, 1), "west": (-1, 0, 0), "east": (1, 0, 0)}
BACK = {"up": "down", "down": "up", "north": "south", "south": "north", "west": "east", "east": "west"}


def model(state):
    return model_for("minecraft:" + state, CHAIN)


def look(state):
    """{side of the block: the textures one sees from there}, for the faces that lie on that side."""
    out = {}
    for box in model(state):
        for face, tex in box.faces.items():
            out.setdefault(face, set()).add(tex.replace("block/", ""))
    return out


def reach(state):
    boxes = model(state)
    return tuple(min(b.frm[i] for b in boxes) for i in range(3)), tuple(max(b.to[i] for b in boxes) for i in range(3))


class Cubes(unittest.TestCase):
    def test_a_piston_shows_its_plate_where_it_faces(self):
        for way in WAYS:
            for kind, plate in (("piston", "piston_top"), ("sticky_piston", "piston_top_sticky")):
                with self.subTest(way=way, kind=kind):
                    seen = look(f"{kind}[extended=false,facing={way}]")
                    self.assertEqual(seen[way], {plate})
                    self.assertEqual(seen[BACK[way]], {"piston_bottom"})
                    self.assertTrue(all(seen[s] == {"piston_side"} for s in WAYS if s not in (way, BACK[way])))

    def test_the_wood_of_a_piston_is_at_its_front(self):
        """The top row of the texture of the side lies along the plate."""
        for way, (dx, dy, dz) in WAYS.items():
            with self.subTest(way=way):
                sides = [b for b in model(f"piston[extended=false,facing={way}]") if "block/piston_side" in b.faces.values()]
                self.assertEqual(len(sides), 4)
                for box in sides:
                    down = box.geo[2]                    # the edge along which the texture goes down
                    self.assertLess(down[0] * dx + down[1] * dy + down[2] * dz, 0)

    def test_an_extended_piston_leaves_room_for_its_head(self):
        self.assertEqual(reach("sticky_piston[extended=true,facing=east]"), ((0, 0, 0), (12, 16, 16)))
        self.assertEqual(look("sticky_piston[extended=true,facing=east]")["east"], {"piston_inner"})
        head = look("piston_head[facing=east,short=false,type=sticky]")
        self.assertIn("piston_top_sticky", head["east"])
        self.assertEqual(reach("piston_head[facing=east,short=false,type=normal]"), ((-4, 0, 0), (16, 16, 16)))

    def test_an_observer_looks_one_way_and_answers_the_other(self):
        for way in WAYS:
            with self.subTest(way=way):
                seen = look(f"observer[facing={way},powered=false]")
                self.assertEqual((seen[way], seen[BACK[way]]), ({"observer_front"}, {"observer_back"}))
        self.assertEqual(look("observer[facing=up,powered=true]")["down"], {"observer_back_on"})

    def test_a_dropper_shows_its_mouth(self):
        self.assertEqual(look("dropper[facing=west,triggered=false]")["west"], {"dropper_front"})
        self.assertEqual(look("dispenser[facing=up,triggered=false]")["up"], {"dispenser_front_vertical"})

    def test_a_copper_bulb_shines(self):
        self.assertEqual(look("waxed_copper_bulb[lit=true,powered=false]")["up"], {"copper_bulb_lit"})
        self.assertEqual(look("copper_bulb[lit=false,powered=false]")["up"], {"copper_bulb"})
        self.assertEqual(look("oxidized_copper_bulb[lit=true,powered=true]")["up"], {"oxidized_copper_bulb_lit_powered"})
        self.assertEqual(look("redstone_lamp[lit=true]")["up"], {"redstone_lamp_on"})


class Flat(unittest.TestCase):
    def test_repeaters_and_comparators_are_thin(self):
        for kind in ("repeater[delay=1,facing=north,locked=false,powered=false]", "comparator[facing=north,mode=compare,powered=false]"):
            boxes = model(kind)
            with self.subTest(kind=kind):
                self.assertEqual(boxes[0].to[1], 2)
                self.assertLess(reach(kind)[1][1], 9)

    def test_the_torch_of_a_repeater_moves_with_the_delay(self):
        """facing is the side of the input: the fixed torch stands at the other end."""
        far = [[b.frm[2] for b in model(f"repeater[delay={d},facing=south,locked=false,powered=true]") if b.frm[1] == 2] for d in (1, 4)]
        self.assertEqual((min(far[0]), min(far[1])), (2, 2))
        self.assertEqual(max(far[1]) - max(far[0]), 6)
        self.assertIn("repeater_on", look("repeater[delay=1,facing=south,locked=false,powered=true]")["up"])

    def test_dust_follows_its_connections_and_reddens(self):
        line = model("redstone_wire[east=side,north=none,power=15,south=none,west=side]")
        xs = [b.frm[0] for b in line] + [b.to[0] for b in line]
        self.assertEqual((min(xs), max(xs)), (0, 16))
        off = model("redstone_wire[east=side,north=none,power=0,south=none,west=side]")
        self.assertGreater(line[0].tint["up"][0], off[0].tint["up"][0] + 100)
        climb = model("redstone_wire[east=up,north=none,power=9,south=none,west=side]")
        self.assertEqual(max(b.to[1] for b in climb), 16)

    def test_nothing_is_missing(self):
        """No block of a circuit falls back on a texture that does not exist."""
        for state in ("piston[extended=true,facing=up]", "piston_head[facing=down,short=false,type=sticky]", "observer[facing=north,powered=true]",
                      "repeater[delay=2,facing=east,locked=false,powered=true]", "comparator[facing=west,mode=subtract,powered=true]",
                      "redstone_wire[east=up,north=side,power=3,south=none,west=none]", "dispenser[facing=down,triggered=false]"):
            for box in model(state):
                for tex in box.faces.values():
                    with self.subTest(state=state):
                        self.assertIsNotNone(CHAIN.get(tex), tex)


if __name__ == "__main__":
    unittest.main()
