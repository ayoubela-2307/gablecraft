# Redstone inside a build

A secret door in a cliff, a floor that opens on stairs, a piston bridge under a gate, a circuit the user found or made: how to set it in a beautiful build so that it
still works when the build is finished. Functions: [api.md](api.md), section "Machines".

**Wider than two blocks, or something else than a door, stairs and lights?** The skill Circuit Lab designs and tests any circuit: [circuit-lab.md](circuit-lab.md) sets its mechanisms in
a build and tries the finished build in the real game.

With Circuit Lab, `circuits.watch(door)` then `circuits.trial(b)` also play the secret doors and stairs of this page in the finished build.

**A machine works only as it was tested.** A lantern hung between two pistons, a tuft of grass, a painted wall or a missing block of air, and
it stops. Three habits follow:

1. **Set the machine after the land and the walls, before the furniture, the plants and the lamps.** It brings its own rock and its own air.
2. **Call `machines.keep(b)` last**, after `light.brighten`, `physics.mend` and planting: it puts back what they changed in the machine.
   Rock may stay painted, the rest returns as it was set. The lint kind `machine`, listed as `fix`, says when you forgot.
3. **Never invent a circuit and call it tested.** `secret_door`, `secret_stairs` and `hidden_stairs` were tested in the real game, on their four sides. For anything else, start from
   a file that works (`machines.fit`), or say plainly that the user must try it in a copy of their world.

4. **What shows is what gives it away.** A button or a lever sits on a plain block of the place, never on an observer, a piston or a lamp: a
   plain full block carries its power to the dust behind it, and an observer hidden behind that dust sees it change. A hole in the floor is no secret
   either, even when its stairs are gone: close the floor.

## A door that looks like the wall

`machines.secret_door(b, x, y, z, facing)` makes an opening two wide and two high. Closed, its four blocks are those of the wall
around it, one block deep in it. A stone button outside and another inside open it and close it; a waxed copper bulb remembers which, so it needs
Minecraft 1.21 or later.

```python
from mcbuild import Build, finish, light, machines, nature, physics

b = Build("hideout")
ground = nature.terrain(b, 0, 0, 47, 47, 0, 1.5, seed=3)                   # returns {(x, z): y}
floor = min(ground[x, z] for x in range(14, 34) for z in range(36, 40)) + 1
b.fill(10, floor - 2, 10, 37, floor + 9, 35, "stone")                      # a block of rock; in a real scene, land.cliff or land.mountain
b.fill(16, floor, 14, 30, floor + 4, 27, "air")                            # the room
b.fill(16, floor - 1, 14, 30, floor - 1, 27, "spruce_planks")

door = machines.secret_door(b, 23, floor, 34, "south")                     # one block behind the face, which is at z=35
b.fill(23, floor, 28, 24, floor + 1, 29, "air")                            # go on from the fifth block behind it
door.close()                                                               # delivered shut; leave this out to deliver it open

light.brighten(b)
physics.mend(b)
machines.keep(b)                                                           # last
finish(b, "hideout", formats=("litematic",))
```

- **Where:** in a wall or a slope of rock 10 wide, 6 high and 6 thick: 3 blocks on the left of the opening, 5 on its right (seen from outside),
  the lintel above and one layer below. Holes in that box are filled with the rock of the place, or with `rock=`.
- **What shows is one button.** Put it where the eye does not stop: in the shade of a cleft, behind a fern or a bush that one walks through,
  on a wall that turns a corner. The face can be mossy cobblestone, dirt or planks; behind a block that pistons cannot move, the leaf is of plain rock.
  Paint the wall before you set the door: the leaves take the blocks they find in front of them.
- **Tell a true secret from a decoration:** no path that ends at a blank wall, no lantern beside it. A trail that passes by and goes on to
  something else (a cabin, a jetty) explains the footprints.
- `door.opening`, `door.outside`, `door.inside` give the cells, to lay a carpet or a corridor. Keep both buttons free.

## A floor that opens on stairs

`machines.secret_stairs(b, x, y, z, going, depth)` is the way into a secret room **below**: a cellar, a vault, a laboratory. Shut, there is a floor
and nothing else. A pull on a lever: six blocks of that floor slide aside, and steps come out of both walls, two abreast. Another pull, from above or from
below, and the floor is whole again. Minecraft 1.21 or later.

```python
from mcbuild import Build, finish, light, machines, physics

b = Build("cellar")
b.fill(-16, -11, -9, 24, -1, 11, "stone")                                  # the ground under the house
b.fill(-16, 0, -9, 24, 0, 11, "spruce_planks")                             # its floor, at y=0
b.fill(11, -8, -5, 21, -4, 6, "air")                                       # the secret room: one walks at y=-8
b.fill(8, -8, 0, 10, -6, 1, "air")                                         # and the passage to the stairs
for z in (-2, -1, 2, 3):
    b.fill(-1, 1, z, 3, 3, z, "bookshelf")                                 # two rows of shelves, two deep: the floor slides under them

stairs = machines.secret_stairs(b, 0, 0, 0, "east", depth=8)               # from (0, 0, 0) one goes down to the east

stairs.open()
light.brighten(b)                                                          # the steps cut the light: no dark corner in either state
stairs.close()
light.brighten(b)
physics.mend(b)
machines.keep(b)                                                           # last
finish(b, "cellar", formats=("litematic",))
```

