# Gothic (cathedrals, abbeys, chapels, colleges)

For "gothic", "cathedral", "church", "abbey", "monastery", "cloister", "college", "Notre-Dame" or "vampire castle" requests.
The tools are in `gothic`. Worked example: `examples/gallery/gothic_cathedral.py`, a cathedral with its crypt, bells, cloister and square. For a small church start from the
[chapel](../recipes/chapel.md) recipe. Works from Minecraft 1.20.1.

## Palette

- **Walls:** one pale stone, alone: calcite, or smooth sandstone for a warm church. Do not sprinkle grey into it: the relief makes the texture.
- **Frame:** polished andesite for all that a mason would dress: ribs, shafts, window frames, string courses, parapets.
- **Foundation:** stone bricks with a little andesite, up to the floor and no higher.
- **Roof:** deepslate tiles, very dark, with a crest of green copper along the ridge. The slender spire over the crossing in green copper too.
- **Accent:** gold, only for the bosses, the altar and the hubs of the chandeliers. The colours come from the glass.
- **Wood:** dark oak for doors, stalls, benches and sound boards.

```python
from mcbuild import Material

def palette():
    return {
        "foundation": Material([("stone_bricks", 6), ("andesite", 1), ("cracked_stone_bricks", 1)], scale=2.5, seed=3),
        "wall": "calcite",
        "frame": "polished_andesite",
        "stone_family": "stone_brick",                 # stairs, slabs, walls: copings, pinnacles, railings
        "roof": "deepslate_tiles",
        "roof_family": "deepslate_tile",
        "accent": "gold_block",
        "crest": "waxed_oxidized_cut_copper",
        "wood_family": "dark_oak",
    }

def dark_palette():                                    # a vampire castle, a ruined abbey
    return dict(palette(), wall="polished_deepslate", frame="deepslate_bricks", stone_family="deepslate_brick", crest="waxed_cut_copper",
                foundation=Material([("cobbled_deepslate", 3), ("deepslate_bricks", 2)], seed=3))
```

Glass for `gothic.window` and `gothic.rose`: "blue" in most windows, "red" or "purple" in one of four, "gold" and "green" in the chapels, "pale" in a cloister.

## Shapes and roofs

- **The bay is the unit.** Draw the lines of pillars first; ribs, shafts and buttresses stand on the lines, arches and windows between two lines. Everything repeats from one
  bay to the next, and the two sides mirror each other.
- **Plan of a cross:** nave and lower aisles, a transept as high as the nave, a choir that ends in a half circle with a walk and small round chapels behind it.
- **Three storeys inside:** tall arches, a dark gallery (`gothic.arcade` with `back="deepslate_tiles"`), windows up to the vault. Thin shafts run from the floor to the ribs.
- **Every room is vaulted:** `rib_vault` bay after bay (they share the row of the pillars), `apse_vault` for the round end and, with `inner`, for the walk round it.
- **Outside, the weight goes down in steps:** `flying_buttress` from the wall over the aisle to a pier, the pier steps back as it rises (`buttress`), a `pinnacle` ends it.
- **Roofs** twice as steep as a house: `roofs.pitched(..., pitch="steep")`, `round_roof` round the choir; low lean-to roofs of slabs over the aisles.
- **The front:** two towers, three portals under gables, the rose in the middle, an open gallery over it. Each storey is marked by a string course.

## Proportions

For a cathedral with a nave 13 wide inside: bays of 8, aisles 7 wide, arches 13 high, vault of the nave 34 high (more than twice its width), ridge 53 above the floor, towers 53 to the
parapet and 87 to the point. A window is 5 wide and 11 to 13 high; a rose has a radius of 5 or 6. Length: five bays, the crossing, two bays, the half circle.

For a chapel: 9 wide, bays of 6, vault 12 high, roof as high as the walls.

A pointed arch rises by nearly its width (the default of `gothic.arch`). When it rises by half its width it is a round arch, and the style is gone.

## Signature details

- **A rose** above the main door, and one in each arm of the transept, in another colour.
- **Portals** (`gothic.portal`) in a porch in front of the wall, with three or four orders, a carved tympanum and a lamp at the foot of each jamb.
- **Spires** with crockets (`gothic.spire`), and four pinnacles round their foot; sound boards in the openings of the belfry, real bells and one great bell of copper behind them.
- **Inside:** a labyrinth in the floor, stalls with a wooden screen, a golden altar on two steps, an organ on a stone gallery above the entrance, chandeliers on long chains.
- **To explore:** a crypt under the choir with low vaults and a stair from each aisle; a round stair up each tower to the ringers' room, the bells, the gallery between the
  towers and the oak frame under the roof.
- **Round it:** a paved square with steps up to the doors, a cloister with a garden and a well, a graveyard under old trees.

## Avoid

- Grey blocks sprinkled over white walls. Weather the foot at most.
- Flat fronts: every bay needs a buttress, a set-back window and a string course.
- Coloured glass panes: they show gaps in deep openings. The tools set full glass blocks, one block behind the face.
- Round ends drawn with square corners. `apse_openings` puts the arches and windows on the curve.
- Closed hollows above the vaults. Fill them with rubble as the builders did, or lay a floor there and hang lamps.
- Trees in front of the facade or against the choir: keep both in view.
- Lamps only at the top: with a vault 34 high the floor stays black. Hang them on chains, 5 to 9 blocks above the floor.
