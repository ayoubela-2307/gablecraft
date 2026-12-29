"""Mechanisms of Circuit Lab, the redstone skill that tries every circuit in the real game, set in a beautiful build.

Circuit Lab is another skill, beside this one, and nothing here needs it before you call it: `where()` says whether it is on this
computer. `load("door-3x3")` takes a mechanism it has tested, with its inputs, its author and its trial; `place()` sets it in the
build by one of its ports; `hidden_door()` is a door three wide and three high ready to use; and `trial(b)` plays the same trial again,
in the real game, on the finished build: walls painted, lamps hung, furniture in.
"""
import hashlib
import importlib
import json
import os
import sys
import tempfile
from collections import Counter
from pathlib import Path
from typing import Dict, List, NamedTuple, Optional, Tuple

from .blockstate import AIR, block_id, normalize, parse_state
from . import nbt as tags
from .build import Build
from .connect import finalize, is_full
from .env import home
from .machines import SIDES, _TURNS, _join, _joins, _both, _remember, dust, movable
from .transform import rotate_state

Pos = Tuple[int, int, int]
REPO = "https://github.com/ayoubela-2307/circuit-lab"
DYES = ("white", "orange", "magenta", "light_blue", "yellow", "lime", "pink", "gray", "cyan", "purple", "blue", "brown", "green", "red", "black")


def where() -> Optional[Path]:
    """The folder of Circuit Lab, or None: the CIRCUIT_LAB_DIR variable, else the skill `redstone` or `circuit-lab` in ~/.claude/skills or beside this one."""
    given = os.environ.get("CIRCUIT_LAB_DIR")
    beside = Path(__file__).resolve().parents[3]
    for folder in [Path(given)] if given else [d / n for d in (Path.home() / ".claude" / "skills", beside) for n in ("redstone", "circuit-lab")]:
        if (folder / "scripts" / "redkit" / "circuit.py").is_file():
            return folder
    return None


def _lab(*names):
    """The modules of Circuit Lab, or an error that says what to do."""
    folder = where()
    if folder is None:
        raise RuntimeError(f"Circuit Lab is not on this computer. It is a free skill for Claude Code on Windows: {REPO} . Without it, use "
                           "machines.secret_door, secret_stairs, hidden_stairs, or machines.fit with a file the user gives")
    if str(folder / "scripts") not in sys.path:
        sys.path.insert(0, str(folder / "scripts"))
    try:
        found = [importlib.import_module(f"redkit.{n}") for n in names]
    except (ImportError, SyntaxError) as e:
        raise RuntimeError(f"Circuit Lab is in {folder} but does not start here: {e}. It needs Windows and Python 3.11 or later") from None
    return found if len(found) > 1 else found[0]


def _play(what, *args, **options):
    """Ask the lab something; a full disk is said in words that help."""
    try:
        return what(*args, **options)
    except Exception as e:
        if type(e).__name__ != "DiskFull":
            raise
        raise RuntimeError(f"Circuit Lab does not start Minecraft on a disk that is nearly full: {e}. Tell the user, who can free some space; delete nothing of theirs") from e