- **Where:** `(x, y, z)` is the first cell of the floor that opens, for who goes down, on the left hand; the opening is 3 long and 2 wide. Going down for
  `depth` blocks, one comes out at `y - depth`, `depth` cells further on: dig the room from there. The tool digs the stairwell itself.
- **What hides it:** the floor slides under something **two deep and three long on each side** of the opening. An aisle between two rows of shelves, crates,
  machines or counters, a passage between two thick walls, a hearth and a bench: choose it for the room, and make it longer than the opening so that
  nothing points at the three cells. Set it before; where there is nothing, the tool lays a kerb of `rim`, which is the least pretty answer.
- **Room it needs:** rock all around the stairwell, 6 thick on the left hand and 7 on the right, and 4 blocks beyond the top of the stairs. It all lies under the
  floor. Keep cellars, foundations and water out of there, or set the machine first and dig after.
- **The levers:** `stairs.top` stands on the floor 4 blocks behind who goes down, on the right; `stairs.foot` on the wall at the bottom, on the left. Dress the
  upper one: between a barrel and a pillar, behind a chair, among other levers on a control desk. A lever alone in the middle of a floor tells everything.
- **`wall`:** the block one sees in the stairwell, `wall="tuff_bricks"` for a cellar in tuff. Without it the rock of the place shows, with its veins of
  diorite and granite. Only what is seen changes, not the whole mass. `tread` gives the steps another block.
- **Do not cut the room above in two:** two rows of shelves with an aisle can leave one block to walk through, or none. Keep two free on one side.
- **In a house that is already there,** compare with the file you loaded before you save: `physics.mend` corrects the whole land (grass under a block becomes
  dirt). Put back what changed outside your works, the owner did not ask for it.
- **`lamp`:** four full blocks that shine (default `ochre_froglight`), two in the walls of the stairwell and two at the end of the passage. Without them
  monsters appear in the dark under the steps. Take one that suits the place: `sea_lantern`, `shroomlight`, `waxed_copper_bulb[lit=true]`.
- **Someone below when it shuts** pulls the lower lever. Someone on the steps falls: that is part of the charm.
- `stairs.open()` and `stairs.close()` draw both states: take a picture of each, check on foot with them open, deliver them shut.

## Stairs that come out of one wall

`machines.hidden_stairs(b, x, y, z, facing, up, steps)` hides 2 to 12 steps in a wall, one block each, up to a floor above **that is already open**: an attic, a
gallery, a ledge in a cliff, the top of a rampart. For a room below a floor, take `secret_stairs`: here the hole would stay in sight. Minecraft 1.21 or later.

```python
from mcbuild import Build, light, machines, physics

b = Build("ledge")
b.fill(0, -2, 0, 26, -1, 16, "grass_block")
b.fill(0, 0, 0, 26, 8, 8, "stone")                                         # a cliff that looks south, its top is the layer 8

stairs = machines.hidden_stairs(b, 14, 0, 8, "south", up="left", steps=7)

light.brighten(b)
physics.mend(b)
machines.keep(b)                                                           # last
```

- **Heights:** `y` is the first layer of air below, and the floor above is the layer `y + steps + 1`: seven steps climb from 0 to a floor at 8. One step
  is always there, `stairs.sill`, in front of the wall just under that floor: make it look like a ledge or a bracket.
- **Room it needs:** a wall 6 thick with its face, and 9 blocks of it beyond the lowest step, on the side where the stairs do not go: that is where the machine
  and both levers are (`stairs.foot` in the wall below, `stairs.top` in the floor above). In front, the steps need their own cells and three of air above them
  (one jumps from each to the next): the tool clears those cells.
- `stairs.out()` draws them out and `stairs.back()` puts them in.

For both:

- **`tread`:** the default takes the blocks of the wall, and nothing shows. Another block (copper in a wall of dark brick) draws a slanted line. Paint the walls before.
- **No lamp of copper bulb and no redstone lamp beside a lever:** each pull switches it. Hang a lantern there.

## Lights that never stop, and a lever nobody should pull

`signals` makes a place look at work, or loud: rows of lights that flash one after the other for ever, red lamps that beat as long as a lever is down, and a noise machine
(clashing notes, bells, a dragon, a creeper: some 200 strikes a second with three of them). Everything was tried in the real game, on every side.

