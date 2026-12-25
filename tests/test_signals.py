"""Circuits that sound or flash: lines that carry far enough, a noise machine, an alarm, lights that never stop."""
import unittest

import _paths  # noqa: F401
from mcbuild import Build, connect, machines, signals
from mcbuild.physics import name
from redstone_model import Model

GOING = ("east", "south", "west", "north")


def ground(r=27, depth=6):
    """A floor at y=0; the rest of the ground is laid only where a circuit goes, see near()."""
    b = Build("s")
    b.fill(-r, 0, -r, r, 0, r, "stone")
    b.fill(-14, -depth, -14, 14, -1, 14, "stone")
    return b


def near(b, c):
    """The circuit and what touches it, for the model."""
    around = {(x + i, y + j, z + k) for x, y, z in c.cells for i in (-1, 0, 1) for j in (-2, -1, 0, 1) for k in (-1, 0, 1)}
    return Model({p: b.get(*p) for p in around if p in b.blocks})


def lever(b, x, y, z, on=False):
    """A lever on a plain block: the dust beside that block gets its power."""
    b.set(x, y, z, "red_concrete")
    b.set(x, y + 1, z, f"lever[face=floor,facing=north,powered={'true' if on else 'false'}]")
    return {(x, y, z), (x, y + 1, z)}


class Lines(unittest.TestCase):
    def test_a_long_line_gets_its_repeaters(self):
        b = ground()
        c = signals.Circuit(b)
        c.add(lever(b, -26, 1, 0))
        cells = c.line((-25, 1, 0), (10, 1, 0), (10, 1, 25), (-20, 1, 25))
        c.done()
        self.assertEqual(signals.starved(b, c.cells), [])
        reps = [p for p in cells if name(b.get(*p)) == "repeater"]
        self.assertGreaterEqual(len(reps), 6)
        self.assertNotIn((10, 1, 0), reps, "a repeater cannot turn a corner")
        self.assertNotIn((10, 1, 25), reps)

    def test_a_line_that_climbs_and_one_that_starts_from_another(self):
        b = ground()
        b.fill(0, 1, -1, 12, 8, 30, "air")
        c = signals.Circuit(b)
        c.add(lever(b, -21, 1, 0))
        c.line((-20, 1, 0), (20, 1, 0))
        c.line((3, 1, 1), (3, 1, 4), (3, 6, 9), (3, 6, 28))       # starts beside the first one, in the middle of it
        c.done()
        self.assertEqual(signals.starved(b, c.cells), [])
        self.assertEqual(name(b.get(3, 1, 0)), "redstone_wire", "no repeater where the other line begins")

    def test_a_line_arrives_with_power_to_spare(self):
        """What it feeds may begin with a few cells of dust of its own."""
        for n in (9, 12, 13, 14, 15, 20, 26):
            b = ground()
            c = signals.Circuit(b)
            c.add(lever(b, -11, 1, 0))
            c.line((-10, 1, 0), (-10 + n, 1, 0))
            c.line((-9 + n, 1, 0), (-9 + n, 1, 5))
            c.done()
            self.assertEqual(signals.starved(b, c.cells), [], n)

    def test_a_line_that_nothing_feeds_is_refused(self):
        b = ground()
        c = signals.Circuit(b)
        c.line((0, 1, 0), (9, 1, 0))
        with self.assertRaisesRegex(ValueError, "no power reaches"):
            c.done()

    def test_two_things_in_one_cell_are_refused(self):
        c = signals.Circuit(ground())
        c.line((0, 1, 0), (9, 1, 0))
        with self.assertRaisesRegex(ValueError, r"\(5, 1, 0\)"):
            c.line((5, 1, -5), (5, 1, 5))

    def test_a_crooked_line_is_refused(self):
        with self.assertRaisesRegex(ValueError, "corner"):
            signals.Circuit(ground()).line((0, 1, 0), (5, 1, 3))

    def test_the_circuit_is_remembered(self):
        b = ground()
        c = signals.Circuit(b)
        c.add(lever(b, 0, 1, 0))
        c.line((1, 1, 0), (9, 1, 0))
        c.done()
        self.assertEqual(machines.damaged(b), [])
        b.set(4, 1, 0, "lantern")
        self.assertEqual(machines.damaged(b), [[(4, 1, 0)]])


