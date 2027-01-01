# A whole world

`world.save` writes a build as a Minecraft world: the user opens the game, Singleplayer, and walks in it. No Litematica, no pasting. Use it when they
ask for "a map", "a world", a place to visit with friends, or one land that holds several builds. **It needs Minecraft 26.4 or newer** (the files of a
world changed there): for an older game hand over the schematic. Hand over the `.litematic` too when the build may be wanted elsewhere.

A single schematic, in one line: `python "<skill dir>/scripts/mcbuild" world castle.litematic --name "My castle" --around grass`.

## Steps

1. **Plan the land as one place, not a row of exhibits.** List the builds with their sizes, give each the surroundings its style asks for (the
   Japanese house among cherry trees, the desert house on sand, the chalet under the snow line), put the largest where they are seen from afar,
   and leave 20 to 40 blocks between two styles, filled with woods, a river or a rise. Ask what must be in it if the list is not clear.
2. **The heights of the game:** the sea is at y=62, land from 63. `land.sea`, then `land.island`; or `nature.terrain` with a base of 64 and
   `around="grass"`. Then `land.mountain`, `land.canyon`, `nature.river`: see [terraforming.md](terraforming.md).
3. **Set the builds down.** From the toolkit: `village.settle` levels the plot, turns the door to the road and joins the slope. A schematic the user has:
   `formats.load`, level a plot with `land.flatten`, then `b.paste(part, dx, y, dz)` with its own ground at the height of the plot, and
   `land.smooth` on a ring around it. Measure where its ground is (`land.read(part)`), do not guess it: a build sunk by one block or floating is
   the first thing one sees.
4. **Roads to every door:** `village.street` in a town, `nature.trail` in the country. Someone must be able to walk from the start to each door.
5. **Woods and planting last,** off the roads (`keep=ways`), then `light.brighten` and `physics.mend`.
6. **The start:** a small square with a board of `world.travel` signs, one for each place, and a sign back to the square at each place. Nothing may move after
   the signs: they hold places of the world.
7. **`world.save`,** then render the whole from two sides and look, as for any build.

```python
from mcbuild import Build, land, light, nature, physics, village, world

b = Build("harbour isle")
ground = land.sea(b, ((-44, -44), (44, 44)))                    # y=62, as in the game
land.island(b, ground, ((-38, -38), (38, 38)), height=10, seed=4)
ways = dict(village.square(b, ground, 0, 0, 7))
ways.update({c: y for c, y in village.street(b, ground, [(7, 0), (16, -3), (26, 1)]).items() if c not in ways})
house = village.relatives(1, seed=2)[0]
spot = village.settle(b, ground, *village.house(**house), at=(17, -8), side="south")
village.doorstep(b, ground, spot, ways)
nature.woods(b, ground, kinds=("cherry",), density=.3, keep=ways)
light.brighten(b)
physics.mend(b)

x, z = spot.door
start = (0, ways[0, 4] + 1, 4)                                  # where the feet are: the block above the paving
world.travel(b, -2, ways[-2, -3] + 1, -3, "south", ["Old house", "click to go"], (x, spot.y + 1, z), yaw=180)
world.travel(b, x + 2, spot.y + 1, z, "south", ["Back to square"], start, yaw=180)
world.save(b, "Harbour Isle", spawn=start, biome="cherry_grove", biomes=[(((-38, 30), (38, 38)), "beach")])
```

## What it does for you

- **Under the build:** stone, deepslate and bedrock. A bridge or a jetty past the shore keeps the open sea below it.
- **Around it:** `around="sea"` (default), `"grass"` at the height of the border, `"void"`. The game goes on with the same layers for ever, without a step.
- **Peaceful by default:** `mode="creative"` or `"adventure"` have no monsters and no rain, and nothing burns or eats the place. `"survival"` is an ordinary world.
- **Biomes** colour the grass and the leaves and bring their sounds: `biomes=[(area, "cherry_grove"), ...]` over `biome`. An unknown name is refused.
- **`nether=`** takes a second Build, at y from 0 to 127, in a sea of lava at 31. A portal joins the two if both sides are built and lit: 8 blocks here are 1 block there.
- **Refused before anything is written:** a start or a sign that leads into a wall, into water or over a drop.
- **Where it goes:** the `saves` of the user's game if it can open it, else `~/Gablecraft/worlds/`: then give them the folder and say where to copy it. A
  world of theirs, or one they already opened, is never replaced: the new one takes another name.

## Limits and traps

- **Size:** a Build is kept in memory. Up to about 400 x 400 blocks is comfortable (a few minutes); keep the land thin, `save` adds the rock.
- **A travel sign works only in a world written here.** Since 26.4 a sign runs its command only if the file allows it; `world.travel` allows it for
  that one jump and nothing else. Never allow it for signs that come from someone else's schematic.
- **Empty chests, plain banners:** a world keeps the words of signs and the contents of containers from Circuit Lab, not the items of a loaded schematic, nor its animals.
- **The first opening is slower:** the game works out the light then. Say it, so that nobody thinks it is stuck.
- **Do not write into a world the user plays in.** To change a delivered one, write a new world.
- `consider: the sea around would run in`: an opening of the border is below the sea. Close it, or make the land wider there.
