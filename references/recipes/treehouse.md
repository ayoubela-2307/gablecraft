# Recipe: tree house

A round elven house in a giant tree, reached by a ramp that winds up the trunk, with a hanging bridge to a lookout in a second tree. Use it alone in a wood, or
repeat its two halves to make a hamlet or a city. Style: [elven](../styles/elven.md). Tools: `grove`.

## Steps

1. **Trunks first**, bare (`grove.trunk`). Everything else is placed from their middle and their radius.
2. **Ways on paper:** a `grove.Walks` with its decks, its ramp and its bridge, all given as centres and heights. `build` lays the floors, opens the deck where the ramp comes up,
   and puts a railing at every edge.
3. **Keep the way free:** `keep = w.clear()`, and add what each `grove.bower` returns.
4. **Houses:** `bower(..., trunk=t)` round a trunk, `bower` alone on a deck beside it, `glass=None` for an open pavilion. Point the doors at the bridge and the ramp.
5. **Furnish** round the trunk before the leaves come.
6. **Crowns last:** `t.crown(...)`, `t.brackets(...)` under each deck, then `t.plant(b, keep)`: leaves and boughs grow round all that stands there.
7. **Ground:** roots, moss, a trail to the foot of the ramp, small trees far enough to leave the trunks in view.

```python
import math

from mcbuild import Build, grove, light, nature, physics


def build(height=20, reach=36, wall="pale_oak", roof="dark_prismarine", rib="waxed_oxidized_cut_copper", leaves=grove.GOLD, seed=0):
    b = Build("tree_house")
    ground = nature.terrain(b, -24, -24, reach + 20, 24, 0, 0, seed=seed)
    home = grove.trunk(b, 0, 1, 0, height + 34, 4, seed=seed + 2)
    look = grove.trunk(b, reach, 1, -6, height + 26, 3, seed=seed + 5)

    w = grove.Walks([home, look])                      # the ways: heights are those of the feet
    foot = w.ramp(0, 0, 5.6, 1, height, end=100, width=2.4)
    w.deck(0, 0, 13, height)
    w.deck(reach, -6, 7, height + 2)
    w.bridge((0, 0, height), (reach, -6, height + 2), width=3, sag=1)
    w.build(b)
    keep = w.clear()

    to = math.degrees(math.atan2(-6, reach))
    keep |= grove.bower(b, 0, height, 0, 9.5, doors=(to, 180), height=5, wall=wall, roof=roof, rib=rib, trunk=home)
    keep |= grove.bower(b, reach, height + 2, -6, 5, doors=(to + 180, 90), glass=None, wall=wall, roof=roof, rib=rib, trunk=look, eaves=1.5)

    ways = {c for c, hs in w.cells().items() if any(k == "ramp" and h > 2 * height - 7 for h, k in hs.items())}
    pieces = ("bookshelf", "barrel[facing=up]", "crafting_table", "chiseled_bookshelf[facing=south]", "loom[facing=south]", "bookshelf")
    for i, s in enumerate(pieces + pieces):            # along the wall, away from the doors and the ramp
        a = math.radians(205 + 11 * i if i < 6 else 25 + 11 * (i - 6))
        x, z = round(8.2 * math.cos(a)), round(8.2 * math.sin(a))
        if (x, z) not in ways and b.get(x, height, z) == "minecraft:air" and not b.get(x, height - 1, z).endswith("air"):
            b.set(x, height, z, s)
            if i % 3 == 0:
                b.set(x, height + 1, z, "potted_fern")

    for t, deck, r in ((home, height, 12), (look, height + 2, 6)):
        t.crown(.66, 12, 8, ground)
        t.brackets(deck, r)
        t.plant(b, keep, leaves=leaves)

    nature.trail(b, [(-22, 16), (-12, 12), foot], ground, width=3, seed=seed)
    near = {c for c in ground if math.hypot(*c) < 17 or math.hypot(c[0] - reach, c[1] + 6) < 12 or b.get(c[0], ground[c], c[1]) != "minecraft:grass_block"}
    nature.woods(b, ground, kinds=("birch", "spruce"), density=.4, sizes=("small",), keep=near, seed=seed + 3)
    nature.undergrowth(b, ground, density=.3, flowers=("lily_of_the_valley", "allium", "azure_bluet"), seed=seed)
    physics.mend(b)
    light.brighten(b)
    return b
```

## Variations

- **Higher:** `height=32`. The ramp takes one more turn by itself; keep at least 14 blocks of trunk above the deck for the roof.
- **A hamlet:** four or five trees at 28 to 45 blocks from each other, decks at different heights, bridges that make a loop. See `examples/gallery/elven_city.py`.
- **Two storeys of decks:** a wide market deck below, the house 15 to 20 blocks above it, and a second ramp from one to the other at another radius.
- **Older worlds than 26.3:** `leaves=("azalea_leaves", "oak_leaves")` for green, `("cherry_leaves",)` for pink.
- **A stilt village or a cliff:** `Walks` needs no tree: decks on posts, bridges from ledge to ledge.

## Common mistakes

- Planting the crown before the decks: boughs end up in the rooms. Trunk, ways, houses, crown.
- A bridge from edge to edge. Give the middles of the two decks: the tool finds the edges, and refuses a slope one cannot walk.
- A house as wide as its deck: leave 3 blocks of gallery round it, that is where the view is.
- Laying another floor over the last steps of a ramp: replace planks only, never slabs.
- Small trees against the trunks: they hide the roots, which make the tree look old.
