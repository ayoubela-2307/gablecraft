"""A small model of redstone at rest: from the levers and the copper bulbs of a build, what each part ends up doing.

It knows no time: it says whether a machine is wired as it is drawn, for both states and any position of its levers. Only the
real game says that it moves well."""
from mcbuild import physics
from mcbuild.blockstate import parse_state
from mcbuild.connect import is_full

SIDES = {"north": (0, 0, -1), "south": (0, 0, 1), "west": (-1, 0, 0), "east": (1, 0, 0), "up": (0, 1, 0), "down": (0, -1, 0)}
FLAT = ("north", "south", "west", "east")
BACK = {"north": "south", "south": "north", "west": "east", "east": "west", "up": "down", "down": "up"}


def step(p, side):
    return tuple(a + b for a, b in zip(p, SIDES[side]))


class Model:
    """cells: {(x, y, z): state}. fired: observers that are giving their pulse."""

    def __init__(self, cells, fired=()):
        self.kind = {p: physics.name(s) for p, s in cells.items()}
        self.props = {p: parse_state(s)[1] for p, s in cells.items()}
        self.solid = {p for p, s in cells.items() if is_full(s) and not any(w in s for w in ("piston", "observer", "bulb", "redstone_block"))}
        self.fired, self.dust = set(fired), {p: 0 for p, k in self.kind.items() if k == "redstone_wire"}
        self.on = {p: False for p, k in self.kind.items() if k in ("repeater", "comparator")}
        self.on.update({p: True for p, k in self.kind.items() if "redstone" in k and "torch" in k})
        for _ in range(200):
            before = dict(self.dust), dict(self.on)
            self._flow()
            self.on = {p: self._works(p) for p in self.on}
            if before == (self.dust, self.on):
                return
        raise AssertionError("the circuit never comes to rest")

    def _points(self, p):
        return [s for s in FLAT if self.props[p].get(s, "none") != "none"]

    def _gives(self, q, side, to_dust=False, strong=False):
        """The power that the part at q gives to the cell on one of its sides."""
        kind, props = self.kind.get(q, "air"), self.props.get(q, {})
        if kind == "redstone_wire":
            return 0 if to_dust or side == "up" else self.dust[q] if side == "down" or side in self._points(q) else 0
        if kind in ("repeater", "comparator"):
            return 15 if self.on[q] and side == BACK[props["facing"]] else 0
        if kind == "observer":
            return 15 if q in self.fired and side == BACK[props["facing"]] else 0
        if kind == "redstone_torch":
            return 15 if self.on[q] and (side == "up" if strong else side != "down") else 0
        if kind == "redstone_wall_torch":
            return 15 if self.on[q] and (side == "up" if strong else side != BACK[props["facing"]]) else 0
        if kind == "lever":
            held = {"floor": "down", "ceiling": "up"}.get(props["face"], BACK[props["facing"]])
            return 15 if props["powered"] == "true" and (side == held or not strong) else 0
        if q in self.solid and not strong:
            return max(self._gives(step(q, s), BACK[s], to_dust, True) for s in SIDES)
        return 0

    def power(self, p, but=()):
        """What a part at p receives."""
        return max(self._gives(step(p, s), BACK[s]) for s in SIDES if s not in but)

    def _flow(self):
        self.dust = {p: max(self._gives(step(p, s), BACK[s], True) for s in SIDES) for p in self.dust}
        todo = sorted(self.dust, key=self.dust.get)
        while todo:
            p = todo.pop()
            for s in FLAT:
                flat, up, down = step(p, s), step(step(p, s), "up"), step(step(p, s), "down")
                near = [flat] + ([up] if step(p, "up") not in self.solid else []) + ([down] if flat not in self.solid else [])
                for q in near:
                    if q in self.dust and self.dust[q] < self.dust[p] - 1:
                        self.dust[q] = self.dust[p] - 1
                        todo.append(q)

    def _works(self, p):
        kind, props = self.kind[p], self.props[p]
        if kind == "redstone_torch":
            return self._gives(step(p, "down"), "up") == 0
        if kind == "redstone_wall_torch":
            return self._gives(step(p, BACK[props["facing"]]), props["facing"]) == 0
        behind = step(p, props["facing"])
        if kind == "comparator" and "bulb" in self.kind.get(behind, ""):
            return self.props[behind]["lit"] == "true"
        return max(self._gives(behind, BACK[props["facing"]]), self.dust.get(behind, 0)) > 0

    def pushed(self):
        """{piston: whether it is extended}, the odd power of the cell above it included."""
        return {p: self.power(p, (self.props[p]["facing"],)) > 0 or self.power(step(p, "up"), ("down",)) > 0
                for p, k in self.kind.items() if k in ("piston", "sticky_piston")}

    def wrong(self):
        """What is not drawn as it would be at rest."""
        out = [(p, "dust", v, self.props[p]["power"]) for p, v in self.dust.items() if str(v) != self.props[p]["power"]]
        out += [(p, self.kind[p], v) for p, v in self.on.items() if str(v).lower() != self.props[p].get("powered", self.props[p].get("lit"))]
        return out + [(p, "piston", v) for p, v in self.pushed().items() if str(v).lower() != self.props[p]["extended"]]