class Levers(unittest.TestCase):
    def test_a_lever_on_a_desk_sends_its_power_under_the_floor(self):
        for going in GOING:
            for on in (False, True):
                b = ground()
                b.set(4, 1, 4, "black_concrete")
                c = signals.Circuit(b)
                p = c.lever(4, 1, 4, going, "red_concrete")
                dx, dz = {"east": (1, 0), "west": (-1, 0), "south": (0, 1), "north": (0, -1)}[going]
                self.assertEqual(p, (4 + 2 * dx, -1, 4 + 2 * dz))
                c.line(p, (p[0] + 9 * dx, -1, p[2] + 9 * dz))
                c.done()
                self.assertTrue(connect.is_full(b.get(4 + dx, 0, 4 + dz)), "nothing shows in the floor")
                self.assertEqual(b.get(4, 1, 4), "minecraft:red_concrete")
                if on:
                    b.set(4, 2, 4, b.get(4, 2, 4).replace("powered=false", "powered=true"))
                m = near(b, c)
                self.assertEqual(m.dust[p] > 0, on, going)

    def test_it_needs_a_plain_block(self):
        with self.assertRaisesRegex(ValueError, "plain"):
            signals.Circuit(ground()).lever(0, 1, 0, "east", "glass")


class Noise(unittest.TestCase):
    def scene(self, going, on=False, **kw):
        b = ground()
        c = signals.Circuit(b)
        n = signals.noise(c, 0, 1, 0, going, **kw)
        x, y, z = n.start
        dx, dz = {"east": (-1, 0), "west": (1, 0), "south": (0, -1), "north": (0, 1)}[going]
        b.set(x, y - 1, z, "stone")
        c.line(n.start)
        c.add(lever(b, x + dx, y, z + dz, on))
        c.done()
        return b, c, n

    def test_every_note_can_be_heard_and_gets_its_beat(self):
        for going in GOING:
            b, c, n = self.scene(going)
            self.assertEqual(signals.starved(b, c.cells), [], going)
            self.assertGreaterEqual(len(n.voices), 28)
            for x, y, z in n.voices:
                above = b.get(x, y + 1, z)
                self.assertTrue(above == "minecraft:air" or above.split("[")[0].endswith(("_head", "_skull")), above)
                sides = [(x + a, y, z + k) for a, k in ((1, 0), (-1, 0), (0, 1), (0, -1))]
                self.assertTrue(any(connect.is_full(b.get(*p)) and name(b.get(p[0], y + 1, p[2])) == "redstone_wire" for p in sides), (x, y, z))

    def test_no_repeater_is_as_slow_as_the_beat(self):
        """A repeater of 4 ticks behind another one never goes out when the beat is 4 on, 4 off: seen in the real game,
        half of the machine stayed silent."""
        b, c, n = self.scene("east")
        for p in c.cells:
            if name(b.get(*p)) == "repeater":
                self.assertIn("delay=1", b.get(*p))

    def test_silent_with_the_lever_down_every_voice_struck_with_it_up(self):
        b, c, n = self.scene("south")
        self.assertEqual(near(b, c).wrong(), [])
        b, c, n = self.scene("south", on=True)                  # the model knows no time: it shows the beat at its highest
        m = near(b, c)
        self.assertEqual([p for p in n.voices if not m.power(p)], [])

    def test_its_size(self):
        b, c, n = self.scene("east", long=3)
        xs, ys, zs = zip(*(p for p in c.cells if p[0] >= 0))
        self.assertEqual((max(xs), min(ys), max(ys), min(zs), max(zs)), (9, 1, 3, -1, 10))
        with self.assertRaises(ValueError):
            self.scene("east", long=0)