class Mechanism:
    """A circuit with what one needs to use it. blocks: {(x, y, z): state}, air included where it must stay empty; ports: named cells;
    data: contents of its containers, {(x, y, z): (id, text, tags)}; credits: the authors to name; scenario: the trial it passed, in the words of Circuit Lab."""

    def __init__(self, name: str, blocks: Dict[Pos, str], ports: Dict[str, Pos], scenario: Optional[dict] = None, credits=(), data=None, spam=None):
        self.name, self.blocks, self.ports = name, {p: normalize(s) for p, s in blocks.items()}, dict(ports)
        self.scenario, self.credits, self.data, self.spam = scenario, list(credits), dict(data or {}), spam

    def __str__(self) -> str:
        (lo, hi) = self.box()
        return "\n".join([f"{self.name}: {' x '.join(str(b - a + 1) for a, b in zip(lo, hi))} (x, y, z)", "  ports: " + ", ".join(f"{n} {p}" for n, p in self.ports.items()),
                          "  " + ("has its trial" if self.scenario else "no trial: give a scenario before circuits.trial")] + [f"  credit: {c}" for c in self.credits])

    def box(self) -> Tuple[Pos, Pos]:
        """Its lowest and its highest corner."""
        return tuple(tuple(f(axis) for axis in zip(*self.blocks)) for f in (min, max))

    def after(self, *steps, wait: int = 100) -> "Mechanism":
        """The same mechanism once somebody has acted on it, as the real game leaves it: `door.after(("press", "outside"))` is the door shut.
        Takes some minutes the first time (Circuit Lab starts Minecraft, without a window), then the answer is kept in circuits/ of the shared folder."""
        steps = [(s, p) for s, p in steps]
        for _, port in steps:
            if port not in self.ports:
                raise ValueError(f"{self.name} has no port {port!r}: it has {', '.join(self.ports)}")
        key = hashlib.sha256(json.dumps([sorted((list(p), s) for p, s in self.blocks.items()), sorted((n, list(p)) for n, p in self.ports.items()),
                                         sorted((list(p), d[1]) for p, d in self.data.items()), steps, wait]).encode()).hexdigest()[:16]
        kept = Path(home()) / "circuits" / f"{self.name}-{key}.json"
        if kept.is_file():
            blocks = {tuple(p): s for p, s in json.loads(kept.read_text(encoding="utf-8"))["blocks"]}
        else:
            lab, trace = _lab("lab", "trace")
            low = self.box()[0]
            here = lambda p: tuple(a - b for a, b in zip(p, low))
            moves = [{"at": 5 + i * wait, "do": s, "port": p} for i, (s, p) in enumerate(steps)]
            end = 5 + len(steps) * wait
            case = {"id": "after", "circuit": self._json(self.blocks, low), "scenario": {"max_ticks": end + 30, "rest": False, "steps": moves + [{"at": end, "until": end + 20, "expect": "calm"}]}}
            with tempfile.TemporaryDirectory(prefix="gablecraft-") as out:
                got = _play(lab.run_cases, [case], Path(out), trace=True)["cases"][0]
                if not got["ok"]:
                    raise RuntimeError(f"{self.name} does not come to rest after {steps}: {_said(got['failure'], low)}")
                now = {here(p): s for p, s in self.blocks.items()}
                for e in trace.load(Path(out) / "after.trace.jsonl"):
                    if e["type"] == "block":
                        now[tuple(e["pos"])] = e["new"]
            blocks = {tuple(a + b for a, b in zip(p, low)): normalize(s) for p, s in now.items()}
            kept.parent.mkdir(parents=True, exist_ok=True)
            kept.write_text(json.dumps({"mechanism": self.name, "after": steps, "blocks": sorted((list(p), s) for p, s in blocks.items())}), encoding="utf-8")
        return Mechanism(self.name, blocks, self.ports, None, self.credits, self.data)

    def _json(self, blocks: Dict[Pos, str], low: Pos, more=(), data=None) -> dict:
        """The circuit as the lab reads it, its lowest corner at 0."""
        circuit = _lab("circuit").Circuit()
        from .formats._common import block_data
        b = Build("circuit")
        b.blocks = dict(blocks)
        least = b.bounds()[0]
        lit = {tuple(a + c for a, c in zip(p, least)): f"{{OutputSignal:{int(d['OutputSignal'])}}}" for p, (_, d) in block_data(b).items() if "OutputSignal" in d}
        for p, s in blocks.items():
            if s != AIR:
                known = (self.data if data is None else data).get(p)
                circuit.set(tuple(a - c for a, c in zip(p, low)), s, nbt=known[1] if known else lit.get(p))
        for n, p in self.ports.items():
            circuit.ports[n] = _lab("circuit").Port(tuple(a - c for a, c in zip(p, low)))        # port() refuses the names of the parts, "stairs.step-1"
        return circuit.to_json(unchecked=True)


def _said(failure: dict, low: Pos) -> str:
    at = tuple(a + b for a, b in zip(failure["pos"], low)) if failure.get("pos") else "?"
    return f"{failure['kind']} at tick {failure['tick']}, at {at}: expected {failure['expected']}, got {failure['actual']}"


