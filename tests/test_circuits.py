"""Mechanisms of Circuit Lab in a build. The lab itself is replaced by a small stand-in: the real one starts Minecraft, see test_real_lab."""
import json
import os
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

import _paths  # noqa: F401
from mcbuild import Build, circuits, finish, machines
from mcbuild.blockstate import AIR, parse_state
from mcbuild.formats import load, save

STANDIN = {
    "__init__": "",
    "blocks": """
        def entity(state):
            return state.partition("[")[0] if "barrel" in state or "comparator" in state else None
    """,
    "nbt": """
        class Byte(int): pass
        class Int(int): pass
        def parse(text):
            return {"Items": [{"Slot": Byte(0), "count": Int(3), "id": "minecraft:stone"}]}
    """,
    "circuit": """
        from collections import namedtuple
        Block, Port = namedtuple("Block", "state nbt"), namedtuple("Port", "pos side", defaults=[None])
        def near(pos, side):
            return (pos[0], pos[1], pos[2] + {"north": -1, "south": 1}[side])
        class Circuit:
            def __init__(self):
                self.blocks, self.ports, self.credits = {}, {}, []
            def set(self, pos, state, items=None, nbt=None):
                if "unheard_of" in state:
                    raise ValueError(state)
                self.blocks[pos] = Block(state, nbt)
            def port(self, name, pos, side=None):
                if "." in name:
                    raise ValueError(name)
                self.ports[name] = Port(pos, side)
            def written(self):
                return self
            def to_json(self, unchecked=False):
                assert min(min(p) for p in self.blocks) >= 0
                return {"blocks": [{"pos": list(p), "state": b.state, "nbt": b.nbt} for p, b in self.blocks.items()],
                        "ports": {n: list(p.pos) for n, p in self.ports.items()}}
    """,
    "library": """
        from collections import namedtuple
        from .circuit import Circuit
        class LibraryError(Exception): pass
        Module, Source = namedtuple("Module", "name verdict scenario source circuit"), namedtuple("Source", "title")
        def _hatch():
            c = Circuit()
            c.size = (2, 1, 2)
            c.set((0, 0, 0), "minecraft:sticky_piston[extended=false,facing=east]")
            c.set((1, 0, 0), "minecraft:white_concrete")
            c.set((0, 0, 1), "minecraft:barrel[facing=up,open=false]", nbt="{Items:[...]}")
            c.port("leaf", (1, 0, 0)); c.port("in", (0, 0, 0), "north")
            c.credits = ["Hatch, by Someone"]
            return c
        STEPS = {"max_ticks": 20, "steps": [{"at": 1, "expect": "block", "port": "leaf", "is": "minecraft:white_concrete"}]}
        def modules():
            return [Module("hatch", "validated", STEPS, Source("Small hatch"), _hatch()), Module("wreck", "broken", None, Source("Wreck"), None)]
        def load(name):
            if name != "hatch":
                raise LibraryError("no module " + name)
            return _hatch()
    """,
    "trace": """
        import json
        def load(path):
            return [json.loads(line) for line in open(path).readlines()]
    """,
    "lab": """
        import json, os
        seen = []
        def run_cases(cases, folder, trace=False, **options):
            seen.append(cases)
            if trace:
                with open(os.path.join(folder, cases[0]["id"] + ".trace.jsonl"), "w") as f:
                    f.write(json.dumps({"type": "shape", "pos": [0, 0, 0]}) + "\\n")
                    f.write(json.dumps({"type": "block", "pos": [1, 0, 0], "new": "minecraft:air"}) + "\\n")
            return {"game_version": "9.9", "cases": [{"id": c["id"], "ok": True, "failure": None} for c in cases]}
        def settle_all(circuits, folder, **options):
            out = []
            for c in circuits:
                torn = any("redstone_torch" in b["state"] for b in c["blocks"])
                out.append({**c, "blocks": [{**b, "state": b["state"].replace("extended=false", "extended=true") if torn else b["state"]} for b in c["blocks"]]})
            return out
    """,
    "robust": """
        from collections import namedtuple
        Report = namedtuple("Report", "ok failures")
        def variants(case, spam=None):
            return [case]
        def report(case, spam, cycles, results):
            return Report(all(r["ok"] for r in results), {r["id"]: r["failure"] for r in results if not r["ok"]})
    """,
}


