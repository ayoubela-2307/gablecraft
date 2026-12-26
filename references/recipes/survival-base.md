# Recipe: survival base

A house to live from: a labelled storage wing, furnaces, a crafting corner, a bed under the roof and a field that feeds the player, all in blocks of the first
evenings (logs, planks, cobblestone, glass). Use it for "a base", "a starter house", "a house for my survival world". Tools: `plans`, `interiors.chest_wall`, `props.farm`.

## Steps

1. **Ask or choose the wood** the player has most of: it makes the frame, the floors and the roof. A second, paler wood fills the walls.
2. **Two wings:** the house and, at right angles, a storage wing without windows on its sides: chests take these walls.
3. **Foundation of one layer above the ground**, not deeper: every buried block has to be mined by hand.
4. **Storage:** two `chest_wall` face to face with three blocks between them, two chests high, one label for each pair.
5. **Work:** furnaces and a smoker (never lit: they are empty), a crafting table on the way from the door to the chests.
6. **Loft** (`plans.loft`) with the bed, reached by real stairs, not a ladder.
7. **Field** (`props.farm`) in view of the door, gate towards the house, a path from one to the other.
8. **Light the whole plot:** a lamp every 8 blocks or so, or the first creeper takes the porch away.

```python
from mcbuild import Build, elements, interiors, light, nature, physics, plans, props, roofs


def build(wood="spruce", wall="birch_planks", stone="cobblestone", roof="spruce", trim="dark_oak", store=9, farm=(-17, 0, -6, 12),
          labels=("Stone", "Wood", "Ores", "Food", "Farm", "Tools", "Redstone", "Misc"), seed=0):
    b = Build("survival_base")
    main, wing = (0, 0, 14, 8), (6, 6, 14, 8 + store)
    ground = nature.terrain(b, -22, -9, 23, 16 + store, 0, 0, seed=seed)

    low, top = plans.Plan(main, wing), plans.Plan(main)
    plans.base(b, low, 0, 1, stone)
    bays = plans.storey(b, low, 2, 5, wood, wall, step={"south": 6, "north": 5})
    plans.floor(b, low, 1, f"{wood}_planks")
    entry = next(v for v in bays if v.facing == "south" and v.z <= 8)
    porch = plans.door(b, entry, wood=wood, step=stone)
    for v in bays:
        if v != entry and v.width >= 2 and not (v.facing in ("east", "west") and v.z > 6):     # chests stand on the sides of the wing
            plans.window(b, v, 3, wood=wood, shutters=v.width >= 4, flowers=v.facing == "south")
    plans.roof(b, [(*main, "x"), (*wing, "z")], 6, roof, trim=trim, gable_fill=wall, gable_frame=wood)
    for x in (0, 14):                                  # daylight in the loft
        b.fill(x, 7, 4, x, 8, 4, "glass_pane")
    b.fill(10, 7, wing[3], 10, 8, wing[3], "glass_pane")
    elements.chimney(b, 11, 1, spec=stone, smoke=True)
    plans.loft(b, top, 5, f"{wood}_planks")
    for x in range(7, 14):                             # a railing where the loft looks down on the chests
        if b.get(x, 6, 7) == "minecraft:air":
            b.set(x, 6, 7, f"{wood}_fence")

    stairs = interiors.staircase(b, 4, 2, 2, "east", 4, wood)
    for x, s in ((10, "furnace"), (11, "furnace"), (12, "smoker")):
        b.set(x, 2, 2, f"{s}[facing=south,lit=false]")
    b.set(12, 2, 3, "crafting_table")
    interiors.furnish(b, 2, 2, 5, 6, 2, "dining", wood, hearth=None, keep=stairs | {(entry.middle[0] + i, 6) for i in (-1, 0, 1)}, seed=seed + 3)
    n = (wing[3] - 9) // 2 * 2
    half = n // 2
    for x, facing, words in ((8, "east", labels[:half]), (12, "west", labels[half:n])):
        interiors.chest_wall(b, x, 2, 8, facing, n, labels=words, wood=wood)
    interiors.furnish(b, 2, 2, 12, 6, 6, "bedroom", wood, hearth=None, keep=stairs, seed=seed + 6)

    fx0, fz0, fx1, fz1 = farm
    props.farm(b, *farm, 0, wood=wood, gate="east", seed=seed)
    gate = (fx1 + 1, (fz0 + fz1) // 2)
    nature.trail(b, [porch, (porch[0], porch[1] + 5), (1, 15 + store)], ground, 3, seed=seed + 4)
    nature.trail(b, [(porch[0], porch[1] + 2), gate], ground, 2, seed=seed + 5)
    props.woodpile(b, 15, 1, 9, "east", wood, 4, 2, seed=seed + 1)
    for x, z in ((porch[0] + 2, porch[1] + 5), (17, 2), (17, 8 + store), (-4, -4), (10, -4), (-12, 16), (3, 13 + store)):
        props.lamp_post(b, x, ground[(x, z)] + 1, z, "lantern", wood)

    used = {(x, z) for x in range(-4, 19) for z in range(-4, 13 + store)} | {(x, z) for x in range(fx0 - 2, fx1 + 4) for z in range(fz0 - 2, fz1 + 3)}
    nature.woods(b, ground, ("oak", "birch"), 0.5, ("small", "medium"), keep=used | {c for c in ground if c[1] > 10}, seed=seed + 6)
    way = {(porch[0] + i, porch[1] + k) for i in (-1, 0, 1) for k in (0, 1, 2)}
    nature.undergrowth(b, ground, 0.12, seed=seed + 7, keep=way)
    light.brighten(b)
    physics.mend(b)
    return b
```

## Variations

- **More storage:** `store=13` makes the wing longer, with four more double chests; give eight to twelve labels.
- **Other woods:** `build(wood="oak", trim="oak")`. The walls stay the palest part: all in one wood, a house is a brown lump.
- **Only what they have:** ask for their chests' content and run `stock` ([survival](../survival.md)).
- **Later in the game:** an enchanting corner (15 bookshelves round the table, one block of air between), a cellar for a mine entrance, a pen beside the field.
- **A hidden door, a sorter, an automatic farm** are circuits: [machines](../machines.md).

## Common mistakes

- A pretty vegetable patch (`props.garden_bed`) where the player asked to live from it: it has gaps and too few plants.
- Furnaces that burn with nothing inside, chests under a full block (they do not open), a chest wall with one block in front of it.
- Rare things in a starter house: bookshelves by the dozen, copper, quartz, mossy stone bricks in the foundation.
- Trees in front of the house or the field: they belong behind.
- A plot in the dark: the house is lit, the doorstep is not.