def wrap(circuit, scenario: Optional[dict] = None, name: str = "circuit", spam: Optional[dict] = None) -> Mechanism:
    """A Mechanism from a `Circuit` just made with Circuit Lab, in the same script: `circuits.wrap(circuit, scenario, "tavern-door")`."""
    nbt, blocks = _lab("nbt", "blocks")
    data = {p: (blocks.entity(b.state), b.nbt, _tags(nbt.parse(b.nbt))) for p, b in circuit.written().blocks.items() if b.nbt and "OutputSignal" not in b.nbt}
    drawn = Build(name)
    drawn.blocks = {p: normalize(b.state) for p, b in circuit.blocks.items()}
    for p, s in list(drawn.blocks.items()):              # dust set without its joins: the lab leaves them to the game, a file must have them
        kind, props = parse_state(s)
        if kind == "minecraft:redstone_wire" and all(props.get(side, "none") == "none" for side in SIDES) and any(_joins(drawn, *p, side) != "none" for side in SIDES):
            _join(drawn, *p, power=props.get("power", 0))
    return Mechanism(name, drawn.blocks, {n: tuple(p.pos) for n, p in circuit.ports.items()}, scenario, circuit.credits, data, spam)


def _tags(value):
    """What Circuit Lab read, in the types that our files are written with: they have the same names."""
    if isinstance(value, dict):
        return {k: _tags(v) for k, v in value.items()}
    if type(value) is list:
        items = [_tags(v) for v in value]
        return tags.List(tags._tag_id(items[0]) if items else tags.TAG_END, items)
    return value if isinstance(value, str) else getattr(tags, type(value).__name__)(value)


def load(name: str) -> Mechanism:
    """A mechanism of the library of Circuit Lab, tested in the version of the game it has now, with its trial. `shelf()` lists them."""
    library = _lab("library")
    try:
        circuit = library.load(name)
    except library.LibraryError as e:
        raise ValueError(f"{e}. In the library: {', '.join(m.name for m in library.modules() if m.verdict == 'validated') or 'nothing yet'}") from None
    found = wrap(circuit, next(m.scenario for m in library.modules() if m.name == name), name)
    near = _lab("circuit").near
    for n, port in list(circuit.ports.items()):      # the lab names so the cell where a trial puts a source or a chest
        if port.side:
            found.ports[f"front of {n}"] = tuple(near(port.pos, port.side))
    return found


def shelf(*words: str) -> str:
    """What Circuit Lab has tested on this computer, one line each, with the ports; `words` keeps those that have them all."""
    lines = []
    for m in _lab("library").modules():
        if m.verdict == "validated":
            text = f"{m.name}: {m.source.title or m.name}; {' x '.join(map(str, m.circuit.size))}; ports {', '.join(m.circuit.ports)}"
            if all(w.lower() in text.lower() for w in words):
                lines.append(text)
    return "\n".join(lines) or "nothing tested yet for these words: ask Circuit Lab (the skill `redstone`) for the mechanism, then circuits.wrap"


class Placed:
    """What place() returns. ports: where each port is in the build; cells: the whole mechanism, remembered for machines.keep()."""

    def __init__(self, mechanism: Mechanism, at: Pos, origin: Pos, turns: int, skin: Dict[str, str]):
        self.mechanism, self.at, self.origin, self.turns, self.skin = mechanism, tuple(at), tuple(origin), turns, skin
        self.cells: Dict[Pos, str] = {}
        self.tried = None
        self.draft = False

    def out(self, p: Pos) -> Pos:
        """From a cell of the mechanism to the build."""
        i, j, k = (a - b for a, b in zip(p, self.origin))
        for _ in range(self.turns):
            i, k = -k, i
        return self.at[0] + i, self.at[1] + j, self.at[2] + k

    @property
    def ports(self) -> Dict[str, Pos]:
        return {n: self.out(p) for n, p in self.mechanism.ports.items()}

    def moved(self, dx: int, dy: int, dz: int) -> "Placed":
        new = Placed(self.mechanism, (self.at[0] + dx, self.at[1] + dy, self.at[2] + dz), self.origin, self.turns, self.skin)
        new.cells = {(x + dx, y + dy, z + dz): s for (x, y, z), s in self.cells.items()}
        new.draft = self.draft
        return new


