# Tested redstone from Circuit Lab

[Circuit Lab](https://github.com/ayoubela-2307/circuit-lab) is another skill, called `redstone` in Claude Code. It designs circuits and tries them in the real game,
without a window. `circuits` takes its mechanisms, sets them in a beautiful build, and **plays their trial again on the finished build**: walls painted, lamps hung, furniture in.
Functions: [api.md](api.md), section "Mechanisms from Circuit Lab".

**Is it here?** `circuits.where()` gives its folder, or None. It needs Windows, Python 3.11, Java, and 2 GB free on the disk C: each time Minecraft starts. Without it, use `machines.secret_door`, `secret_stairs` or
`hidden_stairs` ([machines.md](machines.md)), and tell the user in one line that Circuit Lab would open more. Never install it without a yes.

## Which way

| The user wants | Take |
|---|---|
| A hidden door 2x2, lights that flash | `machines`, `signals`: nothing else to install, already tested |
| Stairs that come out of a wall | `machines.hidden_stairs`: a lever at the foot and one upstairs, so that nobody is stuck above. `motion.stairs` of Circuit Lab has one command: only where one never needs it from the other end |
| A hidden door 3x3 | `circuits.hidden_door` |
| Something Circuit Lab has tested here | `print(circuits.shelf("sorter"))`, then `circuits.load(name)` and `circuits.place` |
| Anything else that moves, sorts, counts or waters | the skill `redstone` first, for the circuit alone; then `circuits.wrap` and `circuits.place` |

`circuits.watch(stairs)` lets the trial play a `secret_door`, `secret_stairs` or `hidden_stairs` of `machines` too, once the walls are painted and the machine is shut.

**Who does what:** the circuit is designed and proven alone, with the rules of `redstone`. The building is drawn with the rules of this skill. `circuits.trial` proves both together.

## A door three wide and three high that looks like the wall

```python
# no-run
from mcbuild import Build, circuits, finish, light, machines, physics

b = Build("cellar")
b.fill(-14, -4, -4, 28, 8, 24, "stone")                       # the ground around
b.fill(-13, -1, 0, 2, 4, 14, "stone_bricks")                  # a cellar in masonry, one walks at y=0
b.fill(-12, 0, 1, 1, 3, 13, "air")
b.fill(11, 0, 1, 20, 3, 13, "air")                            # and the vault behind its east wall

door = circuits.hidden_door(b, 3, 0, 4, "west")               # one block behind the face of the wall, which is at x=2
for z in (3, 7, 11):                                          # posts: the door is one bay among others
    b.fill(1, 0, z, 1, 3, z, "dark_oak_log")

door.open()
light.brighten(b)                                             # no dark corner in either state
door.close()
light.brighten(b)
physics.mend(b)
machines.keep(b)                                              # last change
print(circuits.trial(b))                                      # some minutes: run the script in the background
finish(b, "cellar", formats=("litematic",))
```

- **Where:** seen from outside, `(x, y, z)` is the lowest cell of the opening on the left, one block behind the face. Count 3 blocks of rock on its left, 9 on its right, 3 below the
  floor, 8 above it, 8 behind the face. **The button stands on the wall, 4 blocks to the right of the opening:** the room must reach that far (`door.outside`, `door.inside` give the cells).
- **Under a house, count the depth:** the machine rises 8 above the floor of the cellar, so that floor lies 10 below the grass at least. The way down is a flight or a stair tower that goes on below
  the ground floor (`elements.spiral_stairs(..., landings=[y of the ground floor])`: the layer one walks **on**, not the first one of air).
- **Draw the place first:** `hidden_door(..., draft=True)` gives the look at once, shut and open, without redstone nor lab. `finish` reminds you to take `draft` away.
- **Hide the hollow.** The shut door is one block deep in the wall. Bare, it draws a square. Stand posts on both sides, repeat them along the wall with a beam and brackets: it becomes one bay among
  others and nobody looks twice. Paint the wall before: the leaves wear the blocks they stand behind, one by one. What makes the other bays goes **in front** of the wall
  (posts, a beam, barrels), never into it: the wall 9 blocks to the right belongs to the machine.
- **The first time takes some minutes:** the real game shuts the door once to see where each leaf goes. The answer is kept in `circuits/` of the shared folder.
- Its library must hold `door-3x3`. If the error says it does not, ask `redstone` to rebuild it: the door is by SacredRedstone, on the Minecraft Wiki, CC BY-NC-SA 3.0. Name the author when you
  hand over the build. Never put this door in a shared recipe or in something sold.
- A press while the door moves does nothing: it needs about 3 seconds between two presses.

## Another mechanism of the library

```python
# no-run
from mcbuild import Build, circuits

b = Build("workshop")
print(circuits.shelf())                                       # name, size and ports of all that was tested
m = circuits.load("hex-d-latch")
print(m)                                                      # its ports, its author
b.fill(-6, -3, -6, 12, 8, 12, "stone_bricks")
p = circuits.place(b, m, 2, 0, 2, port="store", facing="south", front="north")
print(p.ports)                                                # where each port is in the build
```

- `port` is the one that lands on the given cell: the lever, the first step, the lowest cell of a doorway. `front` is the side people look at in the drawing (Circuit Lab draws its own doors and
  stairs to be seen from the north), `facing` where that side looks in the build.
- `skin={"smooth_stone": "bricks"}` dresses the blocks that show. Hoppers, barrels and droppers keep the items that make them work.
- **Its whole box is emptied,** as it was tested. Hide that hollow behind a floor or a wall, and light it, away from the dust. `hollow=False` keeps the rock between its parts: then only `trial` says whether it still works.

## A mechanism made for this build

Load the skill `redstone` and follow it: the scenario first, then the circuit, until it passes alone. Then, in the same script as the build:

```python
# no-run
import sys
from mcbuild import Build, circuits, machines
sys.path.insert(0, str(circuits.where() / "scripts"))
from redkit import motion
from redkit.circuit import Circuit

circuit = Circuit()                                           # four steps that come out of a wall, seen from the north, and a lever on that wall
circuit.add(motion.stairs(4, "bricks"), "stairs", (0, 0, 1))
for x in (-3, -2, -1):
    for y in range(5):
        circuit.set((x, y, 2), "bricks")
circuit.set((-2, 1, 1), "lever[face=wall,facing=north]")
circuit.port("lever", (-2, 1, 1))
circuit.port("wall", (-2, 1, 2), "south")
circuit.link("wall", "stairs.command")

steps = [f"stairs.step-{n}" for n in (1, 2, 3, 4)]
look = lambda block, at, until: [{"at": at, "until": until, "expect": "block", "port": s, "is": block} for s in steps]
scenario = {"max_ticks": 200, "steps": [*look("air", 0, 4), {"at": 5, "do": "pull", "port": "lever"}, *look("bricks", 40, 90),
                                        {"at": 95, "do": "pull", "port": "lever"}, {"at": 95, "by": 190, "expect": "rest"}]}
attic = circuits.wrap(circuit, scenario, "attic-stairs", spam={"port": "lever", "do": "pull", "wait": 80})

b = Build("house")
b.fill(-8, -1, -8, 12, 7, 6, "spruce_planks")
b.fill(-7, 0, -7, 11, 6, 0, "air")
p = circuits.place(b, attic, 0, 0, 0, port="stairs.step-1", facing="north", front="north", skin={"bricks": "spruce_planks"})
machines.keep(b)
print(circuit.problems(), p.ports["lever"])
print(circuits.trial(b))
```

`wrap` turns the finished `Circuit` into a mechanism to `place`. Its ports keep their names. **Write the scenario with
port names only:** it follows the mechanism wherever it is set and however it is turned, and blocks changed by `skin` are changed in it too.

`m.after(("pull", "lever"))` gives the same mechanism as the game leaves it after that gesture: to deliver a door shut, or to draw both states.

## The trial on the finished build

`circuits.trial(b)` cuts each mechanism out of the finished build with two blocks around it, lets the game join walls and dust, then plays its scenario: on four sides, across chunk borders,
three times in a row, and with commands that come too fast when `spam` says how.

- **Call it after `machines.keep(b)`,** in the background: Minecraft starts twice. "Lab busy" means that another session is using it: wait. Never stop a Java you did not start.
- It answers with the place in the build where something goes wrong. "Do not stay as they are": a block touches the machine, look at that cell. "Does not work": a part is blocked or missing. Move what you
  added, never a part of the machine.
- `finish` says which mechanism was not tried **as it stands**: a lantern hung after the trial, and it says so again. A script that runs again without its trial and draws the same thing is recognised.
- In brackets, what the trial left out, such as "commands too fast: not tested": repeat it to the user.
- **The trial does not walk.** Check yourself that one can reach the button: a stair landing one block too high shuts a cellar off, and `finish` says so under `bad_steps`.
- **Tell the user what was tried:** "opened and shut in Minecraft 26.4.1 inside this build", with the version that `trial` prints. No player, creature or minecart takes part, and other versions were not tried.
- `RuntimeError` or `LabError`: the lab could not answer (a disk with less than 2 GB free, for example: tell the user, and delete nothing of theirs). The mechanism is then "tested alone, not in the build": say so.
