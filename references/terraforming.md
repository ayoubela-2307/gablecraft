# Terraforming: changing land that is already there

For land the user already has: a piece of their world saved as a schematic, or a finished scene. To make new ground
under a new build, use `nature.terrain` ([nature.md](nature.md)).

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
| "a hollow", "dig here" | `land.dig(b, ground, area, 4)` |
| "widen the river", "a bay" | `land.dig(b, ground, area, 5)` with an area that reaches the water: it comes in at its own level |
| "a lake", "a pond here" | `land.dig(b, ground, area, 5, water=True)` |
| "flat, to build on" | `land.flatten(b, ground, land.columns(place, grow=6))` |
| "a cliff" | `land.cliff(b, ground, area, 10, facing="south")` |
| "make this slope steeper, rocky" | `land.cliff(b, ground, area)`: it finds the side and the height by itself |
| "softer", "less bumpy", "it looks artificial" | `land.smooth(b, ground, area)`; `amount=0.5` a touch, `3` a lot |
| "I want to walk up there" | `land.smooth(b, ground, area, steepest=1)` |
| "a river", "a path", "a waterfall" | `nature.river`, `nature.trail`, `nature.cascade` with this `ground` |

`area` is any list of `(x, z)` or `(x, y, z)` cells, such as the selection of the editor, or two opposite corners.
`land.columns(area, grow=6)` makes it 6 blocks wider on every side.

## Sizes that look right

- **A hill needs room:** an area 4 to 5 times as wide as the hill is high gives grass slopes, 3 times gives steep ones,
  less turns to rock. If the user selected a small place and wants a tall hill, take a wider area and say so.
- **The slopes are inside the area.** The heart of the area gets the full change and its limits get none. For a level place
  of 20 × 20, give 32 × 32 (`grow=6`), and tell the user that the ground is joined 6 blocks around.
- **A cliff** needs an area 2 to 3 times as deep as it is high: the foot, the face, then the top that joins the land behind.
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

1. **Big shapes first, then small ones:** hills and cliffs, then `dig`, then a last `smooth(..., amount=0.5)` over places
   where two changes meet. Read the ground again (`land.read`) after anything built by hand or by `nature`.
2. **Two or three changes of different sizes** look better than one: a hill of 9 with a shoulder of 4 beside it,
   overlapping. A single round hill in a plain looks placed there.
3. **Dress only what you changed:** `nature.undergrowth(b, {c: ground[c] for c in changed}, 0.15)` gives new slopes the same
   grass as the rest. Look at the density around first.
4. **Do not plant trees, add rocks or lay paths nobody asked for.** Offer them in one line instead. Land the user knows
   well is not an empty plot.
5. Say what went: compare `len(ground.trees)` before and after, and tell the user if a tree was lost.

## Common mistakes

- An area drawn right against the house: the 2 blocks around it do not move, so a high hill there ends in a steep bank.
  Leave 6 blocks or more.
- Asking for 20 blocks of height in a small selection: it makes a rock tower, not a hill.
- Using `nature.terrain` or `Build.fill` on existing land: everything there is lost, and the seams show.
- Calling `land.read` before placing the house, then changing the land with that old `ground`: read it again after building.
- Changing the land under a finished house. Move the hill, not the house; or do the land first, then build.
