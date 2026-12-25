# Elven (tree cities, houses in giant trees, halls under golden leaves)

For "elven", "elf city", "tree house", "treetop village", "Lothlorien", "wood elves" or "fairy forest" requests. The tools are in `grove`. Worked example:
`examples/gallery/elven_city.py`, six giant trees with a market, a great hall, houses, a library and a hanging garden, all joined by bridges. For one house start from the
[tree house](../recipes/treehouse.md) recipe. The golden leaves need Minecraft 26.3; with `older_palette()` it works from 1.20.1.

## Palette

- **Bark:** silver grey, three woods from the light ridges to the dark hollows: acacia wood, pale oak wood, dark oak wood (`grove.BARK`).
- **Leaves:** one colour for all the giants. Gold (`grove.GOLD`: poplar) with a little orange in the shade; green or pink also work. Small trees below in dark green.
- **Walls:** pale oak, nearly white, between slender dark posts, with more glass than wood.
- **Roof:** sea green, dark prismarine, with its edge and its ribs in green copper. It must be neither the colour of the leaves nor that of the bark.
- **Walks:** spruce floors, dark oak rims and railings: they draw the line of each deck from afar.
- **Accent:** gold and a few teal cloths, inside only.

```python
from mcbuild import Material

def palette():
    return {
        "foundation": Material([("spruce_planks", 1)]),            # the decks
        "wall": "pale_oak_planks",
        "frame": "stripped_dark_oak_log",
        "rim": "dark_oak_planks",
        "roof": "dark_prismarine",
        "rib": "waxed_oxidized_cut_copper",
        "accent": "gold_block",
        "bark": ("acacia_wood", "pale_oak_wood", "dark_oak_wood"),
        "leaves": ("yellow_poplar_leaves", "yellow_poplar_leaves", "orange_poplar_leaves"),
        "wood_family": "pale_oak",
    }

def older_palette():                                    # before 26.3, and before pale oak (1.21.4)
    return dict(palette(), wall="birch_planks", wood_family="birch", bark=("acacia_wood", "spruce_wood", "dark_oak_wood"), leaves=("azalea_leaves", "oak_leaves"))
```

## Shapes and roofs

- **Everything is round:** trunks, decks, houses. Straight lines are only for the bridges.
- **The house goes round the trunk** (`grove.bower(..., trunk=t)`): the bark is its inner wall, and the trunk comes out through the roof. Small houses stand on their own deck beside
  the tree, two to a tree, like fruit on a branch.
- **Roofs sweep:** steep at the top, nearly flat at the eaves, turned up at the edge. The tool draws them; ribs only on roofs of radius 8 and more, a small one gets speckled.
- **Ramps, not stairs,** wind up the trunk in slabs, and hanging bridges sag a little between two decks of different heights.
- **Brackets** curve out of the trunk under each deck: without them the decks look pinned on.

## Proportions

For a city: trunks 4 to 7 in radius and 55 to 95 high, 40 to 50 blocks from the next; the main tree a third taller than the others and in the middle. Decks at 20 to 46, no two
neighbours at the same height. A deck is 3 to 5 blocks wider all round than its house. The crown starts at two thirds of the height, so that the houses stay in view under it.

For one house: a trunk of radius 4, 50 to 55 high, the deck at 20.

A ramp climbs about 3 times its radius in a turn. A bridge needs two blocks along for each block up, its sag included.

## Signature details

- **A loop:** one can go round the city and come back another way. Check that every place is reached on foot.
- **Lanterns on long chains** and glowing vines under the rims and the boughs, at uneven lengths.
- **A great hall** round the main trunk, its table curved along the wall, its throne against the bark.
- **A garden on a deck,** with a cherry tree, a pool and benches; a market with a few striped stalls on the lowest and widest deck.
- **On the ground,** big roots, moss, a stream, a trail with a carved gate, fallen golden leaves, lights hidden under moss carpets.

## Avoid

- Decks full of stalls and barrels: leave the middle free and group things at the edge.
- Crowns that touch the roofs or join into one ceiling: each tree keeps its own outline.
- A white wall spotted with other woods: keep it plain, the posts and the glass give the rhythm.
- Green roofs under green leaves. Change one of the two.
- Railings across the way in: `Walks.build` opens them where two ways meet; do not add any by hand.
- Dark ground under the decks: monsters appear there by day. Hide shroomlights under moss carpets.