def _lay(b: Build, placed: Placed, blocks: Dict[Pos, str]) -> Dict[Pos, str]:
    done = {placed.out(p): rotate_state(placed.skin.get(s, s), placed.turns) for p, s in blocks.items()}
    b.blocks.update(done)
    return done


def place(b: Build, mechanism: Mechanism, x: int, y: int, z: int, port: Optional[str] = None, facing: str = "south", front: str = "south",
          skin: Optional[dict] = None, hollow: bool = True) -> Placed:
    """Set a mechanism in the build, its `port` (or its lowest corner) at (x, y, z). front: the side of the mechanism that people look at,
    as it was drawn; facing: where that side looks in the build. skin: other blocks for those that show, a plain full block for a plain full block.
    hollow: clear its whole box, as it was tested; False keeps the rock between its parts, then trial() must say whether it still works."""
    for side in (facing, front):
        if side not in _TURNS:
            raise ValueError(f"facing and front must be one of {', '.join(_TURNS)}, not {side!r}")
    if port is not None and port not in mechanism.ports:
        raise ValueError(f"{mechanism.name} has no port {port!r}: it has {', '.join(mechanism.ports)}")
    skin = {normalize(k): normalize(v) for k, v in (skin or {}).items()}
    for old, new in skin.items():
        if not movable(new):
            raise ValueError(f"{new} cannot stand for {old}: a piston does not move it, or it is not a full block")
    lo, hi = mechanism.box()
    placed = Placed(mechanism, (x, y, z), mechanism.ports[port] if port else lo, (_TURNS[facing] - _TURNS[front]) % 4, skin)
    blocks = {(i, j, k): AIR for i in range(lo[0], hi[0] + 1) for j in range(lo[1], hi[1] + 1) for k in range(lo[2], hi[2] + 1)} if hollow else {}
    placed.cells = _remember(b, _lay(b, placed, {**blocks, **mechanism.blocks}))
    b.data.update({placed.out(p): d for p, d in mechanism.data.items()})
    b.circuits.append(placed)
    return placed


def watch(machine) -> Placed:
    """Let trial() play a secret_door, secret_stairs or hidden_stairs of machines.py too, in the finished build: each lever or button is used from both
    states. Call it once the walls are painted, with the machine shut as it is delivered."""
    shut, opened = _both(machine)
    if any(machine.b.get(*p) != shut[p] and not (movable(machine.b.get(*p)) and movable(shut[p])) for p in shut if shut[p] != opened[p]):
        raise ValueError("deliver it shut: call close() or back() before circuits.watch")
    door = hasattr(machine, "outside")
    seen = [p for p in [*getattr(machine, "opening", ()), *getattr(machine, "steps", ())] if shut[p] != opened[p]]
    first, second = ("outside", "inside") if door else ("foot", "top") if hasattr(machine, "sill") else ("top", "foot")
    ports = {**{f"part-{n}": p for n, p in enumerate(seen)}, first: getattr(machine, first), second: getattr(machine, second)}
    do, steps, at = "press" if door else "pull", [], 0
    look = lambda state, at, until: [{"at": at, "until": until, "expect": "block", "port": f"part-{n}", "is": block_id(state[p])} for n, p in enumerate(seen)]
    steps += look(shut, 0, 4)
    for n, port in enumerate((first, second, second, first)):
        at = 5 + 120 * n
        steps += [{"at": at, "do": do, "port": port}, *look(shut if n % 2 else opened, at + _FAR, at + 115)]
    scenario = {"max_ticks": at + 300, "steps": [*steps, {"at": at + 116, "by": at + 290, "expect": "rest"}]}
    name = "secret-door" if door else "hidden-stairs" if hasattr(machine, "sill") else "secret-stairs"
    placed = Placed(Mechanism(name, shut, ports, scenario, spam={"port": first, "do": do, "wait": 100}), (0, 0, 0), (0, 0, 0), 0, {})
    placed.cells = machine.cells
    machine.b.circuits.append(placed)
    return placed


# --- a door three wide and three high -------------------------------------------------------------------------------------------------

_OPENING = [(i, j) for j in (0, 1, 2) for i in (0, 1, 2)]
_FAR = 60                                            # ticks one door takes to shut or to open, buttons included


