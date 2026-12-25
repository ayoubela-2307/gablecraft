"""Cities in giant trees: walks high up that one can really follow, and never fall from."""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))

from mcbuild import Build, grove, nature, physics  # noqa: E402

AIR = "minecraft:air"


def tops(b):
    """Every place where one can stand: (x, z) -> heights of the feet, slabs included."""
    out = {}
    for (x, y, z), s in b.blocks.items():
        n = physics.name(s)
        if physics.passable(s) or "fence" in n or "lantern" in n or "chain" in n:
            continue
        h = y + (.5 if "slab" in n and "type=bottom" in s else 1)
        if all(physics.passable(b.get(x, y + k, z)) for k in (1, 2)):
            out.setdefault((x, z), []).append(h)
    return out


def reach(b, start):
    """All that is reached on foot from there, without a single jump, and the places where one could fall."""
    at, seen, todo, falls = tops(b), {start}, [start], set()
    for x, z, h in todo:
        for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            c = (x + i, z + j)
            near = [k for k in at.get(c, ()) if abs(k - h) <= .5]
            for k in near:
                if (*c, k) not in seen:
                    seen.add((*c, k))
                    todo.append((*c, k))
            y = math.ceil(h)
            if not near and all(physics.passable(b.get(c[0], y + k, c[1])) for k in (-1, 0, 1)) and not any(k >= h - 1 for k in at.get(c, ()) if k <= h):
                falls.add((x, z, h))
    return seen, falls