```python
from mcbuild import Build, light, machines, physics, props, signals

b = Build("control room")
b.fill(0, -8, 0, 30, 0, 24, "stone")                                      # plain rock: the circuits go in it
b.fill(0, 1, 0, 30, 6, 24, "gray_concrete")
b.fill(1, 1, 1, 29, 5, 23, "air")

c = signals.Circuit(b)                                                    # 1. draw everything
beat = signals.busy(c, 3, -4, 13, "east")                                 # starts by itself after the paste, never stops
wall = signals.blinkers(c, 6, -2, 3, "east", 20, sides=(-1,))             # a wall of lights along x; lamps on its right, so to the south
c.line(beat.end, (16, -3, 15), (16, -3, 9), (3, -3, 9), (3, -3, 3), (4, -2, 3), wall.start)
start = c.lever(24, 1, 16, "south")                                       # 2. the lever, on its red block
row = signals.noise(c, 18, -7, 12, "west", 3)
c.line(start, (24, -1, 20), (28, -1, 20), (28, -5, 16), (28, -5, 12), row.start)
c.done()                                                                  # 3. lay it: an error says where no power arrives, or which line plays a note in passing

for x, y, z in wall.lamps:                                                # 4. then dress it
    b.set(x, y, z + 1, "cyan_stained_glass")
props.sign(b, 24, 1, 17, "south", ["DO NOT", "TOUCH"], wood="dark_oak", colour="yellow", glow=True)
light.brighten(b)
physics.mend(b)
machines.keep(b)                                                          # last
```

- **Draw, then lay.** Dust takes its shape from its neighbours: put all the parts and lines in one `Circuit`, call `done()` once, dress the rest afterwards. Two circuits
  that must not feed each other stay two cells apart, or on two layers with a full block between them.
- **Where:** under a floor, over a ceiling, behind a wall, in rock that is full everywhere else. `busy` starts by itself because its light sensor wakes up in the dark:
  under the open sky it stops.
- **A line** begins beside what feeds it (`c.lever(...)`, `.end`) and stops at a `.start`. Give it a straight cell with nothing beside it every 13. It gives its power to
  the block under it: a `redstone_lamp` beside or below that block lights up (declare it with `c.add([cell])`).
- **Lamps behind glass:** coloured glass in front of a lamp makes a status light; leave some out (`lamp=`) and mix in `sea_lantern` for lights that stay on.
- **Noise:** it is heard 48 blocks away through any wall. **Tell the user where the lever is**, deliver it switched off, and never put it where someone may pull it by chance.
- **On a server,** say that `busy` keeps working as long as someone is near: two or three are nothing, fifty are a lot.
- Whole example, with its room: the recipe [server room](recipes/server-room.md) (`references/recipes/server-room.md`).

## A circuit from a file

```python
from mcbuild import Build, machines

circuit = Build("circuit")                                                 # in real life: the path of a .litematic
circuit.set(0, 0, 0, "sticky_piston[extended=false,facing=east]")
circuit.set(1, 0, 0, "white_concrete")

b = Build("wall")
b.fill(0, 0, 0, 20, 8, 6, "bricks")
machines.fit(b, circuit, 6, 2, 3, "south", skin={"white_concrete": "bricks"})
```

- The front of the file looks south; `facing` turns it. Its corner of lowest x, y and z goes to the given place **before** turning, and the turn is made around
  that corner: draw the result once to see where the rest went.
- **`skin` changes the blocks that show** (the leaves of a door) for those of the wall. Only a plain full block for a plain full block.
  Leave the frame and every other part alone: observers, slabs and glass are often there for a reason.
- Its air is part of it: the room of the pistons and of the dust stays empty.
- **Whose circuit is it?** Use a file the user gives, or one whose licence allows it, name its author when you hand over the build, and never put
  it in a shared recipe.
- **The hollows its leaves leave behind are dark**, and two blocks high a monster can appear there. A lamp would stop the machine: put a
  shroomlight or a froglight in the rock beside the hollow, they are full blocks and carry power as stone does (glowstone and sea lanterns do not).
- Know its rhythm before adding a button: many piston doors jam when the second press comes before the first movement ends.

## Dust

`machines.dust(b, cells)` lays redstone dust with the shape the game gives it, climbs steps of one block and clears the cell above
them. A straight line gives its power to the block at its end; a line that turns just before the block does not: end it with a
repeater. Power fades after 15 blocks.

## Handing it over

- Tell the user how it opens, that it is delivered open or closed, and the minimum version.
- **Litematica pastes without waking the blocks, which is what a machine needs.** On a server that places the blocks one by one, a door delivered
  shut may open by itself: a press or two puts it right. With WorldEdit, `//perf neighbors off` before pasting does the same; in survival, build the
  machine first, try it, then the wall around it.
- In a render, take a view cut through the machine (`cut=`) to check that nothing stands in the way.
