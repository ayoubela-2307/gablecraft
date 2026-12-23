# Redstone inside a build

A secret door in a cliff, stairs that come out of a wall, a piston bridge under a gate, a circuit the user found or made: how to set it in a beautiful build so that it
still works when the build is finished. Functions: [api.md](api.md), section "Machines".

**A machine works only as it was tested.** A lantern hung between two pistons, a tuft of grass, a painted wall or a missing block of air, and
it stops. Three habits follow:

1. **Set the machine after the land and the walls, before the furniture, the plants and the lamps.** It brings its own rock and its own air.
2. **Call `machines.keep(b)` last**, after `light.brighten`, `physics.mend` and planting: it puts back what they changed in the machine.
   Rock may stay painted, the rest returns as it was set. The lint kind `machine`, listed as `fix`, says when you forgot.
3. **Never invent a circuit and call it tested.** `secret_door` and `hidden_stairs` were tested in the real game, on their four sides. For anything else, start from
   a file that works (`machines.fit`), or say plainly that the user must try it in a copy of their world.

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

## Stairs that come out of a wall

`machines.hidden_stairs(b, x, y, z, facing, up, steps)` hides 2 to 12 steps in a wall. A pull on a lever and they all come out, one block each,
up to the floor above; another pull, from below or from above, and the wall is smooth again. Without them the room below is a pit with no way in:
a cellar, a laboratory, a vault, an attic. Minecraft 1.21 or later (a copper bulb remembers).

```python
from mcbuild import Build, finish, light, machines, physics

b = Build("cellar")
b.fill(0, 0, 0, 24, 13, 16, "stone")                                       # the ground; the floor of the house is its layer 13
b.fill(4, 5, 9, 20, 11, 14, "air")                                         # the cellar: one walks at y=5
b.fill(6, 12, 9, 13, 13, 10, "air")                                        # the opening in the floor, over the stairs only
b.fill(3, 5, 8, 21, 12, 8, "stone_bricks")                                 # the wall that hides them, its face is at z=8

stairs = machines.hidden_stairs(b, 13, 5, 8, "south", up="left", steps=7, tread="chiseled_stone_bricks")
b.fill(6, 14, 8, 14, 14, 11, "iron_bars")                                  # a rail around the opening, but where one arrives
b.fill(6, 14, 9, 13, 14, 10, "air")

light.brighten(b)
physics.mend(b)
machines.keep(b)                                                           # last
finish(b, "cellar", formats=("litematic",))
```

- **Heights:** `y` is the first layer of air below, and the floor above is the layer `y + steps + 1`: seven steps climb from 5 to a floor at 13. One step
  is always there, `stairs.sill`, in front of the wall just under that floor: the opening ends above it, and the floor begins right after.
- **Room it needs:** a wall 4 thick with its face, and 8 blocks of it beyond the lowest step, on the side where the stairs do not go: that is where the machine
  and both levers are (`stairs.foot` in the wall below, `stairs.top` in the floor above). In front, the steps need their own cells and three of air above them
  (one jumps from each to the next): the tool clears those cells.
- **`tread`:** the default takes the blocks of the wall, and nothing shows. Another block (copper in a wall of dark brick) draws a slanted line that
  makes one wonder. Paint the wall before.
- **No lamp of copper bulb and no redstone lamp beside a lever:** each pull switches it. Hang a lantern there.
- **Someone who falls in when they are shut** is not trapped: the lower lever calls the steps. Seven blocks still hurt: put the rail.
- `stairs.out()` draws them out and `stairs.back()` puts them in: take one picture of each, check on foot with them out, deliver them in.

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