def _big_door() -> Tuple[Mechanism, List[Pos]]:
    """The 3x3 door of the library, open, in stone, with its own command: a button outside, a button inside, a copper bulb that remembers, and
    a line of repeaters that makes it deaf while it moves (two presses too close would jam it). The opening is at 0..2, 0..2, 0; outside is south."""
    try:
        found = load("door-3x3")
    except ValueError as e:
        raise ValueError(f"{e}. Ask Circuit Lab to rebuild the 3x3 piston door of 56 cells by SacredRedstone, from the Minecraft Wiki, and to keep it in its library as door-3x3") from None
    part = Build("door")
    part.fill(-3, -3, -7, 11, 7, 1, "stone")
    for (x, y, z), s in found.blocks.items():
        if z == 0:
            part.set(x - 2, y - 2, 0, s)
    leaves = [p for p, s in part.blocks.items() if s == "minecraft:light_gray_concrete"]
    part.fill(0, 0, -7, 2, 2, 1, AIR)
    repeater = lambda x, y, z, to, delay: part.set(x, y, z, f"repeater[facing={to},delay={delay}]")
    part.set(2, 5, -1, "comparator[facing=north]")
    part.set(2, 5, -2, "waxed_copper_bulb")
    repeater(3, 5, -2, "east", 1)
    wires = [(x, 5, -2) for x in range(4, 11)]
    for x in (4, 7, 10):
        repeater(x, 5, -3, "north", 1)
        wires.append((x, 5, -4))
    for x in (5, 6, 8, 9):
        repeater(x, 5, -4, "east", 4)
    wires += [(6, 1, z) for z in range(-5, 1)] + [(4, 1, -5), (5, 1, -5), (7, 1, -5), (8, 2, -5), (9, 3, -5), (10, 4, -5)]
    dust(part, wires)
    part.set(6, 1, 2, "stone_button[face=wall,facing=south]")
    part.set(2, 1, -5, "stone_button[face=wall,facing=west]")
    ports = {"outside": (6, 1, 2), "inside": (2, 1, -5), **{f"passage-{i}-{j}": (i, j, 0) for i, j in _OPENING}}
    credits = [f"{c}, with another command" for c in found.credits]
    return Mechanism("hidden-door-3x3", part.blocks, ports, None, credits), leaves


def _draft_door() -> Tuple[Mechanism, List[Pos]]:
    """The same door without its machine: to draw the place where it goes."""
    part = Build("door")
    part.fill(-3, -3, -7, 11, 7, 1, "stone")
    part.fill(0, 0, -7, 2, 2, 1, AIR)
    part.set(6, 1, 2, "stone_button[face=wall,facing=south]")
    part.set(2, 1, -5, "stone_button[face=wall,facing=west]")
    ports = {"outside": (6, 1, 2), "inside": (2, 1, -5), **{f"passage-{i}-{j}": (i, j, 0) for i, j in _OPENING}}
    return Mechanism("hidden-door-3x3", part.blocks, ports), [(8, j, -3 - i) for i, j in _OPENING]


class HiddenDoor(Placed):
    """What hidden_door() returns. opening: its nine cells; outside, inside: the buttons."""

    def close(self):
        """Shut, as the real game leaves it after a press: deliver it so."""
        self._put(self.shut)

    def open(self):
        self._put(self.wide)

    def _put(self, blocks):
        self.cells.update(_lay(self.b, self, blocks))
        full = blocks is self.shut
        look = lambda full, at, until: [{"at": at, "until": until, "expect": "block", "port": f"passage-{i}-{j}", "is": block_id(self.shut[(i, j, 0)]) if full else AIR}
                                        for i, j in _OPENING]
        self.mechanism.scenario = {"max_ticks": 320, "steps": [*look(full, 0, 4), {"at": 5, "do": "press", "port": "outside"}, *look(not full, 5 + _FAR, 104),
                                                               {"at": 105, "do": "press", "port": "inside"}, *look(full, 105 + _FAR, 210), {"at": 210, "by": 310, "expect": "rest"}]}
        self.mechanism.spam = {"port": "outside", "do": "press", "wait": 100, "rest": False,                 # it ignores what comes too fast: twenty presses leave it on the other side
                               "then": [{"at": 5, "do": "press", "port": "outside"}, *look(full, 5 + _FAR, 104)]}


