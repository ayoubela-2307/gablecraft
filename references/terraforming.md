# Terraforming: changing land that is already there

For land the user already has: a piece of their world saved as a schematic, or a finished scene. Also for mountains and
islands in a new scene. To make simple new ground under a new build, use `nature.terrain` ([nature.md](nature.md)).

`land` reads the ground, changes its shape inside an area, and joins the result to what is around. You choose the
place, the tool and the size; it takes care of the rest:

- grass, soil and rock are laid again as they are in that place (a desert stays a desert), with bare rock on steep faces;
- **buildings are never touched**, nor the 2 blocks around them, nor the ceiling of a cellar;
- rivers and their banks stay (except with `dig`); water never spills;
- trees and flowers move with the ground. A tree whose place becomes water or bare rock is gone;
- nothing changes outside the area, and the edge of the file stays, because it has to meet the world once pasted.

```python
from mcbuild import Build, land, nature
b = Build("valley")
nature.terrain(b, -30, -30, 30, 30, 20, 2, seed=3)          # here: the user's file, formats.load(path)
ground = land.read(b)                                       # once, then every tool keeps it up to date
changed = land.hill(b, ground, ((-24, -24), (2, 4)), 9, seed=1)
print(len(changed), "columns changed,", len(ground.trees), "trees left")
```

## Which tool

| The user says | Call |
|---|---|
| "a hill here", "raise this" | `land.hill(b, ground, area, 8)` |
| "a mountain", "mountains behind the house" | `land.mountain(b, ground, area, 40)`; a long area makes a range |
| "with snow", "no snow" | `snow=True`, `snow=False`, or `snow=95` for the y where it begins |
| "an island", "islands" | `land.island(b, ground, area, 12)`: the area is a piece of open water |
| "an island from nothing", "an archipelago" | `ground = land.sea(b, ((0, 0), (149, 149)))`, then an `island` or several |
| "a canyon", "a gorge", "a ravine" | `land.canyon(b, ground, area, 16)`; `water=True` for a stream; `width=8` for a narrow ravine |
| "a canyon from here to there" | `land.canyon(b, ground, area, 16, path=[(x, z), (x, z), ...])` |
| "a cave" | `land.cave(b, ground, area)`; `lush=True` for moss and glow berries; `lit=False` to leave it dark |
| "an arch", "a rock bridge" | `land.arch(b, ground, area, 20)`: it goes along the length of the area |
| "a lava lake", "a sea of lava" | in the Nether `land.dig(b, ground, area, 5, water=True)` is lava by itself; from nothing: `land.sea(b, area, fluid="lava")` |
| "basalt pillars" | `nature.basalt(b, area_cells, ground, 10)` |
| "a hollow", "dig here" | `land.dig(b, ground, area, 4)` |
| "widen the river", "a bay" | `land.dig(b, ground, area, 5)` with an area that reaches the water: it comes in at its own level |
| "a lake", "a pond here" | `land.dig(b, ground, area, 5, water=True)` |
| "flat, to build on" | `land.flatten(b, ground, land.columns(place, grow=6))` |
| "a cliff" | `land.cliff(b, ground, area, 10, facing="south")` |
| "a waterfall", "a cascade here" | `land.waterfall(b, ground, area, 13, facing="south")`: cliff, fall, pool and stream in one call; `path=True` for a trail up to the spring |
| "make this slope steeper, rocky" | `land.cliff(b, ground, area)`: it finds the side and the height by itself |
| "softer", "less bumpy", "it looks artificial" | `land.smooth(b, ground, area)`; `amount=0.5` a touch, `3` a lot |
| "I want to walk up there" | `land.smooth(b, ground, area, steepest=1)` |
| "a river", "a path", "a torrent from ledge to ledge" | `nature.river`, `nature.trail`, `nature.cascade` with this `ground` |

`area` is any list of `(x, z)` or `(x, y, z)` cells, such as the selection of the editor, or two opposite corners.
`land.columns(area, grow=6)` makes it 6 blocks wider on every side.

## Sizes that look right

- **A hill needs room:** an area 4 to 5 times as wide as the hill is high gives grass slopes, 3 times gives steep ones,
  less turns to rock. If the user selected a small place and wants a tall hill, take a wider area and say so.
- **A mountain** wants an area 2.5 to 3 times as wide as it is high (100 × 100 for 40). It needs 20 × 20 free at least.
  Without `height` it takes what the area allows. More height in the same place gives sheer walls and needles.
  Rivers and houses inside the area stay, and the valleys come down to them: a village at the foot of the peaks is one
  call, with the village inside the area.
- **An island** is smaller than its area: water stays open all around. Give 60 × 60 for an island of about 45.
  `height` 3 to 6 is a sandbank with grass, 10 to 16 a green island with rocky capes, 25 and more a mountain in the sea.
  The bed of the sea has to be in the file. In a river it leaves a channel on both sides.
- **A canyon** winds only if the area is wider than it: give 40 × 100 for one of 24 wide. It comes up gently at both ends,
  so an area at least 6 times as long as it is deep can be walked from end to end. In red sand its walls are bands of terracotta.