class Walks(unittest.TestCase):
    def test_a_ramp_climbs_round_a_trunk_to_a_deck(self):
        b = Build("t")
        b.fill(-16, 0, -16, 16, 0, 16, "grass_block")
        grove.trunk(b, 0, 1, 0, 34, 4, seed=2)
        w = grove.Walks()
        foot = w.ramp(0, 0, 6, 1, 21, end=90)
        w.deck(0, 0, 11, 21)
        w.build(b)
        at = tops(b)
        self.assertIn(1, at[foot])
        seen, falls = reach(b, (*foot, 1))
        self.assertTrue([p for p in seen if p[2] == 21 and math.hypot(p[0], p[1]) > 9], "the deck is reached without a jump")
        self.assertEqual({f for f in falls if f[2] > 1}, set(), "a railing wherever one could fall")

    def test_a_bridge_hangs_between_two_decks(self):
        for angle in (0, 20, 45, 70, 90, 200):
            a = math.radians(angle)
            q = (round(40 * math.cos(a)), round(40 * math.sin(a)))
            b, w = Build("t"), grove.Walks()
            w.deck(0, 0, 6, 20)
            w.deck(*q, 6, 24)
            w.bridge((0, 0, 20), (*q, 24), sag=2)
            w.build(b)
            seen, falls = reach(b, (0, 0, 20))
            self.assertIn((*q, 24), seen, angle)
            self.assertEqual(falls, set(), angle)

    def test_a_trunk_goes_through_its_decks_in_one_piece(self):
        b = Build("t")
        t = grove.trunk(b, 0, 1, 0, 50, 4, seed=2)
        before = {p for p, s in b.blocks.items() if s != AIR}
        w = grove.Walks([t])
        w.deck(0, 0, 11, 21)
        w.ramp(0, 0, 6.5, 1, 21, end=90)
        w.build(b)
        cut = {p for p in before if b.get(*p) == AIR and math.hypot(p[0], p[2]) < 4}
        self.assertEqual(cut, set())
        self.assertFalse(w.clear() & {p for p in before if p[1] in (21, 22) and math.hypot(p[0], p[2]) < 2})

    def test_a_ramp_over_a_deck_has_a_railing(self):
        b = Build("t")
        t = grove.trunk(b, 0, 1, 0, 60, 4, seed=2)
        w = grove.Walks([t])
        w.deck(0, 0, 13, 10)
        w.ramp(0, 0, 6, 10, 26, end=90)
        w.deck(0, 0, 9, 26)
        w.build(b)
        top = [p for p in reach(b, (11, 0, 10))[0] if p[2] == 26]
        self.assertTrue(top, "the ramp starts on the deck")
        c, at = w.cells(), tops(b)
        bad = [(x, z, h) for (x, z), hs in c.items() for h in hs if h > 26 and h % 2 == 0 and h < 52 for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1))
               if (x, z) in at and h / 2 in at[(x, z)] and all(physics.passable(b.get(x + i, h // 2 + k, z + j)) for k in (0, 1, -1, -2))]
        self.assertEqual(bad, [])

    def test_a_bridge_too_steep_is_refused(self):
        w = grove.Walks()
        with self.assertRaises(ValueError):
            w.bridge((0, 0, 20), (20, 0, 34), sag=2)

    def test_the_way_stays_open_through_wood(self):
        b, w = Build("t"), grove.Walks()
        b.fill(8, 10, -4, 12, 40, 4, "oak_log")
        w.deck(0, 0, 5, 20)
        w.deck(24, 0, 5, 20)
        w.bridge((0, 0, 20), (24, 0, 20), sag=1)
        w.build(b)
        self.assertIn((24, 0, 20), reach(b, (0, 0, 20))[0])

    def test_clear_tells_leaves_where_not_to_grow(self):
        b, w = Build("t"), grove.Walks()
        w.deck(0, 0, 5, 20)
        self.assertTrue({(0, y, 0) for y in (20, 21, 22)} <= w.clear())
        self.assertNotIn((0, 30, 0), w.clear())


class Giants(unittest.TestCase):
    def test_a_giant_keeps_clear_of_what_is_built_in_it(self):
        b = Build("t")
        keep = {(x, y, z) for x in range(6, 16) for y in range(20, 27) for z in range(-5, 6)}
        t = grove.giant(b, 0, 1, 0, 50, 4, seed=3, keep=keep)
        self.assertFalse(keep & set(b.blocks))
        self.assertGreater(b.bounds()[1][1], 45)
        self.assertGreater(sum("leaves" in s for s in b.blocks.values()), 1500)
        self.assertLess(math.hypot(*t.centre(25)), 3)
        self.assertEqual([p for p in physics.troubles(b)], [])

    def test_seeds_make_different_trees(self):
        a, c = Build("a"), Build("c")
        grove.giant(a, 0, 1, 0, 45, 4, seed=1)
        grove.giant(c, 0, 1, 0, 45, 4, seed=2)
        self.assertNotEqual(set(a.blocks), set(c.blocks))


class Bowers(unittest.TestCase):
    def test_a_house_on_a_deck_is_entered_on_foot(self):
        b, w = Build("t"), grove.Walks()
        w.deck(0, 0, 11, 20)
        w.build(b)
        grove.bower(b, 0, 20, 0, 6, doors=(90,))
        seen, _ = reach(b, (0, 9, 20))
        self.assertIn((0, 0, 20), seen)
        self.assertTrue(any("glass" in s for s in b.blocks.values()))

    def test_its_floor_leaves_the_steps_of_a_ramp_alone(self):
        b = Build("t")
        t = grove.trunk(b, 0, 1, 0, 60, 4, seed=2)
        w = grove.Walks([t])
        w.deck(0, 0, 15, 10)
        w.ramp(0, 0, 6, 10, 26, end=90)
        w.deck(0, 0, 14, 26)
        w.build(b)
        grove.bower(b, 0, 26, 0, 11, doors=(0, 180), trunk=t, floor="stripped_spruce_wood")
        seen, _ = reach(b, (13, 0, 10))
        self.assertIn((13, 0, 26), seen)

    def test_a_house_round_a_trunk_closes_on_it(self):
        b = Build("t")
        t = grove.trunk(b, 0, 1, 0, 60, 5, seed=2)
        grove.bower(b, 0, 21, 0, 10, doors=(0, 180), trunk=t)
        cx, cz = t.centre(24)
        for a in range(0, 360, 15):                       # look straight up from inside: the roof is above everywhere
            x, z = round(cx + 7.5 * math.cos(math.radians(a))), round(cz + 7.5 * math.sin(math.radians(a)))
            self.assertTrue(any((x, y, z) in b.blocks and b.get(x, y, z) != AIR for y in range(24, 45)), a)


if __name__ == "__main__":
    unittest.main()