def hidden_door(b: Build, x: int, y: int, z: int, facing: str = "south", rock=None, lamp="ochre_froglight", draft: bool = False) -> HiddenDoor:
    """A door three wide and three high that looks like the wall around it, with a button outside and one inside. Needs Circuit Lab, with
    `door-3x3` in its library; Minecraft 1.21 or later. It is set shut; `door.open()` shows it open.

    (x, y, z): the opening's lowest cell on the left of who looks at it from outside, one block behind the face of the wall, as in
    machines.secret_door; y is the first layer of air. It needs a wall or a hill 15 wide (3 on the left of the opening, 9 on the right), 11 high
    from three below the floor, 8 thick behind its face. Holes there are filled with `rock` (default: what is most common there). The leaves wear the blocks of the
    face they stand behind. Dig both rooms first or after, but leave the wall of the button free: four blocks to the right of the opening outside, on the right wall of the
    way inside. lamp: a full block that shines, two of them in the walls of that way, or monsters appear in the hollows of the door. It comes with the first seven blocks of the way behind it; go on from the eighth. The 3x3 door is by SacredRedstone
    (CC BY-NC-SA 3.0): name the author, and do not put it in a recipe or in something sold.

    draft: the look alone, without redstone nor Circuit Lab, to design the place quickly. Take it away before the trial and the delivery."""
    if facing not in _TURNS:
        raise ValueError(f"facing must be one of {', '.join(_TURNS)}, not {facing!r}")
    drawn, leaves = _draft_door() if draft else _big_door()
    marks = {p: f"minecraft:{dye}_concrete" for p, dye in zip(sorted(leaves), DYES)}         # to see in the game where each one goes
    marked = Mechanism(drawn.name, {**drawn.blocks, **marks}, drawn.ports, None, drawn.credits)
    if draft:
        closed = {**marked.blocks, **{p: "minecraft:stone" for p in leaves}, **{(i, j, 0): marks[p] for (i, j), p in zip(_OPENING, leaves)}}
    else:
        closed = marked.after(("press", "outside")).blocks
    goes = {s: p for p, s in closed.items() if s in marks.values() and p[2] == 0 and p[:2] in _OPENING}
    if len(goes) != 9:
        raise RuntimeError(f"the door-3x3 of this library does not shut as expected: {len(goes)} of its 9 cells are filled")
    door = HiddenDoor(drawn, (x, y, z), (0, 0, 0), _TURNS[facing], {})
    door.b, door.draft = b, draft
    back = -door.turns % 4
    there = {p: b.get(*door.out(p)) for p in drawn.blocks}
    around = Counter(s for s in there.values() if movable(s))
    rock = normalize(rock) if rock else around.most_common(1)[0][0] if around else "minecraft:stone"
    if not movable(rock):
        raise ValueError(f"rock must be a plain full block, not {rock}")
    lamp = normalize(lamp)
    if not is_full(lamp) or block_id(lamp).endswith(("glowstone", "sea_lantern", "redstone_lamp", "bulb")):
        raise ValueError(f"lamp must be a full block that carries power as stone does, a froglight or a shroomlight, not {lamp}")

    def wall(p):
        s = there[p]
        return rotate_state(s, back) if movable(s) or "grass_block" in s else rock
    face = {}
    for i, j in _OPENING:
        s = wall((i, j, 1))
        face[(i, j, 0)] = "minecraft:dirt" if "grass_block" in s else s
    paint = {s: face[p] for s, p in goes.items()}

    def dressed(blocks):
        out = {}
        for p, s in blocks.items():
            if s in paint:
                out[p] = paint[s]
            elif s == "minecraft:stone" and drawn.blocks[p] == s:                   # plain rock: the wall that was there; what carries dust stays plain
                out[p] = rock if (p[0], p[1] + 1, p[2]) in drawn.blocks and "redstone_wire" in drawn.blocks[(p[0], p[1] + 1, p[2])] else wall(p)
            else:
                out[p] = s
        out[(-1, 1, -1)] = out[(3, 1, -1)] = lamp
        return out
    door.wide, door.shut = dressed(marked.blocks), dressed(closed)
    door.mechanism = Mechanism(drawn.name, door.wide, drawn.ports, None, drawn.credits)
    door.opening = [door.out((i, j, 0)) for i, j in _OPENING]
    door.outside, door.inside = door.ports["outside"], door.ports["inside"]
    door.cells = _remember(b, {})
    door.open()
    door.cells.open = dict(door.cells)
    door.close()
    b.circuits.append(door)
    return door


