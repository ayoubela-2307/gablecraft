"""Grey textures get the colour the game gives to that block, not the green of the grass."""
import unittest
from unittest import mock

import _paths  # noqa: F401
from mcbuild.render.models import GRASS_TINT, model_for
from mcbuild.render.quads import quads_for
from mcbuild.render.textures import Texture, TextureChain

WHITE = (255, 255, 255)
RED = "redstone_wire[east=side,north=none,power={},south=none,west=side]"


class Tints(unittest.TestCase):
    """A pack whose textures are all grey, as those the game colours are."""
    rgb = (150, 150, 150)

    def setUp(self):
        self.chain = mock.Mock(wraps=TextureChain())
        self.chain.get = lambda name: Texture(16, bytearray((*self.rgb, 255) * 256))
        self.chain.json = lambda path: None

    def editor(self, state, tinted=True):
        """The colours of a block in the 3D editor, drawn from the game's own model."""
        short = state.partition("[")[0]
        face = {"texture": "#t", **({"tintindex": 0} if tinted else {})}
        files = {f"blockstates/{short}.json": {"variants": {"": {"model": "block/m"}}},
                 "models/block/m.json": {"textures": {"t": "block/" + short}, "elements": [
                     {"from": [0, 0, 0], "to": [16, 1, 16], "faces": {"up": face}}]}}
        self.chain.json = files.get
        try:
            return {tuple(q["tint"]) for q in quads_for("minecraft:" + state, self.chain)["quads"]}
        finally:
            self.chain.json = lambda path: None

    def picture(self, state):
        return {(box.tint or {}).get(f) or WHITE for box in model_for("minecraft:" + state, self.chain) for f in box.faces}

    def test_redstone_is_red_and_brighter_with_power(self):
        off, on = (next(iter(self.editor(RED.format(p)))) for p in (0, 15))
        for colour in (off, on):
            self.assertGreater(colour[0], 60)
            self.assertLess(max(colour[1:]), 60)
        self.assertGreater(on[0], off[0] + 100)
        self.assertEqual(self.picture(RED.format(15)), {on})

    def test_stems_turn_from_green_to_yellow(self):
        for state, colour in (("melon_stem[age=0]", (0, 255, 0)), ("pumpkin_stem[age=7]", (224, 199, 28)),
                              ("attached_melon_stem[facing=north]", (224, 199, 28))):
            with self.subTest(state):
                self.assertEqual(self.editor(state), {colour})
                self.assertEqual(self.picture(state), {colour})

    def test_dead_leaves_are_brown_and_lily_pads_dark(self):
        for state, colour in (("leaf_litter[facing=north,segment_amount=4]", (163, 117, 70)), ("lily_pad", (32, 128, 48))):
            with self.subTest(state):
                self.assertEqual(self.editor(state), {colour})
                self.assertEqual(self.picture(state), {colour})

    def test_what_the_game_does_not_colour_stays_grey(self):
        for state in ("pale_oak_leaves", "stonecutter[facing=north]", "powder_snow_cauldron[level=3]"):
            with self.subTest(state):
                self.assertEqual(self.editor(state), {WHITE})

    def test_grass_stays_green(self):
        for state in ("grass_block[snowy=false]", "fern", "potted_fern", "bush", "pink_petals[facing=north,flower_amount=4]"):
            with self.subTest(state):
                self.assertEqual(self.editor(state), {GRASS_TINT})
        self.assertEqual(self.editor("pink_petals[facing=north,flower_amount=4]", tinted=False), {WHITE})


class Coloured(Tints):
    """A pack that brings its own colours: only redstone, whose light changes, is still coloured."""
    rgb = (150, 60, 20)
    test_stems_turn_from_green_to_yellow = test_grass_stays_green = None

    def test_dead_leaves_are_brown_and_lily_pads_dark(self):
        for state in ("leaf_litter[facing=north,segment_amount=4]", "lily_pad", "melon_stem[age=0]"):
            with self.subTest(state):
                self.assertEqual(self.editor(state), {WHITE})
                self.assertEqual(self.picture(state), {WHITE})


if __name__ == "__main__":
    unittest.main()