class WithLab(unittest.TestCase):
    """A stand-in for Circuit Lab in a temporary folder, and nothing left of it afterwards."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        kit = Path(self.tmp.name) / "lab" / "scripts" / "redkit"
        kit.mkdir(parents=True)
        for name, text in STANDIN.items():
            (kit / f"{name}.py").write_text(textwrap.dedent(text), encoding="utf-8")
        old, path = dict(os.environ), list(sys.path)
        self._forget()
        os.environ.update(CIRCUIT_LAB_DIR=str(kit.parents[1]), GABLECRAFT_DIR=self.tmp.name, GABLECRAFT_GAME="none")

        def back():
            os.environ.clear()
            os.environ.update(old)
            sys.path[:] = path
            self._forget()
        self.addCleanup(back)

    @staticmethod
    def _forget():
        for name in [n for n in sys.modules if n.partition(".")[0] == "redkit"]:
            del sys.modules[name]

    def lab(self):
        return sys.modules["redkit.lab"]


class PlaceTests(WithLab):
    def test_a_mechanism_comes_with_its_ports_its_author_and_its_trial(self):
        m = circuits.load("hatch")
        self.assertEqual(m.ports, {"leaf": (1, 0, 0), "in": (0, 0, 0), "front of in": (0, 0, -1)})
        self.assertEqual(m.credits, ["Hatch, by Someone"])
        self.assertTrue(m.scenario)
        self.assertIn("hatch", circuits.shelf("small"))
        self.assertNotIn("wreck", circuits.shelf())
        with self.assertRaisesRegex(ValueError, "hatch"):
            circuits.load("wreck")

    def test_dust_laid_without_its_joins_is_joined_as_the_game_does(self):
        circuits.where()
        circuits.load("hatch")
        c = sys.modules["redkit.circuit"].Circuit()                       # Circuit Lab leaves the joins to the game: a file must have them
        for i in range(3):
            c.set((i, 0, 0), "minecraft:stone")
        c.set((2, 1, 0), "minecraft:stone")
        c.set((0, 1, 0), "minecraft:redstone_wire")
        c.set((1, 1, 0), "minecraft:redstone_wire[east=none,north=none,power=0,south=none,west=none]")
        c.set((2, 2, 0), "minecraft:redstone_wire")
        c.set((9, 0, 0), "minecraft:stone")
        c.set((9, 1, 0), "minecraft:redstone_wire[east=none,north=side,power=0,south=side,west=none]")
        m = circuits.wrap(c)
        joins = {p: {k: v for k, v in parse_state(s)[1].items() if v in ("side", "up")} for p, s in m.blocks.items() if "wire" in s}
        self.assertEqual(joins, {(0, 1, 0): {"east": "side", "west": "side"}, (1, 1, 0): {"east": "up", "west": "side"},
                                 (2, 2, 0): {"east": "side", "west": "side"}, (9, 1, 0): {"north": "side", "south": "side"}})

    def test_set_by_a_port_on_the_four_sides(self):
        step = {"south": (1, 0), "west": (0, 1), "north": (-1, 0), "east": (0, -1)}      # where the piston looks: east when the front looks south
        for facing, (dx, dz) in step.items():
            b = Build("wall")
            b.fill(0, 0, 0, 20, 9, 20, "bricks")
            p = circuits.place(b, circuits.load("hatch"), 10, 4, 10, port="leaf", facing=facing, skin={"white_concrete": "bricks"})
            self.assertEqual(p.ports["leaf"], (10, 4, 10))
            self.assertEqual(b.get(10, 4, 10), "minecraft:bricks")
            self.assertEqual(p.ports["in"], (10 - dx, 4, 10 - dz))
            self.assertIn("sticky_piston", b.get(10 - dx, 4, 10 - dz))
            self.assertEqual(sum(s == AIR for s in p.cells.values()), 1)                 # its box is cleared, as it was tested
            b.set(10 - dx, 4, 10 - dz, "stone")
            self.assertEqual(machines.keep(b), 1)

    def test_what_cannot_be_placed_is_refused(self):
        m = circuits.load("hatch")
        for wrong in ({"port": "door"}, {"facing": "up"}, {"skin": {"white_concrete": "glass"}}):
            with self.assertRaises(ValueError):
                circuits.place(Build("b"), m, 0, 0, 0, **wrong)

    def test_the_contents_of_its_containers_are_saved(self):
        b = Build("b")
        p = circuits.place(b, circuits.load("hatch"), 0, 0, 0)
        c = Build("town")
        c.paste(b, 5, 1, 0)
        self.assertEqual(c.circuits[0].ports["leaf"], (6, 1, 0))
        path = os.path.join(self.tmp.name, "b.nbt")
        save(c, path)
        from mcbuild import nbt
        kept = [e["nbt"] for e in nbt.read_nbt(path)[1]["blocks"] if "nbt" in e]
        self.assertEqual(kept[0]["Items"][0]["id"], "minecraft:stone")
        self.assertEqual(load(path).get(0, 0, 1), p.mechanism.blocks[(0, 0, 1)])

    def test_after_an_action_and_only_once_in_the_game(self):
        m = circuits.load("hatch")
        pulled = m.after(("press", "in"))
        self.assertEqual(pulled.blocks[(1, 0, 0)], AIR)
        self.assertEqual(m.after(("press", "in")).blocks, pulled.blocks)
        self.assertEqual(len(self.lab().seen), 1)
        with self.assertRaisesRegex(ValueError, "leaf"):
            m.after(("press", "bell"))


class TrialTests(WithLab):
    def town(self):
        b = Build("town")
        b.fill(-4, -4, -4, 8, 6, 8, "stone")
        b.fill(-4, 1, -4, 8, 6, 8, AIR)
        b.set(1, 1, 1, "lantern")
        return b, circuits.place(b, circuits.load("hatch"), 0, 0, 0, facing="west", skin={"white_concrete": "stone"})

    def test_the_finished_build_is_tried_as_it_stands(self):
        b, p = self.town()
        x, y, z = p.ports["leaf"]
        b.set(x, y + 1, z, "red_carpet")
        b.set(x, y + 2, z, "unheard_of")                                                 # newer than the game of the lab
        self.assertTrue(any("not yet in this build" in n for n in circuits.notes(b)))
        p.mechanism.ports["part.leaf"] = p.mechanism.ports["leaf"]                       # as Circuit Lab names the ports of a part
        v = circuits.trial(b)
        self.assertTrue(v.ok, str(v))
        self.assertIn("9.9", str(v))
        case, = self.lab().seen[-1]
        self.assertEqual(case["scenario"]["steps"][0]["is"], "minecraft:stone")          # the leaf wears the wall
        sent = {tuple(q["pos"]): q["state"] for q in case["circuit"]["blocks"]}
        i, j, k = case["circuit"]["ports"]["leaf"]
        self.assertEqual(sent[(i, j, k)], "minecraft:stone")
        self.assertIn("facing=east", sent[(i - 1, j, k)])                                # turned back as it was drawn
        self.assertIn("red_carpet", sent[(i, j + 1, k)])
        self.assertFalse(any("not yet in this build" in n for n in circuits.notes(b)))
        b.set(x, y + 1, z, AIR)                                                          # changed since: it must be tried again
        self.assertTrue(any("not yet in this build" in n for n in circuits.notes(b)))

    def test_what_disturbs_it_is_said_with_its_place(self):
        b, p = self.town()
        x, y, z = p.ports["in"]
        b.set(x, y + 1, z, "redstone_torch")
        v = circuits.trial(b)
        self.assertFalse(v.ok)
        self.assertIn(str((x, y, z)), str(v))

    def test_without_a_trial_or_a_mechanism(self):
        with self.assertRaises(ValueError):
            circuits.trial(Build("empty"))
        b = Build("b")
        m = circuits.load("hatch")
        m.scenario = None
        circuits.place(b, m, 0, 0, 0)
        self.assertFalse(circuits.trial(b).ok)

    def test_finish_names_the_author(self):
        b, _ = self.town()
        r = finish(b, os.path.join(self.tmp.name, "town"), views=("sw",), scale=4, formats=("litematic",))
        self.assertTrue(any("Hatch, by Someone" in n for n in r["notes"]))


class AloneTests(unittest.TestCase):
    def test_without_circuit_lab_the_rest_works_and_the_error_says_what_to_do(self):
        old = os.environ.get("CIRCUIT_LAB_DIR")
        os.environ["CIRCUIT_LAB_DIR"] = os.path.join(tempfile.gettempdir(), "nothing-here")
        try:
            self.assertIsNone(circuits.where())
            with self.assertRaisesRegex(RuntimeError, "secret_door"):
                circuits.load("door-3x3")
        finally:
            os.environ.pop("CIRCUIT_LAB_DIR") if old is None else os.environ.update(CIRCUIT_LAB_DIR=old)
        self.assertEqual(circuits.notes(Build("b")), [])


class SecretTests(WithLab):
    """The machines of machines.py in the trial of the finished build, and what two new Claudes stumbled on."""

    def stairs(self):
        b = Build("cliff")
        b.fill(-4, -3, -4, 32, -1, 32, "stone_bricks")
        b.fill(0, 0, 0, 28, 7, 28, "andesite")
        return b, machines.hidden_stairs(b, 14, 0, 28, "south", "left", 6)

    def test_hidden_stairs_take_part_in_the_trial(self):
        b, s = self.stairs()
        with self.assertRaisesRegex(ValueError, "watch"):
            circuits.trial(b)
        before = dict(b.blocks)
        p = circuits.watch(s)
        self.assertEqual(b.blocks, before)                                 # looking at both states changes nothing
        self.assertEqual((p.ports["foot"], p.ports["top"]), (s.foot, s.top))
        steps = p.mechanism.scenario["steps"]
        self.assertEqual([e["port"] for e in steps if e.get("do") == "pull"], ["foot", "top", "top", "foot"])
        first = [e for e in steps if e.get("port") == "part-0"]
        self.assertEqual([e["is"].partition(":")[2] for e in first], ["air", "andesite", "air", "andesite", "air"])
        self.assertTrue(circuits.trial(b).ok)

    def test_both_secret_ways_too(self):
        b = Build("cliff")
        b.fill(-20, -14, -20, 40, 12, 28, "stone")
        door = machines.secret_door(b, 0, 0, 27, "south")
        door.close()
        self.assertEqual([e["is"] for e in circuits.watch(door).mechanism.scenario["steps"] if e.get("port") == "part-0"][:2], ["minecraft:stone", AIR])
        b.fill(-20, 13, -20, 40, 13, 28, "spruce_planks")
        stairs = machines.secret_stairs(b, 10, 13, 0, "east", depth=8)
        w = circuits.watch(stairs)
        self.assertEqual([e["port"] for e in w.mechanism.scenario["steps"] if e.get("do") == "pull"], ["top", "foot", "foot", "top"])
        self.assertEqual(len(b.circuits), 2)

    def test_a_build_tried_once_is_remembered(self):
        def make():
            b, s = self.stairs()
            circuits.watch(s)
            return b
        self.assertTrue(any("not yet" in n for n in circuits.notes(make())))
        circuits.trial(make())
        self.assertEqual(circuits.notes(make()), [])                       # the script runs again, without the trial
        b = make()
        b.set(*b.circuits[0].out(next(p for p, s in b.circuits[0].mechanism.blocks.items() if "bulb" in s)), "stone")
        self.assertTrue(any("not yet" in n for n in circuits.notes(b)))

    def test_what_was_left_out_of_the_trial_is_said(self):
        b, s = self.stairs()
        circuits.watch(s)
        circuits.where() and circuits.shelf()
        import redkit.robust as robust
        plain = robust.report
        robust.report = lambda *a: type("R", (), {"ok": True, "failures": {}, "untested": ["commands too fast: not tested"]})()
        self.addCleanup(setattr, robust, "report", plain)
        self.assertIn("commands too fast: not tested", str(circuits.trial(b)))

    def test_a_full_disk_says_so(self):
        class DiskFull(Exception):
            pass
        b, s = self.stairs()
        circuits.watch(s)
        circuits.shelf()
        import redkit.lab as lab

        def full(*a, **k):
            raise DiskFull("C: 0.6 GB free, at least 2 needed")
        plain = lab.settle_all, lab.run_cases
        lab.settle_all = lab.run_cases = full
        self.addCleanup(lambda: (setattr(lab, "settle_all", plain[0]), setattr(lab, "run_cases", plain[1])))
        with self.assertRaisesRegex(RuntimeError, "free some space"):
            circuits.trial(b)
        with self.assertRaisesRegex(RuntimeError, "free some space"):
            circuits.load("hatch").after(("press", "in"))

    def test_a_draft_of_the_big_door_needs_no_lab(self):
        os.environ["CIRCUIT_LAB_DIR"] = os.path.join(self.tmp.name, "nothing-here")
        b = Build("cellar")
        b.fill(-20, -6, -20, 20, 12, 1, "stone_bricks")
        d = circuits.hidden_door(b, 0, 0, 0, "south", draft=True)
        self.assertEqual({b.get(*p) for p in d.opening}, {"minecraft:stone_bricks"})
        self.assertEqual((d.outside, d.inside), ((6, 1, 2), (2, 1, -5)))
        d.open()
        self.assertEqual({b.get(*p) for p in d.opening}, {AIR})
        d.close()
        self.assertTrue(any("draft" in n for n in circuits.notes(b)))
        with self.assertRaisesRegex(ValueError, "draft"):
            circuits.trial(b)
        c = Build("town")
        c.paste(b, 50, 0, 0)
        self.assertTrue(any("draft" in n for n in circuits.notes(c)))


@unittest.skipUnless(os.environ.get("GABLECRAFT_LAB") and circuits.where(), "starts Minecraft: set GABLECRAFT_LAB=1, with Circuit Lab installed")
class RealLabTests(unittest.TestCase):
    def test_a_hidden_door_works_and_a_spoiled_one_is_found(self):
        town = Build("town")
        for dx, facing in ((0, "south"), (60, "east")):
            b = Build("cliff")
            b.fill(-22, -6, -22, 22, 12, 22, "stone")
            door = circuits.hidden_door(b, 0, 0, 0, facing)
            if dx:
                b.set(*door.out((7, 5, -6)), "redstone_block")
                b.set(*door.out((7, 5, -5)), "redstone_wire")
            town.paste(b, dx, 0, 0)
        ways = Build("cliff")
        ways.fill(-22, -6, -22, 22, 12, 27, "stone")
        way = machines.secret_door(ways, 0, 0, 26, "south")
        way.close()
        circuits.watch(way)
        town.paste(ways, 120, 0, 0)
        good, small, bad = sorted(circuits.trial(town).lines, key=lambda t: ("works in this build" not in t, t))
        self.assertIn("works in this build", good)
        self.assertNotIn("not tested", good)
        self.assertIn("secret-door: works in this build", small)
        self.assertNotIn("works in this build", bad)


if __name__ == "__main__":
    unittest.main()