# --- the trial, on the finished build --------------------------------------------------------------------------------------------------

class Verdict(NamedTuple):
    ok: bool
    lines: List[str]

    def __str__(self) -> str:
        return "\n".join(self.lines)


_LIVELY = ("water", "lava", "fire", "soul_fire", "bubble_column", "kelp", "seagrass")
_LOOSE = ("sand", "gravel", "concrete_powder", "anvil", "suspicious_", "dragon_egg", "pointed_dripstone", "scaffolding")


def _around(b: Build, placed: Placed, margin: int) -> Dict[Pos, str]:
    """The mechanism and what stands around it in the finished build, turned back as it was drawn. Beyond, there is nothing: what
    would fall, flow or lose its support at the edge is left out or made plain; it touches no part of the machine there."""
    lo, hi = placed.mechanism.box()
    out, back = {}, -placed.turns % 4
    for i in range(lo[0] - margin, hi[0] + margin + 1):
        for j in range(lo[1] - margin, hi[1] + margin + 1):
            for k in range(lo[2] - margin, hi[2] + margin + 1):
                s = b.get(*placed.out((i, j, k)))
                if s == AIR:
                    continue
                name = block_id(s).rpartition(":")[2]
                edge = not all(a - margin < p < c + margin for a, p, c in zip(lo, (i, j, k), hi))
                if placed.out((i, j, k)) not in placed.cells:
                    if name in _LIVELY or edge and not is_full(s):
                        continue
                    if name in ("grass_block", "mycelium", "podzol", "dirt_path", "farmland"):
                        s = "minecraft:dirt"
                    elif edge and name.startswith(_LOOSE) or name.endswith(_LOOSE):
                        s = "minecraft:stone"
                    elif name.endswith("_leaves"):
                        s = "minecraft:stone" if edge else s
                    if "waterlogged=true" in s:
                        s = s.replace("waterlogged=true", "waterlogged=false")
                out[(i, j, k)] = rotate_state(s, back)
    return out


def _mark(blocks: Dict[Pos, str]) -> str:
    return hashlib.sha256(json.dumps(sorted((list(p), s) for p, s in blocks.items())).encode()).hexdigest()