class Crossed(unittest.TestCase):
    def test_a_line_that_plays_a_note_in_passing_is_refused(self):
        """In the game, a note beside the line of the lights kept on beating with the lever up."""
        b = ground()
        c = signals.Circuit(b)
        n = signals.noise(c, 0, -5, 0, "east")
        x, y, z = max(n.voices)                                 # the end of a row: past it, a line of something else
        c.add(lever(b, x + 1, y + 1, z - 4))
        c.line((x + 1, y + 1, z - 3), (x + 1, y + 1, z + 4))
        c.add([(n.start[0] - 1, n.start[1], n.start[2])])
        b.set(n.start[0] - 1, n.start[1], n.start[2], "redstone_block")
        c.line(n.start)
        with self.assertRaisesRegex(ValueError, "in passing"):
            c.done()

    def test_a_line_two_cells_away_is_accepted(self):
        b = ground()
        c = signals.Circuit(b)
        n = signals.noise(c, 0, -5, 0, "east")
        x, y, z = max(n.voices)
        c.add(lever(b, x + 2, y + 1, z - 4))
        c.line((x + 2, y + 1, z - 3), (x + 2, y + 1, z + 4))
        c.add([(n.start[0] - 1, n.start[1], n.start[2])])
        b.set(n.start[0] - 1, n.start[1], n.start[2], "redstone_block")
        c.line(n.start)
        c.done()


class Lights(unittest.TestCase):
    def test_an_alarm_turns_with_the_lever(self):
        for going in GOING:
            b = ground()
            c = signals.Circuit(b)
            a = signals.alarm(c, 0, 1, 0, going)
            dx, dz = {"east": (1, 0), "west": (-1, 0), "south": (0, 1), "north": (0, -1)}[going]
            c.add(lever(b, a.start[0] - dx, 1, a.start[2] - dz))
            c.line(a.start)
            x, y, z = a.end
            c.line(a.end, (x + 12 * dx, y, z + 12 * dz))
            c.done()
            self.assertEqual(signals.starved(b, c.cells), [], going)

    def test_the_lights_of_a_row_flash_without_any_lever(self):
        for going in GOING:
            b = ground()
            c = signals.Circuit(b)
            s = signals.busy(c, -6, -3, -6, going)
            row = signals.blinkers(c, *s.end, going, 24)
            c.done()
            self.assertEqual(signals.starved(b, c.cells), [], going)
            self.assertGreater(len(row.lamps), 30)
            for p in row.lamps:
                self.assertEqual(name(b.get(*p)), "redstone_lamp")
            eyes = [p for p in c.cells if name(b.get(*p)) == "daylight_detector"]
            self.assertEqual(len(eyes), 2)
            for x, y, z in eyes:                                # it wakes the clock up by going out, so it must be in the dark
                self.assertIn("power=15", b.get(x, y, z))
                self.assertTrue(connect.is_full(b.get(x, y + 1, z)))

    def test_a_line_that_ends_at_the_start_feeds_it(self):
        """The same rule for every part: .start is the last cell of the line, not a cell of the part."""
        for going, (dx, dz) in machines.SIDES.items():
            for make in (signals.noise, signals.alarm, lambda c, *at: signals.blinkers(c, *at, 12)):
                b = ground()
                c = signals.Circuit(b)
                part = make(c, 0, -3, 0, going)
                x, y, z = part.start
                self.assertNotIn(part.start, part.cells)
                c.add([(x - 3 * dx, y, z - 3 * dz)])
                b.set(x - 3 * dx, y, z - 3 * dz, "redstone_block")
                c.line((x - 2 * dx, y, z - 2 * dz), part.start)
                c.done()

    def test_a_row_too_short_is_refused(self):
        with self.assertRaises(ValueError):
            signals.blinkers(signals.Circuit(ground()), 0, 1, 0, "south", 6)


if __name__ == "__main__":
    unittest.main()