- **A cave** needs about 24 × 24 without buildings or water. Best is an area that holds the foot of a hill or a cliff
  and what is behind it: the way in opens in the slope. On flat land it is a ramp, and the file has to be about 20 deep.
  Glow lichen keeps monsters away; tell the user it is there on purpose. `size` is the radius of the hall.
- **An arch** needs a strip about 3 times as long as it is wide, 18 × 7 at least; 60 × 22 with a height of 24 is a landmark.
  Its feet stand on land or on the bed of the water, and boats and paths go under it. If a building is in the way it takes
  another place in the area, or a shorter span: give a wide area when you do not mind where it stands.
- **Vary the sizes:** one large island and two or three small ones, not in a row; a main peak with a lower one beside it.
- **The slopes are inside the area.** The heart of the area gets the full change and its limits get none. For a level place
  of 20 × 20, give 32 × 32 (`grow=6`), and tell the user that the ground is joined 6 blocks around.
- **A cliff** needs an area 2 to 3 times as deep as it is high: the foot, the face, then the top that joins the land behind.
- **A waterfall** needs 26 × 26 at least, for a fall of 7 or 8. For 13 give about 65 × 60: the cliff curves round the pool on
  one side, and the other side is a slope you walk up. On a hillside it finds its side and height by itself; on flat land say
  `facing`, the side one looks at it from (the house, the path). `width` is the number of columns of water: 2 to 5 look right, more is a sheet.
- **A lake** of 5 blocks deep needs at least 20 × 20. On a slope the water settles at the lowest bank; when there is no
  room for one, `dig` says so: flatten first, or dig deeper.
- Change `seed` when the shape does not please: same place, another outline.

## In the live editor

The selection is the area: "here" means `s.selection`. One tool, one push, so that the user can undo it.

```python
# no-run
from mcbuild import land, live, render
s = live.connect()
b = s.build
ground = land.read(b)
changed = land.cliff(b, ground, s.selection, 10, facing="south", seed=2)
xs, zs = [c[0] for c in changed], [c[1] for c in changed]
render.render(render.crop(b, (min(xs) - 8, min(zs) - 8, max(xs) + 8, max(zs) + 8)), "look.png", view="sw", scale=10)
print(s.push("a cliff here"))                   # after you have looked at the picture
```

- With one block selected, grow it: `land.columns(s.selection, grow=14)`.
- **Look at the picture before the push**, from the side the change can be seen.
- `ValueError: nothing can change here` means that the area holds only a building, water or the edge of the file: ask the
  user for another place, or for more room.

## Making it natural

1. **Big shapes first, then small ones:** mountains and islands, hills and cliffs, then `dig`, then a last `smooth(..., amount=0.5)` over places
   where two changes meet. Read the ground again (`land.read`) after anything built by hand or by `nature`.
2. **Two or three changes of different sizes** look better than one: a hill of 9 with a shoulder of 4 beside it,
   overlapping. A single round hill in a plain looks placed there.
3. **Dress only what you changed:** `nature.undergrowth(b, {c: ground[c] for c in changed}, 0.15)` gives new slopes the same
   grass as the rest. Look at the density around first.
4. **Do not plant trees, add rocks or lay paths nobody asked for.** Offer them in one line instead. Land the user knows
   well is not an empty plot.
   New land is another matter: an island or a mountain made from nothing is a bare build. Dress it as one, with
   `nature.woods` on the low gentle parts, `nature.undergrowth`, a few `nature.boulders` near the beach, and leave the
   beaches, the crests and the snow empty.
5. Say what went: compare `len(ground.trees)` before and after, and tell the user if a tree was lost.

## In the Nether

`land.read` looks at what the land is made of. On netherrack, nylium, basalt or blackstone every tool follows: "water" means lava, on
beds of blackstone and magma; new faces are netherrack, basalt and blackstone; there is no snow, moss, gravel or sand. Keep
3 blocks between a stream of lava and a path. In the Overworld, a pool of lava is `land.dig` without water, then lava set by hand below the rim.

## Common mistakes

- An area drawn right against the house: the 2 blocks around it do not move, so a high hill there ends in a steep bank.
  Leave 6 blocks or more.
- `nature.terrain` with a large `amplitude` for mountains: it makes round bumps. Lay flat land with it, then call
  `land.read` and `land.mountain`.
- A picture from above shows nothing of a cave: cut the land open at the height of the hall. Make a `Build` with the
  blocks up to that y and render it.
- A copy from a server that hides its ores is full of false ones: `land` ignores them when it picks the rock, but a deep cut can still show
  a few. Turn them into the rock around them first (`_ore` blocks, `raw_*` blocks, `ancient_debris`), if the user agrees.
- A waterfall made by hand with one source on top of a wall: it spreads over the rock like a flat blue strip. A fall is drawn block by
  block: sources behind the lip, `water[level=1]` on it, `water[level=8]` all the way down, and sources under it. `land.waterfall` does this.
- A canyon or a cave in a file that is only a few blocks deep. Ask the user to copy the place from further down.
- Asking for 20 blocks of height in a small selection: it makes a rock tower, not a hill.
- Using `nature.terrain` or `Build.fill` on existing land: everything there is lost, and the seams show.
- Calling `land.read` before placing the house, then changing the land with that old `ground`: read it again after building.
- Changing the land under a finished house. Move the hill, not the house; or do the land first, then build.