def trial(b: Build, margin: int = 2) -> Verdict:
    """Play the trial of every mechanism again, in the real game, on the finished build: call it last, after machines.keep(b). Circuit Lab starts
    Minecraft without a window, twice; count some minutes and run it in the background. Each mechanism is tried with the blocks that stand up to `margin` cells around it,
    on its four sides, across chunk borders, and three times in a row. print() the answer; `.ok` is True when all of them passed."""
    if not b.circuits:
        raise ValueError("no mechanism of circuits.py in this build: place one first, or circuits.watch(door) for a secret_door, secret_stairs or hidden_stairs")
    if any(p.draft for p in b.circuits):
        raise ValueError("a hidden door is still a draft, without redstone: set it again without draft=True")
    lab, robust, circuit = _lab("lab", "robust", "circuit")
    final, lines, ok, ready = finalize(b), [], True, []
    for n, placed in enumerate(b.circuits):
        m = placed.mechanism
        if not m.scenario:
            lines.append(f"{m.name}: not tried, it has no scenario; give one to circuits.wrap")
            ok = False
            continue
        there = _around(final, placed, margin)
        low = tuple(map(min, zip(*there, *m.ports.values())))
        data = {p: final.data[placed.out(p)] for p in there if placed.out(p) in final.data}
        known = {p: s for p, s in there.items() if _known(circuit, s)}
        skins = {normalize(a): c for a, c in placed.skin.items()}
        steps = [{**s, **{k: skins.get(normalize(s[k]), s[k]) for k in ("is", "state") if k in s}} for s in m.scenario["steps"]]
        ready.append((placed, there, low, {"id": f"{n}-{m.name}", "circuit": m._json(known, low, data=data), "scenario": {**m.scenario, "steps": steps}}))
    if not ready:
        return Verdict(ok, lines)
    folder = Path(tempfile.gettempdir()) / "gablecraft-trial"
    cases = []
    for (placed, there, low, case), found in zip(ready, _play(lab.settle_all, [c["circuit"] for *_, c in ready], folder)):      # the walls and the dust as the game joins them
        m = placed.mechanism
        if isinstance(found, Exception):
            ok = False
            lines.append(f"{m.name}: moves by itself in this build: {_said(found.failure, low)}; {_place(placed, found.failure, low)}")
            continue
        sent, now = ({tuple(a + c for a, c in zip(q["pos"], low)): normalize(q["state"]) for q in some["blocks"]} for some in (case["circuit"], found))
        here = [p for p in m.blocks if _plain(now.get(p, AIR)) != _plain(sent.get(p, AIR))]
        if here:
            ok = False
            p = here[0]
            lines.append(f"{m.name}: {len(here)} of its blocks do not stay as they are in this build, first at {placed.out(p)}: "
                         f"{sent.get(p, AIR)} becomes {now.get(p, AIR)}. Something touches it that must not")
            continue
        cases.append((placed, there, low, {**case, "circuit": found}))
    if cases:
        tries = [(c, robust.variants(c[3], c[0].mechanism.spam)) for c in cases]
        verdict = _play(lab.run_cases, [v for _, vs in tries for v in vs], folder)
        by = {r["id"]: r for r in verdict["cases"]}
        for (placed, there, low, case), vs in tries:
            report = robust.report(case, placed.mechanism.spam, 3, [by[v["id"]] for v in vs])
            placed.tried = _mark(there) if report.ok else None
            ok = ok and report.ok
            name = placed.mechanism.name
            if report.ok:
                left = [t for t in getattr(report, "untested", ()) if "wider than a chunk" not in t]
                lines.append(f"{name}: works in this build, tried {len(vs)} times in Minecraft {verdict['game_version']}" + (f" ({'; '.join(left)})" if left else ""))
                _write_down(placed.tried)
            else:
                first = next(iter(report.failures.values()))
                lines.append(f"{name}: does not work in this build, {len(report.failures)} trials of {len(vs)} fail: {_said(first, low)}; {_place(placed, first, low)}")
    return Verdict(ok, lines)


def _known(circuit, state: str) -> bool:
    """A block that the version of the lab does not have is left out: nothing of the machine is one."""
    try:
        circuit.Circuit().set((0, 0, 0), state)
        return True
    except ValueError:
        return False


def _plain(state: str) -> str:
    """The state without what depends on the moment."""
    name, props = parse_state(state)
    return normalize(f"{name}[{','.join(f'{k}={v}' for k, v in sorted(props.items()) if k not in ('power', 'distance', 'persistent'))}]" if props else name)


def _place(placed: Placed, failure: dict, low: Pos) -> str:
    return f"in the build, {placed.out(tuple(a + c for a, c in zip(failure['pos'], low)))}" if failure.get("pos") else "place not given"


def _tried() -> List[str]:
    """The builds that passed, as marks: a script that runs again without its trial finds its own."""
    try:
        return json.loads((Path(home()) / "circuits" / "tried.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def _write_down(mark: str) -> None:
    path = Path(home()) / "circuits" / "tried.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps([*(m for m in _tried() if m != mark), mark][-500:]), encoding="utf-8")


def notes(b: Build) -> List[str]:
    """What finish() says of the mechanisms: whom to credit, and whether each was tried as it stands."""
    out, final = [], None
    for placed in getattr(b, "circuits", ()):
        m = placed.mechanism
        out += [f"credit to give with the build: {c}" for c in m.credits]
        if placed.draft:
            out.append(f"{m.name} is a draft: there is no redstone in it. Set it again without draft=True before you deliver")
            continue
        final = final or finalize(b)
        if _mark(_around(final, placed, 2)) not in (placed.tried, *_tried()):
            out.append(f"{m.name} was tested alone, not yet in this build as it stands: circuits.trial(b) does it in the real game")
    return list(dict.fromkeys(out))
